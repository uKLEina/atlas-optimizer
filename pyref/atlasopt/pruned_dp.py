"""双対上昇刈り込み + 木分解 DP(PoE2 パッシブツリー用の採用ソルバー)。

PoE2 の本体ツリーは約4,700ノード・treewidth 12〜13 あり、全体に木分解 DP
(dp.py)を掛けると指定10個でも数分以上かかる。そこで指定ごとに:

1. reduction.build で除外・到達不能 terminal・葉・チェーンを処理する
2. dual_ascent.run で下界 lb と被約費用を得る(数十ミリ秒)
3. 予算 B = lb から始め、「コスト B 以下の木に使われうるノード」だけの核グラフを作り、
   その上で dp.solve(辞書式 (points, ε) の厳密 DP)を解く
4. DP の解のポイント数 c が c ≤ B なら終了。そうでなければ B を 1 増やして 3 へ

厳密性: 核グラフ(B)はコスト B 以下の木をすべて含む(dual_ascent の刈り込み定理)。
c ≤ B なら最適値 opt ≤ c ≤ B なので、ポイント最適な木はすべて核に入っており、
核上の DP の答えは全体の (points, ε) 辞書式最小と一致する。c > B なら opt > B が
分かるだけなので B を上げる。B = opt に達すれば必ず止まる。

核の幅は通常 3〜6 まで縮む(実測は DESIGN.md)。
"""

from __future__ import annotations

import time

from . import dp, dual_ascent
from .decomposition import build_decomposition
from .graph import AtlasGraph
from .reduction import build
from .result import SolveResult


def solve(
    g: AtlasGraph,
    terminals,
    excluded=(),
    time_limit: float = 60.0,  # 互換のため受ける(未使用)
    node_weights=None,
    stats: list | None = None,
) -> SolveResult:
    t0 = time.time()
    red = build(g, terminals, excluded, node_weights)
    if not red.terminals:
        nodes = frozenset({g.root}) | red.merged.get(g.root, frozenset())
        return SolveResult(
            len(nodes) - 1, nodes, "optimal", float(len(nodes) - 1), red.ignored_terminals
        )

    da = dual_ascent.run(g, red)
    wanted = sorted(set(terminals) - {g.root} - set(red.ignored_terminals))
    budget = da.lb
    cap: int | None = None  # 既知の実行可能解のポイント数
    while True:
        kern = dual_ascent.kernel(g, red, da, budget)
        sub = {v: g.adj[v] & kern for v in kern}
        sub_g = AtlasGraph(adj=sub, info={}, mastery_notables={}, root=g.root)
        td = build_decomposition(sub, g.root)
        res = dp.solve(sub_g, wanted, node_weights=node_weights, td=td)
        if stats is not None:
            stats.append((budget, len(kern), td.width, res.points if res.status == "optimal" else None))
        # 核が terminal を root と繋げない場合 DP は該当 terminal を ignored 扱いにする
        feasible = res.status == "optimal" and not res.ignored_terminals
        if feasible:
            if res.points <= budget:
                return SolveResult(
                    points=res.points,
                    nodes=res.nodes,
                    status="optimal",
                    dual_bound=float(res.points),
                    ignored_terminals=red.ignored_terminals,
                    solve_time=time.time() - t0,
                )
            cap = res.points if cap is None else min(cap, res.points)
        budget += 1
        if cap is not None and budget > cap:
            budget = cap
