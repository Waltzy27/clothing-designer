import type { BodyMeasurements, GenerationResult, Point2D } from '../engine/types';
import { buildAssembly } from './assembly';
import type { AssemblyItem } from './assembly';
import { svg } from './dom';
import { WEAVE_OVERRIDE_MAP } from './options';
import { attachPinchZoom } from './viewport';
import { buildDensityTile, darker, FIBER_COLORS, lightness } from './fabricTile';
import type { Tile } from './fabricTile';

export const BACKDROPS = ['Transparency Checkerboard', 'Contrast Backing (Warm Tan)', 'High-Contrast Dark Studio', 'Light Studio'];
const SCALE = 6.2;
const px = (v: number): number => v / SCALE;

const backdropCss = (mode: string): string => {
  if (mode === 'Transparency Checkerboard') {
    return 'background-color:#2c323b;background-image:linear-gradient(45deg,#3a424e 25%,transparent 25%,transparent 75%,#3a424e 75%),linear-gradient(45deg,#3a424e 25%,transparent 25%,transparent 75%,#3a424e 75%);background-size:24px 24px;background-position:0 0,12px 12px;';
  }
  if (mode === 'Contrast Backing (Warm Tan)') return 'background:#b89578;';
  if (mode === 'Light Studio') return 'background:#e9edf2;';
  return 'background:#14181f;';
};

/** Flat-lay of the assembled garment, filled with a procedural fibre texture. */
export class AssembledView {
  readonly root: SVGSVGElement;
  private defs: SVGElement;
  private scene: SVGGElement;
  private view = { x: 0, y: 0, w: 100, h: 100 };
  private drag: { x: number; y: number; vx: number; vy: number } | null = null;

  constructor() {
    this.defs = svg('defs');
    this.scene = svg('g') as SVGGElement;
    this.root = svg('svg', { class: 'pattern-svg', preserveAspectRatio: 'xMidYMid meet' }, this.defs, this.scene) as SVGSVGElement;
    attachPinchZoom(this.root, () => this.view, (v) => {
      this.view = v;
      this.apply();
    }, () => {
      this.drag = null;
    });
    this.root.addEventListener('wheel', (e) => {
      e.preventDefault();
      const r = this.root.getBoundingClientRect();
      const k = e.deltaY < 0 ? 1 / 1.15 : 1.15;
      const fx = (e.clientX - r.left) / r.width;
      const fy = (e.clientY - r.top) / r.height;
      const v = this.view;
      this.view = { x: v.x + v.w * (1 - k) * fx, y: v.y + v.h * (1 - k) * fy, w: v.w * k, h: v.h * k };
      this.apply();
    }, { passive: false });
    this.root.addEventListener('pointerdown', (e) => {
      this.drag = { x: e.clientX, y: e.clientY, vx: this.view.x, vy: this.view.y };
      this.root.setPointerCapture(e.pointerId);
    });
    this.root.addEventListener('pointermove', (e) => {
      if (!this.drag) return;
      const r = this.root.getBoundingClientRect();
      const s = Math.max(this.view.w / r.width, this.view.h / r.height);
      this.view = { ...this.view, x: this.drag.vx - (e.clientX - this.drag.x) * s, y: this.drag.vy - (e.clientY - this.drag.y) * s };
      this.apply();
    });
    this.root.addEventListener('pointerup', () => { this.drag = null; });
  }

  private apply(): void {
    const v = this.view;
    this.root.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
  }

