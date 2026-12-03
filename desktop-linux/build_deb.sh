#!/usr/bin/env bash
# 打包成 .deb（Debian / Ubuntu / Mint 通用，架构 all）
# 依赖： dpkg-deb（dpkg 自带）
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
APP="timeline-analyzer"
VER="1.0"
ARCH="all"
OUT="$here/dist"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

ROOT="$WORK/${APP}_${VER}_${ARCH}"

echo "==> 组装 $ROOT"
install -d "$ROOT/DEBIAN" \
           "$ROOT/usr/lib/$APP/assets" \
           "$ROOT/usr/bin" \
           "$ROOT/usr/share/applications" \
           "$ROOT/usr/share/icons/hicolor/256x256/apps" \
           "$ROOT/usr/share/doc/$APP"

install -m 644 "$here"/src/*.py "$ROOT/usr/lib/$APP/"
install -m 644 "$here"/assets/icon.png "$ROOT/usr/lib/$APP/assets/"
install -m 644 "$here"/assets/icon.png "$ROOT/usr/share/icons/hicolor/256x256/apps/$APP.png"
install -m 644 "$here"/README_Linux.md "$ROOT/usr/share/doc/$APP/"

cat > "$ROOT/usr/bin/$APP" <<EOF
#!/bin/sh
exec python3 /usr/lib/$APP/app_fast.py "\$@"
EOF
chmod 755 "$ROOT/usr/bin/$APP"

sed "s|@BIN@|$APP|g" "$here/timeline-analyzer.desktop" \
    > "$ROOT/usr/share/applications/$APP.desktop"

INSTALLED_SIZE="$(du -sk "$ROOT" | cut -f1)"

cat > "$ROOT/DEBIAN/control" <<EOF
Package: $APP
Version: $VER
Section: utils
Priority: optional
Architecture: $ARCH
Depends: python3 (>= 3.8), python3-tk, fonts-noto-cjk | fonts-wqy-zenhei | fonts-arphic-uming
Installed-Size: $INSTALLED_SIZE
Maintainer: Hull City Chinese Supporters Network <debug@hullcity.org.uk>
Homepage: https://steamcommunity.com/workshop/
Description: Timeline Analyzer - history event log analyzer
 Parses simulated history event logs (HistoryEvents_*.txt) into state tables,
 life cycles, restorations, destructions and event statistics.
 Supports Chinese / English / French logs, three export levels and a
 dark-friendly wide table UI built with Tk.
EOF

cat > "$ROOT/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -q /usr/share/icons/hicolor || true
exit 0
EOF
chmod 755 "$ROOT/DEBIAN/postinst"

cat > "$ROOT/DEBIAN/postrm" <<'EOF'
#!/bin/sh
set -e
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database /usr/share/applications || true
exit 0
EOF
chmod 755 "$ROOT/DEBIAN/postrm"

mkdir -p "$OUT"
echo "==> 生成 .deb"
dpkg-deb --build --root-owner-group "$ROOT" "$OUT/${APP}_${VER}_${ARCH}.deb"
echo
echo "完成： $OUT/${APP}_${VER}_${ARCH}.deb"
echo "安装： sudo apt install ./dist/${APP}_${VER}_${ARCH}.deb"
