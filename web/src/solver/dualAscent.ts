/**
 * 双対上昇法(Wong)による下界と、被約費用による証明付きの刈り込み。
 * pyref/atlasopt/dual_ascent.py の移植(あちらが仕様原本。定理と証明は docstring 参照)。
 *
 * 決定性: アークは縮約辺を (u, v) 昇順に並べて u→v, v→u の順に作る。
 * terminal の処理順は (|W|, id) 最小優先。ヒープ内で同じ terminal は高々1エントリなので
 * キーは全順序になり、pyref の heapq と同じ順で処理される。
 */

import type { AtlasGraph } from "../data/graph";
import { cost } from "../data/graph";
import { edgeKey, type ReducedGraph } from "./reduction";

export interface DualAscent {
  readonly lb: number;
  readonly tail: readonly string[];
  readonly head: readonly string[];
  readonly edgeOf: readonly string[]; // アーク → 縮約辺キー
  readonly rc: readonly number[];
  readonly distRoot: ReadonlyMap<string, number>;
  readonly distTerm: ReadonlyMap<string, number>;
}

/** (number, string) の辞書式最小ヒープ */
class MinHeap<T extends readonly [number, string]> {
  private a: T[] = [];
  private static less(x: readonly [number, string], y: readonly [number, string]): boolean {
    return x[0] < y[0] || (x[0] === y[0] && x[1] < y[1]);
  }
  get size(): number {
    return this.a.length;
  }
  push(x: T): void {
    const a = this.a;
    a.push(x);
    let i = a.length - 1;
    while (i > 0) {
      const p = (i - 1) >> 1;
      if (!MinHeap.less(a[i]!, a[p]!)) break;
      [a[i], a[p]] = [a[p]!, a[i]!];
      i = p;
    }
  }
  pop(): T {
    const a = this.a;
    const top = a[0]!;
    const last = a.pop()!;
    if (a.length > 0) {
      a[0] = last;
      let i = 0;
      for (;;) {
        const l = 2 * i + 1;
        const r = l + 1;
        let m = i;
        if (l < a.length && MinHeap.less(a[l]!, a[m]!)) m = l;
        if (r < a.length && MinHeap.less(a[r]!, a[m]!)) m = r;
        if (m === i) break;
        [a[i], a[m]] = [a[m]!, a[i]!];
        i = m;
      }
    }
    return top;
  }
}

function nodeCost(g: AtlasGraph, red: ReducedGraph, v: string): number {
  const comp = red.merged.get(v);
  if (comp === undefined) return cost(g, v);
  let s = 0;
  for (const x of comp) s += cost(g, x);
  return s;
}

function dijkstra(
  adj: ReadonlyMap<string, readonly (readonly [string, number])[]>,
  sources: Iterable<string>,
): Map<string, number> {
  const dist = new Map<string, number>();
  const pq = new MinHeap<[number, string]>();
  for (const s of [...sources].sort()) {
    dist.set(s, 0);
    pq.push([0, s]);
  }
  while (pq.size > 0) {
    const [d, x] = pq.pop();
    if (d > dist.get(x)!) continue;
    for (const [y, c] of adj.get(x) ?? []) {
      const nd = d + c;
      const prev = dist.get(y);
      if (prev === undefined || nd < prev) {
        dist.set(y, nd);
        pq.push([nd, y]);
      }
    }
  }
  return dist;
}

export function run(g: AtlasGraph, red: ReducedGraph): DualAscent {
  const root = g.root;
  const tail: string[] = [];
  const head: string[] = [];
  const edgeOf: string[] = [];
  const arcCost: number[] = [];
  const edges = [...red.edges.values()].sort((x, y) =>
    x.u < y.u ? -1 : x.u > y.u ? 1 : x.v < y.v ? -1 : x.v > y.v ? 1 : 0,
  );
  for (const e of edges) {
    const key = edgeKey(e.u, e.v);
    for (const [a, b] of [
      [e.u, e.v],
      [e.v, e.u],
    ] as const) {
      if (b === root) continue;
      tail.push(a);
      head.push(b);
      edgeOf.push(key);
      arcCost.push(e.w + nodeCost(g, red, b));
    }
  }

  const inArcs = new Map<string, number[]>();
  head.forEach((b, i) => {
    let l = inArcs.get(b);
    if (!l) inArcs.set(b, (l = []));
    l.push(i);
  });

  const rc = [...arcCost];

  /** rc=0 のアークを逆に辿って t に届く集合 W。root に届いたら null */
  const component = (t: string): Set<string> | null => {
    const W = new Set([t]);
    const stack = [t];
    while (stack.length > 0) {
      const x = stack.pop()!;
      for (const i of inArcs.get(x) ?? []) {
        if (rc[i] === 0) {
          const u = tail[i]!;
          if (u === root) return null;
          if (!W.has(u)) {
            W.add(u);
            stack.push(u);
          }
        }
      }
    }
    return W;
  };

  let lb = 0;
  const heap = new MinHeap<[number, string]>();
  for (const t of [...red.terminals].sort()) {
    const W = component(t);
    if (W !== null) heap.push([W.size, t]);
  }
  while (heap.size > 0) {
    const [size, t] = heap.pop();
    let W = component(t);
    if (W === null) continue;
    if (W.size > size) {
      heap.push([W.size, t]);
      continue;
    }
    const cut: number[] = [];
    for (const x of W) for (const i of inArcs.get(x) ?? []) if (!W.has(tail[i]!)) cut.push(i);
    let delta = Infinity;
    for (const i of cut) delta = Math.min(delta, rc[i]!);
    for (const i of cut) rc[i] = rc[i]! - delta;
    lb += delta;
    W = component(t);
    if (W !== null) heap.push([W.size, t]);
  }

  for (const x of red.merged.get(root) ?? []) if (x !== root) lb += cost(g, x);

  const fw = new Map<string, [string, number][]>();
  const bw = new Map<string, [string, number][]>();
  tail.forEach((a, i) => {
    const b = head[i]!;
    if (!fw.has(a)) fw.set(a, []);
    if (!bw.has(b)) bw.set(b, []);
    fw.get(a)!.push([b, rc[i]!]);
    bw.get(b)!.push([a, rc[i]!]);
  });
  return {
    lb,
    tail,
    head,
    edgeOf,
    rc,
    distRoot: dijkstra(fw, [root]),
    distTerm: dijkstra(bw, red.terminals),
  };
}

/** コスト budget 以下の木に使われうる元グラフのノード集合(root・terminal 含む) */
export function kernel(
  g: AtlasGraph,
  red: ReducedGraph,
  da: DualAscent,
  budget: number,
): Set<string> {
  const big = budget + 1;
  const keepEdges = new Set<string>();
  for (let i = 0; i < da.tail.length; i++) {
    const bound =
      da.lb +
      (da.distRoot.get(da.tail[i]!) ?? big) +
      da.rc[i]! +
      (da.distTerm.get(da.head[i]!) ?? big);
    if (bound <= budget) keepEdges.add(da.edgeOf[i]!);
  }
  const nodes = new Set<string>([g.root, ...red.terminals]);
  for (const key of keepEdges) {
    const e = red.edges.get(key)!;
    nodes.add(e.u);
    nodes.add(e.v);
    for (const p of e.path) nodes.add(p);
  }
  const out = new Set<string>();
  for (const x of nodes) for (const y of red.merged.get(x) ?? [x]) out.add(y);
  return out;
}