  /** Returns the fibre coverage of the default texture, in percent. */
  render(result: GenerationResult, fiberHex: string, backdrop: string, body: BodyMeasurements | null = null, showCroquis = true): number {
    this.root.setAttribute('style', backdropCss(backdrop));
    this.defs.replaceChildren();
    this.scene.replaceChildren();
    const vp = result.vizParams as Record<string, unknown>;
    const tiles = new Map<string, { id: string; tile: Tile }>();
    const patternFor = (params: Record<string, unknown>, hex: string = fiberHex): { id: string; tile: Tile } => {
      const key = JSON.stringify(params) + hex;
      let hit = tiles.get(key);
      if (!hit) {
        const tile = buildDensityTile(params, hex, SCALE);
        const id = `fiber${tiles.size}`;
        const pat = svg('pattern', { id, patternUnits: 'userSpaceOnUse', width: tile.widthCm, height: tile.heightCm });
        pat.append(svg('image', { href: tile.canvas.toDataURL(), width: tile.widthCm, height: tile.heightCm, preserveAspectRatio: 'none' }));
        this.defs.append(pat);
        hit = { id, tile };
        tiles.set(key, hit);
      }
      return hit;
    };
    const base = patternFor(vp);
    const edge = lightness(fiberHex) > 80 ? darker(fiberHex, 155) : '#94a3b8';
    const tieW = Math.max(1.6, Math.min(5, (typeof vp['tie_strands'] === 'number' ? vp['tie_strands'] : 1) * 1.1));
    const lightBackdrop = backdrop === 'Light Studio';

    const path = (rings: readonly (readonly Point2D[])[]): string =>
      rings.map((r) => 'M' + r.map(([x, y]) => `${x.toFixed(3)} ${y.toFixed(3)}`).join('L') + 'Z').join('');

    const draw = (item: AssemblyItem): SVGElement | null => {
      if (item.kind === 'title') {
        const t = svg('text', { x: item.x, y: item.y + 2, 'text-anchor': 'middle', 'font-size': 2.4, 'font-weight': 700, fill: lightBackdrop ? '#1e293b' : '#f1f5f9', 'font-family': 'Segoe UI, sans-serif' });
        t.textContent = item.text;
        return t;
      }
      if (item.kind === 'shape') {
        const piece = item.piece;
        let params = (piece.vizOverride as Record<string, unknown> | null) ?? vp;
        const weave = piece.weaveOverride ? WEAVE_OVERRIDE_MAP[piece.weaveOverride] : undefined;
        if (weave) params = { ...params, discipline: 'Woven & Knit', weave };
        const pieceHex = piece.colorOverride ? FIBER_COLORS[piece.colorOverride] ?? fiberHex : fiberHex;
        const fill = patternFor(params, pieceHex).id;
        const g = svg('g');
        for (const s of item.shapes) {
          g.append(svg('path', { d: path([s.outer, ...s.holes]), 'fill-rule': 'evenodd', fill: `url(#${fill})`, stroke: edge, 'stroke-width': px(1.8), 'stroke-linejoin': 'round' }));
        }
        return g;
      }
      if (item.kind === 'hardware') {
        const g = svg('g');
        for (const l of item.lines) {
          const d = 'M' + l.map(([x, y]) => `${x.toFixed(3)} ${y.toFixed(3)}`).join('L');
          g.append(svg('path', { d, fill: 'none', stroke: '#eab308', 'stroke-width': px(3.2), 'stroke-linecap': 'round', 'stroke-linejoin': 'round' }));
          g.append(svg('path', { d, fill: 'none', stroke: '#fef08a', 'stroke-width': px(1.2), 'stroke-linecap': 'butt' }));
        }
        for (const [x, y] of item.drills) g.append(svg('circle', { cx: x, cy: y, r: px(3), fill: '#1e293b', stroke: '#eab308', 'stroke-width': px(3.2) }));
        return g;
      }
      if (item.kind === 'croquis') {
        const g = svg('g');
        const skin = { fill: 'rgba(216,184,158,0.45)', stroke: 'rgba(235,205,180,0.67)', 'stroke-width': px(1.4), 'stroke-linejoin': 'round' };
        g.append(svg('path', { d: path([item.body]), ...skin }));
        g.append(svg('ellipse', { cx: item.head.cx, cy: item.head.cy, rx: item.head.rx, ry: item.head.ry, ...skin }));
        const guide = { stroke: 'rgba(245,222,198,0.47)', 'stroke-width': px(0.9), 'stroke-dasharray': `${px(4)} ${px(3)}`, fill: 'none' };
        for (const [a, b] of item.guides) g.append(svg('line', { x1: a[0], y1: a[1], x2: b[0], y2: b[1], ...guide }));
        for (const [x, y] of item.markers) g.append(svg('circle', { cx: x, cy: y, r: 0.7, ...guide }));
        return g;
      }
      if (item.kind === 'catenary') {
        const pearl = item.material.includes('Pearl');
        const color = pearl ? '#f8fafc' : item.material.includes('Chain') ? '#eab308' : '#ede0cc';
        const d = 'M' + item.pts.map(([x, y]) => `${x.toFixed(3)} ${y.toFixed(3)}`).join('L');
        return svg('path', { d, fill: 'none', stroke: color, 'stroke-width': px(2.6), 'stroke-linecap': pearl ? 'butt' : 'round', ...(pearl ? { 'stroke-dasharray': `${px(2.6)} ${px(2.6)}` } : {}) });
      }
      if (item.kind === 'pleat') {
        return svg('line', { x1: item.a[0], y1: item.a[1], x2: item.b[0], y2: item.b[1], stroke: edge, 'stroke-width': px(0.9), 'stroke-dasharray': `${px(4)} ${px(3)}` });
      }
      if (item.kind === 'tie') {
        return svg('line', { x1: item.a[0], y1: item.a[1], x2: item.b[0], y2: item.b[1], stroke: fiberHex, 'stroke-width': px(tieW), 'stroke-linecap': 'round' });
      }
      return svg('line', { x1: item.x, y1: item.y1, x2: item.x, y2: item.y2, stroke: fiberHex, 'stroke-width': Math.max(px(1), (item.cordMm / 10) * 0.9), 'stroke-linecap': 'round' });
    };

    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    const grow = (x: number, y: number): void => {
      minX = Math.min(minX, x);
      maxX = Math.max(maxX, x);
      minY = Math.min(minY, y);
      maxY = Math.max(maxY, y);
    };
    for (const item of buildAssembly(result, body, showCroquis).items) {
      const node = draw(item);
      if (node) this.scene.append(node);
      if (item.kind === 'shape') for (const s of item.shapes) for (const [x, y] of s.outer) grow(x, y);
      else if (item.kind === 'title') grow(item.x, item.y);
      else if (item.kind === 'croquis') for (const [x, y] of item.body) grow(x, y);
      else if (item.kind === 'fringe') grow(item.x, item.y2);
    }
    if (Number.isFinite(minX)) {
      const pad = 8;
      this.view = { x: minX - pad, y: minY - pad, w: maxX - minX + 2 * pad, h: maxY - minY + 2 * pad };
    }
    this.apply();
    return base.tile.coveragePct;
  }
}
