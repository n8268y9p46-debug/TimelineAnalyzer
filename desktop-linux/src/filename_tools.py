"""User-visible names for exported Timeline Analyzer files."""

import re
from pathlib import PureWindowsPath


def export_name(source, category, extension):
    stem = PureWindowsPath(source).stem or "HistoryEvents"
    clean = lambda value: re.sub(r'[<>:"/\\|?*\x00-\x1f\x7f]', "_", value).strip(" .")
    stem = clean(stem) or "HistoryEvents"
    category = (clean(category).encode()[:120].decode(errors="ignore") or "分析结果")
    suffix = "TimelineAnalyzer" + category + extension
    return stem.encode()[:240 - len(suffix.encode())].decode(errors="ignore") + suffix


def middle_ellipsis(text, width, measure):
    if measure(text) <= width:
        return text
    if measure("…") > width:
        return ""
    low, high = 0, len(text)
    while low < high:
        count = (low + high + 1) // 2
        tail = count // 2
        short = text[:count - tail] + "…" + (text[-tail:] if tail else "")
        if measure(short) <= width:
            low = count
        else:
            high = count - 1
    tail = low // 2
    return text[:low - tail] + "…" + (text[-tail:] if tail else "")
