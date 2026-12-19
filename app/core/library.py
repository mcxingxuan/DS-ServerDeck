"""服务端库：每个实例一个文件夹，统一放在 Data/servers/<名称>/ 下。

- 新建实例时自动建目录，服务端本体（jar / 启动脚本 / 配置 / 插件 / 世界）
  全部留在里面，删实例不会动别人的文件。
- 从外部拖进来或选择的文件夹直接原地使用，不复制、不搬移，软件只记住路径。
"""
from __future__ import annotations

import logging
import re
import shutil
from pathlib import Path

from ..config import SERVERS_DIR, ensure_data_dir

log = logging.getLogger(__name__)

_BAD = re.compile(r'[\\/:*?"<>|\r\n\t]+')
_RESERVED = {"con", "prn", "aux", "nul", "com1", "lpt1"}


def root() -> Path:
    """服务端库根目录，首次调用时创建。"""
    ensure_data_dir()
    SERVERS_DIR.mkdir(parents=True, exist_ok=True)
    return SERVERS_DIR


def sanitize(name: str, fallback: str = "server") -> str:
    text = _BAD.sub("_", (name or "").strip()).strip(" .")
    if not text or text.lower() in _RESERVED:
        text = fallback
    return text[:64]


def unique_dir(name: str) -> Path:
    """在不重名的前提下算出库里的目标目录。"""
    base = sanitize(name)
    target = root() / base
    index = 2
    while target.exists():
        target = root() / f"{base}-{index}"
        index += 1
    return target


def is_inside(path: str | Path) -> bool:
    try:
        Path(path).resolve().relative_to(root().resolve())
        return True
    except Exception:
        return False


def looks_like_server(path: str | Path) -> bool:
    """粗略判断一个文件夹像不像 MC 服务端。"""
    folder = Path(path)
    if not folder.is_dir():
        return False
    names = {p.name.lower() for p in folder.iterdir() if p.is_file()}
    markers = {"server.properties", "eula.txt", "banned-ips.json", "ops.json", "spigot.yml", "paper.yml"}
    if names & markers:
        return True
    if any(n.endswith(".jar") for n in names):
        return True
    sub = {p.name.lower() for p in folder.iterdir() if p.is_dir()}
    return bool(sub & {"plugins", "world", "mods", "libraries", "config"})


def create_folder(name: str) -> Path:
    target = unique_dir(name)
    target.mkdir(parents=True, exist_ok=False)
    return target


def import_folder(src: str | Path, name: str = "") -> tuple[Path, str]:
    """登记一个外部服务端文件夹：原地使用，不复制、不搬移。

    world、插件、日志都由服务端进程直接读写原目录，软件只记住这个路径，
    删实例也不会碰里面的文件。返回 (目录, 实例名)。
    """
    source = Path(src).expanduser()
    if not source.is_dir():
        raise ValueError(f"不是文件夹：{source}")
    source = source.resolve()
    log.info("已在原地登记服务端目录 %s", source)
    return source, name or source.name


def import_jar(jar: str | Path) -> tuple[Path, str, str]:
    """拖进来的是 jar：建一个同名文件夹，把 jar 放进去。返回 (目录, 名称, jar 文件名)。"""
    source = Path(jar).expanduser()
    if not source.is_file():
        raise ValueError(f"不是文件：{source}")
    target = create_folder(source.stem)
    dest = target / source.name
    shutil.copy2(source, dest)
    log.info("已导入服务端 jar %s -> %s", source, dest)
    return target, source.stem, dest.name