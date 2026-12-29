import { solveCatenaryCurve } from '../engine/drapexd';
import { layoutPieces } from '../engine/exporters';
import { extractControlIndices } from '../engine/geometry';
import type { GenerationResult, PatternPiece, Point2D } from '../engine/types';
import { svg } from './dom';
import { attachPinchZoom } from './viewport';
import { beginNodeDrag, commitPiece, moveFeature, moveNode } from './editing';
import type { NodeDrag } from './editing';

const pts = (r: readonly Point2D[], ox: number, oy: number): string => r.map(([x, y]) => `${(x + ox).toFixed(3)},${(y + oy).toFixed(3)}`).join(' ');
const signed = (v: number): string => (v >= 0 ? '+' : '') + v.toFixed(1);

export interface ViewOptions {
  showSa: boolean;
  showSupport: boolean;
}

type Drag =
  | { kind: 'pan'; x: number; y: number; vx: number; vy: number; moved: boolean; idx: number | null }
  | { kind: 'node'; nd: NodeDrag; ox: number; oy: number }
  | { kind: 'feature'; piece: PatternPiece; feature: { cxCm: number; cyCm: number }; isCutout: boolean; ox: number; oy: number };

/** 2D pattern sheet. Pan and zoom always work; in edit mode you can select pieces and drag nodes, cutouts and hardware. */
export class PatternView {
  readonly root: SVGSVGElement;
  private scene: SVGGElement;
  private view = { x: 0, y: 0, w: 100, h: 100 };
  private drag: Drag | null = null;
  private result: GenerationResult | null = null;
  private opts: ViewOptions = { showSa: true, showSupport: true };
  private placed: Array<[PatternPiece, number, number]> = [];
  private ctrlOverride: number[] | null = null;
  private coarse = typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches;
  selected = 0;
  editMode = true;
  snap = true;
  onSelect: (index: number, piece: PatternPiece) => void = () => undefined;
  onBeforeEdit: () => void = () => undefined;
  onEdited: () => void = () => undefined;
  onInfo: (text: string) => void = () => undefined;

  constructor() {
    this.scene = svg('g') as SVGGElement;
    this.root = svg('svg', { class: 'pattern-svg', preserveAspectRatio: 'xMidYMid meet' }, this.scene) as SVGSVGElement;
    attachPinchZoom(this.root, () => this.view, (v) => {
      this.view = v;
      this.applyView();
      if (this.editMode) this.refresh();
    }, () => this.cancelDrag());
    this.root.addEventListener('wheel', (e) => this.onWheel(e), { passive: false });
    this.root.addEventListener('pointerdown', (e) => this.onDown(e));
    this.root.addEventListener('pointermove', (e) => this.onMove(e));
    this.root.addEventListener('pointerup', () => this.onUp());
    this.root.addEventListener('pointercancel', () => this.cancelDrag());
  }

  render(result: GenerationResult, opts: ViewOptions, fit = true): void {
    this.result = result;
    this.opts = opts;
    this.scene.replaceChildren();
    const pieces = result.pieces.filter((p: PatternPiece) => opts.showSupport || p.category === 'Main');
    this.placed = layoutPieces(pieces, 6, 135) as Array<[PatternPiece, number, number]>;
    if (this.selected >= this.placed.length) this.selected = 0;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    this.placed.forEach(([p, ox, oy], idx) => {
      this.scene.append(this.drawPiece(p, ox, oy, this.editMode && idx === this.selected, idx));
      for (const [x, y] of p.cutOutline.length > 0 ? p.cutOutline : p.sewOutline) {
        minX = Math.min(minX, x + ox);
        maxX = Math.max(maxX, x + ox);
        minY = Math.min(minY, y + oy);
        maxY = Math.max(maxY, y + oy);
      }
    });
    const sel = this.placed[this.selected];
    if (this.editMode && sel) this.scene.append(this.drawHandles(sel[0], sel[1], sel[2]));
    if (fit && Number.isFinite(minX)) {
      const pad = 4;
      this.view = { x: minX - pad, y: minY - pad, w: maxX - minX + 2 * pad, h: maxY - minY + 2 * pad };
    }
    this.applyView();
  }

