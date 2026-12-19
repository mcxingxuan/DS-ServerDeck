"""扫描服务端 plugins/ 目录，识别插件及其自带的 Web 图形界面。"""
from __future__ import annotations

import json
import logging
import re
import socket
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from . import webpanels

log = logging.getLogger(__name__)

DESCRIPTORS = ("paper-plugin.yml", "plugin.yml", "bungee.yml", "velocity-plugin.json",
               "fabric.mod.json", "META-INF/mods.toml")

CONFIG_SUFFIXES = {".yml", ".yaml", ".conf", ".json", ".properties", ".toml", ".txt", ".ini"}


@dataclass
class WebPanel:
    kind: str                 # local / external / api
    label: str
    url: str
    port: int | None = None
    path: str = "/"
    source: str = "registry"  # registry / manual / guess
    note: str = ""

    @property
    def is_local(self) -> bool:
        return self.kind in ("local", "api")

    def to_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind, "label": self.label, "url": self.url, "port": self.port,
            "path": self.path, "source": self.source, "note": self.note,
        }


@dataclass
class PluginInfo:
    name: str
    version: str = ""
    authors: list[str] = field(default_factory=list)
    description: str = ""
    website: str = ""
    jar: str = ""
    folder: str = ""
    kind: str = "unknown"
    web: WebPanel | None = None
    port_open: bool = False
    note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name, "version": self.version, "authors": self.authors,
            "description": self.description, "website": self.website, "jar": self.jar,
            "folder": self.folder, "kind": self.kind,
            "web": self.web.to_dict() if self.web else None,
            "port_open": self.port_open, "note": self.note,
        }


# ---------------------------------------------------------------------- 工具函数
def _clean(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value)
    return str(value).strip()


def _raw_scalar(text: str, key: str) -> str:
    """从 YAML 原文里取标量，避免 3.20 被解析成 3.2。"""
    m = re.search(rf"(?im)^\s*{re.escape(key)}\s*:\s*(.+?)\s*$", text)
    if not m:
        return ""
    value = m.group(1).strip()
    if value.startswith(("|", ">", "[")):
        return ""
    return value.strip().strip("'\"")


def _yaml_load(text: str) -> dict[str, Any]:
    try:
        import yaml

        data = yaml.safe_load(text)
        return data if isinstance(data, dict) else {}
    except Exception:
        # 退化为逐行 key: value
        out: dict[str, Any] = {}
        for line in text.splitlines():
            m = re.match(r"^([A-Za-z0-9_-]+)\s*:\s*(.+)$", line)
            if m:
                out[m.group(1)] = m.group(2).strip().strip("'\"")
        return out


def _port_open(port: int | None, host: str = "127.0.0.1", timeout: float = 0.35) -> bool:
    if not port or not (0 < int(port) < 65536):
        return False
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True
    except OSError:
        return False


def _read_text(path: Path, limit: int = 300_000) -> str:
    try:
        with path.open("rb") as fh:
            raw = fh.read(limit)
        return raw.decode("utf-8-sig", "replace")
    except OSError:
        return ""


# ---------------------------------------------------------------------- 读取 jar 描述
def _read_descriptor(zf: zipfile.ZipFile) -> tuple[dict[str, Any], str]:
    names = set(zf.namelist())
    for desc in DESCRIPTORS:
        if desc not in names:
            continue
        try:
            text = zf.read(desc).decode("utf-8", "replace")
        except (KeyError, OSError):
            continue

        if desc == "velocity-plugin.json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            return {
                "name": data.get("name") or data.get("id"),
                "version": data.get("version"),
                "authors": data.get("authors") or ([data["author"]] if data.get("author") else []),
                "description": data.get("description"),
                "website": data.get("url"),
            }, "velocity"

        if desc == "fabric.mod.json":
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                continue
            authors = [a.get("name", "") if isinstance(a, dict) else str(a) for a in data.get("authors", [])]
            contact = data.get("contact") or {}
            return {
                "name": data.get("name") or data.get("id"),
                "version": data.get("version"),
                "authors": authors,
                "description": data.get("description"),
                "website": contact.get("homepage") or contact.get("sources"),
            }, "fabric"

        if desc == "META-INF/mods.toml":
            def grab(key: str) -> str:
                m = re.search(rf"(?im)^\s*{key}\s*=\s*(.+)$", text)
                return m.group(1).strip().strip('"') if m else ""

            return {
                "name": grab("displayName") or grab("modId"),
                "version": grab("version"),
                "authors": grab("authors"),
                "description": grab("description"),
                "website": grab("displayURL"),
            }, "forge"

        data = _yaml_load(text)
        kind = "paper" if desc == "paper-plugin.yml" else ("bungee" if desc == "bungee.yml" else "bukkit")
        return {
            "name": data.get("name"),
            "version": _raw_scalar(text, "version") or data.get("version"),
            "authors": data.get("authors") or data.get("author"),
            "description": data.get("description"),
            "website": data.get("website"),
        }, kind

    return {}, "unknown"


