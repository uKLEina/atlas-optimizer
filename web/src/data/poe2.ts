/**
 * PoE2 パッシブツリーのグラフ構築(pyref/atlasopt/poe2.py の移植)。
 *
 * - 擬似ノード "root" の out がクラス別スタート(6個、2クラスずつ共有)。
 *   選んだクラスのスタートを root(コスト0)とし、他クラスのスタートは外す
 * - アセンダンシー(ascendancyId)・Oracle 専用領域(unlockConstraint)・
 *   Mastery(取得不可)・自己ループ辺を外す
 * - root から届かない部分は落とす
 */

import { reachableFrom, type AtlasData, type AtlasGraph, type AtlasNode } from "./graph";

const PSEUDO_ROOT = "root";

export interface Poe2Class {
  name: string;
  ascendancies?: { id: string; name: string }[];
  [key: string]: unknown;
}

export interface Poe2Data extends AtlasData {
  classes: Poe2Class[];
}

interface Poe2Node extends AtlasNode {
  classStartIndex?: number[];
  ascendancyId?: string;
  unlockConstraint?: unknown;
}

/** クラス名(基本クラス)→ スタートノードid */
export function classStarts(data: Poe2Data): Map<string, string> {
  const names = data.classes.map((c) => c.name);
  const out = new Map<string, string>();
  for (const sid of data.nodes[PSEUDO_ROOT]?.out ?? []) {
    for (const ci of (data.nodes[sid] as Poe2Node).classStartIndex ?? []) {
      out.set(names[ci]!, sid);
    }
  }
  return out;
}

export function buildPoe2Graph(data: Poe2Data, className: string): AtlasGraph {
  const nodes = data.nodes as Record<string, Poe2Node>;
  const starts = classStarts(data);
  const root = starts.get(className);
  if (root === undefined) {
    throw new Error(
      `unknown class '${className}' (known: ${[...starts.keys()].sort().join(", ")})`,
    );
  }
  const otherStarts = new Set([...starts.values()].filter((s) => s !== root));

  const isGraphNode = (nid: string): boolean => {
    const nd = nodes[nid];
    return (
      nd !== undefined &&
      nid !== PSEUDO_ROOT &&
      !otherStarts.has(nid) &&
      nd.ascendancyId === undefined &&
      nd.unlockConstraint === undefined &&
      !nd.isMastery
    );
  };

  const adj = new Map<string, Set<string>>();
  for (const nid of Object.keys(nodes)) if (isGraphNode(nid)) adj.set(nid, new Set());
  for (const nid of adj.keys()) {
    const nd = nodes[nid]!;
    for (const other of [...(nd.out ?? []), ...(nd.in ?? [])]) {
      if (other !== nid && adj.has(other)) {
        adj.get(nid)!.add(other);
        adj.get(other)!.add(nid);
      }
    }
  }

  const reach = reachableFrom(adj, root);
  const adjR = new Map<string, Set<string>>();
  const info = new Map<string, AtlasNode>();
  for (const [n, s] of adj) {
    if (!reach.has(n)) continue;
    adjR.set(n, new Set([...s].filter((x) => reach.has(x))));
    info.set(n, nodes[n]!);
  }
  return { adj: adjR, info, masteryNotables: new Map(), root };
}
