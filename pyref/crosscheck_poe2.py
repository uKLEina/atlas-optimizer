#!/usr/bin/env python
"""TS版照合用の PoE2 ケース+期待値生成器。

各ケースで pyref の pruned_dp(採用ソルバー、決定的)を解き、ポイント数を多品種フロー
ILP(ilp_mcf、証明付き)と照合してから、points / ignored / ノード集合を焼き込む。
TS 側(`cd web && npm run crosscheck`)は prunedDp が**ノード集合単位で一致**することを検証する。
タイブレーク重み付きケース(weighted、重みは case_weights のハッシュで両側再現)も混ぜ、(points, ε) とノード集合を焼き込む。

使い方:  python crosscheck_poe2.py --cases 60 --seed 0 --out ../web/tests/fixtures/crosscheck_poe2.json
"""

from __future__ import annotations

import argparse
import datetime
import json
import random
import time
from collections import deque

from atlasopt import ilp_mcf, poe2, pruned_dp
from atlasopt.decomposition import fnv1a32
from atlasopt.validate import validate

CLASSES = ("Warrior", "Witch", "Ranger", "Mercenary", "Monk", "Druid")


def case_weights(case_id: int, nodes) -> dict[str, int]:
    """タイブレーク重み。JSON を膨らませないよう TS 側でも同じハッシュで再現する。"""
    return {n: (0, 1, 3, 7)[fnv1a32(f"w{case_id}:{n}") % 4] for n in nodes}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--data", default=None)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    t0 = time.time()
    graphs = {}
    cases = []
    for i in range(args.cases):
        rng = random.Random(f"poe2cc:{args.seed}:{i}")
        cls = CLASSES[i % len(CLASSES)]
        if cls not in graphs:
            g = poe2.load(cls, args.data)
            dist = {g.root: 0}
            q = deque([g.root])
            while q:
                x = q.popleft()
                for y in g.adj[x]:
                    if y not in dist:
                        dist[y] = dist[x] + 1
                        q.append(y)
            graphs[cls] = (g, dist)
        g, dist = graphs[cls]
        radius = rng.choice([20, 35, 50, 80, 10_000])
        pool = sorted(
            n for n, d in dist.items()
            if n != g.root and d <= radius
            and (rng.random() < 0.3 or g.info[n].get("isNotable") or g.info[n].get("isKeystone"))
        )
        terms = rng.sample(pool, min(len(pool), rng.randint(1, 25)))
        excluded = []
        if rng.random() < 0.4:
            excluded = rng.sample(sorted(set(g.adj) - {g.root}), rng.randint(1, 40))
        weights = case_weights(i, g.adj) if i % 3 == 0 else None

        res = pruned_dp.solve(g, terms, excluded, node_weights=weights)
        assert not validate(g, res, terms, excluded), validate(g, res, terms, excluded)
        ref = ilp_mcf.solve(g, terms, excluded)
        assert ref.status == "optimal" and ref.points == res.points, (i, ref.points, res.points)
        assert tuple(ref.ignored_terminals) == tuple(res.ignored_terminals)
        cases.append({
            "id": i,
            "className": cls,
            "terminals": terms,
            "excluded": excluded,
            "weighted": weights is not None,
            "expected": {
                "points": res.points,
                "eps": sum((weights or {}).get(n, 0) for n in res.nodes),
                "ignored": list(res.ignored_terminals),
                "nodes": sorted(res.nodes),
            },
        })
        print(f"[{i + 1}/{args.cases}] {cls} K={len(terms)} points={res.points}", flush=True)

    doc = {
        "meta": {
            "seed": args.seed,
            "emitted": len(cases),
            "dataNodes": len(graphs[CLASSES[0]][0].adj),
            "generatedAt": datetime.date.today().isoformat(),
        },
        "cases": cases,
    }
    with open(args.out, "w") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print(f"{len(cases)} cases in {time.time() - t0:.0f}s -> {args.out}")


if __name__ == "__main__":
    main()
