"""离屏渲染界面预览图（开发用）。

python3 tools/screenshot_demo.py out_dir [主题key]
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_OPENGL", "software")
os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--disable-gpu --no-sandbox")

TMP = Path(tempfile.mkdtemp(prefix="mcsd-shot-"))
os.environ["MCSD_HOME"] = str(TMP / "home")

from app.core.bus import EventBus  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from tools.make_demo import create_demo  # noqa: E402

from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.theme import apply_theme, current  # noqa: E402


def pump(app: QApplication, seconds: float = 0.6) -> None:
    end = time.time() + seconds
    while time.time() < end:
        app.processEvents()
        time.sleep(0.02)


def save_shot(widget, path: Path) -> None:
    """抓图并铺上主题底色，避免透明区域出现棋盘格。"""
    shot = widget.grab()
    from PySide6.QtGui import QColor, QPainter, QPixmap

    canvas = QPixmap(shot.size())
    canvas.fill(QColor(current().bg))
    painter = QPainter(canvas)
    painter.drawPixmap(0, 0, shot)
    painter.end()
    canvas.save(str(path))


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "preview")
    theme_key = sys.argv[2] if len(sys.argv) > 2 else "dsc"
    out.mkdir(parents=True, exist_ok=True)

    demo = create_demo(TMP / "survival-server")
    store = Store()
    store.settings.mobile_panel = True
    store.settings.api_port = 8765
    store.save_settings()
    store.add(Instance(
        name="生存服", path=str(demo), java=str(ROOT / "tools" / "fake-java"),
        jar="server.jar", memory_mb=4096, rcon_port=25575, rcon_password="demo123",
    ))
    # 第二个实例，只用于展示列表状态
    store.add(Instance(name="创造测试服", path=str(demo), java=str(ROOT / "tools" / "fake-java"),
                       jar="server.jar", memory_mb=2048, rcon_port=25576))

    bus = EventBus()
    manager = ServerManager(store, bus)
    api = ControlServer(store, manager, bus)

    app = QApplication(sys.argv)
    apply_theme(app, theme_key)
    window = MainWindow(store, manager, bus, api)
    window.resize(1320, 840)
    window.show()
    pump(app, 1.0)

    window.sidebar.select(store.instances[0].id)
    pump(app, 0.6)
    manager.start(store.instances[0].id)
    pump(app, 3.0)
    save_shot(window, out / "01-overview.png")
    save_shot(window, out / f"overview-{theme_key}.png")

    view = window._views[store.instances[0].id]
    view.tabs.setCurrentIndex(1)
    pump(app, 0.8)
    save_shot(window, out / "02-console.png")

    view.tabs.setCurrentIndex(2)
    view.reload_plugins(force=True)
    pump(app, 0.8)
    save_shot(window, out / "03-plugins.png")

    view.tabs.setCurrentIndex(3)
    pump(app, 0.5)
    save_shot(window, out / "04-settings.png")

    view.tabs.setCurrentIndex(0)
    view.open_panel({"url": "http://127.0.0.1:8123/", "label": "Dynmap 网页地图"})
    pump(app, 2.5)
    save_shot(window, out / "05-plugin-panel.png")

    manager.stop(store.instances[0].id)
    pump(app, 2.0)
    api.stop()
    manager.shutdown_all(timeout=5)
    app.quit()
    print(out.resolve())
    return 0


if __name__ == "__main__":
    sys.exit(main())