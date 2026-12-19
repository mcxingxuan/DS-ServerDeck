"""闪退现场记录：进程级崩溃（C++ 段错误）与 Python 未捕获异常都写进 Data/crash.log。

为什么要有这个：PySide6 里槽函数抛出的异常、Qt 原生层的段错误，在打包成无控制台的
exe 之后是「窗口直接没了、什么都没留下」，用户只能反溃「点一下右键就闪退」。
这里提前挂好 faulthandler 与 excepthook，下一次再出问题就能拿到确切堆栈。
"""
from __future__ import annotations

import faulthandler
import logging
import sys
import traceback
from pathlib import Path

from ..config import CRASH_FILE, ensure_data_dir

log = logging.getLogger(__name__)

_fh_file = None


def install() -> Path | None:
    """装上崩溃记录，返回 crash.log 路径（失败返回 None，绝不因此影响启动）。"""
    global _fh_file
    path: Path | None = None
    try:
        ensure_data_dir()
        _fh_file = open(CRASH_FILE, "a", encoding="utf-8", buffering=1)  # noqa: SIM115
        faulthandler.enable(file=_fh_file, all_threads=True)
        path = CRASH_FILE
    except Exception:  # noqa: BLE001
        _fh_file = None

    def _hook(exc_type, exc, tb):
        text = "".join(traceback.format_exception(exc_type, exc, tb))
        log.error("未捕获异常：\n%s", text)
        try:
            if _fh_file is not None:
                _fh_file.write("\n===== 未捕获异常 =====\n" + text)
                _fh_file.flush()
        except Exception:  # noqa: BLE001
            pass
        # 尽量不直接把窗口杀掉：写到日志后交给原处理器（无控制台时不弹窗）
        if sys.stderr is not None:
            sys.__excepthook__(exc_type, exc, tb)

    sys.excepthook = _hook
    return path


def note(where: str, exc: BaseException) -> None:
    """槽函数里被兜住的异常：进日志，同时留一份在 crash.log 便于用户回报。"""
    text = f"[{where}] {type(exc).__name__}: {exc}"
    log.warning("已拦下的异常 %s", text, exc_info=exc)
    try:
        if _fh_file is not None:
            _fh_file.write("\n" + text + "\n")
            _fh_file.write("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
            _fh_file.flush()
    except Exception:  # noqa: BLE001
        pass
