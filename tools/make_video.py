"""录制演示片：把真实界面离屏逐帧抓成 PNG，再用 ffmpeg 拼成 MP4。

    QT_QPA_PLATFORM=offscreen python3 tools/make_video.py

输出：../演示视频/DazzlingShadow-ServerDeck-1.0.0.mp4 与 frames/*.png
"""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["MCSD_SKIP_TERMS"] = "1"
os.environ["MCSD_HOME"] = "/tmp/vidhome"
shutil.rmtree(os.environ["MCSD_HOME"], ignore_errors=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap  # noqa: E402
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)

from app import i18n  # noqa: E402
from app.core import library  # noqa: E402
from app.core.bus import EventBus  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.ui import theme  # noqa: E402
from app.ui.dialogs import AboutDialog, EulaDialog  # noqa: E402
from app.ui.download_dialog import DownloadDialog  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from app.ui.script_dialog import ScriptDialog  # noqa: E402
from make_demo import create_demo  # noqa: E402

FAKE = str((ROOT / "tools" / "fake-java").resolve())
OUT = ROOT.parent / "演示视频"
FRAMES = OUT / "frames"
shutil.rmtree(FRAMES, ignore_errors=True)
FRAMES.mkdir(parents=True, exist_ok=True)

W, H = 1440, 900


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
folder = make_server("演示服")
store.add(Instance(name="演示服", path=str(folder), jar="server.jar",
                   script="start.sh", memory_mb=6144))
bus = EventBus()
mgr = ServerManager(store, bus)
api = ControlServer(store, mgr, bus)
win = MainWindow(store, mgr, bus, api)
win.resize(W, H)
win.show()
for _ in range(30):
    app.processEvents()
    time.sleep(0.01)
win._select_instance(store.instances[0].id)


def settle(n: int = 30) -> None:
    for _ in range(n):
        app.processEvents()
        time.sleep(0.02)


frames: list[Path] = []


def compose(base: QPixmap, overlay: QPixmap | None = None) -> QImage:
    canvas = QImage(base.width(), base.height(), QImage.Format_ARGB32)
    canvas.fill(QColor(0, 0, 0, 255))
    p = QPainter(canvas)
    p.drawPixmap(0, 0, base)
    if overlay is not None:
        x = max(0, (base.width() - overlay.width()) // 2)
        y = max(0, (base.height() - overlay.height()) // 2)
        p.fillRect(x, y, overlay.width(), overlay.height(), QColor(0, 0, 0, 130))
        p.drawPixmap(x, y, overlay)
    p.end()
    return canvas


def frame(overlay: QPixmap | None = None) -> None:
    settle()
    img = compose(win.grab(), overlay)
    path = FRAMES / f"{len(frames):03d}.png"
    img.save(str(path))
    frames.append(path)


def dialog(dlg, seconds: int = 1) -> None:
    dlg.show()
    for _ in range(35):
        app.processEvents()
        time.sleep(0.01)
    for _ in range(seconds):
        frame(dlg.grab())
    dlg.close()
    settle(5)


# ---------------------------------------------------------------- 分镜
i18n.set_lang("zh")
win.retranslate()
settle()
view = win._current_view()

view.tabs.setCurrentIndex(0)
for _ in range(2):
    frame()

view.tabs.setCurrentIndex(2)
for _ in range(2):
    frame()

d = DownloadDialog(store, win, str(folder))
d.show()
for _ in range(60):
    app.processEvents()
    time.sleep(0.02)
for _ in range(2):
    frame(d.grab())

# 插件页：真的拉一次 Modrinth 结果，顺带解析前置，镜头里能看到「需要前置」
d.seg_plugin.setChecked(True)
try:
    from app.core import downloads as dl
    hits = dl.search_plugins("modrinth", "EssentialsX", 3)
    d.result_list.clear()
    from PySide6.QtWidgets import QListWidgetItem
    for hit in hits:
        item = QListWidgetItem(
            i18n.tf("{0}   ·   {1} 下载", hit.name, hit.downloads_text)
            + (f"   ·   {hit.version}" if hit.version else "")
            + f"\n{hit.description[:120]}")
        item.setData(Qt.ItemDataRole.UserRole, hit)
        d.result_list.addItem(item)
    if hits:
        d.result_list.setCurrentRow(0)
        d.dep_label.setText(i18n.tf("{0} 没有必装前置，直接下载即可。", hits[0].name))
except Exception as exc:  # noqa: BLE001
    print("preview search skipped:", exc)
for _ in range(40):
    app.processEvents()
    time.sleep(0.02)
for _ in range(2):
    frame(d.grab())
d.close()
settle(5)

s = ScriptDialog(store, store.instances[0], win)
dialog(s, 2)

e = EulaDialog("演示服", str(folder), win)
dialog(e, 1)

a = AboutDialog("Dazzling Shadow Server Deck", "1.0.0", str(library.root()), win)
dialog(a, 1)

img = QImage(str(frames[0]))
print("frames", len(frames), img.width(), img.height())

# ---------------------------------------------------------------- 拼片
OUT.mkdir(parents=True, exist_ok=True)
mp4 = OUT / "DazzlingShadow-ServerDeck-1.0.0.mp4"
per = 2.2
cmd = ["ffmpeg", "-y", "-loglevel", "error"]
for f in frames:
    cmd += ["-loop", "1", "-t", f"{per}", "-i", str(f)]
n = len(frames)
chain = []
for i in range(n):
    chain.append(f"[{i}:v]fps=30,format=yuv420p,scale={W}:{H}[v{i}]")
# 简单淡入淡出：每段带 0.35s 交叉
cur = "v0"
for i in range(1, n):
    off = per * i - 0.35 * i
    chain.append(f"[{cur}][v{i}]xfade=transition=fade:duration=0.35:offset={off:.3f}[x{i}]")
    cur = f"x{i}"
filter_str = ";".join(chain)
cmd += ["-filter_complex", filter_str, "-map", f"[{cur}]",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "22",
        "-movflags", "+faststart", str(mp4)]
subprocess.run(cmd, check=True)
print("video", mp4, mp4.stat().st_size)
shutil.rmtree(FRAMES, ignore_errors=True)