# ---------------------------------------------------------------------- 配置探测
def _candidate_configs(plugin_dir: Path, limit: int = 60) -> list[Path]:
    if not plugin_dir.is_dir():
        return []
    out: list[Path] = []
    try:
        for p in plugin_dir.rglob("*"):
            if len(out) >= limit:
                break
            if not p.is_file() or p.suffix.lower() not in CONFIG_SUFFIXES:
                continue
            try:
                if p.stat().st_size > 400_000:
                    continue
            except OSError:
                continue
            out.append(p)
    except OSError:
        pass
    return out


def _find_plugin_folder(plugins_root: Path, name: str, jar_stem: str) -> Path | None:
    if not plugins_root.is_dir():
        return None
    targets = {webpanels.normalize(name), webpanels.normalize(jar_stem)}
    targets.discard("")
    for child in plugins_root.iterdir():
        if not child.is_dir():
            continue
        if webpanels.normalize(child.name) in targets:
            return child
    for child in plugins_root.iterdir():
        if not child.is_dir():
            continue
        n = webpanels.normalize(child.name)
        for t in targets:
            if t and (t in n or n in t):
                return child
    return None


def _spec_port(spec: dict[str, Any], server_path: Path) -> int:
    for rel, pattern in spec.get("configs", []):
        text = _read_text(server_path / rel)
        if not text:
            continue
        m = re.search(pattern, text)
        if m:
            try:
                return int(m.group(1))
            except (ValueError, IndexError):
                continue
    return int(spec.get("port") or 0)


def _guess_web(plugin_dir: Path | None, plugin: PluginInfo, server_path: Path) -> WebPanel | None:
    if plugin_dir is None:
        return None
    for cfg in _candidate_configs(plugin_dir):
        text = _read_text(cfg)
        if not text:
            continue
        if not webpanels.is_web_like_config(cfg.name, text):
            continue
        port = webpanels.guess_port_from_text(text)
        if port and 1 <= port <= 65535:
            return WebPanel(
                kind="local",
                label=f"{plugin.name} 网页界面",
                url=f"http://127.0.0.1:{port}/",
                port=port,
                source="guess",
                note=f"从 {cfg.relative_to(server_path)} 推测端口，可在设置里手动改",
            )
    return None


# ---------------------------------------------------------------------- 主扫描
def _family_key(name: str) -> str:
    """把 LuckPerms / LuckPerms-Bukkit-5.4.140 这类同一插件的不同叫法归到一起。"""
    base = re.split(r"[-_ ]?v?\d", name, maxsplit=1)[0]
    base = re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", base.lower())
    return base or name.lower()


