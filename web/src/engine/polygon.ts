import { boolOp, boundsOf, closeRing, largestShape, offsetRing, openRing, repairRing, shapeArea, signedArea } from './clip';
import type { Ring, Shape } from './clip';
import { cubicBezier, generateHardwareGeometry, linspace, makeGrainline, polylineLength } from './geometry';
import type { CutoutFeature, PatternPiece, Point2D } from './types';

const MITER_LIMIT = 2.5;

export { signedArea };

/** Python: offset_polygon (shapely buffer with mitre joins, optional clip to the fold line). */
export function offsetPolygon(pts: readonly Point2D[], allowanceCm: number, onFold = false): Point2D[] {
  if (allowanceCm <= 0.001 || pts.length < 3) return pts.slice();
  try {
    let shapes = repairRing(pts).flatMap((s) => offsetRing(s.outer, allowanceCm, MITER_LIMIT));
    let best = largestShape(shapes);
    if (!best) return pts.slice();
    if (onFold) {
      const b = boundsOf(best.outer);
      const box: Shape = {
        outer: [
          [0, b.minY - 5],
          [b.maxX + 5, b.minY - 5],
          [b.maxX + 5, b.maxY + 5],
          [0, b.maxY + 5],
        ],
        holes: [],
      };
      shapes = boolOp('intersect', [best], [box]);
      best = largestShape(shapes);
      if (!best) return pts.slice();
    }
    return closeRing(best.outer);
  } catch {
    return pts.slice();
  }
}

/** Python: generate_cutout_polygon, returned as an open ring in piece coordinates. */
export function cutoutRing(c: CutoutFeature): Point2D[] {
  const rx = Math.max(0.6, c.widthCm * 0.5);
  const ry = Math.max(0.6, c.heightCm * 0.5);
  let pts: Point2D[];
  if (c.shape === 'Diamond') {
    pts = [[0, -ry], [rx, 0], [0, ry], [-rx, 0]];
  } else if (c.shape === 'Oval') {
    pts = linspace(0, 2 * Math.PI, 32, false).map((a) => [rx * Math.cos(a), ry * Math.sin(a)] as Point2D);
  } else if (c.shape === 'Teardrop') {
    pts = [
      ...cubicBezier([0, -ry], [rx * 0.45, -ry * 0.35], [rx * 1.15, ry * 0.55], [0, ry], 16),
      ...cubicBezier([0, ry], [-rx * 1.15, ry * 0.55], [-rx * 0.45, -ry * 0.35], [0, -ry], 16).slice(1, -1),
    ];
  } else if (c.shape === 'Keyhole') {
    pts = [
      ...cubicBezier([rx * 0.22, -ry], [rx * 0.25, -ry * 0.25], [rx * 1.12, ry * 0.35], [0, ry], 18),
      ...cubicBezier([0, ry], [-rx * 1.12, ry * 0.35], [-rx * 0.25, -ry * 0.25], [-rx * 0.22, -ry], 18).slice(1),
    ];
  } else if (c.shape === 'Arch / Bridge') {
    pts = [
      ...linspace(Math.PI, 2 * Math.PI, 20).map((a) => [rx * Math.cos(a), -ry * 0.1 + ry * 0.9 * Math.sin(a)] as Point2D),
      [rx, ry],
      [-rx, ry],
    ];
  } else {
    pts = [
      ...cubicBezier([-rx, 0], [-rx * 0.4, -ry * 1.15], [rx * 0.4, -ry * 1.15], [rx, 0], 16),
      ...cubicBezier([rx, 0], [rx * 0.4, ry * 1.15], [-rx * 0.4, ry * 1.15], [-rx, 0], 16).slice(1, -1),
    ];
  }
  const rad = (c.angleDeg * Math.PI) / 180;
  const ca = Math.cos(rad);
  const sa = Math.sin(rad);
  const rotate = Math.abs(c.angleDeg) > 0.1;
  return pts.map(([x, y]) => {
    const rx2 = rotate ? x * ca - y * sa : x;
    const ry2 = rotate ? x * sa + y * ca : y;
    return [rx2 + c.cxCm, ry2 + c.cyCm] as Point2D;
  });
}

