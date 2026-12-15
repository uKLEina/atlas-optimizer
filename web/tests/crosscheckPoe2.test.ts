/**
 * PoE2 パッシブツリーでの pyref 照合。
 *
 * pyref/crosscheck_poe2.py が pruned_dp(採用ソルバー、決定的)を解き、ポイント数を
 * 多品種フロー ILP(証明付き)で照合してから焼き込んだ期待値に対して、TS の prunedDp が
 * points / ignored / (重み付きなら ε)/ **ノード集合の完全一致** を満たすことを確認する。
 *
 * 実行: npm run crosscheck
 */

import { readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { fnv1a32 } from "../src/solver/decomposition";
import { solve } from "../src/solver/prunedDp";
import { validate } from "../src/solver/validate";
import { loadPoe2Graph } from "./helpers/data";

interface Case {
  id: number;
  className: string;
  terminals: string[];
  excluded: string[];
  weighted: boolean;
  expected: { points: number; eps: number; ignored: string[]; nodes: string[] };
}

const here = path.dirname(fileURLToPath(import.meta.url));
const file =
  process.env["CROSSCHECK_POE2_CASES"] ?? path.join(here, "fixtures", "crosscheck_poe2.json");
const doc = JSON.parse(readFileSync(file, "utf-8")) as {
  meta: { seed: number; dataNodes: number };
  cases: Case[];
};

const W = [0, 1, 3, 7] as const;
function caseWeights(id: number, nodes: Iterable<string>): Map<string, number> {
  const m = new Map<string, number>();
  for (const n of nodes) m.set(n, W[fnv1a32(`w${id}:${n}`) % 4]!);
  return m;
}

describe(`crosscheck PoE2: ${path.basename(file)}(${doc.cases.length}ケース)`, () => {
  it("fixture のデータが現行の data.json と一致する", () => {
    expect(loadPoe2Graph("Warrior").adj.size).toBe(doc.meta.dataNodes);
  });
  for (const c of doc.cases) {
    it(
      `case ${c.id} ${c.className}(K=${c.terminals.length}, excl=${c.excluded.length}${c.weighted ? ", weighted" : ""})`,
      { timeout: 60_000 },
      () => {
        const g = loadPoe2Graph(c.className);
        const weights = c.weighted ? caseWeights(c.id, g.adj.keys()) : undefined;
        const res = solve(g, c.terminals, {
          excluded: c.excluded,
          nodeWeights: weights,
        });
        expect(res.status).toBe("optimal");
        expect(res.points).toBe(c.expected.points);
        expect([...res.ignoredTerminals]).toEqual(c.expected.ignored);
        expect(validate(g, res, c.terminals, c.excluded)).toEqual([]);
        let eps = 0;
        for (const n of res.nodes) eps += weights?.get(n) ?? 0;
        expect(eps).toBe(c.expected.eps);
        expect([...res.nodes].sort()).toEqual(c.expected.nodes);
      },
    );
  }
});
