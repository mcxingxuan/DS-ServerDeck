"""PyInstaller 入口：把包内 main() 拉起来。

设置环境变量 MCSD_WE_SELFTEST=<路径> 可做一次 QtWebEngine 冒烟检查，
用于确认打包后的单文件程序里 Chromium 内核能正常起进程。
"""
from __future__ import annotations

import multiprocessing
import os
import sys

from app.main import main


def _webengine_probe(target: str) -> None:
    from pathlib import Path

    from PySide6.QtCore import QCoreApplication, QTimer, Qt
    from PySide6.QtWebEngineWidgets import QWebEngineView
    from PySide6.QtWidgets import QApplication

    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
    app = QApplication([])
    view = QWebEngineView()
    view.resize(480, 320)

    def done(ok: bool) -> None:
        Path(target).write_text("ok" if ok else "fail", encoding="utf-8")
        app.quit()

    view.loadFinished.connect(done)
    view.setHtml("<h1>webengine ok</h1>")
    QTimer.singleShot(20000, app.quit)
    app.exec()


def _report_startup_error() -> None:
    """无控制台模式下崩溃也要留下线索：写日志并弹窗。"""
    import traceback
    from pathlib import Path

    text = traceback.format_exc()
    try:
        from app.config import DATA_DIR

        target = Path(DATA_DIR) / "startup-error.log"
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
    except Exception:  # noqa: BLE001
        target = None
    try:
        from PySide6.QtWidgets import QApplication, QMessageBox

        QApplication.instance() or QApplication([])
        box = QMessageBox()
        box.setWindowTitle("炫影服务端管家 启动失败")
        box.setIcon(QMessageBox.Critical)
        box.setText("程序启动时出错，详细信息已写入：\n" + (str(target) if target else "（未能写入日志）"))
        box.setDetailedText(text[-4000:])
        box.exec()
    except Exception:  # noqa: BLE001
        pass


if __name__ == "__main__":
    multiprocessing.freeze_support()
    probe = os.environ.get("MCSD_WE_SELFTEST")
    if probe:
        _webengine_probe(probe)
        raise SystemExit(0)
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:  # noqa: BLE001
        _report_startup_error()
        raise SystemExit(1)