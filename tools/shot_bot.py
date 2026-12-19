"""离屏截取「设置 · 机器人」页，输出到 ../预览图/。

    QT_QPA_PLATFORM=offscreen python3 tools/shot_bot.py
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
os.environ["MCSD_HOME"] = "/tmp/shotbot"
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
from app.core import botlog, library  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.dialogs import SettingsDialog  # noqa: E402
from app import i18n  # noqa: E402
from make_demo import create_demo  # noqa: E402

OUT = ROOT.parent / "预览图"
OUT.mkdir(exist_ok=True)

app = QApplication([])
theme.apply_theme(app, "dsc")
store = Store()
s = store.settings
s.terms_accepted = True
s.onebot_enabled = True
s.onebot_api = "http://127.0.0.1:3001"
s.onebot_token = "dssd-7f3a9c21"
s.onebot_secret = ""
s.bot_min_role = "admin"
s.qqbot_enabled = False   # 别真的去连开放平台；截完图再勾上
s.qqbot_app_id = "102938475"
s.qqbot_app_secret = "zX8kQ2mNp4Rt6Vy1"
s.qqbot_sandbox = False

folder = library.create_folder("Demo-A")
create_demo(folder)
store.add(Instance(name="Demo-A", path=str(folder), jar="server.jar", memory_mb=6144))

for src, line in [
    ("OneBot", "连接 http://127.0.0.1:3001 …"),
    ("OneBot", "握手成功，账号 3387120456（昵称：炫影管家）"),
    ("QQ官方", "token 获取成功，有效期 7200s"),
    ("QQ官方", "WebSocket 已连接 api.sgroup.qq.com"),
    ("指令", "群 902114 · 状态 → 已回复（Demo-A 运行中，2/20 在线）"),
]:
    botlog.add(src, line)

bus = EventBus()
mgr = ServerManager(store, bus)
api = ControlServer(store, mgr, bus)
win = MainWindow(store, mgr, bus, api)
win.resize(1620, 1090)
win.show()
for _ in range(25):
    app.processEvents()
    time.sleep(0.01)


def settle(n: int = 30) -> None:
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


def compose(base: QPixmap, overlay: QPixmap) -> QImage:
    canvas = QImage(base.width(), base.height(), QImage.Format_ARGB32)
    canvas.fill(QColor(0, 0, 0, 0))
    p = QPainter(canvas)
    p.drawPixmap(0, 0, base)
    x = max(0, (base.width() - overlay.width()) // 2)
    y = max(0, (base.height() - overlay.height()) // 2)
    p.fillRect(x, y, overlay.width(), overlay.height(), QColor(0, 0, 0, 110))
    p.drawPixmap(x, y, overlay)
    p.end()
    return canvas


for lang, prefix in (("zh", "中文"), ("en", "英文")):
    i18n.set_lang(lang)
    store.settings.language = lang
    win.retranslate()
    settle()
    store.settings.qqbot_enabled = True
    dlg = SettingsDialog(store, "http://192.168.1.23:8720", win,
                         apply_theme=win.apply_theme, qqbot=None, tab="bot")
    dlg.resize(1200, 1000)
    dlg.show()
    settle(45)
    compose(win.grab(), dlg.grab()).save(str(OUT / f"64-{prefix}-设置-机器人.png"))
    print("saved", f"64-{prefix}-设置-机器人.png")

    # BOT 连接日志单独抓一张：贴近软件里的真实观感，字也看得清
    view = getattr(dlg, "bot_log_view", None)
    if view is not None:
        view.resize(880, 300)
        settle(20)
        view.grab().save(str(OUT / f"65-{prefix}-BOT连接日志.png"))
        print("saved", f"65-{prefix}-BOT连接日志.png")
    dlg.close()
    settle(6)
