"""全局常量与数据目录。"""
from __future__ import annotations

import os
import secrets
import shutil
import sys
from pathlib import Path

APP_NAME = "Dazzling Shadow Server Deck"
APP_NAME_CN = "炫影 · 服务端管家"
VERSION = "1.2.0"

PKG_DIR = Path(__file__).resolve().parent
ASSETS_DIR = PKG_DIR / "assets"

DATA_FOLDER = "Data"
# 老版本用过的目录名，按顺序尝试搬迁
LEGACY_FOLDERS = ("data", "DazzlingShadow-ServerDeck-Data")


def _migrate_legacy(base: Path, folder: Path) -> None:
    """把老版本的 data/、DazzlingShadow-ServerDeck-Data/ 合并进 Data/。"""
    if folder.exists():
        return
    for name in LEGACY_FOLDERS:
        legacy = base / name
        if legacy.is_dir():
            try:
                shutil.copytree(legacy, folder, dirs_exist_ok=True)
            except OSError:
                try:
                    if not folder.exists():
                        legacy.rename(folder)
                except OSError:
                    pass
            if folder.exists():
                return


def _default_data_dir() -> Path:
    """便携优先：环境变量 > exe 同目录的 Data/ > 用户目录。"""
    env = os.environ.get("DSSD_HOME") or os.environ.get("MCSD_HOME")
    if env:
        return Path(env).expanduser()
    if getattr(sys, "frozen", False):
        base = Path(sys.executable).resolve().parent
    else:
        base = PKG_DIR.parent
    folder = base / DATA_FOLDER
    _migrate_legacy(base, folder)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if os.access(folder, os.W_OK):
            return folder
    except OSError:
        pass
    if getattr(sys, "frozen", False):
        return Path.home() / ".dazzling-shadow-serverdeck"
    return folder


# 数据目录：exe 同级的 Data/，设置、实例、日志、崩溃记录全部在这里
DATA_DIR = _default_data_dir()

SERVERS_DIR = DATA_DIR / "servers"          # 每个服务端一个子文件夹
INSTANCES_FILE = DATA_DIR / "instances.json"
SETTINGS_FILE = DATA_DIR / "settings.json"
LOG_FILE = DATA_DIR / "app.log"
CRASH_FILE = DATA_DIR / "crash.log"          # 闪退现场（faulthandler + 未捕获异常）


def ensure_data_dir() -> Path:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    SERVERS_DIR.mkdir(parents=True, exist_ok=True)
    return DATA_DIR


def new_token(n: int = 24) -> str:
    return secrets.token_urlsafe(n)


def new_instance_id() -> str:
    return secrets.token_hex(5)