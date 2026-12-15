"""有向多品種フロー定式化の ILP(照合オラクル)。

ilp_reduced(単品種フロー + big-M)は LP 緩和が弱く、PoE2 規模では最適性証明が
終わらない。こちらは terminal ごとに別のフローを流す多品種フロー定式化で、
LP 緩和は有向カット定式化と同等に強い(PoE2 の実測では LP 解がほぼ常に整数)。
変数が K 倍になるため遅く、本番には使わない。pruned_dp の照合用。

縮約グラフ(reduction.build)上で:
- y_v: ノード選択 / x_a: アーク使用 / f^k_a: terminal k 向けフロー(連続、≤ x_a)
- 非 root ノードの入次数 = y_v、x_(v→w) ≤ y_v
- 各 k について root から k へ 1 単位のフロー保存
目的は ポイント数(アークのチェーン内部ノード数 + ノードコスト)。
"""

from __future__ import annotations

import time

import highspy

from ._highs import INF, new_model, status_of
from .graph import AtlasGraph
from .reduction import build, expand
from .result import SolveResult


def solve(g: AtlasGraph, terminals, excluded=(), time_limit: float = 600.0, node_weights=None) -> SolveResult:
    red = build(g, terminals, excluded)
    if not red.terminals:
        nodes = frozenset({g.root}) | red.merged.get(g.root, frozenset())
        return SolveResult(len(nodes) - 1, nodes, "optimal", float(len(nodes) - 1), red.ignored_terminals)

    S = red.graph
    V = sorted(S.nodes)
    vi = {v: i for i, v in enumerate(V)}
    arcs: list[tuple[str, str, int]] = []
    for u, v in sorted(tuple(sorted(e)) for e in S.edges):
        w = S.edges[u, v]["w"]
        if v != g.root:
            arcs.append((u, v, w))
        if u != g.root:
            arcs.append((v, u, w))
    n, m, T = len(V), len(arcs), list(red.terminals)
    K = len(T)
    X = lambda a: n + a  # noqa: E731
    F = lambda k, a: n + m + k * m + a  # noqa: E731

    def vcost(v: str) -> int:
        comp = red.merged.get(v)
        return sum(g.cost(x) for x in comp) if comp else g.cost(v)

    in_a: dict[str, list[int]] = {v: [] for v in V}
    out_a: dict[str, list[int]] = {v: [] for v in V}
    for a, (u, v, _) in enumerate(arcs):
        out_a[u].append(a)
        in_a[v].append(a)

    h = new_model(time_limit)
    ncol = n + m + K * m
    cost = [float(vcost(v)) for v in V] + [float(w) for _, _, w in arcs] + [0.0] * (K * m)
    lo = [0.0] * ncol
    for t in [*T, g.root]:
        lo[vi[t]] = 1.0
    h.addVars(ncol, lo, [1.0] * ncol)
    h.changeColsCost(ncol, list(range(ncol)), cost)

    for v in V:
        if v == g.root:
            continue
        idx = [X(a) for a in in_a[v]] + [vi[v]]
        h.addRow(0.0, 0.0, len(idx), idx, [1.0] * len(in_a[v]) + [-1.0])
        for a in out_a[v]:
            h.addRow(-INF, 0.0, 2, [X(a), vi[v]], [1.0, -1.0])
    for k, t in enumerate(T):
        for v in V:
            rhs = 1.0 if v == g.root else (-1.0 if v == t else 0.0)
            idx = [F(k, a) for a in out_a[v]] + [F(k, a) for a in in_a[v]]
            if idx:
                h.addRow(rhs, rhs, len(idx), idx, [1.0] * len(out_a[v]) + [-1.0] * len(in_a[v]))
        for a in range(m):
            h.addRow(-INF, 0.0, 2, [F(k, a), X(a)], [1.0, -1.0])
    h.changeColsIntegrality(
        n + m, list(range(n + m)), [highspy.HighsVarType.kInteger] * (n + m)
    )

    t0 = time.time()
    h.run()
    status = status_of(h)
    col = h.getSolution().col_value
    core = [v for v in V if col[vi[v]] > 0.5]
    used = [(u, v) for a, (u, v, _) in enumerate(arcs) if col[X(a)] > 0.5]
    nodes = expand(red, core, used)
    return SolveResult(
        points=sum(g.cost(x) for x in nodes),
        nodes=nodes,
        status=status,
        dual_bound=h.getInfo().mip_dual_bound,
        ignored_terminals=red.ignored_terminals,
        solve_time=time.time() - t0,
    )
