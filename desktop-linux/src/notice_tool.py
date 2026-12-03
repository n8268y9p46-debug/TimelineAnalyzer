# -*- coding: utf-8 -*-
"""声明文本的查看 / 重新编码小工具（不含明文，可随源码一起分发）。

用法：
    python notice_tool.py show              # 打印当前三语声明
    python notice_tool.py encode "新文案"    # 输出可直接粘进 notice.py 的分片

原理：notice.py 里的文本 = Base64(UTF8 ^ 循环密钥)，按 48 字符切片存放。
"""
import sys
import base64

try:
    import notice
    KEY = notice._KEY
except Exception:                                   # 允许脱离 notice.py 单独使用
    KEY = bytes([0x3D, 0x9A, 0x27, 0xC4, 0x51, 0xEE, 0x08, 0xB3, 0x6F, 0xD2, 0x14, 0x8B])


def encode(text, size=48):
    raw = text.encode("utf-8")
    out = bytes(b ^ KEY[i % len(KEY)] for i, b in enumerate(raw))
    b64 = base64.b64encode(out).decode("ascii")
    return [b64[i:i + size] for i in range(0, len(b64), size)]


def decode(chunks):
    raw = base64.b64decode("".join(chunks))
    return bytes(b ^ KEY[i % len(KEY)] for i, b in enumerate(raw)).decode("utf-8")


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    if sys.argv[1] == "show":
        for lang in ("zh", "en", "fr"):
            print("==== %s ====" % lang)
            print(notice.NOTICE[lang])
            print()
    elif sys.argv[1] == "encode" and len(sys.argv) > 2:
        parts = encode(sys.argv[2])
        print("_XX = _dec([")
        for p in parts:
            print('    "%s",' % p)
        print("])")
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
