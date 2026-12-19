"""录制过渡动效片段：切换实例与标签页时逐帧抓图，encode 成短片。

    QT_QPA_PLATFORM=offscreen python3 tools/make_transition_clip.py

输出：../演示视频/过渡效果.mp4（约 6 秒，30fps）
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
os.environ["MCSD_HOME"] = "/tmp/cliphome"
os.environ["MCSD_ANIM_SCALE"] = "5"  # 动画拉长 5 倍，慢动作更能看清
shutil.rmtree(os.environ["MCSD_HOME"], ignore_errors=True)
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

QMessageBox.information = staticmethod(lambda *a, **k: None)
QMessageBox.warning = staticmethod(lambda *a, **k: None)

from app.core import library  # noqa: E402
from app.core.bus import EventBus  # noqa: E402
from app.core.models import Instance  # noqa: E402
from app.core.server import ServerManager  # noqa: E402
from app.core.store import Store  # noqa: E402
from app.remote.api import ControlServer  # noqa: E402
from app.ui import anim, theme  # noqa: E402
from app.ui.main_window import MainWindow  # noqa: E402
from make_demo import create_demo  # noqa: E402

FAKE = str((ROOT / "tools" / "fake-java").resolve())
OUT = ROOT.parent / "演示视频"
FRAMES = Path("/tmp/clipframes")
shutil.rmtree(FRAMES, ignore_errors=True)
FRAMES.mkdir(parents=True, exist_ok=True)

app = QApplication([])
theme.apply_theme(app, "dsc")
store = Store()
store.settings.terms_accepted = True
for name in ("演示服", "生产服"):
    folder = library.create_folder(name)
    create_demo(folder)
    (folder / "start.sh").write_text(f"#!/usr/bin/env bash\nexec {FAKE} -Xmx6G -jar server.jar nogui\n")
    (folder / "start.sh").chmod(0o755)
    store.add(Instance(name=name, path=str(folder), jar="server.jar", script="start.sh", memory_mb=6144))

bus = EventBus()
mgr = ServerManager(store, bus)
api = ControlServer(store, mgr, bus)
win = MainWindow(store, mgr, bus, api)
win.resize(1280, 800)
win.show()
for _ in range(40):
    app.processEvents()
    time.sleep(0.01)
win._select_instance(store.instances[0].id)
for _ in range(40):
    app.processEvents()
    time.sleep(0.01)

frames: list[Path] = []


def snap() -> None:
    path = FRAMES / f"{len(frames):03d}.png"
    win.grab().save(str(path))
    frames.append(path)


elapsed = []


def capture(seconds: float) -> None:
    begin = time.time()
    end = begin + seconds
    while time.time() < end:
        app.processEvents()
        snap()
        time.sleep(0.002)
    elapsed.append(time.time() - begin)


# 1. 静止 0.4s
capture(0.4)

# 2. 实例切换（右侧整页交叉淡出）
win._select_instance(store.instances[1].id)
capture(0.9)

# 3. 标签页切换 概览 → 控制台
view = win._current_view()
if view is not None:
    view.tabs.setCurrentIndex(0)
    capture(0.3)
    view._pending_shot = view.tabs.currentWidget().grab()
    view.tabs.setCurrentIndex(1)
    capture(0.9)

# 4. 换主题（整窗柔化）
win.apply_theme("jade")
capture(1.0)
win.apply_theme("dsc")
capture(0.6)

fps = max(6, round(len(frames) / max(0.1, sum(elapsed))))
print("frames", len(frames), "fps", fps)
OUT.mkdir(parents=True, exist_ok=True)
mp4 = OUT / "过渡效果.mp4"
subprocess.run(
    ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(fps),
     "-i", str(FRAMES / "%03d.png"), "-c:v", "libx264", "-pix_fmt", "yuv420p",
     "-crf", "20", "-movflags", "+faststart", str(mp4)],
    check=True,
)
print("video", mp4, mp4.stat().st_size)
shutil.rmtree(FRAMES, ignore_errors=True)