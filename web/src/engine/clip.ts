import { difference, EndType, FillRule, inflatePaths, intersect, JoinType, union } from 'clipper2-ts';
import type { Point2D } from './types';

/**
 * Thin wrapper around clipper2-ts. Everything else in the engine talks to polygons only through this file,
 * so a library API change is a one-file fix. Coordinates are centimetres; Clipper works on integers.
 */
export type Ring = Point2D[];
export interface Shape {
  outer: Ring;
  holes: Ring[];
}

const SCALE = 10000;

export function signedArea(r: readonly Point2D[]): number {
  let a = 0;
  for (let i = 0, n = r.length; i < n; i++) {
    const p = r[i]!;
    const q = r[(i + 1) % n]!;
    a += p[0] * q[1] - q[0] * p[1];
  }
  return a / 2;
}

export function openRing(r: readonly Point2D[]): Ring {
  const n = r.length;
  if (n > 1 && r[0]![0] === r[n - 1]![0] && r[0]![1] === r[n - 1]![1]) return r.slice(0, -1);
  return r.slice();
}

export function closeRing(r: readonly Point2D[]): Ring {
  const o = openRing(r);
  return o.length > 0 ? [...o, o[0]!] : o;
}

export function orient(r: readonly Point2D[], ccw = true): Ring {
  const o = openRing(r);
  const a = signedArea(o);
  return a < 0 === ccw ? o.reverse() : o;
}

export function boundsOf(r: readonly Point2D[]): { minX: number; minY: number; maxX: number; maxY: number } {
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const [x, y] of r) {
    if (x < minX) minX = x;
    if (x > maxX) maxX = x;
    if (y < minY) minY = y;
    if (y > maxY) maxY = y;
  }
  return { minX, minY, maxX, maxY };
}

function pointInRing(pt: Point2D, ring: readonly Point2D[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > pt[1] !== b[1] > pt[1] && pt[0] < ((b[0] - a[0]) * (pt[1] - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const toPath = (r: readonly Point2D[]): any =>
  r.map(([x, y]) => ({ x: Math.round(x * SCALE), y: Math.round(y * SCALE) }));

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const fromPath = (p: any): Ring => Array.from(p as ArrayLike<{ x: number; y: number }>).map((q) => [q.x / SCALE, q.y / SCALE] as Point2D);

/** Group Clipper output paths into outer rings with their holes, independent of path orientation. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
function classify(paths: any): Shape[] {
  const rings = (Array.from(paths as ArrayLike<unknown>) as unknown[]).map(fromPath).filter((r) => r.length >= 3);
  const areas = rings.map((r) => Math.abs(signedArea(r)));
  const depth = rings.map((r, i) => {
    let d = 0;
    rings.forEach((other, j) => {
      if (j !== i && areas[j]! > areas[i]! && pointInRing(r[0]!, other)) d++;
    });
    return d;
  });
  const shapes: Shape[] = [];
  const outerIdx: number[] = [];
  rings.forEach((r, i) => {
    if (depth[i]! % 2 === 0) {
      shapes.push({ outer: r, holes: [] });
      outerIdx.push(i);
    }
  });
  rings.forEach((r, i) => {
    if (depth[i]! % 2 === 1) {
      let best = -1;
      outerIdx.forEach((oi, k) => {
        if (pointInRing(r[0]!, rings[oi]!) && (best < 0 || areas[oi]! < areas[outerIdx[best]!]!)) best = k;
      });
      if (best >= 0) shapes[best]!.holes.push(r);
    }
  });
  return shapes;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function shapesToPaths(shapes: readonly Shape[]): any[] {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const out: any[] = [];
  for (const s of shapes) {
    out.push(toPath(orient(s.outer, true)));
    for (const h of s.holes) out.push(toPath(orient(h, false)));
  }
  return out;
}

export function shapeArea(s: Shape): number {
  return Math.abs(signedArea(s.outer)) - s.holes.reduce((a, h) => a + Math.abs(signedArea(h)), 0);
}

export function largestShape(shapes: readonly Shape[]): Shape | null {
  let best: Shape | null = null;
  for (const s of shapes) if (best === null || shapeArea(s) > shapeArea(best)) best = s;
  return best;
}

/** Offset a single ring (mitre joins). Positive delta grows, negative shrinks. */
export function offsetRing(ring: readonly Point2D[], deltaCm: number, miterLimit: number): Shape[] {
  const res = inflatePaths([toPath(orient(ring, true))], deltaCm * SCALE, JoinType.Miter, EndType.Polygon, miterLimit);
  return classify(res);
}

export function boolOp(op: 'difference' | 'union' | 'intersect', a: readonly Shape[], b: readonly Shape[]): Shape[] {
  const fn = op === 'difference' ? difference : op === 'union' ? union : intersect;
  return classify(fn(shapesToPaths(a), shapesToPaths(b), FillRule.NonZero));
}
