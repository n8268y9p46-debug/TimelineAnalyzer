#!/usr/bin/env bash
# 一次性把「Python 3.12 + Tcl/Tk」下载进本目录（约 33 MB 压缩包，解包约 120 MB）。
# 跑完之后本目录就是完全自包含的：./run_portable.sh 不需要系统装 python3-tk。
set -euo pipefail

here="$(cd "$(dirname "$0")" && pwd)"
TAG="20261013"
VER="3.12.15"
FILE="cpython-${VER}+${TAG}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
URL="https://github.com/astral-sh/python-build-standalone/releases/download/${TAG}/cpython-${VER}%2B${TAG}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"

arch="$(uname -m)"
if [ "$arch" != "x86_64" ]; then
    echo "本脚本只提供 x86_64 运行时，当前架构是 $arch。" >&2
    echo "可改用 ./run.sh（需系统 python3 与 python3-tk）。" >&2
    exit 1
fi

if [ -x "$here/runtime/python/bin/python3" ]; then
    echo "运行时已存在，跳过下载：$here/runtime/python/bin/python3"
    exit 0
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT

echo "==> 下载 $FILE"
if command -v curl >/dev/null 2>&1; then
    curl -L --fail --retry 3 --retry-delay 2 -o "$tmp/py.tar.gz" "$URL"
else
    wget -O "$tmp/py.tar.gz" "$URL"
fi

echo "==> 解包"
tar -xzf "$tmp/py.tar.gz" -C "$tmp"
top="$(tar -tzf "$tmp/py.tar.gz" | head -1 | cut -d/ -f1)"
[ -n "$top" ] || { echo "压缩包结构异常" >&2; exit 1; }

rm -rf "$here/runtime"
mkdir -p "$here/runtime"
mv "$tmp/$top" "$here/runtime/python"
chmod +x "$here/runtime/python/bin/"* 2>/dev/null || true

echo "==> 自检（不需要图形界面）"
"$here/runtime/python/bin/python3" - <<'PY'
import sys
print("   Python", sys.version.split()[0])
import tkinter
print("   tkinter", tkinter.TkVersion, "OK")
PY

echo
echo "完成。现在用： ./run_portable.sh 日志.txt"
echo "（仍可随时删掉 runtime/ 目录回到依赖系统 Python 的模式）"
