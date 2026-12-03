#!/usr/bin/env bash
# 不安装、直接在当前目录运行
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"

if ! command -v python3 >/dev/null 2>&1; then
    echo "未找到 python3。Debian/Ubuntu/Mint： sudo apt install python3" >&2
    exit 1
fi
if ! python3 -c "import tkinter" >/dev/null 2>&1; then
    echo "未找到 tkinter。Debian/Ubuntu/Mint： sudo apt install python3-tk" >&2
    exit 1
fi

exec python3 "$here/src/app_fast.py" "$@"
