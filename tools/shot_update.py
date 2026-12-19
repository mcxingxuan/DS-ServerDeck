"""离屏截取「更新提示」相关界面，输出到 ../预览图/。

    QT_QPA_PLATFORM=offscreen python3 tools/shot_update.py
"""
import os
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["MCSD_SKIP_TERMS"] = "1"
os.environ["MCSD_HOME"] = "/tmp/shotupdate"
shutil.rmtree(os.environ["MCSD_HOME"], ignore_errors=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)

from app.ui import theme  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.bus import EventBus  # noqa: E402
from app.core import library, updates  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.dialogs import AboutDialog, SettingsDialog, UpdateDialog  # noqa: E402
from app import i18n  # noqa: E402
from make_demo import create_demo  # noqa: E402

FAKE = str((ROOT / "tools" / "fake-java").resolve())
OUT = ROOT.parent / "预览图"
OUT.mkdir(exist_ok=True)

NOTES = """### 1.2.0

- 新增「发现新版本」提示，可在弹窗里关闭启动自动检查
- 服务端停止改为进程组回收，`start.sh` 不再留下孤儿 java
- Java 探测支持 `JAVA_HOME` 与 `/usr/lib/jvm`
- 修正晨雾浅色主题下插件表选中行的对比度
"""

REL = updates.Release(
    version="1.2.0",
    name="1.2.0",
    notes=NOTES,
    url="https://github.com/mcxingxuan/DS-ServerDeck/releases",
    published="2026-12-16",
    assets=["DazzlingShadow-ServerDeck-1.2.0-win64-Lite.exe",
            "DazzlingShadow-ServerDeck-1.2.0-linux-x86_64"],
)


def make_server(name: str) -> Path:
    folder = library.create_folder(name)
    create_demo(folder)
    (folder / "start.sh").write_text(
        f"#!/usr/bin/env bash\nexec {FAKE} -Xmx6G -jar server.jar nogui\n")
    (folder / "start.sh").chmod(0o755)
    return folder


app = QApplication([])
theme.apply_theme(app, "dsc")
store = Store()
store.settings.terms_accepted = True
f1 = make_server("Demo-A")
store.add(Instance(name="Demo-A", path=str(f1), jar="server.jar",
                   script="start.sh", memory_mb=6144))
bus = EventBus()
mgr = ServerManager(store, bus)
api = ControlServer(store, mgr, bus)
win = MainWindow(store, mgr, bus, api)
win.resize(1440, 900)
win.show()
for _ in range(30):
    app.processEvents()
    time.sleep(0.01)
win._select_instance(store.instances[0].id)


def settle(n: int = 25) -> None:
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


def compose(base: QPixmap, overlay: QPixmap | None = None) -> QImage:
    canvas = QImage(base.width(), base.height(), QImage.Format_ARGB32)
    canvas.fill(QColor(0, 0, 0, 0))
    p = QPainter(canvas)
    p.drawPixmap(0, 0, base)
    if overlay is not None:
        x = max(0, (base.width() - overlay.width()) // 2)
        y = max(0, (base.height() - overlay.height()) // 2)
        p.fillRect(x, y, overlay.width(), overlay.height(), QColor(0, 0, 0, 110))
        p.drawPixmap(x, y, overlay)
    p.end()
    return canvas


def save(canvas: QImage, name: str) -> None:
    canvas.save(str(OUT / name))
    print("saved", name)


def shot_dialog(factory, name: str) -> None:
    settle()
    dlg = factory()
    dlg.show()
    settle(40)
    save(compose(win.grab(), dlg.grab()), name)
    dlg.close()
    settle(6)


for lang, prefix in (("zh", "中文"), ("en", "英文")):
    i18n.set_lang(lang)
    store.settings.language = lang
    win.retranslate()
    win._update_release = REL
    win.nav_update.setText(i18n.tf("发现新版本 v{0}", REL.version))
    win.nav_update.setVisible(True)
    win.statusBar().showMessage(i18n.tf("有新版本 v{0}，点上方按钮查看", REL.version), 60000)
    settle(30)
    save(compose(win.grab()), f"60-{prefix}-发现新版本-动作条.png")
    shot_dialog(lambda: UpdateDialog(REL, "1.1.0", store, win, manual=True),
                f"61-{prefix}-更新弹窗.png")
    shot_dialog(lambda: AboutDialog("Dazzling Shadow Server Deck", "1.1.0",
                                    str(ROOT / "Data"), win,
                                    on_check_update=lambda: None),
                f"62-{prefix}-说明-检查更新.png")
    shot_dialog(lambda: SettingsDialog(store, "", win, apply_theme=win.apply_theme,
                                       tab="appearance"),
                f"63-{prefix}-设置-外观.png")
