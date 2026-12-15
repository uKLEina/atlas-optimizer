/**
 * PoE2 パッシブツリーの描画用モデル: 描画ノード・辺(直線/弧)・スプライト・検索。
 *
 * - ノード座標は data.json の x, y をそのまま使う(Atlas と違い orbit 計算は不要)
 * - 辺は in/out の和。`connections[].orbit ≠ 0` の辺は (orbitX, orbitY) を中心とする
 *   短い方の弧、それ以外は直線(データ上 orbit=0 と connections に無い辺)
 * - 本体ツリーだけを描く(アセンダンシー・Mastery・擬似 root は描かない)
 */

import type { AtlasNode } from "../data/graph";
import type { Poe2Data } from "../data/poe2";

export interface Poe2Node extends AtlasNode {
  x?: number;
  y?: number;
  ascendancyId?: string;
  unlockConstraint?: unknown;
  isJewelSocket?: boolean;
  isGenericAttribute?: boolean;
  classStartIndex?: number[];
  connections?: {
    to: string;
    orbit: number;
    orbitX?: number;
    orbitY?: number;
  }[];
}

export type NodeKind = "normal" | "notable" | "keystone" | "jewel" | "start";

export interface ViewNode {
  id: string;
  x: number;
  y: number;
  kind: NodeKind;
  /** ワールド単位の半径(ヒットテスト・リング描画用) */
  r: number;
  icon: string;
  /** 指定・除外できるか(本体ツリーの通常ノード。他クラス始点や Oracle 専用は不可) */
  selectable: boolean;
}

export interface ViewEdge {
  u: string;
  v: string;
  arc?: {
    cx: number;
    cy: number;
    r: number;
    a0: number;
    a1: number;
    ccw: boolean;
  };
}

export interface Poe2View {
  nodes: Map<string, ViewNode>;
  edges: ViewEdge[];
  bounds: { minX: number; minY: number; maxX: number; maxY: number };
}

const RADIUS: Record<NodeKind, number> = {
  normal: 44,
  notable: 66,
  keystone: 92,
  jewel: 66,
  start: 90,
};

/** stat 文字列のマークアップ "[Key|表示]" / "[表示]" を表示テキストにする */
export function plainStat(s: string): string {
  return s.replace(/\[([^\]|]*\|)?([^\]]*)\]/g, "$2");
}

export function buildView(data: Poe2Data): Poe2View {
  const raw = data.nodes as Record<string, Poe2Node>;
  const startIds = new Set(raw["root"]?.out ?? []);
  const nodes = new Map<string, ViewNode>();
  for (const [id, nd] of Object.entries(raw)) {
    if (id === "root" || nd.x === undefined || nd.y === undefined) continue;
    if (nd.ascendancyId !== undefined || nd.isMastery) continue;
    const kind: NodeKind = startIds.has(id)
      ? "start"
      : nd.isKeystone
        ? "keystone"
        : nd.isJewelSocket
          ? "jewel"
          : nd.isNotable
            ? "notable"
            : "normal";
    nodes.set(id, {
      id,
      x: nd.x,
      y: nd.y,
      kind,
      r: RADIUS[kind],
      icon: nd.icon ?? "",
      selectable: kind !== "start" && nd.unlockConstraint === undefined,
    });
  }

  const edges: ViewEdge[] = [];
  const seen = new Set<string>();
  for (const [id, nd] of Object.entries(raw)) {
    if (!nodes.has(id)) continue;
    const conn = new Map((nd.connections ?? []).map((c) => [c.to, c] as const));
    for (const o of [...(nd.out ?? []), ...(nd.in ?? [])]) {
      if (o === id || !nodes.has(o)) continue;
      const key = id < o ? `${id}|${o}` : `${o}|${id}`;
      if (seen.has(key)) continue;
      seen.add(key);
      const c = conn.get(o) ?? (raw[o]?.connections ?? []).find((x) => x.to === id);
      const a = nodes.get(id)!;
      const b = nodes.get(o)!;
      if (c && c.orbit !== 0 && c.orbitX !== undefined && c.orbitY !== undefined) {
        const cx = c.orbitX;
        const cy = c.orbitY;
        const a0 = Math.atan2(a.y - cy, a.x - cx);
        const a1 = Math.atan2(b.y - cy, b.x - cx);
        let d = a1 - a0;
        while (d > Math.PI) d -= 2 * Math.PI;
        while (d < -Math.PI) d += 2 * Math.PI;
        edges.push({
          u: id,
          v: o,
          arc: {
            cx,
            cy,
            r: Math.hypot(a.x - cx, a.y - cy),
            a0,
            a1,
            ccw: d < 0,
          },
        });
      } else {
        edges.push({ u: id, v: o });
      }
    }
  }

  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const n of nodes.values()) {
    minX = Math.min(minX, n.x);
    minY = Math.min(minY, n.y);
    maxX = Math.max(maxX, n.x);
    maxY = Math.max(maxY, n.y);
  }
  return { nodes, edges, bounds: { minX, minY, maxX, maxY } };
}

/** 名前 + stat(マークアップ除去)への部分一致検索 */
export function searchView(data: Poe2Data, view: Poe2View, query: string): Set<string> {
  const q = query.trim().toLowerCase();
  const hits = new Set<string>();
  if (!q) return hits;
  const raw = data.nodes as Record<string, Poe2Node>;
  for (const id of view.nodes.keys()) {
    const nd = raw[id]!;
    const text = [nd.name ?? "", ...(nd.stats ?? []).map(plainStat)].join("\n").toLowerCase();
    if (text.includes(q)) hits.add(id);
  }
  return hits;
}

/** 最も近いノード(半径内)。見つからなければ null */
export function hitTest(view: Poe2View, wx: number, wy: number, slack = 1.2): string | null {
  let best: string | null = null;
  let bestD = Infinity;
  for (const n of view.nodes.values()) {
    const d = Math.hypot(n.x - wx, n.y - wy);
    if (d <= n.r * slack && d < bestD) {
      bestD = d;
      best = n.id;
    }
  }
  return best;
}
