#!/usr/bin/env bash
# 把 dist-linux 里的单文件打成 AppImage（免安装、双击即用）。
# 用法：bash tools/build_appimage.sh   → dist-appimage/DazzlingShadow-ServerDeck-<ver>-x86_64.AppImage
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${VERSION:-$(python3 -c 'from app.config import VERSION; print(VERSION)' 2>/dev/null || echo 1.1.0)}"
BIN="dist-linux/DazzlingShadow-ServerDeck"
ICON="build/icon-256.png"
APPID="dazzling-shadow-server-deck"

[ -x "$BIN" ] || { echo "先跑 bash tools/build_linux.sh 生成 $BIN"; exit 1; }
[ -f "$ICON" ] || { echo "缺少图标 $ICON"; exit 1; }

TOOL="${APPIMAGETOOL:-/home/user/.cache/appimagetool}"
if [ ! -x "$TOOL" ]; then
    echo "== 下载 appimagetool =="
    curl -sL --max-time 180 -o "$TOOL" \
        https://github.com/AppImage/AppImageKit/releases/download/continuous/appimagetool-x86_64.AppImage
    chmod +x "$TOOL"
fi

APPDIR="build/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
         "$APPDIR/usr/share/applications"
cp "$BIN" "$APPDIR/usr/bin/DazzlingShadow-ServerDeck"
cp "$ICON" "$APPDIR/$APPID.png"
cp "$ICON" "$APPDIR/usr/share/icons/hicolor/256x256/apps/$APPID.png"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
# AppImage 入口：数据目录落在用户可写位置，其余交给主程序
HERE="$(dirname "$(readlink -f "$0")")"
if [ -z "${DSSD_HOME:-}" ] && [ -z "${MCSD_HOME:-}" ]; then
    DSSD_HOME="${XDG_DATA_HOME:-$HOME/.local/share}/dazzling-shadow-serverdeck"
    export DSSD_HOME
fi
mkdir -p "$DSSD_HOME" 2>/dev/null || true
exec "$HERE/usr/bin/DazzlingShadow-ServerDeck" "$@"
EOF
chmod +x "$APPDIR/AppRun"

cat > "$APPDIR/$APPID.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Dazzling Shadow Server Deck
Name[zh_CN]=炫影 · 服务端管家
Comment=Minecraft server manager with console, plugins and remote control
Comment[zh_CN]=Minecraft 服务端管理器：控制台、插件面板、手机与机器人远程控制
Exec=DazzlingShadow-ServerDeck
Icon=$APPID
Terminal=false
Categories=Game;Utility;
StartupWMClass=DazzlingShadow-ServerDeck
EOF
cp "$APPDIR/$APPID.desktop" "$APPDIR/usr/share/applications/"

mkdir -p dist-appimage
OUT="dist-appimage/DazzlingShadow-ServerDeck-${VERSION}-x86_64.AppImage"
ARCH=x86_64 VERSION="$VERSION" "$TOOL" --appimage-extract-and-run "$APPDIR" "$OUT"
ls -lh "$OUT"
