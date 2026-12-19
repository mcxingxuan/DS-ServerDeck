"""程序入口：桌面模式 / 无界面模式（只跑控制服务与机器人）。"""
from __future__ import annotations

import argparse
import logging
import logging.handlers
import os
import sys
import time

from .config import APP_NAME, LOG_FILE, VERSION, ensure_data_dir
from .core.bus import EventBus
from .core.server import ServerManager
from .core.store import Store
from .remote.api import ControlServer

log = logging.getLogger(__name__)


def setup_logging() -> None:
    ensure_data_dir()
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    try:
        handler = logging.handlers.RotatingFileHandler(LOG_FILE, maxBytes=2_000_000,
                                                       backupCount=3, encoding="utf-8")
        handler.setFormatter(fmt)
        root.addHandler(handler)
    except OSError:
        pass
    if sys.stderr is not None:      # 打包成无控制台的 exe 时 stderr 为空
        console = logging.StreamHandler()
        console.setFormatter(fmt)
        console.setLevel(logging.WARNING)
        root.addHandler(console)


def _prepare_qt_env() -> None:
    os.environ.setdefault("QT_ENABLE_HIGHDPI_SCALING", "1")


def run_headless(store: Store, manager: ServerManager, api: ControlServer, start_instances: bool) -> int:
    settings = store.settings
    if not settings.api_enabled:
        settings.api_enabled = True
        store.save_settings()
        print("无界面模式需要控制 API，已自动启用。")

    ok, msg = api.start()
    if not ok:
        print(f"控制服务启动失败：{msg}")
        return 1

    print(f"{APP_NAME} v{VERSION} · 无界面模式")
    print(f"访问地址：{api.lan_url}")
    print(f"本机地址：{api.base_url}")
    print(f"访问令牌：{api.token}")
    if settings.mobile_panel:
        print(f"手机面板：{api.lan_url}/m?token={api.token}")
    print(f"机器人上报：http://localhost:{api.port}/onebot/event")
    print("Ctrl+C 停止。")

    if start_instances:
        for inst in list(store.instances):
            if inst.auto_start:
                ok, msg = manager.start(inst.id)
                print(f"自动启动 {inst.name}：{msg}")

    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\n正在停止所有服务端…")
    finally:
        manager.shutdown_all(timeout=25)
        api.stop()
    return 0


def run_gui(store: Store, manager: ServerManager, bus: EventBus, api: ControlServer,
            selftest: str | None = None) -> int:
    _prepare_qt_env()
    from PySide6.QtCore import QCoreApplication, Qt
    from PySide6.QtWidgets import QApplication

    # QtWebEngine 必须在 QApplication 之前打开共享 OpenGL 上下文，
    # 否则 Windows 上第一次创建内嵌浏览器会直接把进程带走（就是那个「一开网页就闪退」）。
    QCoreApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)

    from .ui.main_window import MainWindow
    from .ui.theme import app_icon, apply_theme, set_liquid

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setWindowIcon(app_icon())
    set_liquid(store.settings.liquid)
    apply_theme(app, store.settings.theme)

    # 首次启动 / 新建数据目录：先确认用户协议，不同意直接退出
    if not store.settings.terms_accepted and not os.environ.get("MCSD_SKIP_TERMS"):
        from .ui.dialogs import TermsDialog

        terms = TermsDialog()
        if terms.exec() != TermsDialog.Accepted:
            log.info("用户未同意用户协议，退出")
            return 0
        store.settings.terms_accepted = True
        store.save_settings()

    window = MainWindow(store, manager, bus, api)
    app.setQuitOnLastWindowClosed(window.tray is None)
    window.show()
    if selftest:
        from PySide6.QtCore import QTimer

        def _shot() -> None:
            try:
                window.grab().save(selftest)
                window.setWindowTitle(window.windowTitle() + " [selftest ok]")
            finally:
                app.quit()

        QTimer.singleShot(1500, _shot)
    try:
        return app.exec()
    finally:
        api.stop()
        manager.shutdown_all(timeout=8)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Minecraft 服务端管理器（桌面 + 远程控制）")
    parser.add_argument("--headless", action="store_true", help="不打开界面，只运行控制 API 与机器人")
    parser.add_argument("--start", action="store_true", help="无界面模式下同时启动标记了自动启动的实例")
    parser.add_argument("--data-dir", help="覆盖数据目录（等同于环境变量 MCSD_HOME）")
    parser.add_argument("--ui-selftest", metavar="PNG", help="启动界面、截图后退出（打包自检用）")
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {VERSION}")
    args = parser.parse_args(argv)

    if args.data_dir:
        os.environ["MCSD_HOME"] = args.data_dir

    from .core import crashlog

    setup_logging()
    crash_path = crashlog.install()
    log.info("启动 %s v%s（崩溃记录：%s）", APP_NAME, VERSION, crash_path)

    store = Store()
    bus = EventBus()
    manager = ServerManager(store, bus)
    api = ControlServer(store, manager, bus)

    if args.headless:
        return run_headless(store, manager, api, args.start)
    return run_gui(store, manager, bus, api, args.ui_selftest)


if __name__ == "__main__":
    import multiprocessing

    multiprocessing.freeze_support()
    sys.exit(main())