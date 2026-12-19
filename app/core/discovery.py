"""服务端目录探测：找 jar、读 server.properties、检查 EULA 与 Java。"""
from __future__ import annotations

import glob
import os
import re
import shutil
import socket
import subprocess
from pathlib import Path
from typing import Any

JAR_PATTERNS = [
    "server.jar", "paper*.jar", "purpur*.jar", "spigot*.jar", "craftbukkit*.jar",
    "fabric-server*.jar", "forge*.jar", "neoforge*.jar", "minecraft_server*.jar", "*.jar",
]


# 常见启动脚本名，按优先级排列（Windows 优先 .bat，Linux 优先 .sh）
SCRIPT_NAMES = [
    "start.bat", "start.cmd", "启动.bat", "开服.bat", "run.bat", "server.bat", "boot.bat",
    "start.sh", "run.sh", "启动.sh", "开服.sh", "boot.sh", "server.sh",
]


def detect_start_script(server_path: str | Path) -> str | None:
    """在目录里找启动脚本，返回文件名（相对路径），找不到返回 None。大小写不敏感。"""
    root = Path(server_path)
    if not root.is_dir():
        return None
    try:
        files = {p.name.lower(): p.name for p in root.iterdir() if p.is_file()}
    except OSError:
        return None
    for name in SCRIPT_NAMES:
        hit = files.get(name.lower())
        if hit:
            return hit
    # 退化：任何 start*/run* 的 .bat/.sh
    for lower, real in sorted(files.items()):
        if lower.endswith((".bat", ".cmd", ".sh")) and (lower.startswith("start") or lower.startswith("run")):
            return real
    return None


def read_server_properties(server_path: str | Path) -> dict[str, str]:
    path = Path(server_path) / "server.properties"
    props: dict[str, str] = {}
    if not path.is_file():
        return props
    try:
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            props[key.strip()] = value.strip()
    except OSError:
        pass
    return props


def is_eula_accepted(server_path: str | Path) -> bool:
    path = Path(server_path) / "eula.txt"
    if not path.is_file():
        return False
    return bool(re.search(r"(?im)^\s*eula\s*=\s*true", path.read_text(encoding="utf-8", errors="replace")))


def write_eula(server_path: str | Path) -> bool:
    path = Path(server_path) / "eula.txt"
    try:
        path.write_text(
            "#By changing the setting below to TRUE you are indicating your agreement to our EULA\n"
            "eula=true\n",
            encoding="utf-8",
        )
        return True
    except OSError:
        return False


def detect_jar(server_path: str | Path) -> str | None:
    root = Path(server_path)
    if not root.is_dir():
        return None
    for pattern in JAR_PATTERNS:
        for p in sorted(root.glob(pattern)):
            if p.is_file():
                return p.name
    return None


def inspect_folder(server_path: str | Path) -> dict[str, Any]:
    root = Path(server_path)
    props = read_server_properties(root)
    plugins_dir = root / "plugins"
    plugin_jars = len(list(plugins_dir.glob("*.jar"))) if plugins_dir.is_dir() else 0
    return {
        "path": str(root),
        "exists": root.is_dir(),
        "jar": detect_jar(root),
        "rcon_port": int(props.get("rcon.port") or 25575),
        "rcon_password": props.get("rcon.password", ""),
        "rcon_enabled": props.get("enable-rcon", "false").lower() == "true",
        "server_port": int(props.get("server-port") or 25565),
        "motd": props.get("motd", ""),
        "level_name": props.get("level-name", "world"),
        "eula": is_eula_accepted(root),
        "has_properties": bool(props),
        "plugin_jars": plugin_jars,
    }


def java_candidates() -> list[str]:
    """按平台列出可能藏着 java 的位置：PATH、JAVA_HOME、以及 Linux 发行版的 JVM 目录。"""
    seen: list[str] = []
    exe_name = "java.exe" if os.name == "nt" else "java"
    for name in ("java", exe_name):
        found = shutil.which(name)
        if found:
            seen.append(found)
    home = os.environ.get("JAVA_HOME", "").strip()
    if home:
        seen.append(str(Path(home) / "bin" / exe_name))
    if os.name != "nt":
        for pattern in ("/usr/lib/jvm/*/bin/java", "/usr/java/*/bin/java",
                        "/opt/java/*/bin/java", "/opt/*/bin/java",
                        "/usr/local/opt/openjdk*/bin/java",
                        "/Library/Java/JavaVirtualMachines/*/Contents/Home/bin/java"):
            seen.extend(sorted(glob.glob(pattern), reverse=True))
    out: list[str] = []
    for item in seen:
        if item and item not in out and Path(item).is_file():
            out.append(item)
    return out


def java_ok(java: str) -> tuple[bool, str]:
    exe = java or "java"
    if Path(exe).is_file():
        return True, exe
    found = shutil.which(exe)
    if not found and exe == "java":
        found = next(iter(java_candidates()), "")
    if found:
        try:
            out = subprocess.run([found, "-version"], capture_output=True, text=True, timeout=8)
            first = (out.stderr or out.stdout).splitlines()
            return True, first[0].strip() if first else found
        except Exception as exc:  # noqa: BLE001
            return False, f"无法执行 {exe}: {exc}"
    return False, f"找不到 Java 可执行文件：{exe}"


def _is_private(ip: str) -> bool:
    return (ip.startswith("192.168.") or ip.startswith("10.")
            or any(ip.startswith(f"172.{i}.") for i in range(16, 32)))


def local_ip() -> str:
    """优先返回家用/公司局域网 IP，避免拿到 169.254 这类链路本地地址。"""
    candidates: list[str] = []
    try:
        import psutil

        for name, addrs in psutil.net_if_addrs().items():
            if any(k in name.lower() for k in ("docker", "veth", "vmnet", "virbr", "br-", "loopback")):
                continue
            for addr in addrs:
                if addr.family == socket.AF_INET and addr.address:
                    candidates.append(addr.address)
    except Exception:
        pass

    try:
        probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        probe.connect(("8.8.8.8", 80))
        candidates.append(probe.getsockname()[0])
        probe.close()
    except OSError:
        pass

    for ip in candidates:
        if _is_private(ip) and not ip.startswith("127."):
            return ip
    for ip in candidates:
        if not ip.startswith(("127.", "169.254.")):
            return ip
    return candidates[0] if candidates else "127.0.0.1"