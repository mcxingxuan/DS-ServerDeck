#!/usr/bin/env bash
# 在云主机上用 Wine 里的 Windows Python 打包「完整版」exe（内置 Chromium）。
# 用法：bash tools/build_win_full.sh
set -euo pipefail
cd "$(dirname "$0")/.."
LOG="$PWD/build_logs"; mkdir -p "$LOG"

export DSSD_ICON="build/mc-server-deck.ico"
export DSSD_VERSION_FILE="tools/version_info.txt"
export DSSD_EXE_NAME="Dazzling Shadow Server Deck"

export WINEPREFIX="$HOME/.wine"
export WINEDEBUG=-all
export DISPLAY=:98

pgrep -f "Xvfb :98" >/dev/null || (Xvfb :98 -screen 0 1400x900x24 >/dev/null 2>&1 &)
sleep 2

echo "== 检查 Windows 侧依赖 =="
script -qec 'wine64 C:/Python311/python.exe -m pip install --no-warn-script-location aiohttp pyyaml' \
    "$LOG/pip-wine.log" >/dev/null 2>&1 || true

echo "== 打包（完整版，含 Chromium） =="
rm -rf build/pyi-full dist-win-full
script -qec 'wine64 C:/Python311/python.exe -m PyInstaller --noconfirm \
    --distpath dist-win-full --workpath build/pyi-full tools/deck_full.spec' \
    "$LOG/build-full.log" >/dev/null 2>&1

ls -l dist-win-full
