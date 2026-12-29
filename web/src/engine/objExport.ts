import { openRing } from './clip';
import type { Ring, Shape } from './clip';
import { unfoldPieceFor3d } from './drapexdHand';
import { buildPieceShape } from './polygon';
import { pyFmt } from './pyrt';
import type { BodyMeasurements, GenerationResult, PatternPiece, Point2D } from './types';

/* Experimental pre-wrapped 3D companion OBJ. Python: export_companion_obj_wrapped.
   shapely's Delaunay triangulate() is replaced by a Bowyer-Watson Delaunay triangulation; where several points lie on one circle
   (symmetrical outlines) the two libraries can pick different diagonals, so triangles can differ while covering the same area. */

type Tri = [number, number, number];
type Circle = { x: number; y: number; r2: number };

function circumcircle(a: Point2D, b: Point2D, c: Point2D): Circle {
  const d = 2 * (a[0] * (b[1] - c[1]) + b[0] * (c[1] - a[1]) + c[0] * (a[1] - b[1]));
  if (Math.abs(d) < 1e-12) return { x: 0, y: 0, r2: Infinity };
  const a2 = a[0] * a[0] + a[1] * a[1];
  const b2 = b[0] * b[0] + b[1] * b[1];
  const c2 = c[0] * c[0] + c[1] * c[1];
  const x = (a2 * (b[1] - c[1]) + b2 * (c[1] - a[1]) + c2 * (a[1] - b[1])) / d;
  const y = (a2 * (c[0] - b[0]) + b2 * (a[0] - c[0]) + c2 * (b[0] - a[0])) / d;
  return { x, y, r2: (a[0] - x) ** 2 + (a[1] - y) ** 2 };
}

/** Delaunay triangulation of a point set (indices into `pts`). */
export function delaunayTriangles(pts: readonly Point2D[]): Tri[] {
  const n = pts.length;
  if (n < 3) return [];
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const [x, y] of pts) {
    minX = Math.min(minX, x);
    maxX = Math.max(maxX, x);
    minY = Math.min(minY, y);
    maxY = Math.max(maxY, y);
  }
  const delta = Math.max(maxX - minX, maxY - minY, 1) * 20;
  const mx = (minX + maxX) / 2;
  const my = (minY + maxY) / 2;
  const all: Point2D[] = [...pts, [mx - delta, my - delta], [mx, my + delta], [mx + delta, my - delta]];
  type T = { v: Tri; cc: Circle };
  const make = (a: number, b: number, c: number): T => ({ v: [a, b, c], cc: circumcircle(all[a]!, all[b]!, all[c]!) });
  let tris: T[] = [make(n, n + 1, n + 2)];

  for (let i = 0; i < n; i++) {
    const [px, py] = all[i]!;
    const bad: T[] = [];
    const keep: T[] = [];
    for (const t of tris) ((px - t.cc.x) ** 2 + (py - t.cc.y) ** 2 < t.cc.r2 * (1 - 1e-12) ? bad : keep).push(t);
    const edges = new Map<string, [number, number, number]>();
    for (const t of bad) {
      const [a, b, c] = t.v;
      for (const [u, w] of [[a, b], [b, c], [c, a]] as const) {
        const key = u < w ? `${u}_${w}` : `${w}_${u}`;
        const seen = edges.get(key);
        edges.set(key, seen ? [u, w, seen[2] + 1] : [u, w, 1]);
      }
    }
    tris = keep;
    for (const [u, w, count] of edges.values()) if (count === 1) tris.push(make(u, w, i));
  }
  return tris.filter((t) => t.v.every((i) => i < n)).map((t) => t.v);
}

function inRing(x: number, y: number, ring: readonly Point2D[]): boolean {
  let inside = false;
  for (let i = 0, j = ring.length - 1; i < ring.length; j = i++) {
    const a = ring[i]!;
    const b = ring[j]!;
    if (a[1] > y !== b[1] > y && x < ((b[0] - a[0]) * (y - a[1])) / (b[1] - a[1]) + a[0]) inside = !inside;
  }
  return inside;
}

