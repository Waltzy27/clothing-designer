import { layoutPieces } from '../engine/exporters';
import type { GenerationResult, PatternPiece, Point2D } from '../engine/types';
import { svg } from './dom';

const pts = (r: readonly Point2D[], ox: number, oy: number): string => r.map(([x, y]) => `${(x + ox).toFixed(3)},${(y + oy).toFixed(3)}`).join(' ');

export interface ViewOptions {
  showSa: boolean;
  showSupport: boolean;
}

/** Read-only 2D pattern sheet: pan with the mouse, zoom with the wheel, click a piece to select it. */
export class PatternView {
  readonly root: SVGSVGElement;
  private scene: SVGGElement;
  private view = { x: 0, y: 0, w: 100, h: 100 };
  private drag: { x: number; y: number; vx: number; vy: number; moved: boolean } | null = null;
  private result: GenerationResult | null = null;
  private opts: ViewOptions = { showSa: true, showSupport: true };
  selected = 0;
  onSelect: (index: number, piece: PatternPiece) => void = () => undefined;

  constructor() {
    this.scene = svg('g') as SVGGElement;
    this.root = svg('svg', { class: 'pattern-svg', preserveAspectRatio: 'xMidYMid meet' }, this.scene) as SVGSVGElement;
    this.root.addEventListener('wheel', (e) => this.onWheel(e), { passive: false });
    this.root.addEventListener('pointerdown', (e) => this.onDown(e));
    this.root.addEventListener('pointermove', (e) => this.onMove(e));
    this.root.addEventListener('pointerup', (e) => this.onUp(e));
  }

  render(result: GenerationResult, opts: ViewOptions, fit = true): void {
    this.result = result;
    this.opts = opts;
    this.scene.replaceChildren();
    const pieces = result.pieces.filter((p: PatternPiece) => opts.showSupport || p.category === 'Main');
    const placed = layoutPieces(pieces, 6, 135) as Array<[PatternPiece, number, number]>;
    if (this.selected >= placed.length) this.selected = 0;
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    placed.forEach(([p, ox, oy], idx) => {
      const g = this.drawPiece(p, ox, oy, idx === this.selected, idx);
      this.scene.append(g);
      for (const [x, y] of p.cutOutline.length > 0 ? p.cutOutline : p.sewOutline) {
        minX = Math.min(minX, x + ox);
        maxX = Math.max(maxX, x + ox);
        minY = Math.min(minY, y + oy);
        maxY = Math.max(maxY, y + oy);
      }
    });
    if (fit && Number.isFinite(minX)) {
      const pad = 4;
      this.view = { x: minX - pad, y: minY - pad, w: maxX - minX + 2 * pad, h: maxY - minY + 2 * pad };
    }
    this.applyView();
  }

  fit(): void {
    if (this.result) this.render(this.result, this.opts, true);
  }

  selectedPiece(): PatternPiece | null {
    if (!this.result) return null;
    const pieces = this.result.pieces.filter((p: PatternPiece) => this.opts.showSupport || p.category === 'Main');
    return pieces[this.selected] ?? null;
  }

  private applyView(): void {
    const v = this.view;
    this.root.setAttribute('viewBox', `${v.x} ${v.y} ${v.w} ${v.h}`);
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
      g.append(poly(p.cutOutline, '#f0f4f8', 1.6, { fill, 'data-hit': 1 }));
      g.append(poly(sew, selected ? '#38bdf8' : '#4cc9f0', selected ? 2.4 : 1.3, { 'stroke-dasharray': selected ? '' : '5 4' }));
    } else {
      g.append(poly(sew, selected ? '#38bdf8' : '#f0f4f8', selected ? 2.4 : 1.6, { fill, 'data-hit': 1 }));
    }
    for (const h of p.computedHoles) g.append(poly(h, '#f43f5e', 1.8, { fill: '#181c22' }));
    if (this.opts.showSa) for (const h of p.computedCutHoles) g.append(poly(h, '#fda4af', 1.1, { 'stroke-dasharray': '4 3' }));
    for (const d of p.darts) g.append(line(d, '#f72585', 1.4));
    for (const l of p.internalLines) g.append(line(l, '#c084fc', 1.2, { 'stroke-dasharray': '2 3' }));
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
  }

  private onDown(e: PointerEvent): void {
    this.drag = { x: e.clientX, y: e.clientY, vx: this.view.x, vy: this.view.y, moved: false };
    this.root.setPointerCapture(e.pointerId);
  }

  private onMove(e: PointerEvent): void {
    if (!this.drag) return;
    const rect = this.root.getBoundingClientRect();
    const dx = e.clientX - this.drag.x;
    const dy = e.clientY - this.drag.y;
    if (Math.abs(dx) + Math.abs(dy) > 3) this.drag.moved = true;
    const scale = Math.max(this.view.w / rect.width, this.view.h / rect.height);
    this.view = { ...this.view, x: this.drag.vx - dx * scale, y: this.drag.vy - dy * scale };
    this.applyView();
  }

  private onUp(e: PointerEvent): void {
    const drag = this.drag;
    this.drag = null;
    if (!drag || drag.moved || !this.result) return;
    const target = (e.target as Element).closest('g[data-index]');
    if (!target) return;
    const idx = Number(target.getAttribute('data-index'));
    this.selected = idx;
    this.render(this.result, this.opts, false);
    const p = this.selectedPiece();
    if (p) this.onSelect(idx, p);
  }
}
