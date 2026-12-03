#!/usr/bin/env bash
# Timeline Analyzer 1.0 —— Debian / Ubuntu / Linux Mint 安装脚本
# 用法： sudo ./install.sh            （装到 /usr/local）
#        PREFIX=$HOME/.local ./install.sh   （仅当前用户）
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
PREFIX="${PREFIX:-/usr/local}"
APP="timeline-analyzer"
LIB="$PREFIX/lib/$APP"
BIN="$PREFIX/bin"
SHARE="$PREFIX/share"

echo "==> 检查依赖"
if ! command -v python3 >/dev/null 2>&1; then
    echo "缺少 python3。请先执行： sudo apt install python3" >&2
    exit 1
fi
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "缺少 tkinter。请先执行： sudo apt install python3-tk" >&2
    exit 1
fi
if ! fc-list :lang=zh >/dev/null 2>&1; then
    echo "提示：未检测到中文字体，界面可能显示方框。建议： sudo apt install fonts-noto-cjk" >&2
fi

echo "==> 安装到 $LIB"
install -d "$LIB/assets" "$BIN" "$SHARE/applications" \
           "$SHARE/icons/hicolor/256x256/apps" "$SHARE/doc/$APP"
install -m 644 "$here"/src/*.py "$LIB"/
install -m 644 "$here"/assets/icon.png "$LIB/assets/"
install -m 644 "$here"/assets/icon.png "$SHARE/icons/hicolor/256x256/apps/$APP.png"
install -m 644 "$here"/README_Linux.md "$SHARE/doc/$APP/" 2>/dev/null || true

cat > "$BIN/$APP" <<EOF
#!/bin/sh
exec python3 "$LIB/app_fast.py" "\$@"
EOF
chmod 755 "$BIN/$APP"

sed "s|@BIN@|$APP|g" "$here/timeline-analyzer.desktop" \
    > "$SHARE/applications/$APP.desktop"
chmod 644 "$SHARE/applications/$APP.desktop"

command -v update-desktop-database >/dev/null 2>&1 && \
    update-desktop-database "$SHARE/applications" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && \
    gtk-update-icon-cache -q "$SHARE/icons/hicolor" >/dev/null 2>&1 || true

echo
echo "完成。"
echo "  命令行启动： $APP [日志文件]"
echo "  桌面菜单：   应用 → Timeline Analyzer"
echo "  卸载：       sudo rm -rf $LIB $BIN/$APP $SHARE/applications/$APP.desktop \\"
echo "                            $SHARE/icons/hicolor/256x256/apps/$APP.png"
