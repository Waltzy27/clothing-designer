import { boolOp, closeRing, largestShape, repairRing, shapeArea } from './clip';
import type { Shape } from './clip';
import { generateHardwareGeometry, makeGrainline, polylineLength } from './geometry';
import { mirrorPieceShapes } from './polygon';
import { pyFmt } from './pyrt';
import type { GenerationResult, PatternPiece, Point2D } from './types';

// The parts of the DrapeXD toolkit that use shapely in Python (boolean cuts, line interpolation, polygon bounds).
// Everything else is generated from the Python source into drapexd.ts.

type Ring = Point2D[];

/** Python: notch_darts_into_perimeter. Carves V-dart triangles out of the outer perimeter. */
export function notchDartsIntoPerimeter(extPts: readonly Point2D[], darts: readonly (readonly Point2D[])[]): Point2D[] {
  if (darts.length === 0 || extPts.length < 3) return extPts.slice();
  const first = largestShape(repairRing(extPts));
  if (!first) return extPts.slice();
  let poly: Shape = first;
  for (const d of darts) {
    if (d.length !== 3) continue;
    const p0 = d[0]!;
    const apex = d[1]!;
    const p2 = d[2]!;
    const vx0 = p0[0] - apex[0];
    const vy0 = p0[1] - apex[1];
    const vx2 = p2[0] - apex[0];
    const vy2 = p2[1] - apex[1];
    const l0 = Math.max(1e-3, Math.hypot(vx0, vy0));
    const l2 = Math.max(1e-3, Math.hypot(vx2, vy2));
    const e0: Point2D = [p0[0] + (vx0 / l0) * 0.45, p0[1] + (vy0 / l0) * 0.45];
    const e2: Point2D = [p2[0] + (vx2 / l2) * 0.45, p2[1] + (vy2 / l2) * 0.45];
    try {
      const tri = largestShape(repairRing([e0, apex, e2]));
      if (!tri) continue;
      const diff = largestShape(boolOp('difference', [poly], [tri]));
      if (diff && diff.outer.length >= 3) poly = diff;
    } catch {
      // keep the previous shape, like the Python version
    }
  }
  return closeRing(poly.outer);
}

/** shapely LineString.interpolate(distance): the point at `dist` along the polyline. */
function interpolateAlong(pts: readonly Point2D[], dist: number): Point2D {
  if (dist <= 0) return pts[0]!;
  let walked = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i]!;
    const b = pts[i + 1]!;
    const seg = Math.hypot(b[0] - a[0], b[1] - a[1]);
    if (seg > 0 && walked + seg >= dist) {
      const t = (dist - walked) / seg;
      return [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t];
    }
    walked += seg;
  }
  return pts[pts.length - 1]!;
}

/** Python: auto_matched_arc_notches. Matched alignment notches along long seams. */
export function autoMatchedArcNotches(p: PatternPiece): Array<readonly [number, number, number, number]> {
  const extra: Array<readonly [number, number, number, number]> = [];
  for (const [, range] of Object.entries(p.seamIndexRanges)) {
    const [i0, i1] = range;
    if (0 <= i0 && i0 < i1 && i1 < p.sewOutline.length) {
      const seg = p.sewOutline.slice(i0, i1 + 1);
      const length = polylineLength(seg);
      if (length < 16) continue;
      const nMarks = Math.max(1, Math.min(3, Math.floor(length / 14)));
      for (let k = 1; k <= nMarks; k++) {
        const frac = k / (nMarks + 1);
        const pt = interpolateAlong(seg, frac * length);
        const ptB = interpolateAlong(seg, Math.min(1, frac + 0.02) * length);
        const tx = ptB[0] - pt[0];
        const ty = ptB[1] - pt[1];
        const tl = Math.max(1e-4, Math.hypot(tx, ty));
        extra.push([pt[0], pt[1], -ty / tl, tx / tl]);
      }
    }
  }
  return extra;
}

const flipPts = (pts: readonly Point2D[]): Point2D[] => pts.map(([x, y]) => [-x, y] as Point2D);