export function cutoutPerimeter(c: CutoutFeature): number {
  const r = closeRing(cutoutRing(c));
  return polylineLength(r);
}

/** Python: build_piece_shapely_polygon. */
export function buildPieceShape(p: PatternPiece): Shape {
  const ext = p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline;
  return { outer: openRing(ext), holes: p.computedHoles.map((h) => openRing(h)) };
}

function mirrorShape(s: Shape): Shape {
  const flip = (r: Ring): Ring => r.map(([x, y]) => [-x, y] as Point2D);
  return { outer: flip(s.outer), holes: s.holes.map(flip) };
}

/** Python: mirror_piece_to_shapely. Only full-width pieces are centred; every other piece is unioned with its mirror image. */
export function mirrorPieceShapes(p: PatternPiece): Shape[] {
  const right = buildPieceShape(p);
  if (p.isFullWidth) {
    const b = boundsOf(right.outer);
    const cx = (b.minX + b.maxX) * 0.5;
    const shift = (r: Ring): Ring => r.map(([x, y]) => [x - cx, y] as Point2D);
    return [{ outer: shift(right.outer), holes: right.holes.map(shift) }];
  }
  try {
    const merged = boolOp('union', [right], [mirrorShape(right)]);
    const best = largestShape(merged);
    return best ? [best] : [right];
  } catch {
    return [right];
  }
}

/** Python: recompute_piece_geometry. Mutates the piece in place. */
export function recomputePieceGeometry(p: PatternPiece): void {
  const repaired = repairRing(p.sewOutline);
  const base: Shape = repaired.length === 1 ? repaired[0]! : { outer: openRing(p.sewOutline), holes: [] };
  const origArea = Math.max(1e-3, shapeArea(base));
  let eff: Shape = base;
  for (const c of p.cutouts) {
    try {
      const diff = largestShape(boolOp('difference', [eff], [{ outer: cutoutRing(c), holes: [] }]));
      if (diff && shapeArea(diff) > origArea * 0.08) eff = diff;
    } catch {
      // keep the previous shape, like the Python version
    }
  }
  p.effectiveSewOutline = closeRing(eff.outer);
  p.computedHoles = eff.holes.map((h) => closeRing(h));

  p.cutOutline = offsetPolygon(p.effectiveSewOutline, p.saCm, p.onFold);
  p.computedCutHoles = [];
  if (p.saCm > 0.05) {
    const inward = Math.min(p.saCm, 0.8);
    for (const h of p.computedHoles) {
      try {
        const hp = largestShape(offsetRing(h, -inward, 5.0));
        if (hp) p.computedCutHoles.push(closeRing(hp.outer));
      } catch {
        // ignore, like the Python version
      }
    }
  }
  p.hwInternalLines = [];
  p.hwDrillHoles = [];
  for (const hw of p.hardware) {
    const g = generateHardwareGeometry(hw);
    p.hwInternalLines.push(...g.lines);
    p.hwDrillHoles.push(...g.drills);
  }
  p.grainline = makeGrainline(p.effectiveSewOutline, p.grainAngle);
  if (p.onFold) {
    const ys = p.effectiveSewOutline.filter((pt) => Math.abs(pt[0]) < 0.05).map((pt) => pt[1]);
    if (ys.length >= 2) p.foldLine = [[0, Math.min(...ys)], [0, Math.max(...ys)]];
  }
  for (const [label, [i0, i1]] of Object.entries(p.seamIndexRanges)) {
    if (0 <= i0 && i0 < i1 && i1 < p.sewOutline.length) {
      p.seamLengths[label] = polylineLength(p.sewOutline.slice(i0, i1 + 1));
    }
  }
}
