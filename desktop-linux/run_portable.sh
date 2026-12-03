#!/usr/bin/env bash
# 完全免安装运行：使用本目录自带的 Python 3.12 + Tcl/Tk（Tk 9.0）。
# 不需要系统安装 python3 / python3-tk。
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
rt="$here/runtime/python"

# 注意：包是 Windows 上解出来的，bin/python3 这个符号链接会变成 0 字节，
# 所以直接用真正的可执行文件 python3.12。
py=""
for c in "$rt/bin/python3.12" "$rt/bin/python3"; do
    if [ -x "$c" ] && [ -s "$c" ]; then py="$c"; break; fi
done
if [ -z "$py" ]; then
    echo "未找到内置运行时（runtime/python/bin/python3.12）。" >&2
    echo "可改用 ./run.sh（需要系统 python3 与 python3-tk）。" >&2
    exit 1
fi

# 自带 Tcl/Tk 库（版本随包变化，自动探测）
for d in "$rt"/lib/tcl[0-9]*; do [ -d "$d" ] && export TCL_LIBRARY="$d" && break; done
for d in "$rt"/lib/tk[0-9]*;  do [ -d "$d" ] && export TK_LIBRARY="$d" && break; done

exec "$py" "$here/src/app_fast.py" "$@"
