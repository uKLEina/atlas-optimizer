import { expect, it } from "vitest";
import { buildLayout } from "../src/ui/layout";
import { loadRawData } from "./helpers/data";

const data = loadRawData();
const layout = buildLayout(data);

it("座標式ゴールデン(Python独立実装で計算した6ノード。16/40軌道の特殊角度表込み)", () => {
  // 1980/3204 は16スロット軌道(非等間隔)。idx 5 → 120°, idx 11 → 240°
  // 38084/19675 は40スロット軌道(非等間隔)。idx 4 → 40°, idx 15 → 135°
  const expected: Record<string, [number, number]> = {
    "29045": [42.53, -6724.81],
    "55117": [-376.57, -6724.81],
    "1980": [3818.16, -5459.34],
    "3204": [-6330.02, -8276.87],
    "38084": [-1399.44, -918.96],
    "19675": [-1367.73, -192.7],
  };
  for (const [id, [x, y]] of Object.entries(expected)) {
    const p = layout.positions.get(id);
    expect(p, id).toBeDefined();
    expect(p!.x).toBeCloseTo(x, 1);
    expect(p!.y).toBeCloseTo(y, 1);
  }
});

it("全実ノードに座標がある(擬似rootは無い)", () => {
  expect(layout.positions.size).toBe(Object.keys(data.nodes).length - 1);
  expect(layout.positions.has("root")).toBe(false);
});

it("エッジは1050本(1052 − Wormholeペア2本)、重複なし、弧は諸元を持つ", () => {
  // Wormhole 同士の長距離辺(2ペア)は描画しない仕様
  expect(layout.edges.length).toBe(1050);
  const seen = new Set<string>();
  let arcs = 0;
  for (const e of layout.edges) {
    const key = e.u < e.v ? `${e.u}|${e.v}` : `${e.v}|${e.u}`;
    expect(seen.has(key)).toBe(false);
    seen.add(key);
    if (e.kind === "arc") {
      arcs++;
      expect(e.r).toBeGreaterThan(0);
      expect(e.cx).toBeDefined();
      expect(e.a0).toBeDefined();
      expect(e.a1).toBeDefined();
      // 短い方の弧を選んでいる(a0→a1 の時計回り角度が π 以下)
      let d = (e.a1! - e.a0!) % (Math.PI * 2);
      if (d < 0) d += Math.PI * 2;
      expect(d).toBeLessThanOrEqual(Math.PI + 1e-9);
    }
  }
  // 同グループ・同軌道のエッジが過半数(探索実測 ~56%)
  expect(arcs).toBeGreaterThan(500);
  expect(arcs).toBeLessThan(700);
});

it("世界範囲が探索実測と整合", () => {
  const b = layout.bounds;
  expect(b.minX).toBeCloseTo(-6868.03, 0);
  expect(b.maxX).toBeCloseTo(6953.11, 0);
  expect(b.minY).toBeCloseTo(-14408.1, 0);
  expect(b.maxY).toBeCloseTo(604.37, 0);
});

function findEdge(u: string, v: string) {
  const e = layout.edges.find((x) => (x.u === u && x.v === v) || (x.u === v && x.v === u));
  expect(e, `${u}-${v}`).toBeDefined();
  return e!;
}

it("connections に載っている辺は、すべて直線", () => {
  let checked = 0;
  for (const [nid, nd] of Object.entries(data.nodes)) {
    for (const c of nd.connections ?? []) {
      expect(findEdge(nid, c.to).kind, `${nid}-${c.to}`).toBe("line");
      checked++;
    }
  }
  expect(checked).toBe(38); // data.json (3.30.0c) の実測値
});

it("connections に載っている同軌道の辺も、軌道弧にしない", () => {
  // Memory Tear Chance → Traumatic Experience(3ノードとも group 151 の軌道3。orbit 0 = 直線)
  expect(findEdge("30254", "40503").kind).toBe("line");
  expect(findEdge("53022", "40503").kind).toBe("line");
  // connections に載っていない同軌道の辺は、従来どおり軌道弧
  expect(findEdge("30254", "52277").kind).toBe("arc");
});
