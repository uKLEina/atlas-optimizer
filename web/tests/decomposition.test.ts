import { readFileSync } from "node:fs";
import { expect, it } from "vitest";
import {
  buildDecomposition,
  DECOMPOSITION_SEED,
  fnv1a32,
  verify,
} from "../src/solver/decomposition";
import { loadGraph } from "./helpers/data";

const g = loadGraph();

it("実グラフの分解が妥当で width ≤ 8", () => {
  // DECOMPOSITION_SEED での実測値(data.json 3.30)。幅が上がったら seed の選び直しを疑う
  const td = buildDecomposition(g.adj, g.root);
  expect(verify(g.adj, td, g.root)).toEqual([]);
  expect(td.width).toBeLessThanOrEqual(8);
  expect(td.bags.length).toBe(g.adj.size);
});

it("fnv1a32 は標準テストベクタに一致(pyref と同じ値)", () => {
  expect(fnv1a32("")).toBe(0x811c9dc5);
  expect(fnv1a32("a")).toBe(0xe40c292c);
  expect(fnv1a32("foobar")).toBe(0xbf9cf968);
});

it("DECOMPOSITION_SEED が pyref と一致", () => {
  const py = readFileSync(
    new URL("../../pyref/atlasopt/decomposition.py", import.meta.url),
    "utf8",
  );
  const m = /^DECOMPOSITION_SEED = (\d+)$/m.exec(py);
  expect(m).not.toBeNull();
  expect(DECOMPOSITION_SEED).toBe(Number(m![1]));
});

it("決定的(2回実行で同一)", () => {
  const td1 = buildDecomposition(g.adj, g.root);
  const td2 = buildDecomposition(g.adj, g.root);
  expect(td1).toEqual(td2);
});

it("パスとサイクルの width 厳密値", () => {
  const path = new Map<string, ReadonlySet<string>>([
    ["a", new Set(["b"])],
    ["b", new Set(["a", "c"])],
    ["c", new Set(["b"])],
  ]);
  const td = buildDecomposition(path, "a");
  expect(verify(path, td, "a")).toEqual([]);
  expect(td.width).toBe(1);
  const cycle = new Map<string, ReadonlySet<string>>([
    ["a", new Set(["b", "c"])],
    ["b", new Set(["a", "c"])],
    ["c", new Set(["a", "b"])],
  ]);
  const td2 = buildDecomposition(cycle, "a");
  expect(verify(cycle, td2, "a")).toEqual([]);
  expect(td2.width).toBe(2);
});
