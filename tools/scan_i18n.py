"""英文覆盖率检查：以英文启动，扫主窗口、四个标签页、右键菜单和所有弹窗，
报告仍然残留中文的文案条数（数据本身的插件名、实例名不算）。

    QT_QPA_PLATFORM=offscreen python3 tools/scan_i18n.py
"""
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["MCSD_HOME"] = "/tmp/scanhome"
os.environ["MCSD_SKIP_TERMS"] = "1"
shutil.rmtree(os.environ["MCSD_HOME"], ignore_errors=True)
sys.path.insert(0, str(ROOT))

from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QLabel, QAbstractButton, QGroupBox, QTabWidget, QComboBox,
    QLineEdit, QPlainTextEdit, QTableWidget, QWidget, QMessageBox, QDialog,
)

CJK = re.compile(r"[\u4e00-\u9fff]")
FOUND: dict[str, str] = {}


def note(text: str, where: str) -> None:
    if not text or not CJK.search(text):
        return
    FOUND.setdefault(text.strip()[:140], where)


def scan(root: QWidget, label: str) -> None:
    for w in [root] + root.findChildren(QWidget):
        cls = type(w).__name__
        if isinstance(w, QDialog) and w.windowTitle():
            note(w.windowTitle(), f"{label}/{cls}.windowTitle")
        if isinstance(w, QGroupBox):
            note(w.title(), f"{label}/{cls}.title")
        if isinstance(w, QAbstractButton):
            note(w.text(), f"{label}/{cls}.text")
        if isinstance(w, QLabel):
            note(w.text(), f"{label}/{cls}.text")
        if isinstance(w, (QLineEdit, QPlainTextEdit)):
            note(w.placeholderText(), f"{label}/{cls}.placeholder")
        if isinstance(w, QComboBox):
            for i in range(w.count()):
                note(w.itemText(i), f"{label}/{cls}.item")
        if isinstance(w, QTabWidget):
            for i in range(w.count()):
                note(w.tabText(i), f"{label}/{cls}.tab")
        if isinstance(w, QTableWidget):
            for i in range(w.columnCount()):
                it = w.horizontalHeaderItem(i)
                if it:
                    note(it.text(), f"{label}/{cls}.header")
            for r in range(min(w.rowCount(), 12)):
                for c in range(w.columnCount()):
                    it = w.item(r, c)
                    if it:
                        note(it.text(), f"{label}/{cls}.cell")
        if w.toolTip():
            note(w.toolTip(), f"{label}/{cls}.tooltip")


def main() -> None:
    QMessageBox.information = staticmethod(lambda *a, **k: None)
    QMessageBox.warning = staticmethod(lambda *a, **k: None)
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)

    from app.ui import theme
    from app.core.store import Store
    from app.core.server import ServerManager
    from app.core.bus import EventBus
    from app.core import library
    from app.core.models import Instance
    from app.remote.api import ControlServer
    from app.ui.main_window import MainWindow
    from app.ui.dialogs import (AboutDialog, EulaDialog, InstanceDialog, SettingsDialog,
                                PanelMappingDialog, TermsDialog)
    from app.ui.download_dialog import DownloadDialog
    from app.ui.script_dialog import ScriptDialog
    sys.path.insert(0, str(ROOT / "tools"))
    from make_demo import create_demo

    fake = str((ROOT / "tools" / "fake-java").resolve())

    def make_server(name: str) -> Path:
        folder = library.create_folder(name)
        create_demo(folder)
        (folder / "start.sh").write_text(
            f"#!/usr/bin/env bash\nexec {fake} -Xmx4G -jar server.jar nogui\n")
        (folder / "start.sh").chmod(0o755)
        return folder

    app = QApplication([])
    theme.apply_theme(app, "dsc")
    store = Store()
    store.settings.language = "en"
    store.settings.terms_accepted = True
    folder = make_server("Demo-A")
    store.add(Instance(name="Demo-A", path=str(folder), jar="server.jar",
                       script="start.sh", memory_mb=6144))
    bus = EventBus()
    mgr = ServerManager(store, bus)
    api = ControlServer(store, mgr, bus)
    win = MainWindow(store, mgr, bus, api)
    win.resize(1332, 868)
    win.show()
    for _ in range(40):
        app.processEvents()
        time.sleep(0.02)
    win._select_instance(store.instances[0].id)
    for _ in range(40):
        app.processEvents()
        time.sleep(0.02)
    view = win._current_view()

    scan(win, "main")
    for name in ["overview", "console", "manage", "plugins", "settings"]:
        idx = view.page_index(name)
        view.tabs.setCurrentIndex(idx)
        for _ in range(15):
            app.processEvents()
            time.sleep(0.02)
        scan(view.tabs.widget(idx), f"tab-{name}")

    pv = view.plugins_view
    pv.table.selectRow(0)
    for act in pv._build_menu(pv._selected_plugin()).actions():
        note(act.text(), "plugins-menu")

    d1 = InstanceDialog(store, None, win)
    d1.show(); app.processEvents(); scan(d1, "instance"); d1.close()
    d2 = SettingsDialog(store, "", win, apply_theme=win.apply_theme, qqbot=api.qqbot, tab="bot")
    d2.show(); app.processEvents(); scan(d2, "settings"); d2.close()
    d3 = DownloadDialog(store, win, str(folder))
    d3.show()
    for _ in range(80):
        app.processEvents()
        time.sleep(0.02)
    scan(d3, "download"); d3.close()
    d4 = ScriptDialog(store, store.instances[0], win)
    d4.show()
    for _ in range(30):
        app.processEvents()
        time.sleep(0.02)
    scan(d4, "script"); d4.close()
    d5 = PanelMappingDialog("BlueMap", {"name": "BlueMap", "url": "http://127.0.0.1:8100/",
                                        "kind": "internal", "port": 8100}, win)
    d5.show(); app.processEvents(); scan(d5, "mapping"); d5.close()
    d6 = TermsDialog(win)
    d6.show(); app.processEvents(); scan(d6, "terms"); d6.close()
    d7 = EulaDialog(store.instances[0].name, store.instances[0].path, win)
    d7.show(); app.processEvents(); scan(d7, "eula"); d7.close()
    d8 = AboutDialog("Dazzling Shadow Server Deck", "1.0.0", "C:/Data", win)
    d8.show(); app.processEvents(); scan(d8, "about"); d8.close()

    print(f"LEFTOVER={len(FOUND)}")
    for text, where in sorted(FOUND.items()):
        print(f"[{where}] {text}")


main()