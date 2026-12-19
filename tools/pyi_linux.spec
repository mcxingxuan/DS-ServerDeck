# -*- mode: python ; coding: utf-8 -*-
"""Linux 单文件打包：在 Analysis 之后按需剔除用不到的二进制，控制体积。

    pyinstaller --noconfirm --distpath dist-linux --workpath build/pyi-linux tools/pyi_linux.spec
"""
from pathlib import Path

ROOT = Path(SPECPATH).resolve().parent          # noqa: F821 - SPECPATH 由 PyInstaller 注入
DROP_PREFIX = (
    "PySide6/Qt/lib/libQt6Quick", "PySide6/Qt/lib/libQt6Qml",
    "PySide6/Qt/lib/libQt6Pdf", "PySide6/Qt/lib/libQt6Network",
    "PySide6/Qt/lib/libQt6OpenGL", "PySide6/Qt/lib/libQt6Designer",
    "PySide6/Qt/lib/libQt6Charts", "PySide6/Qt/lib/libQt6DataVisualization",
    "PySide6/Qt/lib/libQt6Multimedia", "PySide6/Qt/lib/libQt6WebEngine",
    "PySide6/Qt/lib/libQt6Sql", "PySide6/Qt/lib/libQt6Test",
    "PySide6/Qt/plugins/platformthemes/libqgtk3",
    "PySide6/Qt/plugins/platforminputcontexts",
    "PySide6/Qt/plugins/wayland",
    "PySide6/Qt/plugins/sqldrivers",
    "PySide6/Qt/plugins/multimedia",
    "PySide6/Qt/qml", "PySide6/Qt/translations",
    "uvloop", "pydantic_core", "pydantic", "_brotli", "brotli",
    "chardet", "cryptography", "_cffi_backend",
    "_decimal", "_ctypes/test", "test/",
)
DROP_EXACT = {"libgtk-3.so.0", "libgdk-3.so.0", "libgtksourceview-4.so.0"}


def keep(entry: tuple[str, str, str]) -> bool:
    name = entry[0].replace("\\", "/")
    if name.endswith(".dist-info") or name.endswith(".egg-info"):
        return False
    if Path(name).name in DROP_EXACT:
        return False
    return not any(name.startswith(p) or f"/{p}" in f"/{name}" for p in DROP_PREFIX)


a = Analysis(                                   # noqa: F821
    [str(ROOT / "launcher.py")],
    pathex=[str(ROOT)],
    datas=[(str(ROOT / "app" / "assets"), "app/assets")],
    hiddenimports=[],
    excludes=[
        "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineCore", "PySide6.QtWebEngineQuick",
        "PySide6.QtQuick", "PySide6.QtQml", "PySide6.QtPdf", "PySide6.QtPdfWidgets",
        "PySide6.QtNetwork", "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets",
        "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtMultimedia", "PySide6.QtCharts",
        "PySide6.Qt3DCore", "PySide6.QtDataVisualization", "PySide6.QtDesigner",
        "tkinter", "torch", "scipy", "pandas", "matplotlib", "PIL", "sklearn",
        "IPython", "notebook", "pytest", "uvloop", "pydantic", "cryptography",
        "brotli", "brotlicffi", "chardet", "unittest",
    ],
    noarchive=False,
)
a.binaries = [b for b in a.binaries if keep(b)]
a.datas = [d for d in a.datas if keep(d)]
a.zipfiles = [z for z in a.zipfiles if keep(z)]

pyz = PYZ(a.pure)                               # noqa: F821
exe = EXE(                                      # noqa: F821
    pyz, a.scripts, a.binaries, a.datas, [],
    name="DazzlingShadow-ServerDeck",
    debug=False, bootloader_ignore_signals=False, strip=True,
    upx=False, console=False, disable_windowed_traceback=False,
    argv_emulation=False, target_arch=None, codesign_identity=None,
    entitlements_file=None,
)
