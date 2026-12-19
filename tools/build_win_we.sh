#!/usr/bin/env bash
# 在云主机上用 wine 打 Windows 完整版（内置 Chromium）。
# 容器 /usr 会被定时还原，wine 可能中途消失：这里每轮先补装 wine 再打包，失败就重来。
set -uo pipefail
cd "$(dirname "$0")/.."
LOG="$PWD/build_logs"; mkdir -p "$LOG"

export DSSD_ICON="build/mc-server-deck.ico"
export DSSD_VERSION_FILE="tools/version_info.txt"
export DSSD_EXE_NAME="Dazzling Shadow Server Deck"
export WINEPREFIX="$HOME/.wine" WINEDEBUG=-all DISPLAY=:98

for try in 1 2 3 4 5 6; do
  echo "== 第 $try 轮 =="
  if ! command -v wine64 >/dev/null 2>&1; then
      echo "== 补装 wine =="
      sudo -n dpkg -i /home/user/.cache/wine-debs/*.deb >/dev/null 2>&1
  fi
  command -v wine64 >/dev/null 2>&1 || { sleep 5; continue; }
  pgrep -f "Xvfb :98" >/dev/null || (Xvfb :98 -screen 0 1400x900x24 >/dev/null 2>&1 &)
  sleep 2

  rm -rf build/pyi-we dist-win-we
  script -qec 'wine64 C:/Python311/python.exe -m PyInstaller --noconfirm --log-level WARN \
      --distpath dist-win-we --workpath build/pyi-we tools/deck_win_we.spec' \
      "$LOG/winwe-try$try.log" >/dev/null 2>&1
  if ls dist-win-we/*.exe >/dev/null 2>&1; then
      echo "== 成功 =="; ls -l dist-win-we; exit 0
  fi
  echo "== 第 $try 轮失败 =="
  sleep 3
done
echo "== 全部轮次失败 =="; exit 1
