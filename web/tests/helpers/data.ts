/**
 * Node 環境(Vitest)での data.json 読み込み。パス解決順は pyref/atlasopt/graph.py と同じ:
 * vendor/atlastree-export/data.json → リポジトリ直下の data.json
 */

import { existsSync, readFileSync } from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { buildGraph, type AtlasData, type AtlasGraph } from "../../src/data/graph";
import { buildPoe2Graph, type Poe2Data } from "../../src/data/poe2";

const repoRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "../../..");
const candidates = [
  path.join(repoRoot, "vendor", "atlastree-export", "data.json"),
  path.join(repoRoot, "data.json"),
];

export function loadRawData(): AtlasData {
  for (const p of candidates) {
    if (existsSync(p)) return JSON.parse(readFileSync(p, "utf-8")) as AtlasData;
  }
  throw new Error(
    `data.json not found — run \`git submodule update --init\` (searched: ${candidates.join(", ")})`,
  );
}

let cached: AtlasGraph | undefined;

export function loadGraph(): AtlasGraph {
  cached ??= buildGraph(loadRawData());
  return cached;
}

const poe2Path = path.join(repoRoot, "vendor", "poe2-skilltree-export", "data.json");
let poe2Raw: Poe2Data | undefined;

export function loadPoe2RawData(): Poe2Data {
  if (!existsSync(poe2Path)) {
    throw new Error(
      `${poe2Path} not found — run \`git submodule update --init vendor/poe2-skilltree-export\``,
    );
  }
  poe2Raw ??= JSON.parse(readFileSync(poe2Path, "utf-8")) as Poe2Data;
  return poe2Raw;
}

const poe2Graphs = new Map<string, AtlasGraph>();

export function loadPoe2Graph(className: string): AtlasGraph {
  let g = poe2Graphs.get(className);
  if (!g) poe2Graphs.set(className, (g = buildPoe2Graph(loadPoe2RawData(), className)));
  return g;
}
