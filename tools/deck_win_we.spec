# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 规格：完整版单文件（Windows），手动收集 Chromium。

为什么不用 PyInstaller 自带的 QtWebEngine 钩子：那套钩子要在构建机上真的把
QtWebEngine 模块 import 起来，交叉打包（wine 里的 Windows Python）时会把
wine 卡死。这里改成按文件名白名单把 QtWebEngine 需要的文件直接塞进包里，
运行时的目录结构与 site-packages/PySide6 完全一致，真 Windows 上能正常加载。
"""
import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent      # 规格文件在 tools/ 下，项目根是上一层

BLOCK = [
    # WebEngine 之外用不到的 Qt 模块
    "PySide6.QtQuick3D", "PySide6.QtCharts", "PySide6.QtDataVisualization",
    "PySide6.QtGraphs", "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets",
    "PySide6.QtSpatialAudio", "PySide6.QtNetworkAuth", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtUiTools", "PySide6.QtHelp", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSerialPort",
    "PySide6.QtSensors", "PySide6.QtTextToSpeech", "PySide6.QtSvgWidgets",
    "PySide6.QtStateMachine", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
    "PySide6.QtHttpServer", "PySide6.QtWebSockets",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
    "tkinter", "torch", "scipy", "pandas", "matplotlib", "numpy", "PIL", "cv2",
    "sklearn", "IPython", "notebook", "pytest", "setuptools", "pydoc_data",
    "cryptography", "pydantic", "pydantic_core", "uvloop", "httptools", "aiohttp_cors",
    "brotli", "brotlicffi", "cchardet", "aiodns", "pycares", "orjson", "ujson",
    "gtk", "gi", "cairo", "pango", "dbus", "dbus_next", "rich", "pygments",
    "chardet", "mypy", "mypyc",
    "pydoc", "doctest", "distutils", "lib2to3", "test", "unittest",
]

DROP_PARTS = (
    "PySide6/Qt/lib/cmake",
    "PySide6/examples", "PySide6/include", "PySide6/scripts",
)
DROP_QT_LIB_PREFIXES = (
    "libQt6Designer", "libQt6Charts",
    "libQt6DataVisualization", "libQt6Graphs", "libQt6Multimedia", "libQt6SpatialAudio",
    "libQt6Pdf", "libQt6Bluetooth", "libQt6Nfc", "libQt6SerialPort", "libQt6Sensors",
    "libQt6TextToSpeech", "libQt6Sql", "libQt6Test",
    "libQt6Wayland", "libQt6EglFS", "libQt6EglFs", "libQt6ShaderTools",
    "libQt6StateMachine", "libQt6RemoteObjects",
    "libQt6Scxml", "libQt6HttpServer", "libQt6WebSockets",
    "libQt63D", "libQt6QmlCompiler",
    "libswresample", "libswscale",
    "libgtk-3", "libgdk-3", "libgdk_pixbuf", "libcairo", "libpango", "libatk-1",
    "libqgtk3", "libqgtk", "mypyc", "chardet/models",
    "libepoxy", "libwayland-client", "libwayland-cursor", "libwayland-egl",
)
DROP_PLUGIN_DIRS = (
    "PySide6/Qt/plugins/sqldrivers", "PySide6/Qt/plugins/multimedia",
    "PySide6/Qt/plugins/assetimporters",
    "PySide6/Qt/plugins/sceneparsers", "PySide6/Qt/plugins/renderers",
    "PySide6/Qt/plugins/wayland", "PySide6/Qt/plugins/wayland-decoration-client",
    "PySide6/Qt/plugins/wayland-graphics-integration-client",
    "PySide6/Qt/plugins/wayland-graphics-integration-server",
    "PySide6/Qt/plugins/wayland-shell-integration",
    "PySide6/Qt/plugins/egldeviceintegrations",
    "PySide6/Qt/plugins/designer", "PySide6/Qt/plugins/geometryloaders",
    "PySide6/Qt/plugins/canbus", "PySide6/Qt/plugins/texttospeech",
    "PySide6/Qt/plugins/position", "PySide6/Qt/plugins/sensors",
    "PySide6/Qt/translations", "PySide6/Qt/qml",
)
KEEP_IMAGEFORMATS = ("qjpeg", "qgif", "qico", "qwebp")
DROP_ANY_NAME = ("libgtk-3", "libgdk-3", "libqgtk3", "libgdk_pixbuf")


def _drop(entry) -> bool:
    name = entry[0].replace("\\", "/")
    base = name.rsplit("/", 1)[-1]
    if base.startswith(DROP_ANY_NAME):
        return True
    if any(part in name for part in DROP_PARTS):
        return True
    if any(name.startswith("PySide6/Qt/lib/" + p) or ("/" + p) in name
           for p in DROP_QT_LIB_PREFIXES):
        return True
    if any(name.startswith(d + "/") for d in DROP_PLUGIN_DIRS):
        return True
    if "plugins/imageformats/" in name:
        stem = Path(name).stem
        if stem not in KEEP_IMAGEFORMATS:
            return True
    if name.endswith((".pyi", ".pyx", ".c", ".h", ".lib", ".exp", ".pdb")):
        return True
    return False


# ------------------------------------------------------------------ Chromium
import PySide6  # noqa: E402

PKG = Path(PySide6.__file__).parent
DESTS = ["PySide6"]   # Windows 下 Qt 库就在 PySide6/ 目录里，不用再放一份到 Qt/lib

DLL_EXACT = [
    "Qt6WebEngineCore.dll", "Qt6WebEngineWidgets.dll", "Qt6WebEngineQuick.dll",
    "Qt6WebEngineQuickDelegatesQml.dll",
    "QtWebEngineCore.pyd", "QtWebEngineWidgets.pyd", "QtWebEngineQuick.pyd",
    "QtWebEngineProcess.exe", "opengl32sw.dll",
    "Qt6Quick.dll", "Qt6QuickWidgets.dll", "Qt6QuickControls2.dll",
    "Qt6QuickControls2Impl.dll", "Qt6QuickTemplates2.dll", "Qt6QuickLayouts.dll",
    "Qt6Qml.dll", "Qt6QmlModels.dll", "Qt6QmlWorkerScript.dll",
    "Qt6Network.dll", "Qt6WebChannel.dll", "Qt6Positioning.dll",
    "Qt6OpenGL.dll", "Qt6OpenGLWidgets.dll", "Qt6Svg.dll", "Qt6PrintSupport.dll",
]
DATA_FILES = [
    "resources/icudtl.dat",
    "resources/qtwebengine_devtools_resources.pak",
    "resources/qtwebengine_resources.pak",
    "resources/qtwebengine_resources_100p.pak",
    "resources/qtwebengine_resources_200p.pak",
    "resources/v8_context_snapshot.bin",
    "translations/qtwebengine_locales/en-US.pak",
    "translations/qtwebengine_locales/zh-CN.pak",
    "translations/qtwebengine_en.qm",
    "translations/qtwebengine_zh_CN.qm",
]

we_binaries, we_datas = [], []  # DLL 全部走 datas，避免 PE 分析
for rel in DLL_EXACT:
    src = PKG / rel
    if not src.is_file():
        print("!! 缺少 WebEngine 文件:", rel)
        continue
    for dest in DESTS:
        # 放进 datas 而不是 binaries：PyInstaller 只会把 datas 原样拷进包里，
        # 不会对 150MB 的 Qt6WebEngineCore.dll 做 PE 依赖分析（wine 下那一步又慢又容易崩）。
        we_datas.append((str(src), dest))
for rel in DATA_FILES:
    src = PKG / rel
    if not src.is_file():
        print("!! 缺少 WebEngine 数据:", rel)
        continue
    for dest in DESTS:
        we_datas.append((str(src), dest + "/" + str(Path(rel).parent).replace("\\", "/")))

a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[],
    binaries=we_binaries,
    datas=[(str(ROOT / "app" / "assets"), "app/assets")] + we_datas,
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=BLOCK,
    noarchive=False,
    optimize=2,
)
a.binaries = TOC([e for e in a.binaries if not _drop(e)])
a.datas = TOC([e for e in a.datas if not _drop(e)])

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name=os.environ.get("DSSD_EXE_NAME", "DazzlingShadow-ServerDeck"),
    debug=False,
    bootloader_ignore_signals=False,
    strip=(os.name != "nt"),
    upx=False,
    icon=str(ROOT / os.environ["DSSD_ICON"]) if os.environ.get("DSSD_ICON") else None,
    version=str(ROOT / os.environ["DSSD_VERSION_FILE"]) if os.environ.get("DSSD_VERSION_FILE") else None,
    console=False,
    disable_windowed_traceback=False,
)
