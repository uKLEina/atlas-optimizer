/**
 * PoE2 用ソルバー Web Worker。選択クラスのグラフを常駐させ、prunedDp で解く。
 * 応答の形は Atlas の worker と同じ(SolverClient をそのまま使う)。
 */

import type { AtlasGraph } from "../data/graph";
import { buildPoe2Graph, type Poe2Data } from "../data/poe2";
import { solve } from "../solver/prunedDp";
import type { WorkerResponse } from "../solver/worker";

export type Poe2WorkerRequest =
  | { type: "init"; data: Poe2Data; className: string }
  | {
      type: "solve";
      gen: number;
      terminals: string[];
      excluded: string[];
      weights?: Record<string, number>;
    };

let graph: AtlasGraph | null = null;

// WebWorker の lib を tsconfig 全体に足さずに済ませるための最小構造型(Atlas の worker と同じ)
const ctx = self as unknown as {
  postMessage(msg: WorkerResponse): void;
  onmessage: ((ev: MessageEvent<Poe2WorkerRequest>) => void) | null;
};
const post = (msg: WorkerResponse): void => ctx.postMessage(msg);

ctx.onmessage = (ev) => {
  const msg = ev.data;
  if (msg.type === "init") {
    graph = buildPoe2Graph(msg.data, msg.className);
    post({ type: "ready" });
    return;
  }
  if (!graph) {
    post({ type: "error", gen: msg.gen, message: "worker not initialized" });
    return;
  }
  try {
    const weights = msg.weights ? new Map(Object.entries(msg.weights)) : undefined;
    // グラフ外(他クラスのスタート・アセンダンシー等)の指定は到達不能として扱う
    const known = (ids: string[]) => ids.filter((n) => graph!.adj.has(n));
    const terms = known(msg.terminals);
    const unknownTerms = msg.terminals.filter((n) => !graph!.adj.has(n));
    const res = solve(graph, terms, {
      excluded: known(msg.excluded),
      nodeWeights: weights,
    });
    const result = {
      ...res,
      ignoredTerminals: [...res.ignoredTerminals, ...unknownTerms].sort(),
    };
    post({ type: "result", gen: msg.gen, result });
  } catch (e) {
    post({
      type: "error",
      gen: msg.gen,
      message: e instanceof Error ? e.message : String(e),
    });
  }
};
