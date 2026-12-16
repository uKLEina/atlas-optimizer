"""代表のスライドの本文を spec に入れる（本文の段の最初の数枚）。使い方: python3 bodies_sample.py spec.json"""
import json, sys

p = sys.argv[1]
s = json.load(open(p))
NOTE = "読む資料なので、話し手のノートは置かない"
EX = [["r", [2, 1]], ["a", [2, 0]], ["b", [1, 0]], ["c", [1, 1]], ["e", [0, 0]], ["d", [3, 1]], ["f", [4, 1]]]
EDGES = [["r", "a"], ["a", "b"], ["b", "c"], ["c", "r"], ["b", "e"], ["r", "d"], ["d", "f"]]


def ex_graph(title, sel, path_edges):
    nodes = []
    for v, at in EX:
        n = {"id": v, "at": at}
        if v == "r":
            n["mark"] = "start"
        elif v in sel:
            n["mark"] = "em"
        nodes.append(n)
    edges = [{"ends": e, "mark": "em"} if e in path_edges else e for e in EDGES]
    return {"title": title, "nodes": nodes, "edges": edges}


B = {}
B["Atlas Treeは名前と違って木ではなく、967個のノードと1050本の辺を持つ無向グラフとして扱う"] = {
    "variant": "bullets",
    "bullets": [
        "ノードは取れる1つ1つの項目で、辺は隣り合って続けて取れる関係を表す",
        "点数を使わないMasteryのノードは、グラフから除いてある",
        "スタートのノードは1つで、そこからつながった所しか取れない",
        {"text": "辺がノード数より多いので、グラフにはサイクルがある", "sub": ["967ノードの木なら、辺はちょうど966本になる"]},
    ],
    "after": "この講義の数は、どれもゲームのバージョン3.30のデータで数えたもの",
}
B["例のグラフでは、eとfを取る最小の配置は5点で、aを通る形とcを通る形の2通りがある"] = {
    "variant": "graph",
    "lead": "黒がスタートr、赤が選ぶノード。指定ノードはeとf",
    "graphs": [
        ex_graph("aを通る形: a、b、d、e、f", "abdef", [["r", "a"], ["a", "b"], ["b", "e"], ["r", "d"], ["d", "f"]]),
        ex_graph("cを通る形: b、c、d、e、f", "bcdef", [["b", "c"], ["c", "r"], ["b", "e"], ["r", "d"], ["d", "f"]]),
    ],
    "height": 300,
    "after": "どちらも5点なので、どちらを答えにするかは第3部の最後で決める",
}
B["決まり3がないと、間の袋でそのノードを一度忘れるので、両側で選んだかどうかが食い違っても気づけない"] = {
    "variant": "graph",
    "graphs": [{
        "title": "決まり3を満たさない袋の並べ方",
        "nodes": [{"id": "X", "at": [0, 0], "label": "{a,b,r}", "mark": "em"},
                  {"id": "Y", "at": [0, 1], "label": "{c,r}"},
                  {"id": "Z", "at": [0, 2], "label": "{b,c,r}", "mark": "em"}],
        "edges": [["X", "Y"], ["Y", "Z"]],
    }],
    "height": 420,
    "itemsWidth": 1000,
    "items": [
        "bを含む袋{a,b,r}と{b,c,r}の間に、bを含まない袋{c,r}が挟まっている",
        "DPは{c,r}へ進むときに、bを一度忘れる",
        "そのため、{a,b,r}の側でbを選び、{b,c,r}の側でbを選ばなくても、食い違いが分からない",
    ],
    "after": "bを含む袋がひと続きなら、bの選び方は袋から袋へ引き継がれ、食い違いようがない",
}
SQ = {"a": [1, 0], "b": [0, 0], "c": [0, 1], "r": [1, 1]}
B["次にaを消すと袋{a,b,r}ができ、隣のbとrの間に辺b-rを足す"] = {
    "variant": "graph",
    "graphs": [
        {"title": "aを消す前",
         "nodes": [{"id": "a", "at": SQ["a"], "mark": "em"}, {"id": "b", "at": SQ["b"]}, {"id": "c", "at": SQ["c"]}, {"id": "r", "at": SQ["r"]}],
         "edges": [["r", "a"], ["a", "b"], ["b", "c"], ["c", "r"]]},
        {"title": "aを消した後",
         "nodes": [{"id": "b", "at": SQ["b"]}, {"id": "c", "at": SQ["c"]}, {"id": "r", "at": SQ["r"]}],
         "edges": [["b", "c"], ["c", "r"], {"ends": ["b", "r"], "mark": "dashed"}]},
    ],
    "height": 340,
    "itemsWidth": 820,
    "numbered": True,
    "items": [
        "aの隣はbとrなので、袋{a,b,r}を作る",
        "bとrはまだ辺でつながっていないので、辺b-r（破線）を足す",
        "それからaを消す",
    ],
    "after": "e、f、dはもう消してあるので、残りは四角形のb、c、rとaだけ",
}
B["{a,b,r}から始まる部分木では、bとrがaを通ってつながる行と、つながらない行が残る"] = {
    "variant": "table",
    "lead": "{a,b,r}の3ノードを入れてからaを出すと、袋に残るbとrについて3行が残る",
    "table": {
        "headers": ["b", "r", "塊の分け方", "点数", "この行の配置"],
        "rows": [
            ["選ばない", "選ぶ", "rだけ", "0", "rだけ"],
            ["選ぶ", "選ぶ", "bとrは別々", "1", "b（aは選ばない）"],
            ["選ぶ", "選ぶ", "bとrが同じ塊", "2", "a、b（aを通ってつながる）"],
        ],
        "emRows": [2],
    },
    "after": "aだけを選んでrとつながる配置（1点）は、出した後に1行目と同じ行になり、点数の小さい1行目だけが残った",
}
B["下だけにあるノードと上だけにあるノードの間に辺があると、決まり2で両方を含む袋が要るが、決まり3からそんな袋は作れない"] = {
    "variant": "bullets",
    "lead": "袋Bを袋の木から外すと、袋の木は上と下に分かれる",
    "numbered": True,
    "bullets": [
        "uは下の袋だけに、wは上の袋だけに入っていて、u-wが辺だとする",
        "決まり2から、uとwを両方含む袋Xがどこかにある",
        {"text": "uを含む袋は下にあり、決まり3からひと続きなので、Xも下にある", "sub": ["Xが上にあると、間のBもuを含むことになり、uが下だけにあることと食い違う"]},
        "同じ理由で、wを含むXは上にもあることになり、食い違う",
    ],
    "after": "だから下と上をつなぐ辺はなく、下から上への道は必ず袋Bのノードを通る",
}
B["遅い分解と速い分解で、袋の大きさの分布も合流の数もほぼ同じだった"] = {
    "variant": "table",
    "lead": "どちらも3.30のグラフで作った幅8の分解で、違うのはタイの崩し方だけ",
    "table": {
        "headers": ["", "シード11（遅い）", "シード18（速い）"],
        "rows": [
            ["9ノードの袋", "4個", "4個"],
            ["8ノードの袋", "2個", "2個"],
            ["7ノードの袋", "3個", "4個"],
            ["7ノード以上の袋での合流", "9か所", "9か所"],
            ["1回のDPの時間（Python版）", "約13.6秒", "約0.9秒"],
        ],
        "emRows": [4],
    },
    "after": "形の数はほとんど同じなのに、時間は15倍ほど違う",
}

