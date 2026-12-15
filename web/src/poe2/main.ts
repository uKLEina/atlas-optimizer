/**
 * PoE2 パッシブツリー版のエントリポイント(poe2.html)。
 *
 * Atlas 版と同じ操作感(クリック3状態・自動再計算・✅ Optimal バッジ)で、
 * クラスを選んで本体ツリーの最小ポイント配置を求める。ソルバーは prunedDp
 * (双対上昇で証明付き刈り込み → 木分解 DP)を Web Worker で動かす。
 *
 * 指定・除外はクラスを切り替えても保持する(ノードは全クラス共通)。
 */

import "@fontsource-variable/inter";
import "@fontsource/cinzel/600.css";
import "../style.css";
import type { AtlasGraph } from "../data/graph";
import { classStarts, type Poe2Data } from "../data/poe2";
import { SolverClient } from "../solver/client";
import { AppState } from "../ui/state";
import { Tooltip } from "../ui/tooltip";
import { Viewport } from "../ui/viewport";
import { Poe2Renderer, type SpriteSheet } from "./renderer";
import { buildView, hitTest, plainStat, searchView, type Poe2Node } from "./view";

const SOLVE_DEBOUNCE_MS = 150;
const CLASS_KEY = "poe2opt.class";

function mustGet<T extends HTMLElement = HTMLElement>(id: string): T {
  const el = document.getElementById(id);
  if (!el) throw new Error(`#${id} not found`);
  return el as T;
}

async function loadSheet(base: string, name: string): Promise<SpriteSheet | null> {
  try {
    const meta = (await (await fetch(`${base}${name}.json`)).json()) as {
      frames: SpriteSheet["frames"];
      meta: { scale?: string };
    };
    const img = new Image();
    img.src = `${base}${name}.webp`;
    await img.decode();
    return { img, frames: meta.frames, scale: Number(meta.meta.scale ?? 1) };
  } catch {
    return null; // アイコン無しでも動く(円で描く)
  }
}