/** Python: unfold_piece_for_3d. A full left+right piece for 3D draping, optionally with V-cut darts. */
export function unfoldPieceFor3d(p: PatternPiece, vCutDarts = false): PatternPiece {
  const base: PatternPiece = structuredClone(p);
  base.notches = [...base.notches, ...autoMatchedArcNotches(base)];

  if (!base.onFold || base.isFullWidth) {
    let ext: Point2D[] = (base.effectiveSewOutline.length > 0 ? base.effectiveSewOutline : base.sewOutline).slice();
    if (vCutDarts && base.darts.length > 0) {
      ext = notchDartsIntoPerimeter(ext, base.darts);
      base.darts = [];
    }
    base.sewOutline = ext;
    base.effectiveSewOutline = ext;
    base.cutOutline = [];
    return base;
  }

  const full = mirrorPieceShapes(base)[0]!;
  let ext: Point2D[] = closeRing(full.outer);
  const holes: Ring[] = full.holes.map((h) => closeRing(h));
  const ys = full.outer.map((q) => q[1]);
  const minY = Math.min(...ys);
  const maxY = Math.max(...ys);

  let darts: Point2D[][] = [...base.darts, ...base.darts.map(flipPts)];
  if (vCutDarts && darts.length > 0) {
    ext = notchDartsIntoPerimeter(ext, darts);
    darts = [];
  }
  const intLines: Point2D[][] = [...base.internalLines, ...base.internalLines.map(flipPts)];
  const pleats = [
    ...base.pleatLines,
    ...base.pleatLines.map(([a, b, mv]) => [[-a[0], a[1]], [-b[0], b[1]], mv] as const),
  ] as typeof base.pleatLines;
  const notches = [
    ...base.notches,
    ...base.notches.filter(([nx]) => Math.abs(nx) > 0.05).map(([nx, ny, dx, dy]) => [-nx, ny, -dx, dy] as const),
  ];
  const drills: Point2D[] = [...base.drillHoles, ...base.drillHoles.filter(([x]) => Math.abs(x) > 0.05).map(([x, y]) => [-x, y] as Point2D)];

  const hwLines: Point2D[][] = [];
  const hwDrills: Point2D[] = [];
  for (const hw of base.hardware) {
    const g = generateHardwareGeometry(hw);
    hwLines.push(...g.lines);
    hwDrills.push(...g.drills);
    if (Math.abs(hw.cxCm) >= 1.2) {
      hwLines.push(...g.lines.map(flipPts));
      hwDrills.push(...g.drills.map(([x, y]) => [-x, y] as Point2D));
    }
  }

  base.onFold = false;
  base.isFullWidth = true;
  base.sewOutline = ext;
  base.effectiveSewOutline = ext;
  base.cutOutline = [];
  base.computedHoles = holes;
  base.computedCutHoles = [];
  base.darts = darts;
  base.internalLines = intLines;
  base.pleatLines = pleats;
  base.hwInternalLines = hwLines;
  base.notches = notches;
  base.drillHoles = drills;
  base.hwDrillHoles = hwDrills;
  base.foldLine = [[0, minY], [0, maxY]];
  base.grainline = makeGrainline(ext, base.grainAngle);
  base.cutQty = base.cutQty.split('on Fold').join('(Unfolded 3D Shell)');
  return base;
}

/** Python: calculate_bolt_nesting. Shelf-packs all pieces into a fabric bolt width and reports yardage. */
export function calculateBoltNesting(result: GenerationResult, boltWidthCm = 152, gapCm = 1.8): string {
  type Item = [string, number, number, number, boolean];
  const items: Item[] = [];
  for (const p of result.pieces) {
    if (p.name.includes('Reference Note')) continue;
    const pts = p.cutOutline.length > 0 ? p.cutOutline : p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline;
    const shapes = repairRing(pts);
    let minX = Infinity;
    let minY = Infinity;
    let maxX = -Infinity;
    let maxY = -Infinity;
    let area = 0;
    for (const s of shapes) {
      area += shapeArea(s);
      for (const [x, y] of s.outer) {
        minX = Math.min(minX, x);
        maxX = Math.max(maxX, x);
        minY = Math.min(minY, y);
        maxY = Math.max(maxY, y);
      }
    }
    if (!Number.isFinite(minX)) continue;
    const w = maxX - minX;
    const h = maxY - minY;
    const qty = p.cutQty.includes('Cut 2') || p.cutQty.includes('2 Cups') ? 2 : p.cutQty.includes('Cut 4') ? 4 : 1;
    for (let q = 0; q < qty; q++) {
      const [pw, ph] = w <= boltWidthCm - 2 ? [w, h] : [h, w];
      items.push([qty > 1 ? `${p.name} #${q + 1}` : p.name, pw, ph, area, p.onFold]);
    }
  }

  items.sort((a, b) => -Number(a[4]) + Number(b[4]) || -a[2] + b[2] || -a[1] + b[1]);
  const shelves: Array<[number, number, string[]]> = [];
  let totalPieceArea = 0;
  for (const [name, w, h, area] of items) {
    totalPieceArea += area;
    let placed = false;
    for (let idx = 0; idx < shelves.length; idx++) {
      const [ux, sh, names] = shelves[idx]!;
      if (ux + w + gapCm <= boltWidthCm && h <= sh * 1.15) {
        shelves[idx] = [ux + w + gapCm, Math.max(sh, h), [...names, name]];
        placed = true;
        break;
      }
    }
    if (!placed) shelves.push([w + gapCm, h, [name]]);
  }

  const totalLenCm = shelves.reduce((acc, s) => acc + s[1] + gapCm, 0) + 10;
  const totalLenM = totalLenCm / 100;
  const totalLenYd = totalLenM * 1.09361;
  const boltArea = Math.max(1, boltWidthCm * totalLenCm);
  const effPct = Math.min(98, (totalPieceArea / boltArea) * 100);
  const wastePct = Math.max(2, 100 - effPct);

  const lines = [
    `=== FABRIC BOLT NESTING & YARDAGE REPORT (${pyFmt(boltWidthCm, '.0f')} cm / ${pyFmt(boltWidthCm / 2.54, '.0f')}" Bolt) ===`,
    `Total Cut Instances Packed: ${items.length} | Grain-Locked Shelves: ${shelves.length}`,
    `REQUIRED FABRIC LENGTH: ${pyFmt(totalLenM, '.2f')} meters (${pyFmt(totalLenYd, '.2f')} yards) [includes 10 cm squaring buffer]`,
    `Marker Efficiency: ${pyFmt(effPct, '.1f')}%  |  Estimated Offcut Waste: ${pyFmt(wastePct, '.1f')}%`,
    '',
    'SHELF CUTTING LAYOUT (Selvedge to Selvedge):',
  ];
  shelves.forEach(([ux, sh, names], i) => {
    lines.push(`  Row ${i + 1} (Height ${pyFmt(sh, '.1f')} cm, Width ${pyFmt(ux, '.1f')}/${pyFmt(boltWidthCm, '.0f')} cm): ${names.join(', ')}`);
  });
  return lines.join('\n');
}
