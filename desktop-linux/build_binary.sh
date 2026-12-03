#!/usr/bin/env bash
# 可选：用 PyInstaller 打成单文件可执行（不依赖系统 Python，但体积约 15MB+）
# 需要联网安装 pyinstaller： python3 -m pip install --user pyinstaller
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

if ! python3 -m PyInstaller --version >/dev/null 2>&1; then
    echo "请先安装 PyInstaller： python3 -m pip install --user pyinstaller" >&2
    exit 1
fi

rm -rf "$here/build" "$here/dist"
python3 -m PyInstaller --noconfirm --clean --onefile --windowed \
    --name TimelineAnalyzer \
    --icon "$here/assets/icon.png" \
    --add-data "$here/assets/icon.png:assets" \
    --distpath "$here/dist" --workpath "$here/build" --specpath "$here/build" \
    "$here/src/app_fast.py"

chmod 755 "$here/dist/TimelineAnalyzer"
echo
echo "完成： $here/dist/TimelineAnalyzer"
echo "自检： $here/dist/TimelineAnalyzer --selftest 日志.txt /tmp/out.txt"
