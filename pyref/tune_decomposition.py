#!/usr/bin/env python
"""木分解の DECOMPOSITION_SEED を選ぶ(リーグ更新時に実行する)。

消去順のタイの崩し方(seed)で、分解の幅と DP の実行時間が大きく変わる。
同じ幅でも DP 時間は10倍以上ばらつき、bag サイズからの見積もりは実測と合わないため、
DP を実際に走らせて選ぶ:

1. seed 0..N-1 で分解を作り、幅が最小のものだけを候補に残す
2. 候補ごとに固定のベンチケースで DP を並列に計測する(粗い選別)
3. 上位5件を1プロセスで計測し直し、合計時間が最短の seed を推奨する

結果を pyref/atlasopt/decomposition.py と web/src/solver/decomposition.ts の
DECOMPOSITION_SEED に書き、crosscheck fixture を再生成する(手順は README)。

使い方:  python tune_decomposition.py [--seeds 200] [--jobs 8]
"""

from __future__ import annotations

import argparse
import os
import random
import time
from concurrent.futures import ProcessPoolExecutor

from atlasopt import dp, load
from atlasopt.decomposition import DECOMPOSITION_SEED, build_decomposition, verify

_g = None


def _graph():
    global _g
    if _g is None:
        _g = load()
    return _g


def bench_cases(g) -> list[list[str]]:
    """固定のベンチケース。terminal が少ないほど DP は遅いため、少なめの指定を中心にする。"""
    notables = sorted(n for n, d in g.info.items() if d.get("isNotable"))
    nodes = sorted(set(g.adj) - {g.root})
    rng = random.Random(42)
    cases = [rng.sample(notables, 10), rng.sample(notables, 30)]
    cases.append(random.Random(7).sample(nodes, 5))
    return cases


def _width(seed: int) -> tuple[int, int]:
    g = _graph()
    return seed, build_decomposition(g.adj, g.root, seed=seed).width


def _time(seed: int) -> tuple[int, float]:
    g = _graph()
    td = build_decomposition(g.adj, g.root, seed=seed)
    total = 0.0
    for terms in bench_cases(g):
        t0 = time.perf_counter()
        dp.solve(g, terms, td=td)
        total += time.perf_counter() - t0
    return seed, total


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--seeds", type=int, default=200)
    ap.add_argument("--jobs", type=int, default=max(1, (os.cpu_count() or 2) // 2))
    args = ap.parse_args()

    with ProcessPoolExecutor(args.jobs) as ex:
        widths = dict(ex.map(_width, range(args.seeds)))
        best_w = min(widths.values())
        cands = sorted(s for s, w in widths.items() if w == best_w)
        print(f"{args.seeds} seeds: 最小幅 {best_w} の候補 {len(cands)} 個")
        rough = sorted(ex.map(_time, cands), key=lambda r: (r[1], r[0]))

    print("並列計測(粗い選別)の上位:")
    for s, t in rough[:10]:
        print(f"  seed {s:4d}  {t:6.2f}s")

    g = _graph()
    top = [s for s, _ in rough[:5]]
    if DECOMPOSITION_SEED not in top:
        top.append(DECOMPOSITION_SEED)
    print("1プロセスで再計測:")
    final = []
    for s in top:
        td = build_decomposition(g.adj, g.root, seed=s)
        assert verify(g.adj, td, g.root) == []
        _, t = _time(s)
        mark = "  (現在の DECOMPOSITION_SEED)" if s == DECOMPOSITION_SEED else ""
        print(f"  seed {s:4d}  width {td.width}  {t:6.2f}s{mark}")
        final.append((t, s, td.width))
    t, s, w = min(f for f in final if f[2] == best_w)
    print(f"推奨: DECOMPOSITION_SEED = {s}(width {w}、ベンチ合計 {t:.2f}s)")


if __name__ == "__main__":
    main()