/** Triangles of the Delaunay triangulation of the shape's vertices whose centre lies inside the shape (shapely: triangulate + contains). */
export function triangulateShape(shape: Shape): Array<[Point2D, Point2D, Point2D]> {
  const rings: Ring[] = [openRing(shape.outer), ...shape.holes.map((h) => openRing(h))];
  const seen = new Set<string>();
  const pts: Point2D[] = [];
  for (const r of rings) {
    for (const p of r) {
      const key = `${p[0]}_${p[1]}`;
      if (!seen.has(key)) {
        seen.add(key);
        pts.push(p);
      }
    }
  }
  const out: Array<[Point2D, Point2D, Point2D]> = [];
  for (const [a, b, c] of delaunayTriangles(pts)) {
    const A = pts[a]!;
    const B = pts[b]!;
    const C = pts[c]!;
    const cx = (A[0] + B[0] + C[0]) / 3;
    const cy = (A[1] + B[1] + C[1]) / 3;
    if (inRing(cx, cy, rings[0]!) && !rings.slice(1).some((h) => inRing(cx, cy, h))) out.push([A, B, C]);
  }
  return out;
}

/** The OBJ text for already-unfolded shell pieces. */
export function objFromShells(title: string, shells: readonly PatternPiece[], m: BodyMeasurements): string {
  const radiusTorso = Math.max(12, m.fullBust / (2 * Math.PI) + 1.2);
  const hpsY = m.waistToFloor + m.frontWaistLen;
  const waistY = m.waistToFloor;
  const lines: string[] = [
    `# Pre-Wrapped 3D Garment Companion OBJ — ${title}`,
    '# Units: Centimeters (cm) | Y-Up | Front = +Z, Back = -Z',
    '# Paired with DrapeXD 3D-Ready DXF for experimental CLO/3D garment import',
  ];
  let vOffset = 1;

  for (const p of shells) {
    const shape = buildPieceShape(p);
    if (shape.outer.length < 3) continue;
    const tris = triangulateShape(shape);
    if (tris.length === 0) continue;

    const role = p.role || '';
    const isBack = role.includes('back');
    const isSleeve = role.includes('sleeve');
    const isLower = ['skirt', 'bottom', 'pant'].some((k) => role.includes(k));
    const xs = shape.outer.map((q) => q[0]);
    const ys = shape.outer.map((q) => q[1]);
    const minX = Math.min(...xs);
    const maxX = Math.max(...xs);
    const minY = Math.min(...ys);
    const cx = (minX + maxX) * 0.5;
    const yTopWorld = isLower ? waistY : hpsY;

    const wrap = (xCm: number, yCm: number): [number, number, number] => {
      const lx = xCm - cx;
      const wy = yTopWorld - (yCm - minY);
      if (isSleeve) {
        const theta = lx / 6.5;
        return [radiusTorso + 7 + 6.5 * Math.sin(theta), wy, 6.5 * Math.cos(theta)];
      }
      const theta = lx / radiusTorso;
      if (isBack) return [-radiusTorso * Math.sin(theta), wy, -radiusTorso * Math.cos(theta)];
      return [radiusTorso * Math.sin(theta), wy, radiusTorso * Math.cos(theta)];
    };

    lines.push(`g ${[...p.name].map((c) => (/[\p{L}\p{N}]/u.test(c) ? c : '_')).join('')}`);
    const vertMap = new Map<string, number>();
    const localVerts: Point2D[] = [];
    const faces: Tri[] = [];
    for (const tri of tris) {
      const idx: number[] = [];
      for (const [vx, vy] of tri) {
        const key = `${Math.round(vx * 1000)}_${Math.round(vy * 1000)}`;
        if (!vertMap.has(key)) {
          vertMap.set(key, vOffset + localVerts.length);
          localVerts.push([vx, vy]);
        }
        idx.push(vertMap.get(key)!);
      }
      faces.push([idx[0]!, idx[1]!, idx[2]!]);
    }
    for (const [vx, vy] of localVerts) {
      const [wx, wy, wz] = wrap(vx, vy);
      lines.push(`v ${pyFmt(wx, '.3f')} ${pyFmt(wy, '.3f')} ${pyFmt(wz, '.3f')}`);
    }
    for (const [vx, vy] of localVerts) lines.push(`vt ${pyFmt(vx * 0.01, '.4f')} ${pyFmt(-vy * 0.01, '.4f')}`);
    for (const [a, b, c] of faces) lines.push(`f ${a}/${a} ${b}/${b} ${c}/${c}`);
    vOffset += localVerts.length;
  }
  return lines.join('\n') + '\n';
}

/** Python: export_companion_obj_wrapped, returning the OBJ text instead of writing a file. */
export function exportCompanionObjWrapped(result: GenerationResult, m: BodyMeasurements): string {
  let shells = result.pieces.filter((p) => p.category === 'Main').map((p) => unfoldPieceFor3d(p, true));
  if (shells.length === 0) shells = result.pieces.map((p) => unfoldPieceFor3d(p, true));
  return objFromShells(result.styleTitle, shells, m);
}

