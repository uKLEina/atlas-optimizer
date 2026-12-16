#!/usr/bin/env python3
"""dump_text.js の全文から、受講者に見えない行を消して、文言のレビューに渡す読む物を作る。

使い方: python3 strip_meta.py <全文.md> <出力.md>
消すもの: 先頭の説明（最初の「## 1.」より前）、スピーカーノート、「／型:」の行、
扉の「到達状態:」「単位:」とその箇条書き、休憩の「再開時刻:」。
見出し・本文・表・図の文字は全部残す。
"""
import re
import sys


def strip(text: str) -> str:
    lines = text.split("\n")
    start = next(i for i, l in enumerate(lines) if l.startswith("## 1."))
    out = []
    in_notes = in_units = False
    for l in lines[start:]:
        if l.startswith("## "):
            in_notes = in_units = False
        if l.strip() == "スピーカーノート:":
            in_notes = True
        if in_notes or "／型:" in l:
            continue
        if l.startswith(("到達状態:", "再開時刻:")):
            continue
        if l.startswith("単位:"):
            in_units = True
            continue
        if in_units and l.startswith("- "):
            continue
        in_units = False
        out.append(l)
    return re.sub(r"\n{3,}", "\n\n", "\n".join(out)).rstrip("\n") + "\n"


if __name__ == "__main__":
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8") as f:
        result = strip(f.read())
    with open(dst, "w", encoding="utf-8") as f:
        f.write(result)
