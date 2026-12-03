#!/usr/bin/env bash
# 维护用：把 Windows 侧的最新源码同步到本目录（两者在同一工作区时）
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
src="$(cd "$here/.." && pwd)/02_源码库_SimHistoryAnalyzer"

if [ ! -d "$src" ]; then
    echo "未找到源码目录： $src" >&2
    echo "（本脚本只在两个目录并列存放时有用；否则请手动拷贝 .py 文件）" >&2
    exit 1
fi

cp "$src"/*.py "$here/src/"
[ -f "$src/assets/icon.png" ] && cp "$src/assets/icon.png" "$here/assets/"
echo "已从 $src 同步源码到 $here/src"
ls -1 "$here/src"
