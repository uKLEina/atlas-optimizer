#!/usr/bin/env python
"""PoE2 パッシブツリーでの乱数照合 — pruned_dp を独立オラクルで検証する。

PoE2 の本体ツリー(約4,300ノード・treewidth 12〜13)は全体 DP も ilp_reduced も
現実的な時間で解けないため、オラクルは多品種フロー ILP(ilp_mcf、LP 緩和が強く
証明まで届く)を使う。各ケース:

- クラス・terminal(Notable/Keystone/任意ノード)・除外をランダムに選ぶ
- pruned_dp の解を validate し、ilp_mcf(証明付き)とポイント数・無視リストを照合
- 不変量: terminal 順序の入れ替え、解に含まれるノードの追加でポイント不変
- タイブレーク重み付きでもポイント不変

使い方:  python fuzz_poe2.py --cases 60 --seed 0 --jobs 4
"""

from __future__ import annotations

import argparse
import os
import random
import sys
import time
from collections import deque
from concurrent.futures import ProcessPoolExecutor, as_completed

from atlasopt import ilp_mcf, poe2, pruned_dp
from atlasopt.validate import validate

CLASSES = ("Warrior", "Witch", "Ranger", "Mercenary", "Monk", "Druid")
_graphs: dict = {}
_args = None


def _init_worker(args) -> None:
    global _args
    _args = args


def _graph(cls):
    if cls not in _graphs:
        g = poe2.load(cls, _args.data)
        dist = {g.root: 0}
        q = deque([g.root])
        while q:
            x = q.popleft()
            for y in g.adj[x]:
                if y not in dist:
                    dist[y] = dist[x] + 1
                    q.append(y)
        _graphs[cls] = (g, dist)
    return _graphs[cls]


def run_case(index: int, seed: int) -> tuple[int, str, list[str]]:
    rng = random.Random(f"poe2:{seed}:{index}")
    cls = rng.choice(CLASSES)
    errs: list[str] = []
    try:
        g, dist = _graph(cls)
        radius = rng.choice([20, 35, 50, 80, 10_000])
        kind = rng.random()
        pool = sorted(
            n
            for n, d in dist.items()
            if n != g.root
            and d <= radius
            and (kind < 0.3 or g.info[n].get("isNotable") or g.info[n].get("isKeystone"))
        )
        terms = rng.sample(pool, min(len(pool), rng.randint(1, _args.max_terminals)))
        excluded = []
        if rng.random() < 0.4:
            excluded = rng.sample(sorted(set(g.adj) - {g.root}), rng.randint(1, 40))

        res = pruned_dp.solve(g, terms, excluded)
        errs += [f"pruned_dp invalid: {p}" for p in validate(g, res, terms, excluded)]
        ref = ilp_mcf.solve(g, terms, excluded, time_limit=_args.oracle_limit)
        if ref.status != "optimal":
            errs.append(f"oracle not optimal ({ref.status}); skipped compare")
        else:
            errs += [f"oracle invalid: {p}" for p in validate(g, ref, terms, excluded)]
            if ref.points != res.points:
                errs.append(f"pruned_dp={res.points} oracle={ref.points}")
            if tuple(ref.ignored_terminals) != tuple(res.ignored_terminals):
                errs.append(f"ignored {res.ignored_terminals} vs oracle {ref.ignored_terminals}")

        shuffled = terms[:]
        rng.shuffle(shuffled)
        if pruned_dp.solve(g, shuffled, excluded).points != res.points:
            errs.append("order dependence")
        if len(res.nodes) > 1:
            extra = rng.choice(sorted(res.nodes - {g.root}))
            r3 = pruned_dp.solve(g, [*terms, extra], excluded)
            if r3.points != res.points:
                errs.append(f"adding selected node {extra} changed points {res.points}->{r3.points}")
        weights = {n: rng.choice([0, 1, 3, 7]) for n in g.adj}
        rw = pruned_dp.solve(g, terms, excluded, node_weights=weights)
        errs += [f"weighted invalid: {p}" for p in validate(g, rw, terms, excluded)]
        if rw.points != res.points:
            errs.append(f"weighted changed points {res.points}->{rw.points}")
    except Exception as e:
        errs.append(f"exception: {type(e).__name__}: {e}")
    return index, cls, errs


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--cases", type=int, default=60)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--data", default=None)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) - 1))
    ap.add_argument("--max-terminals", type=int, default=20)
    ap.add_argument("--oracle-limit", type=float, default=300.0)
    args = ap.parse_args()

    t0 = time.time()
    failures = 0
    with ProcessPoolExecutor(args.jobs, initializer=_init_worker, initargs=(args,)) as ex:
        futs = [ex.submit(run_case, i, args.seed) for i in range(args.cases)]
        for f in as_completed(futs):
            i, cls, errs = f.result()
            if errs:
                failures += 1
                print(f"case {i} ({cls}): FAIL")
                for e in errs:
                    print(f"    {e}")
    print(f"{args.cases - failures}/{args.cases} OK  ({time.time() - t0:.0f}s)")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
