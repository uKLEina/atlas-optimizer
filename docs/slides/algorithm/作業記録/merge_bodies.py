"""作業記録/本文/*.json（見出し→本文）を spec.json に入れる。見出しが一致しない本文と、本文の無い講義のスライドを報告する。
使い方: python3 merge_bodies.py spec.json 作業記録/本文"""
import json, pathlib, sys

NOTE = "読む資料なので、話し手のノートは置かない"
spec_p, d = sys.argv[1], pathlib.Path(sys.argv[2])
s = json.load(open(spec_p))
bodies = {}
for f in sorted(d.glob("*.json")):
    for k, v in json.load(open(f)).items():
        if k in bodies:
            print("重複", f.name, k)
        bodies[k] = v
titles = {x["title"] for x in s["slides"]}
for k in bodies:
    if k not in titles:
        print("見出しが無い", k)
n = 0
for x in s["slides"]:
    if x["title"] in bodies:
        x["body"] = bodies[x["title"]]
        x["notes"] = NOTE
        n += 1
missing = [x["no"] for x in s["slides"] if x["type"] == "lecture" and not (x.get("body") or {}).get("variant")]
json.dump(s, open(spec_p, "w"), ensure_ascii=False, indent=2)
open(spec_p, "a").write("\n")
print("入れた", n, "枚／本文の無い講義", missing)