async function init(): Promise<void> {
  const loading = mustGet("loading");
  const canvas = mustGet<HTMLCanvasElement>("tree");
  loading.textContent = "Loading tree data…";
  const res = await fetch("poe2/data.json");
  if (!res.ok) throw new Error(`Failed to fetch data.json: HTTP ${res.status}`);
  const data = (await res.json()) as Poe2Data;
  loading.textContent = "Loading icons…";
  const skills = await loadSheet("poe2/assets/", "skills");

  const view = buildView(data);
  const starts = classStarts(data);
  const raw = data.nodes as Record<string, Poe2Node>;

  // AppState は「指定可能か」を adj と root で判定するので、全クラス共通の
  // 指定可能ノード集合を持つ疑似グラフを渡す(実際の求解グラフは worker 側でクラス別に作る)
  const selectable = new Map<string, ReadonlySet<string>>();
  for (const n of view.nodes.values()) if (n.selectable) selectable.set(n.id, new Set());
  const markGraph: AtlasGraph = {
    adj: selectable,
    info: new Map(),
    masteryNotables: new Map(),
    root: "root",
  };
  const state = new AppState(markGraph, {
    notables: new Map(),
    siblings: new Map(),
  });
  const viewport = new Viewport(canvas);
  const renderer = new Poe2Renderer(canvas, view, viewport, state, skills);
  const tooltip = new Tooltip(mustGet("tooltip"));

  let dirty = true;
  const requestDraw = (): void => {
    dirty = true;
  };
  const frame = (): void => {
    if (dirty) {
      dirty = false;
      renderer.draw();
    }
    requestAnimationFrame(frame);
  };

  // --- ソルバー(クラスごとに worker を作り直す) ---
  let solver: SolverClient | null = null;
  const solveNow = (): void => {
    if (!solver) return;
    if (state.terminals().length === 0) {
      solver.cancel();
      state.clearResult();
      return;
    }
    state.setSolving();
    solver.request(state.terminals(), state.excluded());
  };
  let debounce: number | undefined;
  state.onMarksChange(() => {
    window.clearTimeout(debounce);
    if (state.terminals().length === 0) {
      solver?.cancel();
      state.clearResult();
      return;
    }
    state.setSolving();
    debounce = window.setTimeout(solveNow, SOLVE_DEBOUNCE_MS);
  });

  const classSel = mustGet<HTMLSelectElement>("class");
  for (const name of starts.keys()) {
    const opt = document.createElement("option");
    opt.value = name;
    opt.textContent = name;
    classSel.append(opt);
  }
  const setClass = (name: string): void => {
    solver?.dispose();
    renderer.startId = starts.get(name)!;
    localStorage.setItem(CLASS_KEY, name);
    solver = new SolverClient(
      data,
      (r) => state.setResult(r),
      (m) => state.setError(m),
      undefined,
      {
        createWorker: () =>
          new Worker(new URL("./worker.ts", import.meta.url), {
            type: "module",
          }),
        initMessage: { type: "init", data, className: name },
      },
    );
    solveNow();
    requestDraw();
  };
  classSel.addEventListener("change", () => setClass(classSel.value));
  const saved = localStorage.getItem(CLASS_KEY);
  classSel.value = saved && starts.has(saved) ? saved : "Witch";

  // --- パネル ---
  const pointsEl = mustGet("points-used");
  const statusEl = mustGet("status");
  const ignoredWrap = mustGet("ignored-wrap");
  const ignoredEl = mustGet("ignored");
  const update = (): void => {
    const r = state.result;
    pointsEl.textContent = String(r?.points ?? 0);
    let text: string;
    let cls: string;
    if (state.solving) [text, cls] = ["Solving…", "solving"];
    else if (state.solveError) [text, cls] = [`Error: ${state.solveError}`, "error"];
    else if (!r) [text, cls] = ["Click nodes to select targets", "idle"];
    else if (r.status === "optimal") [text, cls] = ["✅ Optimal", "optimal"];
    else [text, cls] = ["Infeasible (likely a bug)", "error"];
    statusEl.textContent = text;
    statusEl.className = `status ${cls}`;
    const ignored = r?.ignoredTerminals ?? [];
    ignoredWrap.hidden = ignored.length === 0;
    ignoredEl.replaceChildren(
      ...ignored.map((id) => {
        const li = document.createElement("li");
        li.textContent = raw[id]?.name || id;
        li.title = "Click to jump to this node";
        li.addEventListener("click", () => {
          const n = view.nodes.get(id);
          if (n) viewport.centerOn(n.x, n.y);
          requestDraw();
        });
        return li;
      }),
    );
  };
  state.subscribe(() => {
    update();
    requestDraw();
  });

  const search = mustGet<HTMLInputElement>("search");
  const searchClear = mustGet("search-clear");
  const applySearch = (): void => {
    state.setSearch(searchView(data, view, search.value));
    searchClear.hidden = search.value.length === 0;
  };
  search.addEventListener("input", applySearch);
  searchClear.addEventListener("click", () => {
    search.value = "";
    applySearch();
    search.focus();
  });
  mustGet("reset").addEventListener("click", () => state.reset());

  // --- 操作: ドラッグで移動・ホイールでズーム・クリックで3状態 ---
  let drag: { x: number; y: number; moved: boolean } | null = null;
  canvas.addEventListener("pointerdown", (ev) => {
    drag = { x: ev.clientX, y: ev.clientY, moved: false };
    canvas.setPointerCapture(ev.pointerId);
  });
  canvas.addEventListener("pointermove", (ev) => {
    if (drag) {
      const dx = ev.clientX - drag.x;
      const dy = ev.clientY - drag.y;
      if (drag.moved || Math.hypot(dx, dy) > 4) {
        drag.moved = true;
        viewport.pan(dx, dy);
        drag.x = ev.clientX;
        drag.y = ev.clientY;
        tooltip.hide();
        requestDraw();
        return;
      }
    }
    const rect = canvas.getBoundingClientRect();
    const [wx, wy] = viewport.toWorld(ev.clientX - rect.left, ev.clientY - rect.top);
    const id = hitTest(view, wx, wy);
    state.setHover(id);
    const nd = id ? raw[id] : undefined;
    if (nd && view.nodes.get(id!)!.kind !== "start") {
      tooltip.show(
        { ...nd, stats: (nd.stats ?? []).map(plainStat), reminderText: [] },
        ev.clientX,
        ev.clientY,
      );
    } else tooltip.hide();
  });
  canvas.addEventListener("pointerup", (ev) => {
    const wasDrag = drag?.moved ?? false;
    drag = null;
    if (wasDrag) return;
    const rect = canvas.getBoundingClientRect();
    const [wx, wy] = viewport.toWorld(ev.clientX - rect.left, ev.clientY - rect.top);
    const id = hitTest(view, wx, wy);
    if (id) state.cycle(id);
  });
  canvas.addEventListener("pointerleave", () => {
    state.setHover(null);
    tooltip.hide();
  });
  canvas.addEventListener(
    "wheel",
    (ev) => {
      ev.preventDefault();
      const rect = canvas.getBoundingClientRect();
      viewport.zoomAt(ev.clientX - rect.left, ev.clientY - rect.top, Math.exp(-ev.deltaY * 0.0015));
      requestDraw();
    },
    { passive: false },
  );

  const resize = (): void => {
    renderer.resize();
    requestDraw();
  };
  window.addEventListener("resize", resize);
  renderer.resize();
  viewport.fit(view.bounds, 600);
  setClass(classSel.value);
  update();
  loading.remove();
  requestAnimationFrame(frame);

  (window as unknown as Record<string, unknown>)["__poe2"] = {
    state,
    viewport,
    view,
    requestDraw,
  };
}

void init().catch((err: unknown) => {
  const loading = document.getElementById("loading");
  if (loading) loading.textContent = `Initialization failed: ${String(err)}`;
  console.error(err);
});
