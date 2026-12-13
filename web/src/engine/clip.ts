import { difference, FillRule, intersect, union } from 'clipper2-ts';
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

function dedupeRing(r: readonly Point2D[]): Ring {
  const out: Ring = [];
  for (const p of r) {
    const last = out[out.length - 1];
    if (!last || Math.hypot(p[0] - last[0], p[1] - last[1]) > 1e-9) out.push(p);
  }
  while (out.length > 1 && Math.hypot(out[0]![0] - out[out.length - 1]![0], out[0]![1] - out[out.length - 1]![1]) <= 1e-9) out.pop();
  return out;
}

/** True when two non-adjacent edges of the ring properly cross. */
export function ringSelfIntersects(r: readonly Point2D[]): boolean {
  const n = r.length;
  const o = (a: Point2D, b: Point2D, c: Point2D): number => (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]);
  const opposite = (x: number, y: number): boolean => (x > 1e-12 && y < -1e-12) || (x < -1e-12 && y > 1e-12);
  for (let i = 0; i < n; i++) {
    const a = r[i]!;
    const b = r[(i + 1) % n]!;
    for (let j = i + 2; j < n; j++) {
      if (i === 0 && j === n - 1) continue;
      const c = r[j]!;
      const d = r[(j + 1) % n]!;
      if (opposite(o(a, b, c), o(a, b, d)) && opposite(o(c, d, a), o(c, d, b))) return true;
    }
  }
  return false;
}

/**
 * Same effect as shapely's Polygon(ring).buffer(0): a valid ring is returned as is; a self-crossing ring keeps only
 * the regions wound the same way as the ring's net orientation.
 */
export function repairRing(ring: readonly Point2D[]): Shape[] {
  const pts = dedupeRing(orient(ring, true));
  if (pts.length < 3) return [];
  if (!ringSelfIntersects(pts)) return [{ outer: pts, holes: [] }];
  const path = toPath(pts);
  return classify(union([path], [path], FillRule.Positive));
}

/**
 * Raw (self-intersecting) offset curve of a counter-clockwise ring, using the same join rules as GEOS/JTS buffer
 * with mitre joins: a mitre up to `mitreLimit * distance`, then a clipped (limited) mitre. Positive distance grows
 * the ring, negative shrinks it. The result must be cleaned with a polygon union.
 */