  refresh(): void {
    if (this.result) this.render(this.result, this.opts, false);
  }

  fit(): void {
    if (this.result) this.render(this.result, this.opts, true);
  }

  setEditMode(on: boolean): void {
    this.editMode = on;
    this.refresh();
  }

  selectedPiece(): PatternPiece | null {
    return this.placed[this.selected]?.[0] ?? null;
  }

  /** Stop whatever the finger or mouse was doing (a second finger arrived, or the pointer was cancelled). */
  private cancelDrag(): void {
    const d = this.drag;
    this.drag = null;
    if (d && (d.kind === 'node' || d.kind === 'feature') && this.result) {
      this.ctrlOverride = null;
      commitPiece(this.result, d.kind === 'node' ? d.nd.piece : d.piece);
      this.refresh();
      this.onEdited();
    }
  }

  private applyView(): void {
    const v = this.view;
    this.root.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
  }

  /** Scene units (cm) per screen pixel. */
  private cmPerPx(): number {
    const r = this.root.getBoundingClientRect();
    return r.width > 0 && r.height > 0 ? Math.max(this.view.w / r.width, this.view.h / r.height) : 0.2;
  }

  private toScene(e: PointerEvent): Point2D | null {
    const m = this.root.getScreenCTM();
    if (!m) return null;
    const p = this.root.createSVGPoint();
    p.x = e.clientX;
    p.y = e.clientY;
    const q = p.matrixTransform(m.inverse());
    return [q.x, q.y];
  }

  private drawPiece(p: PatternPiece, ox: number, oy: number, selected: boolean, index: number): SVGGElement {
    const g = svg('g', { 'data-index': index }) as SVGGElement;
    const sew = p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline;
    const fill = selected ? 'rgba(45,65,92,0.72)' : p.category === 'Main' ? 'rgba(45,58,75,0.59)' : 'rgba(70,52,85,0.55)';
    const common = { 'vector-effect': 'non-scaling-stroke', 'stroke-linejoin': 'round' };
    const poly = (points: readonly Point2D[], stroke: string, width: number, extra: Record<string, string | number> = {}): SVGElement =>
      svg('polygon', { points: pts(points, ox, oy), fill: 'none', stroke, 'stroke-width': width, ...common, ...extra });
    const line = (points: readonly Point2D[], stroke: string, width: number, extra: Record<string, string | number> = {}): SVGElement =>
      svg('polyline', { points: pts(points, ox, oy), fill: 'none', stroke, 'stroke-width': width, ...common, ...extra });

    if (this.opts.showSa && p.cutOutline.length > 0) {
      g.append(poly(p.cutOutline, '#f0f4f8', 1.6, { fill }));
      g.append(poly(sew, selected ? '#38bdf8' : '#4cc9f0', selected ? 2.4 : 1.3, { 'stroke-dasharray': selected ? '' : '5 4' }));
    } else {
      g.append(poly(sew, selected ? '#38bdf8' : '#f0f4f8', selected ? 2.4 : 1.6, { fill }));
    }
    for (const h of p.computedHoles) g.append(poly(h, '#f43f5e', 1.8, { fill: '#181c22' }));
    if (this.opts.showSa) for (const h of p.computedCutHoles) g.append(poly(h, '#fda4af', 1.1, { 'stroke-dasharray': '4 3' }));
    for (const d of p.darts) g.append(line(d, '#f72585', 1.4));
    for (const l of p.internalLines) g.append(line(l, '#c084fc', 1.2, { 'stroke-dasharray': '2 3' }));
    for (const [p0, p1, mv] of p.pleatLines) {
      g.append(line([p0, p1], mv === 'M' ? '#a855f7' : '#22d3ee', mv === 'M' ? 1.4 : 1.3, mv === 'M' ? {} : { 'stroke-dasharray': '4 3' }));
      const t = svg('text', { x: p0[0] + ox - 0.7, y: p0[1] + oy + 0.9, 'font-size': 1.2, 'font-weight': 700, fill: mv === 'M' ? '#c084fc' : '#22d3ee', class: 'piece-label' });
      t.textContent = mv;
      g.append(t);
    }
    for (const cat of p.catenaries) {
      const [curve] = solveCatenaryCurve([cat.x1Cm, cat.y1Cm], [cat.x2Cm, cat.y2Cm], cat.sagCm);
      g.append(line(curve, '#fde047', 2.0, { 'stroke-dasharray': '2 3' }));
    }
    for (const l of p.hwInternalLines) g.append(line(l, '#fbbf24', 2.2));
    for (const [x, y] of p.hwDrillHoles) g.append(svg('circle', { cx: x + ox, cy: y + oy, r: 0.5, fill: '#181c22', stroke: '#fbbf24', 'stroke-width': 1.5, ...common }));
    for (const [x, y] of p.drillHoles) g.append(svg('circle', { cx: x + ox, cy: y + oy, r: 0.4, fill: 'none', stroke: '#f72585', 'stroke-width': 1.4, ...common }));
    for (const [nx, ny, dx, dy] of p.notches) g.append(line([[nx, ny], [nx + dx * 0.9, ny + dy * 0.9]], '#ff9f1c', 1.8));
    if (p.grainline) g.append(line([p.grainline[0], p.grainline[1]], '#80ed99', 1.3));
    if (p.foldLine) g.append(line([p.foldLine[0], p.foldLine[1]], '#ffd166', 1.8, { 'stroke-dasharray': '8 3 2 3' }));

    const xs = sew.map((q) => q[0]);
    const ys = sew.map((q) => q[1]);
    const cx = (Math.min(...xs) + Math.max(...xs)) / 2 + ox;
    const cy = (Math.min(...ys) + Math.max(...ys)) / 2 + oy;
    const label = svg('text', { x: cx, y: cy, 'text-anchor': 'middle', class: 'piece-label', 'font-size': 1.7 });
    label.textContent = `${p.name} — ${p.cutQty}`;
    g.append(label);
    return g;
  }

