#!/usr/bin/env bash
# 在云主机上用 Wine 里的 Windows Python 打包 Lite 版 exe。
# 用法：bash tools/build_win_lite.sh
set -euo pipefail
cd "$(dirname "$0")/.."
LOG="$PWD/build_logs"; mkdir -p "$LOG"

export DSSD_ICON="build/mc-server-deck.ico"
export DSSD_VERSION_FILE="tools/version_info.txt"
export DSSD_EXE_NAME="Dazzling Shadow Server Deck Lite"

export WINEPREFIX="$HOME/.wine"
export WINEDEBUG=-all
export DISPLAY=:98

pgrep -f "Xvfb :98" >/dev/null || (Xvfb :98 -screen 0 1400x900x24 >/dev/null 2>&1 &)
sleep 2

if ! command -v wine64 >/dev/null 2>&1; then
    echo "== 安装 wine =="
    sudo -n apt-get update -qq
    sudo -n apt-get install -y --no-install-recommends wine64 wine
fi

echo "== 检查 Windows 侧依赖 =="
script -qec 'wine64 C:/Python311/python.exe -m pip install --no-warn-script-location aiohttp pyyaml' \
    "$LOG/pip-wine.log" >/dev/null 2>&1 || true
script -qec 'wine64 C:/Python311/python.exe -c "import aiohttp, yaml; print(aiohttp.__version__, yaml.__version__)"' \
    "$LOG/dep-wine.log" >/dev/null 2>&1 || true
tail -2 "$LOG/dep-wine.log" || true

echo "== 打包 =="
rm -rf build/pyi-lite dist-lite
script -qec 'wine64 C:/Python311/python.exe -m PyInstaller --noconfirm \
    --distpath dist-lite --workpath build/pyi-lite tools/deck.spec' \
    "$LOG/build-lite.log" >/dev/null 2>&1

ls -l dist-lite