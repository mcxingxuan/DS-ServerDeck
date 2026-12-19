#!/usr/bin/env bash
# 在 Linux 上打单文件可执行程序（PyInstaller + tools/deck_full.spec）。
# 用法：bash tools/build_linux.sh
set -euo pipefail
cd "$(dirname "$0")/.."

echo "== 检查依赖 =="
python3 -c "import PyInstaller, PySide6, aiohttp, yaml" || {
    echo "缺依赖，先执行：pip install pyinstaller PySide6 aiohttp pyyaml"; exit 1; }

rm -rf build/pyi-linux-full dist-linux-full
python3 -m PyInstaller --noconfirm --distpath dist-linux-full --workpath build/pyi-linux-full \
    tools/deck_full.spec

chmod +x dist-linux-full/DazzlingShadow-ServerDeck
ls -l dist-linux-full
