"""把主窗口与弹窗离屏合成成预览图，输出到 ../预览图/。

    QT_QPA_PLATFORM=offscreen python3 tools/shots_i18n.py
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
os.environ["MCSD_HOME"] = "/tmp/shothome"
shutil.rmtree(os.environ["MCSD_HOME"], ignore_errors=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtCore import Qt, QPoint  # noqa: E402
from PySide6.QtGui import QImage, QPainter, QColor, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)

from app.ui import theme  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.bus import EventBus  # noqa: E402
from app.core import library  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.dialogs import SettingsDialog, TermsDialog, InstanceDialog  # noqa: E402
from app.ui.download_dialog import DownloadDialog  # noqa: E402
from app.ui.script_dialog import ScriptDialog  # noqa: E402
from app import i18n  # noqa: E402
from make_demo import create_demo  # noqa: E402

FAKE = str((ROOT / "tools" / "fake-java").resolve())
OUT = ROOT.parent / "预览图"
OUT.mkdir(exist_ok=True)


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
for _ in range(30):
    app.processEvents()
    time.sleep(0.01)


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
    print("saved", name, canvas.width(), canvas.height())


def shot(name: str) -> None:
    settle()
    save(compose(win.grab()), name)


def shot_dialog(dlg, name: str) -> None:
    dlg.show()
    settle(35)
    save(compose(win.grab(), dlg.grab()), name)
    dlg.close()
    settle(5)


# ------------------------------------------------------------------ 中文
i18n.set_lang("zh")
store.settings.language = "zh"
win.retranslate()
settle()
view = win._current_view()
view.tabs.setCurrentIndex(0); shot("31-中文-概览.png")
view.tabs.setCurrentIndex(2); shot("32-中文-插件页.png")

d2 = SettingsDialog(store, "", win, apply_theme=win.apply_theme, qqbot=api.qqbot, tab="bot")
shot_dialog(d2, "33-中文-设置BOT.png")
d3 = DownloadDialog(store, win, str(f1))
shot_dialog(d3, "34-中文-下载中心.png")
d4 = ScriptDialog(store, store.instances[0], win)
shot_dialog(d4, "35-中文-启动脚本.png")
d6 = TermsDialog(win)
shot_dialog(d6, "36-中文-用户协议.png")

# ------------------------------------------------------------------ English
i18n.set_lang("en")
store.settings.language = "en"
win.retranslate()
settle()
view = win._current_view()
view.tabs.setCurrentIndex(0); shot("37-英文-Overview.png")
view.tabs.setCurrentIndex(1); shot("38-英文-Console.png")
view.tabs.setCurrentIndex(2); shot("39-英文-Plugins.png")

pv = view.plugins_view
pv.table.selectRow(0)
menu = pv._build_menu(pv._selected_plugin())
pix = QPixmap(menu.sizeHint())
pix.fill(Qt.transparent)
menu.render(pix)
cell = pv.table.visualRect(pv.table.model().index(0, 0))
pt = pv.table.viewport().mapTo(win, QPoint(cell.left() + 120, cell.bottom()))
canvas = compose(win.grab())
painter = QPainter(canvas)
painter.drawPixmap(pt, pix)
painter.end()
save(canvas, "40-英文-Plugins-右键菜单.png")

d2 = SettingsDialog(store, "", win, apply_theme=win.apply_theme, qqbot=api.qqbot, tab="bot")
shot_dialog(d2, "41-英文-Settings-Bot.png")
d3 = DownloadDialog(store, win, str(f1))
shot_dialog(d3, "42-英文-Download.png")
d4 = ScriptDialog(store, store.instances[0], win)
shot_dialog(d4, "43-英文-StartScript.png")
d5 = InstanceDialog(store, None, win)
shot_dialog(d5, "44-英文-AddServer.png")
d6 = TermsDialog(win)
shot_dialog(d6, "45-英文-Terms.png")

print("done")