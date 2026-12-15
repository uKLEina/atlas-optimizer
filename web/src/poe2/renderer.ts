/**
 * PoE2 ツリーの canvas 描画。辺 → ノード(アイコン + 状態リング)の順に描く。
 *
 * 色の意味(Atlas 版と揃える):
 *   指定 = 緑 / 除外 = 赤 / 解に含まれる経由ノード = 金 / 検索ヒット = 水色
 * 縮小時(scale が小さい)はアイコンを省いて円だけ描く(4,000ノード超を軽く保つ)。
 */

import type { AppState } from "../ui/state";
import type { Viewport } from "../ui/viewport";
import type { Poe2View, ViewNode } from "./view";

export interface SpriteSheet {
  img: HTMLImageElement;
  frames: Record<string, { frame: { x: number; y: number; w: number; h: number } }>;
  scale: number; // シート画像のピクセル / 原寸ピクセル
}

const COLORS = {
  bg: "#0b0d12",
  edge: "#343a46",
  edgeOn: "#d9b25f",
  node: "#5b6372",
  nodeOn: "#d9b25f",
  terminal: "#4ade80",
  excluded: "#ef4444",
  search: "#38bdf8",
  hover: "#ffffff",
  startOther: "#2a2f39",
  startMine: "#8b6f3a",
};

const ICON_KEY: Record<string, string> = {
  normal: "normalActive",
  notable: "notableActive",
  keystone: "keystoneActive",
  jewel: "normalActive",
  start: "normalActive",
};

export class Poe2Renderer {
  private readonly ctx: CanvasRenderingContext2D;
  /** 現在のクラスのスタートノード */
  startId = "";

  constructor(
    private readonly canvas: HTMLCanvasElement,
    private readonly view: Poe2View,
    private readonly viewport: Viewport,
    private readonly state: AppState,
    private readonly skills: SpriteSheet | null,
  ) {
    this.ctx = canvas.getContext("2d")!;
  }

  resize(): void {
    const dpr = window.devicePixelRatio || 1;
    this.canvas.width = Math.round(this.canvas.clientWidth * dpr);
    this.canvas.height = Math.round(this.canvas.clientHeight * dpr);
  }

  draw(): void {
    const { ctx, viewport: vp, state, view } = this;
    const dpr = window.devicePixelRatio || 1;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = COLORS.bg;
    ctx.fillRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.setTransform(dpr * vp.scale, 0, 0, dpr * vp.scale, dpr * vp.offsetX, dpr * vp.offsetY);

    const sel = state.result?.nodes ?? new Set<string>();
    const vis = vp.visibleWorldRect(300);
    const inView = (n: ViewNode): boolean =>
      n.x >= vis.minX && n.x <= vis.maxX && n.y >= vis.minY && n.y <= vis.maxY;
    const px = 1 / vp.scale; // 1 スクリーン px のワールド長

    // 辺: 未選択 → 選択の順(選択を上に)
    for (const pass of [false, true]) {
      ctx.strokeStyle = pass ? COLORS.edgeOn : COLORS.edge;
      ctx.lineWidth = Math.max(pass ? 14 : 8, (pass ? 3 : 1.5) * px);
      ctx.beginPath();
      for (const e of view.edges) {
        const on = sel.has(e.u) && sel.has(e.v);
        if (on !== pass) continue;
        const a = view.nodes.get(e.u)!;
        const b = view.nodes.get(e.v)!;
        if (!inView(a) && !inView(b)) continue;
        if (e.arc) {
          ctx.moveTo(a.x, a.y);
          ctx.arc(e.arc.cx, e.arc.cy, e.arc.r, e.arc.a0, e.arc.a1, e.arc.ccw);
        } else {
          ctx.moveTo(a.x, a.y);
          ctx.lineTo(b.x, b.y);
        }
      }
      ctx.stroke();
    }

    const detailed = vp.scale >= 0.09 && this.skills !== null;
    for (const n of view.nodes.values()) {
      if (!inView(n)) continue;
      const on = sel.has(n.id);
      const mark = state.markOf(n.id);

      if (n.kind === "start") {
        ctx.fillStyle = n.id === this.startId ? COLORS.startMine : COLORS.startOther;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r, 0, Math.PI * 2);
        ctx.fill();
        continue;
      }

      const drewIcon = detailed && this.drawIcon(n, on || mark === "terminal");
      if (!drewIcon) {
        ctx.fillStyle = on ? COLORS.nodeOn : COLORS.node;
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r * 0.7, 0, Math.PI * 2);
        ctx.fill();
      }

      let ring: string | null = null;
      if (mark === "terminal") ring = COLORS.terminal;
      else if (mark === "excluded") ring = COLORS.excluded;
      else if (on) ring = COLORS.nodeOn;
      if (state.search.has(n.id) && !ring) ring = COLORS.search;
      if (ring) {
        ctx.strokeStyle = ring;
        ctx.lineWidth = Math.max(10, 2.5 * px);
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + 6, 0, Math.PI * 2);
        ctx.stroke();
      }
      if (mark === "excluded") {
        const k = n.r * 0.6;
        ctx.strokeStyle = COLORS.excluded;
        ctx.beginPath();
        ctx.moveTo(n.x - k, n.y - k);
        ctx.lineTo(n.x + k, n.y + k);
        ctx.moveTo(n.x + k, n.y - k);
        ctx.lineTo(n.x - k, n.y + k);
        ctx.stroke();
      }
      if (state.hover === n.id) {
        ctx.strokeStyle = COLORS.hover;
        ctx.lineWidth = Math.max(6, 1.5 * px);
        ctx.beginPath();
        ctx.arc(n.x, n.y, n.r + 18, 0, Math.PI * 2);
        ctx.stroke();
      }
    }
  }

  /** スプライトのアイコンを円形に切り抜いて描く。見つからなければ false */
  private drawIcon(n: ViewNode, active: boolean): boolean {
    const sheet = this.skills!;
    const f = sheet.frames[`${ICON_KEY[n.kind]}:${n.icon}`]?.frame;
    if (!f) return false;
    const { ctx } = this;
    const size = n.r * 2 * (n.kind === "normal" ? 0.95 : 0.85);
    ctx.save();
    ctx.globalAlpha = active ? 1 : 0.55;
    ctx.beginPath();
    ctx.arc(n.x, n.y, size / 2, 0, Math.PI * 2);
    ctx.clip();
    ctx.drawImage(sheet.img, f.x, f.y, f.w, f.h, n.x - size / 2, n.y - size / 2, size, size);
    ctx.restore();
    return true;
  }
}
