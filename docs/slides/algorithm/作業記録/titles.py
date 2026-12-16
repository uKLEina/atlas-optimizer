"""spec.json から見出しの一覧（Markdown）を作る。使い方: python3 titles.py spec.json out.md"""
import json, sys

s = json.load(open(sys.argv[1]))
parts = {p["no"]: p for p in s["parts"]}
L = ["# 見出しの一覧", "", ""]
cur_part, cur_unit = None, None
for x in s["slides"]:
    if x["part"] != cur_part:
        cur_part, cur_unit = x["part"], None
        p = parts.get(cur_part)
        if p:
            L += [f"## 第{p['no']}部 {p['title']}", f"副題: {p['subtitle']}", "この部でできるようになること:"]
            L += [f"- {o}" for o in p["objectives"]]
            L += ["", ""]
    if x["type"] == "section":
        continue
    unit = x["unit"] or ("はじめに" if x["no"] <= 2 else ("まとめ" if x["type"] != "achieve" else cur_unit))
    if unit != cur_unit:
        cur_unit = unit
        if L[-1] != "":
            L.append("")
        L.append(f"### {unit}")
    L.append(f"{x['no']}. {x['title']}")
    if x["no"] == 2:
        L += [f"   - 第{p['no']}部 {p['title']}（{p['subtitle']}）" for p in s["parts"]]
    if x["type"] == "achieve" or x["no"] == 2:
        L.append("")
open(sys.argv[2], "w").write("\n".join(L) + "\n")