def scan_plugins(server_path: str | Path, overrides: dict[str, dict[str, Any]] | None = None) -> list[PluginInfo]:
    root = Path(server_path)
    plugins_root = root / "plugins"
    if not plugins_root.is_dir():
        return []
    overrides = overrides or {}
    results: list[PluginInfo] = []

    jars = _find_jars(plugins_root)
    seen: dict[str, PluginInfo] = {}
    for jar in jars:
        stem = jar.stem
        info = PluginInfo(name=stem, jar=jar.name)
        try:
            with zipfile.ZipFile(jar) as zf:
                data, kind = _read_descriptor(zf)
            info.kind = kind
            if data.get("name"):
                info.name = _clean(data["name"])
            info.version = _clean(data.get("version"))
            info.authors = [a.strip() for a in _clean(data.get("authors")).split(",") if a.strip()]
            info.description = _clean(data.get("description"))[:300]
            info.website = _clean(data.get("website"))
        except zipfile.BadZipFile:
            info.note = "不是有效的 jar 文件"
        except Exception as exc:  # noqa: BLE001
            info.note = f"读取失败: {exc}"

        plugin_dir = _find_plugin_folder(plugins_root, info.name, stem)
        info.folder = plugin_dir.name if plugin_dir else ""

        if plugin_dir is None:
            candidate = plugins_root / info.name
            plugin_dir = candidate if candidate.is_dir() else None
            info.folder = plugin_dir.name if plugin_dir else ""

        info.web = _resolve_web(root, plugins_root, info, stem, overrides, plugin_dir)
        if info.web and info.web.port:
            info.port_open = _port_open(info.web.port)

        key = _family_key(info.name or stem)
        old = seen.get(key)
        if old is None:
            seen[key] = info
            results.append(info)
        elif jar.parent == plugins_root and Path(old.jar).parent != plugins_root:
            # 根目录的 jar 优先于子目录里的旧副本
            results[results.index(old)] = info
            seen[key] = info

    return results


# 这些目录里都是“副本”，不是真正在用的插件：
#   .paper-remapped —— Paper 1.20.5+ 会把插件重映射一份到带哈希的子目录
#   update / backup / old —— 插件自更新留下的旧版本
_SKIP_DIRS = {
    ".paper-remapped", "update", "updates", "backup", "backups", "old", "old_versions",
    "cache", ".cache", "tmp", "temp", "trash", ".trash", "disabled", ".git",
}
_SKIP_SUFFIX = (".jar.bak", ".bak", ".old", ".disabled", ".tmp", ".download", ".part")


def _find_jars(plugins_root: Path) -> list[Path]:
    """递归找 jar：兼容大写 .JAR、子目录，但跳过更新/备份/重映射产生的副本。"""
    found: list[Path] = []
    try:
        for p in plugins_root.rglob("*"):
            if not (p.is_file() and p.suffix.lower() == ".jar"):
                continue
            rel = p.relative_to(plugins_root)
            if any(part.startswith(".") or part.lower() in _SKIP_DIRS for part in rel.parts[:-1]):
                continue
            if p.name.lower().endswith(_SKIP_SUFFIX):
                continue
            found.append(p)
    except OSError:
        return []
    # 根目录优先，其次目录层级浅的，最后按文件名
    return sorted(found, key=lambda p: (len(p.relative_to(plugins_root).parts), p.name.lower()))


def _resolve_web(
    server_path: Path,
    plugins_root: Path,
    info: PluginInfo,
    jar_stem: str,
    overrides: dict[str, dict[str, Any]],
    plugin_dir: Path | None,
) -> WebPanel | None:
    # 1) 用户手动映射优先
    keys = [info.name, webpanels.normalize(info.name), jar_stem, webpanels.normalize(jar_stem)]
    for key in keys:
        data = overrides.get(key)
        if not data:
            continue
        port = int(data.get("port") or 0) or None
        path = data.get("path") or "/"
        kind = data.get("kind") or "local"
        url = data.get("url") or (f"http://127.0.0.1:{port}{path}" if port else "")
        if url:
            return WebPanel(kind=kind, label=f"{info.name} 网页界面", url=url,
                            port=port, path=path, source="manual")

    # 2) 已知插件登记表
    spec = webpanels.match_plugin(info.name, jar_stem)
    if spec:
        if spec.get("kind") == "external":
            return WebPanel(kind="external", label=spec["label"], url=spec["url"], source="registry")
        port = _spec_port(spec, server_path) or int(spec.get("port") or 0)
        path = spec.get("path", "/")
        if port:
            return WebPanel(kind=spec.get("kind", "local"), label=spec["label"],
                            url=f"http://127.0.0.1:{port}{path}", port=port, path=path,
                            source="registry", note=spec.get("doc", ""))

    # 3) 从插件自己的配置里猜
    return _guess_web(plugin_dir, info, server_path)


def scan_plugin_summary(server_path: str | Path) -> dict[str, Any]:
    plugins = scan_plugins(server_path)
    return {
        "count": len(plugins),
        "web_count": sum(1 for p in plugins if p.web),
        "online_count": sum(1 for p in plugins if p.port_open),
        "plugins": [p.to_dict() for p in plugins],
    }