hit = 0
for x in s["slides"]:
    if x["title"] in B:
        x["body"] = B[x["title"]]
        x["notes"] = NOTE
        hit += 1
# 表紙・地図・達成チェックを、Modernist で組める形にする
parts = s["parts"]
for x in s["slides"]:
    if x["type"] == "title":
        x["body"] = {"subtitle": "Atlas Treeの最小のポイント配置を、厳密に、1秒以内で求める仕組み"}
        x["notes"] = NOTE
    if x["type"] == "map":
        x["type"] = "lecture"
        x["body"] = {"variant": "table", "table": {"headers": ["部", "やること", "分かること"],
                     "rows": [[f"第{p['no']}部", p["title"], p["subtitle"]] for p in parts]}}
        x["notes"] = NOTE
    if x["type"] == "achieve":
        x["type"] = "lecture"
        items = x["body"]["items"]
        x["body"] = {"variant": "bullets", "numbered": True, "bullets": [i[2:] if i[1] == " " else i for i in items]}
        x["notes"] = NOTE
    if x["type"] == "section":
        x["notes"] = NOTE
for p_ in parts:
    p_.setdefault("label", f"第{p_['no']}部")
json.dump(s, open(p, "w"), ensure_ascii=False, indent=2)
open(p, "a").write("\n")
print("本文を入れた", hit, "枚")
