"""双対上昇法(Wong)による下界と、被約費用によるノード刈り込み。

縮約グラフ(reduction.build の結果)を root からの有向アーボレッセンス問題に直し、
有向カット定式化の LP 双対を貪欲に上げる。各アーク (u→v) のコストは
「チェーン内部ノード数 w + v のコスト(隣接 terminal 縮約で潰した成分なら成分のノード数)」。

得られるもの:
- lb: 最適ポイント数の下界(双対実行可能解の目的値)
- 被約費用 rc(≥0)

刈り込み定理(厳密): 双対実行可能性から、任意の実行可能アーボレッセンス T について
    cost(T) ≥ lb + rc(T)
が成り立つ。葉がすべて terminal の木(ポイント最適な木は必ずそう)がアーク a=(u→v) を
含むなら、T は root→u の経路・a・v から子孫の terminal への経路を互いに素に含むので
    cost(T) ≥ lb + dist_rc(root, u) + rc(a) + dist_rc(v, terminals)
右辺が予算 B を超えるアークは「コスト B 以下のどの木にも使われない」。
両向きとも刈られた辺は捨ててよく、コスト B 以下の木はすべて残る。

決定性(TS 逐語移植のため): アークは縮約グラフの辺を (u, v) 昇順に並べて
u→v, v→u の順に作る。terminal の処理順は (|W|, id) のヒープ。
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from .graph import AtlasGraph
from .reduction import ReducedGraph


@dataclass(frozen=True)
class DualAscent:
    lb: int  # 元のポイント数の単位での下界
    arcs: tuple[tuple[str, str], ...]  # (tail, head)
    edge_of: tuple[tuple[str, str], ...]  # アーク → 縮約グラフの辺(u<v の正規形)
    rc: tuple[int, ...]  # 被約費用
    dist_root: dict[str, int]  # rc での root からの距離
    dist_term: dict[str, int]  # rc での terminal までの距離(逆向き)


def _node_cost(g: AtlasGraph, red: ReducedGraph, v: str) -> int:
    comp = red.merged.get(v)
    if comp is None:
        return g.cost(v)
    return sum(g.cost(x) for x in comp)


def _dijkstra(adj: dict[str, list[tuple[str, int]]], sources) -> dict[str, int]:
    dist = {s: 0 for s in sources}
    pq = [(0, s) for s in sorted(dist)]
    heapq.heapify(pq)
    while pq:
        d, x = heapq.heappop(pq)
        if d > dist[x]:
            continue
        for y, c in adj.get(x, ()):
            nd = d + c
            if nd < dist.get(y, nd + 1):
                dist[y] = nd
                heapq.heappush(pq, (nd, y))
    return dist


def run(g: AtlasGraph, red: ReducedGraph) -> DualAscent:
    root = g.root
    S = red.graph
    arcs: list[tuple[str, str]] = []
    edge_of: list[tuple[str, str]] = []
    cost: list[int] = []
    for u, v in sorted(tuple(sorted(e)) for e in S.edges):
        w = S.edges[u, v]["w"]
        for a, b in ((u, v), (v, u)):
            if b == root:
                continue
            arcs.append((a, b))
            edge_of.append((u, v))
            cost.append(w + _node_cost(g, red, b))

    in_arcs: dict[str, list[int]] = {}
    for i, (_, b) in enumerate(arcs):
        in_arcs.setdefault(b, []).append(i)

    rc = list(cost)

    def component(t: str) -> set[str] | None:
        """rc=0 のアークを逆に辿って t に届く集合 W。root に届いたら None(t は充足)。"""
        W = {t}
        stack = [t]
        while stack:
            x = stack.pop()
            for i in in_arcs.get(x, ()):
                if rc[i] == 0:
                    u = arcs[i][0]
                    if u == root:
                        return None
                    if u not in W:
                        W.add(u)
                        stack.append(u)
        return W

    lb = 0
    heap: list[tuple[int, str]] = []
    for t in sorted(red.terminals):
        W = component(t)
        if W is not None:
            heap.append((len(W), t))
    heapq.heapify(heap)
    while heap:
        size, t = heapq.heappop(heap)
        W = component(t)
        if W is None:
            continue
        if len(W) > size:  # 古いキー。最小のものから処理するため入れ直す
            heapq.heappush(heap, (len(W), t))
            continue
        cut = [i for x in W for i in in_arcs.get(x, ()) if arcs[i][0] not in W]
        delta = min(rc[i] for i in cut)
        for i in cut:
            rc[i] -= delta
        lb += delta
        W = component(t)
        if W is not None:
            heapq.heappush(heap, (len(W), t))

    # root 成分に潰した terminal(root 以外)はどのアークにも乗らない定数
    lb += sum(g.cost(x) for x in red.merged.get(root, ()) if x != root)

    fw: dict[str, list[tuple[str, int]]] = {}
    bw: dict[str, list[tuple[str, int]]] = {}
    for i, (a, b) in enumerate(arcs):
        fw.setdefault(a, []).append((b, rc[i]))
        bw.setdefault(b, []).append((a, rc[i]))
    return DualAscent(
        lb=lb,
        arcs=tuple(arcs),
        edge_of=tuple(edge_of),
        rc=tuple(rc),
        dist_root=_dijkstra(fw, [root]),
        dist_term=_dijkstra(bw, red.terminals),
    )


def kernel(g: AtlasGraph, red: ReducedGraph, da: DualAscent, budget: int) -> frozenset[str]:
    """コスト budget 以下の木に使われうる元グラフのノード集合(root・terminal 含む)。"""
    big = budget + 1
    keep_edges: set[tuple[str, str]] = set()
    for i, (a, b) in enumerate(da.arcs):
        bound = da.lb + da.dist_root.get(a, big) + da.rc[i] + da.dist_term.get(b, big)
        if bound <= budget:
            keep_edges.add(da.edge_of[i])
    S = red.graph
    nodes: set[str] = {g.root, *red.terminals}
    for u, v in keep_edges:
        nodes.add(u)
        nodes.add(v)
        nodes.update(S.edges[u, v]["path"])
    out: set[str] = set()
    for x in nodes:
        out.update(red.merged.get(x, (x,)))
    return frozenset(out)
