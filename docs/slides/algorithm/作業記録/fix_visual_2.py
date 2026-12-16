"""Fableの見た目レビュー1周目（後半71〜141）の指摘を spec.json に入れる。番号は今の141枚の番号。
使い方: python3 作業記録/fix_visual_2.py spec.json"""
import json, sys

spec_p = sys.argv[1]
s = json.load(open(spec_p))
S = {x["no"]: x for x in s["slides"]}

# 捨てる行は赤ではなく灰にする（赤は残る行・答えの行に使う）
for n in (79, 81):
    t = S[n]["body"]["table"]
    t["mutedRows"] = t.pop("emRows")
# 90: aを通る行とcを通る行を赤、後で捨てる1行目を灰
t = S[90]["body"]["table"]
t["emRows"], t["mutedRows"] = [1, 2], [0]
# 71: この部の大半の話「葉から表を作る」を強調する
for st in S[71]["body"]["flow"]["steps"]:
    st["em"] = st["label"] == "葉から表を作る"
    if not st["em"]:
        st.pop("em")
# 133: 表の前は表の読み方、縮約の説明は表の後に置く
b = S[133]["body"]
b["lead"], b["after"] = b["after"], b["lead"]

json.dump(s, open(spec_p, "w"), ensure_ascii=False, indent=2)
open(spec_p, "a").write("\n")
print("ok")
