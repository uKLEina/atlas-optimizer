"""Fableの見た目レビュー1周目（前半1〜70）の指摘と、機械の点検で出た参照の言葉を spec.json に入れる。番号は今の141枚の番号。
使い方: python3 作業記録/fix_visual_1.py spec.json"""
import copy, json, sys

spec_p = sys.argv[1]
s = json.load(open(spec_p))
S = {x["no"]: x for x in s["slides"]}


def strings(x):
    if not isinstance(x, (dict, list)):
        return
    it = x.items() if isinstance(x, dict) else enumerate(x)
    for k, v in it:
        if k in ("id", "label", "at", "edges", "mark", "ends"):
            continue
        if isinstance(v, str):
            yield x, k
        else:
            yield from strings(v)


def R(n, old, new):
    hit = 0
    sl = S[n]
    if old in sl["title"]:
        sl["title"] = sl["title"].replace(old, new); hit += 1
    for obj, k in strings(sl["body"]):
        if old in obj[k]:
            obj[k] = obj[k].replace(old, new); hit += 1
    assert hit, (n, old)


# 袋を続けて書かず、読点で区切る（{a,b}{b,c} → {a,b}、{b,c}）
for sl in s["slides"]:
    sl["title"] = sl["title"].replace("}{", "}、{")
    for obj, k in strings(sl["body"]):
        obj[k] = obj[k].replace("}{", "}、{")

# 参照の言葉
R(9, "前のスライドと同じ5ポイントのまま", "aを除外しないときと同じ5ポイントのまま")
R(23, "前のスライドで取り除いた組", "取り除く例で使った組")
R(139, "（前の100ケースとは別）", "（Python版の答え合わせの100ケースとは別）")

# 詰まっているスライドを減らす
S[10]["body"]["items"] = [
    "図ではbを除外したので、eへの道がなくなる",
    "解く前に、除外を通らずにスタートから届くノードを探索で集め、届かない指定ノードは無視したことを答えと一緒に返す",
    "指定ノードそのものを除外したときも、そのノードは無視する",
]
S[17]["body"]["bullets"] = S[17]["body"]["bullets"][1:]
S[21]["body"]["items"] = [
    "aを取り除くと、b、c、eの枝がrの側から切り離される",
    "下に指定ノードがない枝は選ばず、0として渡す",
    "下に指定ノードがある枝は、そのノードを選んで1足し、子から受け取った分も足す",
    "葉の方から順に計算し、スタートで全部の枝を足すと答えになる",
]
S[61]["body"]["items"] = [
    "3つの決まりは袋どうしの線だけで決まるので、どれを根にしても成り立つ",
    "スタートを含む袋なら、DPも根でスタートを見られる。毎回同じ袋になるよう、一番先にできた袋と決めてある",
    "例では{r}のままでもよいが、本番と同じ決まりで{d,r}を根にする。{d,r}と{r}の親と子が入れ替わるだけ",
]

# 22: 取り除くノードは赤ではなく灰にする（赤は「取りたい・注目する」に使う）
for n in S[22]["body"]["graphs"][0]["nodes"]:
    if n["id"] in ("b", "r"):
        n["mark"] = "muted"
S[22]["body"]["graphs"][0]["title"] = "bとrを取り除く（灰色）"

# 23・44: 袋の木を、57〜60と同じ形（{r}が上）で描く
TEMPLATE = {n["label"]: n["at"] for n in S[57]["body"]["graphs"][0]["nodes"]}
for n in S[23]["body"]["graphs"][0]["nodes"]:
    n["at"] = TEMPLATE[n["label"]]
    if n["label"] in ("{a,b,r}", "{b,c,r}"):
        n["mark"] = "em"
S[23]["body"]["height"] = 440
for g in S[44]["body"]["graphs"]:
    for n in g["nodes"]:
        n["at"] = TEMPLATE[n["label"]]

json.dump(s, open(spec_p, "w"), ensure_ascii=False, indent=2)
open(spec_p, "a").write("\n")
print("枚数", len(s["slides"]))
