"""BOT 连接日志：内存环形缓冲，供设置里的「BOT 日志」面板实时显示。"""
from __future__ import annotations

import threading
import time
from collections import deque

MAX_LINES = 400

_lock = threading.Lock()
_lines: deque[str] = deque(maxlen=MAX_LINES)
_version = 0


def add(source: str, text: str) -> None:
    """记一行。source 用 OneBot / QQ / 系统 这类短标签。"""
    global _version
    stamp = time.strftime("%H:%M:%S")
    with _lock:
        _lines.append(f"{stamp} [{source}] {text}")
        _version += 1


def lines() -> list[str]:
    with _lock:
        return list(_lines)


_LINE = __import__("re").compile(r"^(\d\d:\d\d:\d\d) \[([^\]]+)\] (.*)$")


def text(localized: bool = True) -> str:
    """整段文本。localized=True 时按当前界面语言翻译正文，切语言后旧行也跟着变。"""
    rows = lines()
    if not localized:
        return "\n".join(rows)
    from ..i18n import tr

    out: list[str] = []
    for line in rows:
        m = _LINE.match(line)
        if not m:
            out.append(line)
            continue
        stamp, source, body = m.groups()
        out.append(f"{stamp} [{source}] {tr(body)}")
    return "\n".join(out)


def clear() -> None:
    global _version
    with _lock:
        _lines.clear()
        _version += 1


def version() -> int:
    """内容版本号，UI 用它判断要不要重画。"""
    with _lock:
        return _version