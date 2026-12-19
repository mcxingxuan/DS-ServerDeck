"""在系统文件管理器里打开目录。

Qt 的 QDesktopServices 在没有桌面门户的精简 Linux 上会返回 False，
这时退回 xdg-open / open，保证「打开文件夹」在任何平台都点得动。
"""
from __future__ import annotations

import logging
import os
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

log = logging.getLogger(__name__)


def open_path(target: str | Path) -> bool:
    path = Path(target)
    if not path.exists():
        log.warning("要打开的路径不存在：%s", path)
        return False
    if QDesktopServices.openUrl(QUrl.fromLocalFile(str(path))):
        return True
    if sys.platform.startswith("win"):
        cmds = [["explorer", str(path)]]
    elif sys.platform == "darwin":
        cmds = [["open", str(path)]]
    else:
        cmds = [["xdg-open", str(path)], ["gio", "open", str(path)]]
    for cmd in cmds:
        try:
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             stdin=subprocess.DEVNULL, start_new_session=True)
            return True
        except (OSError, FileNotFoundError):
            continue
    log.warning("没有可用的文件管理器命令，打开失败：%s（平台 %s）", path, os.name)
    return False
