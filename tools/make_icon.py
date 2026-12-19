"""生成 Windows .ico（PNG 内嵌型 ICO）与应用图标 png。

python3 tools/make_icon.py build
"""
from __future__ import annotations

import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QIcon  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from app.ui.theme import app_icon  # noqa: E402


def main() -> int:
    app = QApplication([])
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "build")
    out.mkdir(parents=True, exist_ok=True)

    icon: QIcon = app_icon()
    app.processEvents()
    images = []
    for size in (16, 24, 32, 48, 64, 128, 256):
        pix = icon.pixmap(QSize(size, size))
        png = out / f"icon-{size}.png"
        pix.save(str(png), "PNG")
        images.append((size, png.read_bytes()))

    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries, blobs = b"", b""
    for size, data in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(data), offset)
        blobs += data
        offset += len(data)
    ico = out / "mc-server-deck.ico"
    ico.write_bytes(header + entries + blobs)
    print(ico, ico.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())