#!/usr/bin/env bash
set -uo pipefail
cd "$(dirname "$0")/.."
export DSSD_ICON="build/mc-server-deck.ico" DSSD_VERSION_FILE="tools/version_info.txt"
export DSSD_EXE_NAME="Dazzling Shadow Server Deck Lite"
export WINEPREFIX="$HOME/.wine" WINEDEBUG=-all DISPLAY=:98
mkdir -p build_logs
command -v wine64 >/dev/null 2>&1 || sudo -n dpkg -i /home/user/.cache/wine-debs/*.deb >/dev/null 2>&1
pgrep -f "Xvfb :98" >/dev/null || (Xvfb :98 -screen 0 1400x900x24 >/dev/null 2>&1 &)
sleep 2
rm -rf build/pyi-lite dist-lite
script -qec 'wine64 C:/Python311/python.exe -m PyInstaller --noconfirm --log-level WARN \
  --distpath dist-lite --workpath build/pyi-lite tools/deck.spec' build_logs/lite2.log >/dev/null 2>&1
ls -l dist-lite 2>/dev/null