  /** Blue = outline node (gold if locked to the fold), red square = cutout, amber square = hardware. */
  private drawHandles(p: PatternPiece, ox: number, oy: number): SVGGElement {
    const g = svg('g', { class: 'handles' }) as SVGGElement;
    const k = this.cmPerPx();
    const common = { 'vector-effect': 'non-scaling-stroke' };
    const idx = this.ctrlOverride ?? extractControlIndices(p.sewOutline);
    idx.forEach((vi, pos) => {
      const v = p.sewOutline[vi];
      if (!v) return;
      const locked = p.onFold && Math.abs(v[0]) < 0.05;
      g.append(svg('circle', {
        cx: v[0] + ox, cy: v[1] + oy, r: (this.coarse ? 11 : 5.5) * k, fill: locked ? '#ffd166' : '#38bdf8', stroke: '#0f172a',
        'stroke-width': 1.6, 'data-node': pos, class: 'handle', ...common,
      }));
    });
    const half = (this.coarse ? 12 : 6) * k;
    p.cutouts.forEach((c, i) => g.append(svg('rect', {
      x: c.cxCm + ox - half, y: c.cyCm + oy - half, width: 2 * half, height: 2 * half, fill: '#f43f5e', stroke: '#ffffff',
      'stroke-width': 1.6, 'data-cutout': i, class: 'handle', ...common,
    })));
    p.hardware.forEach((h, i) => g.append(svg('rect', {
      x: h.cxCm + ox - half, y: h.cyCm + oy - half, width: 2 * half, height: 2 * half, fill: '#f59e0b', stroke: '#0f172a',
      'stroke-width': 1.6, 'data-hw': i, class: 'handle', ...common,
    })));
    return g;
  }

