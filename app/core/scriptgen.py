"""启动脚本生成：按内存、版本、GC 生成 start.sh / start.bat / 单行命令。

GC 参数取自 Aikar's flags（https://mcflags.emc.gs）的公开推荐值。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

AIKAR_MODERN = [
    "-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=200",
    "-XX:+UnlockExperimentalVMOptions", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch",
    "-XX:G1NewSizePercent=30", "-XX:G1MaxNewSizePercent=40", "-XX:G1HeapRegionSize=8M",
    "-XX:G1ReservePercent=20", "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4",
    "-XX:InitiatingHeapOccupancyPercent=15", "-XX:G1MixedGCLiveThresholdPercent=90",
    "-XX:G1RSetUpdatingPauseTimePercent=5", "-XX:SurvivorRatio=32",
    "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1",
    "-Dusing.aikars.flags=https://mcflags.emc.gs", "-Daikars.new.flags=true",
]

AIKAR_118 = [
    "-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=200",
    "-XX:+UnlockExperimentalVMOptions", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch",
    "-XX:G1NewSizePercent=30", "-XX:G1MaxNewSizePercent=40", "-XX:G1HeapRegionSize=8M",
    "-XX:G1ReservePercent=20", "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4",
    "-XX:InitiatingHeapOccupancyPercent=15", "-XX:G1MixedGCLiveThresholdPercent=90",
    "-XX:G1RSetUpdatingPauseTimePercent=5", "-XX:SurvivorRatio=32",
    "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1",
]

AIKAR_LEGACY = [
    "-XX:+UseG1GC", "-XX:+ParallelRefProcEnabled", "-XX:MaxGCPauseMillis=200",
    "-XX:+UnlockExperimentalVMOptions", "-XX:+DisableExplicitGC", "-XX:+AlwaysPreTouch",
    "-XX:G1NewSizePercent=40", "-XX:G1MaxNewSizePercent=50", "-XX:G1HeapRegionSize=16M",
    "-XX:G1ReservePercent=15", "-XX:G1HeapWastePercent=5", "-XX:G1MixedGCCountTarget=4",
    "-XX:InitiatingHeapOccupancyPercent=20", "-XX:G1MixedGCLiveThresholdPercent=90",
    "-XX:G1RSetUpdatingPauseTimePercent=5", "-XX:SurvivorRatio=32",
    "-XX:+PerfDisableSharedMem", "-XX:MaxTenuringThreshold=1",
]

ZGC_21 = [
    "-XX:+UseZGC", "-XX:+ZGenerational", "-XX:+AlwaysPreTouch",
    "-XX:+DisableExplicitGC", "-XX:+ParallelRefProcEnabled",
]

ZGC_17 = ["-XX:+UseZGC", "-XX:+AlwaysPreTouch", "-XX:+DisableExplicitGC"]

BASIC = ["-XX:+UseG1GC", "-XX:MaxGCPauseMillis=200", "-XX:+AlwaysPreTouch",
         "-XX:+ParallelRefProcEnabled"]

VERSION_KEYS = ["1205", "118", "117", "1165"]
VERSION_LABELS = {
    "1205": "1.20.5 以上",
    "118": "1.18 – 1.20.4",
    "117": "1.17",
    "1165": "1.16.5 及以下",
}


@dataclass
class ScriptOptions:
    memory_gb: float = 4.0
    name: str = "server"
    jar: str = "server.jar"
    java: str = "java"
    java_in_folder: str = ""        # Java 放服务器根目录时的子文件夹，如 jre
    fmt: str = "sh"                # sh / bat / cmd
    gc: str = "aikar"              # aikar / zgc / basic
    version: str = "1205"
    extra_jvm: str = ""
    xms_equal: bool = True
    utf8: bool = True
    nogui: bool = True
    auto_restart: bool = False
    mojang_fetch: bool = False       # MorninggloryClip：缺核心时从 Mojang 官方源拉取
    mixin_inject: bool = False       # MorninggloryClip：注入 Mixin agent
    mc_version: str = ""             # 拉取核心用的精确版本号，如 1.21.4
    extra_args: list[str] = field(default_factory=list)


MANIFEST_URL = "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json"
DEFAULT_MIXIN_AGENT = "mcg-mixin-agent.jar"


def gc_flags(gc: str, version: str) -> list[str]:
    if gc == "zgc":
        return list(ZGC_21 if version in ("1205", "118") else ZGC_17)
    if gc == "basic":
        return list(BASIC)
    if version == "1205":
        return list(AIKAR_MODERN)
    if version in ("118", "117"):
        return list(AIKAR_118)
    return list(AIKAR_LEGACY)


def java_binary(opts: ScriptOptions) -> str:
    java = (opts.java or "java").strip()
    folder = (opts.java_in_folder or "").strip()
    if not folder:
        return java
    sep = "\\" if opts.fmt == "bat" else "/"
    exe = "java.exe" if opts.fmt == "bat" else "java"
    if folder.endswith(("/", "\\")):
        folder = folder[:-1]
    return f"{folder}{sep}bin{sep}{exe}"


def _memory_mb(opts: ScriptOptions) -> int:
    return max(512, int(round(opts.memory_gb * 1024)))


def _memory_text(opts: ScriptOptions) -> str:
    """按网页版习惯输出 8G / 4608M：整 G 用 G，半 G 用 M（-Xmx1.5G 部分 JVM 不认）。"""
    gb = max(0.5, round(float(opts.memory_gb) * 2) / 2)
    if abs(gb - round(gb)) < 1e-9:
        return f"{int(round(gb))}G"
    return f"{int(round(gb * 1024))}M"


# --------------------------------------------------------- MorninggloryClip 扩展
def _mcver(opts: ScriptOptions) -> str:
    return (opts.mc_version or "").strip() or "1.21.4"


def _ps_fetch(jar: str, ver: str) -> str:
    """Windows 侧一行 PowerShell：查官方清单 → 取 server.url → 下载。"""
    return (
        "powershell -NoProfile -ExecutionPolicy Bypass -Command \""
        "$ProgressPreference='SilentlyContinue'; "
        f"$m=Invoke-RestMethod '{MANIFEST_URL}'; "
        f"$v=($m.versions | Where-Object {{$_.id -eq '{ver}'}}).url; "
        "if (-not $v) { Write-Host 'version not found on Mojang manifest'; exit 1 }; "
        "$s=(Invoke-RestMethod $v).downloads.server.url; "
        "if (-not $s) { Write-Host 'this version has no official server jar'; exit 1 }; "
        f"Invoke-WebRequest -Uri $s -OutFile '{jar}'; "
        f"Write-Host 'downloaded {jar} from Mojang official source'\""
    )


def fetch_block_sh(opts: ScriptOptions) -> list[str]:
    jar, ver = opts.jar, _mcver(opts)
    return [
        "# --- MorninggloryClip: pull the server core from Mojang's official source ---",
        f'JAR="{jar}"',
        f'MCVER="{ver}"',
        f'META="{MANIFEST_URL}"',
        'if [ ! -f "$JAR" ]; then',
        '  echo "[MorninggloryClip] $JAR not found, fetching $MCVER from Mojang ..."',
        '  VJSON=$(curl -fsSL "$META" | grep -o "{[^{}]*\\"id\\": *\\"$MCVER\\"[^{}]*}" '
        '| sed -n \'s/.*"url": *"\\([^"]*\\)".*/\\1/p\' | head -n1)',
  '  if [ -z "$VJSON" ]; then',
        '    echo "[MorninggloryClip] $MCVER not found on the official manifest" >&2',
        '    exit 1',
        '  fi',
        '  JAR_URL=$(curl -fsSL "$VJSON" | grep -o \'"server": *{[^}]*}\' '
        '| sed -n \'s/.*"url": *"\\([^"]*\\)".*/\\1/p\' | head -n1)',
        '  if [ -z "$JAR_URL" ]; then',
        '    echo "[MorninggloryClip] $MCVER has no official server jar" >&2',
        '    exit 1',
        '  fi',
        '  curl -fL --retry 3 -o "$JAR" "$JAR_URL" || { echo "[MorninggloryClip] download failed" >&2; exit 1; }',
        '  echo "[MorninggloryClip] got $JAR from Mojang official source"',
        'fi',
    ]


def fetch_block_bat(opts: ScriptOptions) -> list[str]:
    jar, ver = opts.jar, _mcver(opts)
    return [
        ":: --- MorninggloryClip: pull the server core from Mojang's official source ---",
        f'set "JAR={jar}"',
        f'set "MCVER={ver}"',
        'if not exist "%JAR%" (',
        f"  {_ps_fetch('%JAR%', '%MCVER%')}",
        ')',
    ]


def mixin_block_sh(opts: ScriptOptions) -> list[str]:
    agent = DEFAULT_MIXIN_AGENT
    return [
        "# --- MorninggloryClip: Mixin injection ---",
        f'MCG_AGENT="${{MCG_AGENT:-{agent}}}"',
        'MIXIN_FLAGS=""',
        'if [ -f "$MCG_AGENT" ]; then',
        '  MIXIN_FLAGS="-javaagent:$MCG_AGENT -Dmixin.checks=false"',
        '  echo "[MorninggloryClip] Mixin injection enabled: $MCG_AGENT"',
        'else',
        '  MIXIN_FLAGS="-Dmixin.env.disableRefMap=true"',
        '  echo "[MorninggloryClip] $MCG_AGENT not found, mixin properties only" >&2',
        'fi',
    ]


def mixin_block_bat(opts: ScriptOptions) -> list[str]:
    agent = DEFAULT_MIXIN_AGENT
    return [
        ":: --- MorninggloryClip: Mixin injection ---",
        f'if exist "{agent}" (',
        f'  set "MIXIN_FLAGS=-javaagent:{agent} -Dmixin.checks=false"',
        f'  echo [MorninggloryClip] Mixin injection enabled: {agent}',
        ') else (',
        '  set "MIXIN_FLAGS=-Dmixin.env.disableRefMap=true"',
        f'  echo [MorninggloryClip] {agent} not found, mixin properties only',
        ')',
    ]


def _jvm_list(opts: ScriptOptions) -> list[str]:
    flags: list[str] = []
    if opts.utf8:
        flags.append("-Dfile.encoding=UTF-8")
    flags.extend(gc_flags(opts.gc, opts.version))
    flags.extend([a for a in opts.extra_jvm.split() if a.strip()])
    return flags


def build(opts: ScriptOptions) -> str:
    jvm = _jvm_list(opts)
    java = java_binary(opts)
    val = _memory_text(opts)
    tail = [opts.jar] + (["--nogui"] if opts.nogui else []) + list(opts.extra_args)
    mixin = ["$MIXIN_FLAGS"] if opts.mixin_inject else []
    mixin_bat = ["%MIXIN_FLAGS%"] if opts.mixin_inject else []

    if opts.fmt == "cmd":
        parts = [java, f"-Xms{val}", f"-Xmx{val}"]
        if not opts.xms_equal:
            parts = [java, f"-Xmx{val}"]
        if opts.mixin_inject:
            parts.insert(1, f"-javaagent:{DEFAULT_MIXIN_AGENT} -Dmixin.checks=false")
        line = " ".join(parts + jvm + ["-jar"] + tail)
        notes: list[str] = []
        if opts.mojang_fetch:
            notes.append(":: MorninggloryClip: run once when the core jar is missing (Mojang official source)")
            notes.append(_ps_fetch(opts.jar, _mcver(opts)))
        if opts.mixin_inject:
            notes.append(f":: MorninggloryClip: {DEFAULT_MIXIN_AGENT} must sit next to the jar for the agent to load")
        return "\r\n".join(notes + [line]) + "\r\n" if notes else line

    if opts.fmt == "bat":
        lines = ["@echo off", "cd /d \"%~dp0\"", f"title {opts.name}"]
        if opts.xms_equal:
            lines += [f"set MIN_RAM={val}", f"set MAX_RAM={val}"]
            mem = "-Xms%MIN_RAM% -Xmx%MAX_RAM%"
        else:
            lines += [f"set MAX_RAM={val}"]
            mem = "-Xmx%MAX_RAM%"
        if opts.mojang_fetch:
            lines += fetch_block_bat(opts)
        if opts.mixin_inject:
            lines += mixin_block_bat(opts)
        run = " ".join([java] + mixin_bat + [mem] + jvm + ["-jar"] + tail)
        if opts.auto_restart:
            lines += [":loop", run, "echo Server stopped. Restarting in 5 seconds...",
                      "timeout /t 5 /nobreak >nul", "goto loop"]
        else:
            lines += ["", run, "", "echo Server stopped.", "pause"]
        return "\r\n".join(lines) + "\r\n"

    lines = ["#!/usr/bin/env bash", "set -u", "cd \"$(dirname \"$0\")\""]
    if opts.mojang_fetch:
        lines += fetch_block_sh(opts)
    if opts.mixin_inject:
        lines += mixin_block_sh(opts)
    if opts.xms_equal:
        lines += [f"MIN_RAM={val}", f"MAX_RAM={val}"]
        mem = "-Xms$MIN_RAM -Xmx$MAX_RAM"
    else:
        lines += [f"MAX_RAM={val}"]
        mem = "-Xmx$MAX_RAM"
    lines.append("")
    run = " ".join([java] + mixin + [mem] + jvm + ["-jar"] + tail)
    if opts.auto_restart:
        lines += ["while true; do", f"  {run}", "  echo \"Server stopped. Restarting in 5s...\"",
                  "  sleep 5", "done"]
    else:
        lines += [run, "", "echo \"Server stopped. Press Enter to close.\"", "read -r"]
    return "\n".join(lines) + "\n"


def filename_for(fmt: str) -> str:
    return {"sh": "start.sh", "bat": "start.bat", "cmd": "start-command.txt"}.get(fmt, "start.sh")

# ---------------------------------------------------------------------- 版本识别
_VER_RE = re.compile(r"(\d+)\.(\d+)(?:\.(\d+))?")


def parse_version(text: str) -> tuple[int, int, int] | None:
    """从文件名 / 目录名里抠出版本号，例如 paper-1.21.8-60.jar -> (1, 21, 8)。"""
    for match in _VER_RE.finditer(text or ""):
        major, minor = int(match.group(1)), int(match.group(2))
        patch = int(match.group(3) or 0)
        if major == 1 and 7 <= minor <= 99:
            return major, minor, patch
        if major >= 20:              # 26.x 这种新版本号
            return major, minor, patch
    return None


def bucket_for(text: str) -> str:
    """把版本号映射到 GC 参数档位；识别不出就给 1.20.5 以上（新参数）。"""
    ver = parse_version(text)
    if ver is None:
        return "1205"
    major, minor, patch = ver
    if major >= 20:
        return "1205"
    if minor >= 21 or (minor == 20 and patch >= 5):
        return "1205"
    if minor >= 18:
        return "118"
    if minor == 17:
        return "117"
    return "1165"


def version_text(bucket: str) -> str:
    return VERSION_LABELS.get(bucket, bucket)


# ---------------------------------------------------------------------- 自动配置
_CORE_HINTS = (
    "paper", "purpur", "folia", "leaves", "leaf", "mohist", "youer", "silkard",
    "mili", "luminol", "spigot", "vanilla", "fabric", "forge", "neoforge", "server", "minecraft",
)


def detect_jar(folder: str) -> str:
    """在实例目录里挑服务端核心 jar：优先名字像核心、版本号能认出来的那个。"""
    from pathlib import Path as _Path

    root = _Path(folder)
    if not root.is_dir():
        return ""
    jars = [p for p in sorted(root.glob("*.jar")) if p.is_file()]
    if not jars:
        return ""

    def score(p):
        name = p.name.lower()
        hint = any(h in name for h in _CORE_HINTS)
        has_ver = parse_version(name) is not None
        installed = name in ("installer.jar", "forge-installer.jar") or "installer" in name
        return (hint and not installed, has_ver, p.stat().st_size)

    return max(jars, key=score).name


def autofill(folder: str, fallback_memory: int = 4096) -> dict:
    """按实例目录自动算出一套脚本参数。"""
    jar = detect_jar(folder)
    version = bucket_for(jar or folder)
    return {
        "jar": jar or "server.jar",
        "version": version,
        "memory_gb": max(0.5, round(fallback_memory / 1024 * 2) / 2),
        "name": (jar.rsplit(".", 1)[0] if jar else "") or "",
    }


# ---------------------------------------------------------------------- 自动识别
_VERSION_RE = None


def guess_version(text: str) -> str:
    """从 jar 名 / version.json / 日志里猜出该用哪档 GC 参数。"""
    import re

    m = re.search(r"1\.(\d{1,2})(?:\.(\d{1,2}))?", text or "")
    if not m:
        return "1205"
    minor = int(m.group(1))
    patch = int(m.group(2) or 0)
    if minor >= 21 or (minor == 20 and patch >= 5):
        return "1205"
    if minor == 20 or minor in (18, 19):
        return "118"
    if minor == 17:
        return "117"
    return "1165"


def read_version(folder: str) -> str:
    """尽量从实例目录里读出 MC 版本号（version.json → jar 名 → 最新日志）。"""
    import json
    import re
    from pathlib import Path

    root = Path(folder)
    if not root.is_dir():
        return ""
    vj = root / "version.json"
    if vj.is_file():
        try:
            data = json.loads(vj.read_text(encoding="utf-8", errors="ignore"))
            if isinstance(data.get("id"), str):
                return data["id"]
        except Exception:
            pass
    for jar in sorted(root.glob("*.jar")):
        if re.search(r"1\.\d", jar.name):
            return jar.name
    log = root / "logs" / "latest.log"
    if log.is_file():
        try:
            tail = log.read_text(encoding="utf-8", errors="ignore")[-20000:]
            m = re.search(r"version 1\.(\d{1,2}(?:\.\d{1,2})?)", tail)
            if m:
                return m.group(0)
        except Exception:
            pass
    return ""


def read_max_memory(folder: str, script: str = "") -> int:
    """从启动脚本里读出 -Xmx，返回 MB；读不到返回 0。"""
    import re
    from pathlib import Path

    root = Path(folder)
    names = [script] if script else []
    names += [p.name for p in root.glob("start*.sh")] + [p.name for p in root.glob("start*.bat")]
    for name in names:
        if not name:
            continue
        path = root / name
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except Exception:
            continue
        m = re.search(r"-Xmx(\d+)([MmGg])", text)
        if m:
            value = int(m.group(1))
            return value if m.group(2).lower() == "m" else value * 1024
    return 0
