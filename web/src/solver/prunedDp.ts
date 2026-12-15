/**
 * 双対上昇刈り込み + 木分解 DP。pyref/atlasopt/pruned_dp.py の移植(仕様原本はあちら)。
 *
 * 予算 B を双対上昇の下界から1ずつ上げ、「コスト B 以下の木に使われうる」核グラフ上で
 * 辞書式 DP を解く。解 c が c ≤ B になった時点で全体の辞書式最適(厳密性の証明は
 * pyref の docstring と DESIGN.md「PoE2 パッシブツリー版」)。
 */

import type { AtlasGraph } from "../data/graph";
import { buildDecomposition } from "./decomposition";
import { solve as dpSolve } from "./dp";
import * as dualAscent from "./dualAscent";
import { build } from "./reduction";
import type { SolveResult } from "./result";

export interface PrunedDpOptions {
  excluded?: Iterable<string>;
  nodeWeights?: ReadonlyMap<string, number>;
  /** 各反復の (budget, 核ノード数, 幅, DP の points|null) を記録する(計測用) */
  stats?: [number, number, number, number | null][];
}

export function solve(
  g: AtlasGraph,
  terminals: Iterable<string>,
  options: PrunedDpOptions = {},
): SolveResult {
  const t0 = performance.now();
  const termList = [...terminals];
  const { excluded = [], nodeWeights, stats } = options;
  const red = build(g, termList, excluded, nodeWeights);
  if (red.terminals.length === 0) {
    const nodes = new Set([g.root, ...(red.merged.get(g.root) ?? [])]);
    return {
      points: nodes.size - 1,
      nodes,
      status: "optimal",
      dualBound: nodes.size - 1,
      ignoredTerminals: red.ignoredTerminals,
      solveTime: (performance.now() - t0) / 1000,
    };
  }

  const da = dualAscent.run(g, red);
  const ignored = new Set(red.ignoredTerminals);
  const wanted = [...new Set(termList)].filter((t) => t !== g.root && !ignored.has(t)).sort();
  let budget = da.lb;
  let cap: number | null = null;
  for (;;) {
    const kern = dualAscent.kernel(g, red, da, budget);
    const sub = new Map<string, Set<string>>();
    for (const v of [...kern].sort()) {
      sub.set(v, new Set([...g.adj.get(v)!].filter((x) => kern.has(x))));
    }
    const subG: AtlasGraph = {
      adj: sub,
      info: new Map(),
      masteryNotables: new Map(),
      root: g.root,
    };
    const td = buildDecomposition(sub, g.root);
    const res = dpSolve(subG, wanted, { nodeWeights, td });
    stats?.push([budget, kern.size, td.width, res.status === "optimal" ? res.points : null]);
    const feasible = res.status === "optimal" && res.ignoredTerminals.length === 0;
    if (feasible) {
      if (res.points <= budget) {
        return {
          points: res.points,
          nodes: res.nodes,
          status: "optimal",
          dualBound: res.points,
          ignoredTerminals: red.ignoredTerminals,
          solveTime: (performance.now() - t0) / 1000,
        };
      }
      cap = cap === null ? res.points : Math.min(cap, res.points);
    }
    budget += 1;
    if (cap !== null && budget > cap) budget = cap;
  }
}