  private onWheel(e: WheelEvent): void {
    e.preventDefault();
    const rect = this.root.getBoundingClientRect();
    const k = e.deltaY < 0 ? 1 / 1.15 : 1.15;
    const px = (e.clientX - rect.left) / rect.width;
    const py = (e.clientY - rect.top) / rect.height;
    const v = this.view;
    const nw = v.w * k;
    const nh = v.h * k;
    this.view = { x: v.x + (v.w - nw) * px, y: v.y + (v.h - nh) * py, w: nw, h: nh };
    this.applyView();
    if (this.editMode) this.refresh();
  }

  private onDown(e: PointerEvent): void {
    const piece = this.selectedPiece();
    const sel = this.placed[this.selected];
    const handle = (e.target as Element).closest('[data-node],[data-cutout],[data-hw]');
    if (this.editMode && handle && piece && sel && this.result) {
      const [, ox, oy] = sel;
      this.onBeforeEdit();
      if (handle.hasAttribute('data-node')) {
        const idx = extractControlIndices(piece.sewOutline);
        this.ctrlOverride = idx;
        this.drag = { kind: 'node', nd: beginNodeDrag(piece, idx, Number(handle.getAttribute('data-node'))), ox, oy };
      } else if (handle.hasAttribute('data-cutout')) {
        const feature = piece.cutouts[Number(handle.getAttribute('data-cutout'))];
        if (!feature) return;
        this.drag = { kind: 'feature', piece, feature, isCutout: true, ox, oy };
      } else {
        const feature = piece.hardware[Number(handle.getAttribute('data-hw'))];
        if (!feature) return;
        this.drag = { kind: 'feature', piece, feature, isCutout: false, ox, oy };
      }
      this.root.setPointerCapture(e.pointerId);
      return;
    }
    const hit = (e.target as Element).closest('g[data-index]');
    this.drag = {
      kind: 'pan', x: e.clientX, y: e.clientY, vx: this.view.x, vy: this.view.y, moved: false,
      idx: hit ? Number(hit.getAttribute('data-index')) : null,
    };
    this.root.setPointerCapture(e.pointerId);
  }

  private onMove(e: PointerEvent): void {
    const d = this.drag;
    if (!d) return;
    if (d.kind === 'pan') {
      const rect = this.root.getBoundingClientRect();
      const dx = e.clientX - d.x;
      const dy = e.clientY - d.y;
      if (Math.abs(dx) + Math.abs(dy) > 3) d.moved = true;
      const scale = Math.max(this.view.w / rect.width, this.view.h / rect.height);
      this.view = { ...this.view, x: d.vx - dx * scale, y: d.vy - dy * scale };
      this.applyView();
      return;
    }
    const s = this.toScene(e);
    if (!s) return;
    if (d.kind === 'node') {
      const r = moveNode(d.nd, s[0] - d.ox, s[1] - d.oy, this.snap);
      this.onInfo(`Dragging [${d.nd.piece.name}] → (${r.pt[0].toFixed(1)}, ${r.pt[1].toFixed(1)}) cm | Δ(${signed(r.delta[0])}, ${signed(r.delta[1])}) cm`);
    } else {
      const pt = moveFeature(d.feature, s[0] - d.ox, s[1] - d.oy, this.snap);
      this.onInfo(`Moving ${d.isCutout ? 'Cutout' : 'Hardware'} → (${pt[0].toFixed(1)}, ${pt[1].toFixed(1)}) cm`);
    }
    this.refresh();
  }

  private onUp(): void {
    const d = this.drag;
    this.drag = null;
    if (!d || !this.result) return;
    if (d.kind === 'node' || d.kind === 'feature') {
      const piece = d.kind === 'node' ? d.nd.piece : d.piece;
      this.ctrlOverride = null;
      commitPiece(this.result, piece);
      this.refresh();
      this.onEdited();
      return;
    }
    if (d.moved || !this.editMode || d.idx === null) return;
    this.selected = d.idx;
    this.refresh();
    const p = this.selectedPiece();
    if (p) this.onSelect(this.selected, p);
  }
}