export function rawOffsetRing(ring: readonly Point2D[], dist: number, mitreLimit: number): Ring {
  const n = ring.length;
  const d = Math.abs(dist);
  const s = dist > 0 ? 1 : -1;
  const T: Point2D[] = [];
  const N: Point2D[] = [];
  for (let i = 0; i < n; i++) {
    const p = ring[i]!;
    const q = ring[(i + 1) % n]!;
    const len = Math.hypot(q[0] - p[0], q[1] - p[1]);
    const tx = (q[0] - p[0]) / len;
    const ty = (q[1] - p[1]) / len;
    T.push([tx, ty]);
    N.push([s * ty, -s * tx]);
  }
  const segInt = (a: Point2D, b: Point2D, c: Point2D, e: Point2D): Point2D | null => {
    const rx = b[0] - a[0];
    const ry = b[1] - a[1];
    const sx = e[0] - c[0];
    const sy = e[1] - c[1];
    const den = rx * sy - ry * sx;
    if (Math.abs(den) < 1e-14) return null;
    const t = ((c[0] - a[0]) * sy - (c[1] - a[1]) * sx) / den;
    const u = ((c[0] - a[0]) * ry - (c[1] - a[1]) * rx) / den;
    if (t < 0 || t > 1 || u < 0 || u > 1) return null;
    return [a[0] + t * rx, a[1] + t * ry];
  };
  const out: Ring = [];
  for (let i = 0; i < n; i++) {
    const pi = (i - 1 + n) % n;
    const V = ring[i]!;
    const t0 = T[pi]!;
    const t1 = T[i]!;
    const n0 = N[pi]!;
    const n1 = N[i]!;
    const aEnd: Point2D = [V[0] + d * n0[0], V[1] + d * n0[1]];
    const bStart: Point2D = [V[0] + d * n1[0], V[1] + d * n1[1]];
    const cross = t0[0] * t1[1] - t0[1] * t1[0];
    const dot = t0[0] * t1[0] + t0[1] * t1[1];
    if (Math.abs(cross) < 1e-12 && dot > 0) {
      out.push(aEnd);
      continue;
    }
    if (s * cross > 0) {
      // outside turn: join the two offset segments
      if (Math.hypot(aEnd[0] - bStart[0], aEnd[1] - bStart[1]) < d * 0.001) {
        out.push(aEnd);
        continue;
      }
      const c = n0[0] * n1[0] + n0[1] * n1[1];
      const ratio = Math.sqrt(2 / (1 + c));
      const sx = n0[0] + n1[0];
      const sy = n0[1] + n1[1];
      if (1 + c > 1e-12 && ratio <= mitreLimit) {
        out.push([V[0] + (d * sx) / (1 + c), V[1] + (d * sy) / (1 + c)]);
      } else {
        const sl = Math.hypot(sx, sy);
        const ux = sl < 1e-12 ? t0[0] : sx / sl;
        const uy = sl < 1e-12 ? t0[1] : sy / sl;
        const mitreDist = mitreLimit * d;
        const sinHalf = Math.sqrt(Math.max(0, (1 + c) / 2));
        const half = d - mitreDist * sinHalf;
        const mid: Point2D = [V[0] + ux * mitreDist, V[1] + uy * mitreDist];
        const e1: Point2D = [mid[0] - uy * half, mid[1] + ux * half];
        const e2: Point2D = [mid[0] + uy * half, mid[1] - ux * half];
        const d1 = Math.hypot(e1[0] - aEnd[0], e1[1] - aEnd[1]);
        const d2 = Math.hypot(e2[0] - aEnd[0], e2[1] - aEnd[1]);
        if (d1 <= d2) out.push(e1, e2);
        else out.push(e2, e1);
      }
    } else {
      // inside turn: use the segment intersection if there is one, else a closing segment through the vertex
      const prev = ring[pi]!;
      const next = ring[(i + 1) % n]!;
      const a0: Point2D = [prev[0] + d * n0[0], prev[1] + d * n0[1]];
      const b1: Point2D = [next[0] + d * n1[0], next[1] + d * n1[1]];
      const hit = segInt(a0, aEnd, bStart, b1);
      if (hit) out.push(hit);
      else if (Math.hypot(aEnd[0] - bStart[0], aEnd[1] - bStart[1]) < d * 0.001) out.push(aEnd);
      else {
        out.push(
          aEnd,
          [(aEnd[0] + V[0]) / 2, (aEnd[1] + V[1]) / 2],
          [(bStart[0] + V[0]) / 2, (bStart[1] + V[1]) / 2],
          bStart,
        );
      }
    }
  }
  return out;
}

/** Offset a single ring with shapely-compatible mitre joins. Positive delta grows, negative shrinks. */
export function offsetRing(ring: readonly Point2D[], deltaCm: number, miterLimit: number): Shape[] {
  const pts = dedupeRing(orient(ring, true));
  if (pts.length < 3) return [];
  const path = toPath(rawOffsetRing(pts, deltaCm, miterLimit));
  // Growing: keep every region the raw curve winds around. Shrinking: keep only positively wound regions, which
  // drops the inverted loops that appear where thin parts disappear.
  const rule = deltaCm >= 0 ? FillRule.NonZero : FillRule.Positive;
  return classify(union([path], [path], rule));
}

export function boolOp(op: 'difference' | 'union' | 'intersect', a: readonly Shape[], b: readonly Shape[]): Shape[] {
  const fn = op === 'difference' ? difference : op === 'union' ? union : intersect;
  return classify(fn(shapesToPaths(a), shapesToPaths(b), FillRule.NonZero));
}
