import { describe, expect, it } from "vitest";
import { buildDecomposition } from "../src/solver/decomposition";
import { solve as dpSolve } from "../src/solver/dp";
import { solve } from "../src/solver/prunedDp";
import { validate } from "../src/solver/validate";
import { loadGraph, loadPoe2Graph } from "./helpers/data";
import { mulberry32, randInt, sample } from "./helpers/prng";

describe("prunedDp", () => {
  it("Atlas: 全体 DP と (points, ε) が一致する", { timeout: 120_000 }, () => {
    const g = loadGraph();
    const td = buildDecomposition(g.adj, g.root);
    const rnd = mulberry32(7);
    const nodes = [...g.adj.keys()].filter((n) => n !== g.root).sort();
    for (let i = 0; i < 6; i++) {
      const terms = sample(rnd, nodes, randInt(rnd, 1, 30));
      const w = new Map(nodes.map((n) => [n, Math.floor(rnd() * 4)] as const));
      const a = dpSolve(g, terms, { nodeWeights: w, td });
      const b = solve(g, terms, { nodeWeights: w });
      const eps = (s: ReadonlySet<string>) => [...s].reduce((x, n) => x + (w.get(n) ?? 0), 0);
      expect(validate(g, b, terms, [])).toEqual([]);
      expect([b.points, eps(b.nodes)]).toEqual([a.points, eps(a.nodes)]);
    }
  });

  it("PoE2: 空指定・除外で無視・単一指定", () => {
    const g = loadPoe2Graph("Witch");
    expect(solve(g, []).points).toBe(0);
    const t = [...g.adj.get(g.root)!][0]!;
    expect(solve(g, [t]).points).toBe(1);
    const r = solve(g, [t], { excluded: [t] });
    expect(r.ignoredTerminals).toEqual([t]);
  });
});
