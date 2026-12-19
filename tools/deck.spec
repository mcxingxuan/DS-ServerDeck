# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 规格：Lite 版单文件（Windows / Linux 共用）。

Lite 版不内置 Chromium，只留 QtWidgets 必需的那部分 Qt。除了模块级排除，
还按文件名过滤一批用不上的 Qt 库、插件与翻译文件——这些在多平台上都是死重量。
"""
import os
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent      # 规格文件在 tools/ 下，项目根是上一层

BLOCK = [
    # 用不到的 Qt 模块（应用的界面只有 QtCore / QtGui / QtWidgets）
    "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineQuick",
    "PySide6.QtQuick", "PySide6.QtQuick3D", "PySide6.QtQuickWidgets", "PySide6.QtQml",
    "PySide6.QtCharts", "PySide6.QtDataVisualization", "PySide6.QtGraphs",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtSpatialAudio",
    "PySide6.QtNetwork", "PySide6.QtNetworkAuth", "PySide6.QtSql", "PySide6.QtTest",
    "PySide6.QtDesigner", "PySide6.QtUiTools", "PySide6.QtHelp", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtBluetooth", "PySide6.QtNfc", "PySide6.QtSerialPort",
    "PySide6.QtSensors", "PySide6.QtPositioning", "PySide6.QtTextToSpeech",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.QtSvg", "PySide6.QtSvgWidgets",
    "PySide6.QtStateMachine", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
    "PySide6.QtHttpServer", "PySide6.QtWebChannel", "PySide6.QtWebSockets",
    "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.Qt3DInput", "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation", "PySide6.Qt3DExtras",
    # 与本程序无关的第三方 / 标准库重量级模块
    "tkinter", "torch", "scipy", "pandas", "matplotlib", "numpy", "PIL", "cv2",
    "sklearn", "IPython", "notebook", "pytest", "setuptools", "pydoc_data",
    # 只出现在第三方库的可选依赖里，程序本身不用
    "cryptography", "pydantic", "pydantic_core", "uvloop", "httptools", "aiohttp_cors",
    "brotli", "brotlicffi", "cchardet", "aiodns", "pycares", "orjson", "ujson",
    "gtk", "gi", "cairo", "pango", "dbus", "dbus_next", "rich", "pygments",
    "chardet", "mypy", "mypyc",
    "pydoc", "doctest", "distutils", "lib2to3", "test", "unittest",
]

# 包内按名字过滤（用 basename / 路径片段匹配）
DROP_PARTS = (
    "PySide6/Qt/translations", "PySide6/Qt/qml", "PySide6/Qt/lib/cmake",
    "PySide6/examples", "PySide6/include", "PySide6/scripts",
)
DROP_QT_LIB_PREFIXES = (
    "libQt6WebEngine", "libQt6Quick", "libQt6Qml", "libQt6Designer", "libQt6Charts",
    "libQt6DataVisualization", "libQt6Graphs", "libQt6Multimedia", "libQt6SpatialAudio",
    "libQt6Pdf", "libQt6Bluetooth", "libQt6Nfc", "libQt6SerialPort", "libQt6Sensors",
    "libQt6Positioning", "libQt6TextToSpeech", "libQt6Sql", "libQt6Test",
    "libQt6Wayland", "libQt6EglFS", "libQt6EglFs", "libQt6ShaderTools", "libQt6OpenGL",
    "libQt6Svg", "libQt6Network", "libQt6StateMachine", "libQt6RemoteObjects",
    "libQt6Scxml", "libQt6HttpServer", "libQt6WebChannel", "libQt6WebSockets",
    "libQt63D", "libQt6QmlModels", "libQt6QmlWorkerScript", "libQt6QmlCompiler",
    "libavcodec", "libavformat", "libavutil", "libswresample", "libswscale",
    "libQt6FFmpegStub",
    "libgtk-3", "libgdk-3", "libgdk_pixbuf", "libcairo", "libpango", "libatk-1",
    "libqgtk3", "libqgtk", "mypyc", "chardet/models",
    "libepoxy", "libwayland-client", "libwayland-cursor", "libwayland-egl",
)
DROP_PLUGIN_DIRS = (
    "PySide6/Qt/plugins/sqldrivers", "PySide6/Qt/plugins/multimedia",
    "PySide6/Qt/plugins/qmltooling", "PySide6/Qt/plugins/assetimporters",
    "PySide6/Qt/plugins/sceneparsers", "PySide6/Qt/plugins/renderers",
    "PySide6/Qt/plugins/wayland", "PySide6/Qt/plugins/wayland-decoration-client",
    "PySide6/Qt/plugins/wayland-graphics-integration-client",
    "PySide6/Qt/plugins/wayland-graphics-integration-server",
    "PySide6/Qt/plugins/wayland-shell-integration", "PySide6/Qt/plugins/generic",
    "PySide6/Qt/plugins/egldeviceintegrations", "PySide6/Qt/plugins/xcbglintegrations",
    "PySide6/Qt/plugins/networkinformation", "PySide6/Qt/plugins/tls",
    "PySide6/Qt/plugins/platformthemes",
    "PySide6/Qt/plugins/designer", "PySide6/Qt/plugins/geometryloaders",
    "PySide6/Qt/plugins/canbus", "PySide6/Qt/plugins/texttospeech",
)
KEEP_IMAGEFORMATS = ("qjpeg", "qgif", "qico", "qwebp")
# 这些文件出现在包根目录（不在 PySide6/Qt/lib 下），按文件名匹配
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


a = Analysis(
    [str(ROOT / "launcher.py")],
    pathex=[],
    binaries=[],
    datas=[(str(ROOT / "app" / "assets"), "app/assets")],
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
