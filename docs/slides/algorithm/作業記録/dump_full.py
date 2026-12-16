"""spec.json から、受け手に見える文字だけの全文（Markdown）を作る。図は、ノードと辺を文字で書き出す。
使い方: python3 dump_full.py spec.json out.md"""
import json, sys

s = json.load(open(sys.argv[1]))
parts = {p["no"]: p for p in s["parts"]}
L = []


def items(xs, numbered=False, ind=""):
    for i, it in enumerate(xs, 1):
        t = it if isinstance(it, str) else it["text"]
        L.append(f"{ind}{str(i) + '.' if numbered else '-'} {t}")
        if not isinstance(it, str):
            for sub in it.get("sub", []):
                L.append(f"{ind}    - {sub}")


def table(t):
    if t.get("title"):
        L.append(f"（表）{t['title']}")
    L.append("| " + " | ".join(t["headers"]) + " |")
    L.append("|" + "---|" * len(t["headers"]))
    for r in t["rows"]:
        L.append("| " + " | ".join(r) + " |")


def graph(g):
    lab = {n["id"]: n.get("label", n["id"]) for n in g["nodes"]}
    mk = {}
    for n in g["nodes"]:
        mk.setdefault(n.get("mark", ""), []).append(lab[n["id"]])
    edges, em, dash = [], [], []
    for e in g.get("edges", []):
        ends, m = (e, None) if isinstance(e, list) else (e["ends"], e.get("mark"))
        x = f"{lab[ends[0]]}-{lab[ends[1]]}"
        (em if m == "em" else dash if m == "dashed" else edges).append(x)
    t = f"（図）{g.get('title', '')}: ノード " + "、".join(lab.values())
    if mk.get("start"):
        t += f"（黒: {'、'.join(mk['start'])}）"
    if mk.get("em"):
        t += f"（赤: {'、'.join(mk['em'])}）"
    if mk.get("muted"):
        t += f"（灰: {'、'.join(mk['muted'])}）"
    t += "／線: " + "、".join(edges + em + dash)
    if em:
        t += f"（赤の線: {'、'.join(em)}）"
    if dash:
        t += f"（破線: {'、'.join(dash)}）"
    L.append(t)


for x in s["slides"]:
    b = x.get("body") or {}
    if x["type"] == "section":
        p = parts[x["part"]]
        L += [f"## {x['no']}. 第{p['no']}部 {x['title']}", p["subtitle"], ""]
        continue
    L.append(f"## {x['no']}. {x['title']}")
    if x["type"] == "title":
        L += [b.get("subtitle", ""), ""]
        continue
    if b.get("lead"):
        L.append(b["lead"])
    v = b.get("variant")
    if v == "bullets":
        items(b["bullets"], b.get("numbered", False))
    elif v == "table":
        for t in (b.get("tables") or [b["table"]]):
            table(t)
    elif v == "twocol":
        for side in ("left", "right"):
            c = b[side]
            L.append(f"（{c.get('title', '')}）")
            items(c["items"])
    elif v == "flow":
        L.append(" → ".join(f"［{st['label']}］{st['example']}" for st in b["flow"]["steps"]))
    elif v == "graph":
        for g in b["graphs"]:
            graph(g)
        if b.get("items"):
            items(b["items"], b.get("numbered", False))
    if b.get("after"):
        L.append(b["after"])
    L.append("")
open(sys.argv[2], "w").write("\n".join(L) + "\n")
