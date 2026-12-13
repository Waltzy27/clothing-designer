import type { HardwareAnchor, PatternPiece, Point2D } from './types';

export type SeamDelta = readonly [string, number, number];
type SeamPiece = Pick<PatternPiece, 'role' | 'seamLengths'>;

/** numpy.linspace equivalent. */
export function linspace(a: number, b: number, n: number, endpoint = true): number[] {
  const d = endpoint ? (n > 1 ? n - 1 : 1) : n;
  const out: number[] = [];
  for (let i = 0; i < n; i++) out.push(a + ((b - a) * i) / d);
  return out;
}

/** Python round(): halves go to the nearest even integer. */
export function pyRound(x: number): number {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r;
}

export function cubicBezier(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, n = 18): Point2D[] {
  const pts: Point2D[] = [];
  for (let i = 0; i < n; i++) {
    const t = n === 1 ? 0 : i / (n - 1);
    const u = 1 - t;
    const x = u ** 3 * p0[0] + 3 * u ** 2 * t * p1[0] + 3 * u * t ** 2 * p2[0] + t ** 3 * p3[0];
    const y = u ** 3 * p0[1] + 3 * u ** 2 * t * p1[1] + 3 * u * t ** 2 * p2[1] + t ** 3 * p3[1];
    pts.push([x, y]);
  }
  return pts;
}

export function polylineLength(pts: readonly Point2D[]): number {
  let total = 0;
  for (let i = 0; i < pts.length - 1; i++) {
    const a = pts[i]!;
    const b = pts[i + 1]!;
    total += Math.hypot(b[0] - a[0], b[1] - a[1]);
  }
  return total;
}

export function makeGrainline(pts: readonly Point2D[], angleDeg = 0): readonly [Point2D, Point2D] {
  const xs = pts.map((p) => p[0]);
  const ys = pts.map((p) => p[1]);
  const minx = Math.min(...xs);
  const maxx = Math.max(...xs);
  const miny = Math.min(...ys);
  const maxy = Math.max(...ys);
  const cx = (minx + maxx) * 0.5;
  const cy = (miny + maxy) * 0.5;
  const span = Math.max(1.5, Math.min(Math.min(maxx - minx, maxy - miny) * 0.3, 14));
  const rad = (angleDeg * Math.PI) / 180;
  return [
    [cx - Math.sin(rad) * span, cy - Math.cos(rad) * span],
    [cx + Math.sin(rad) * span, cy + Math.cos(rad) * span],
  ];
}

/** Python name: _dedupe_closed_ring. */
export function dedupeClosedRing(pts: readonly Point2D[], tol = 1e-4): Point2D[] {
  if (pts.length === 0) return [];
  const cleaned: Point2D[] = [pts[0]!];
  for (const pt of pts.slice(1)) {
    const last = cleaned[cleaned.length - 1]!;
    if (Math.hypot(pt[0] - last[0], pt[1] - last[1]) > tol) cleaned.push(pt);
  }
  if (cleaned.length > 1) {
    const first = cleaned[0]!;
    const last = cleaned[cleaned.length - 1]!;
    if (Math.hypot(first[0] - last[0], first[1] - last[1]) <= tol) cleaned.pop();
  }
  return cleaned;
}

export function extractControlIndices(sew: readonly Point2D[], minDistCm = 5.5): number[] {
  const range = (n: number): number[] => Array.from({ length: n }, (_, i) => i);
  if (sew.length < 4) return range(sew.length);
  const first = sew[0]!;
  const last = sew[sew.length - 1]!;
  const n = first[0] === last[0] && first[1] === last[1] ? sew.length - 1 : sew.length;
  if (n <= 8) return range(n);

  const corners: number[] = [];
  for (let i = 0; i < n; i++) {
    const pPrev = sew[(i - 1 + n) % n]!;
    const pCurr = sew[i]!;
    const pNext = sew[(i + 1) % n]!;
    const v1: Point2D = [pCurr[0] - pPrev[0], pCurr[1] - pPrev[1]];
    const v2: Point2D = [pNext[0] - pCurr[0], pNext[1] - pCurr[1]];
    const l1 = Math.hypot(v1[0], v1[1]);
    const l2 = Math.hypot(v2[0], v2[1]);
    if (l1 < 1e-4 || l2 < 1e-4) continue;
    const cosA = Math.max(-1, Math.min(1, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)));
    if ((Math.acos(cosA) * 180) / Math.PI > 18 || i === 0) corners.push(i);
  }
  if (corners.length === 0) corners.push(0);

  const result: number[] = [];
  for (let k = 0; k < corners.length; k++) {
    const a = corners[k]!;
    const b = corners[(k + 1) % corners.length]!;
    result.push(a);
    const between: number[] = [];
    let idx = (a + 1) % n;
    while (idx !== b) {
      between.push(idx);
      idx = (idx + 1) % n;
    }
    if (between.length > 0) {
      const arcLen = polylineLength([sew[a]!, ...between.map((j) => sew[j]!), sew[b]!]);
      if (arcLen >= minDistCm * 1.5) {
        const subCount = Math.min(3, Math.max(1, Math.floor(arcLen / (minDistCm * 1.6))));
        for (let s = 1; s <= subCount; s++) {
          const pos = Math.max(0, Math.min(between.length - 1, pyRound((s * between.length) / (subCount + 1))));
          const candidate = between[pos]!;
          if (!result.includes(candidate)) result.push(candidate);
        }
      }
    }
  }
  return Array.from(new Set(result)).sort((x, y) => x - y);
}

export function deformPieceSmooth(
  baseOutline: readonly Point2D[],
  controlIndices: readonly number[],
  ctrlPos: number,
  dx: number,
  dy: number,
  onFold: boolean,
): Point2D[] {
  const first = baseOutline[0]!;
  const lastPt = baseOutline[baseOutline.length - 1]!;
  const closed = baseOutline.length > 1 && first[0] === lastPt[0] && first[1] === lastPt[1];
  const ring: Point2D[] = closed ? baseOutline.slice(0, -1) : baseOutline.slice();
  const n = ring.length;
  if (n < 3 || controlIndices.length === 0) return baseOutline.slice();
  const m = controlIndices.length;
  const cIdx = controlIndices[ctrlPos]!;
  const prevC = controlIndices[(((ctrlPos - 1) % m) + m) % m]!;
  const nextC = controlIndices[(ctrlPos + 1) % m]!;

  const ringSteps = (start: number, end: number): number[] => {
    const steps: number[] = [];
    let i = start;
    while (i !== end) {
      steps.push(i);
      i = (i + 1) % n;
    }
    return steps;
  };
  const fwd = ringSteps(cIdx, nextC);
  const bwd = ringSteps(prevC, cIdx).reverse();
  const newRing: Point2D[] = ring.slice();

  const applyDelta = (vIdx: number, weight: number): void => {
    const [ox, oy] = ring[vIdx]!;
    let nx = ox + dx * weight;
    const ny = oy + dy * weight;
    if (onFold) nx = Math.abs(ox) < 1e-3 ? 0 : Math.max(0, nx);
    newRing[vIdx] = [nx, ny];
  };

  applyDelta(cIdx, 1);
  fwd.slice(1).forEach((v, i) => applyDelta(v, 0.5 * (1 + Math.cos(Math.PI * ((i + 1) / fwd.length)))));
  bwd.forEach((v, i) => {
    if (v !== prevC) applyDelta(v, 0.5 * (1 + Math.cos(Math.PI * ((i + 1) / (bwd.length + 1)))));
  });
  return closed ? [...newRing, newRing[0]!] : newRing;
}

export function generateHardwareGeometry(hw: HardwareAnchor): { lines: Point2D[][]; drills: Point2D[] } {
  const lines: Point2D[][] = [];
  const drills: Point2D[] = [];
  const rad = (hw.angleDeg * Math.PI) / 180;
  const ca = Math.cos(rad);
  const sa = Math.sin(rad);
  const X = (x: number, y: number): Point2D => [hw.cxCm + x * ca - y * sa, hw.cyCm + x * sa + y * ca];
  const t = hw.hwType;

  if (t.includes('Metal Neckpiece')) {
    const w = Math.max(4, hw.widthCm);
    const h = Math.max(1.5, hw.heightCm);
    const c = cubicBezier([-w * 0.5, -h * 0.4], [-w * 0.25, h * 0.55], [w * 0.25, h * 0.55], [w * 0.5, -h * 0.4], 16);
    lines.push(c.map(([x, y]) => X(x, y)), c.map(([x, y]) => X(x, y + 2.2)));
    drills.push(X(-w * 0.5, -h * 0.4), X(w * 0.5, -h * 0.4));
  } else if (t.includes('O-Ring')) {
    const r = Math.max(0.8, hw.widthCm * 0.5);
    const ring = linspace(0, 2 * Math.PI, 24).map((a) => X(r * Math.cos(a), r * Math.sin(a)));
    ring.push(ring[0]!);
    lines.push(ring);
    drills.push(X(0, 0));
  } else if (t.includes('D-Ring')) {
    const r = Math.max(0.8, hw.widthCm * 0.5);
    const arc = linspace(-Math.PI * 0.5, Math.PI * 0.5, 14).map((a) => X(r * Math.cos(a), r * Math.sin(a)));
    arc.push(arc[0]!);
    lines.push(arc);
    drills.push(X(0, 0));
  } else if (t.includes('U-Bar')) {
    const uw = Math.max(2, hw.widthCm * 0.5);
    const uh = Math.max(3, hw.heightCm);
    lines.push([
      X(-uw, -uh * 0.5),
      ...linspace(Math.PI, 0, 14).map((a) => X(uw * Math.cos(a), uh * 0.2 + uw * 0.9 * Math.sin(a))),
      X(uw, -uh * 0.5),
    ]);
    drills.push(X(-uw, -uh * 0.5), X(uw, -uh * 0.5));
  } else if (t.includes('Chain Strap')) {
    drills.push(X(0, 0));
    lines.push([X(-0.8, 0), X(0.8, 0)], [X(0, -0.8), X(0, 0.8)]);
  } else if (t.includes('Grommet')) {
    const span = Math.max(4, hw.heightCm);
    const cnt = Math.max(2, hw.count);
    lines.push([X(0, -span * 0.5), X(0, span * 0.5)]);
    for (let i = 0; i < cnt; i++) drills.push(X(0, -span * 0.5 + span * (i / Math.max(1, cnt - 1))));
  } else if (t.includes('Boning Channel')) {
    const b = Math.max(6, hw.heightCm);
    lines.push([X(-0.55, -b * 0.5), X(-0.55, b * 0.5)], [X(0.55, -b * 0.5), X(0.55, b * 0.5)]);
    drills.push(X(0, -b * 0.5), X(0, b * 0.5));
  } else if (t.includes('Underwire Channel')) {
    const rw = Math.max(5, hw.widthCm * 0.5);
    const rh = Math.max(3, hw.heightCm);
    const c = cubicBezier([-rw, -rh * 0.4], [-rw * 0.65, rh * 0.65], [rw * 0.65, rh * 0.65], [rw, -rh * 0.4], 18);
    lines.push(c.map(([x, y]) => X(x, y)));
    drills.push(X(-rw, -rh * 0.4), X(rw, -rh * 0.4));
  }
  return { lines, drills };
}

export function computeLiveSeamDeltas(pieces: readonly SeamPiece[]): SeamDelta[] {
  const by = new Map<string, SeamPiece>();
  for (const p of pieces) if (p.role) by.set(p.role, p);
  const pairs: SeamDelta[] = [];

  const fb = by.get('front_bodice');
  const bb = by.get('back_bodice');
  if (fb && bb) {
    if ('Front Side Seam' in fb.seamLengths && 'Back Side Seam' in bb.seamLengths) {
      pairs.push(['Bodice Side (F vs B)', fb.seamLengths['Front Side Seam']!, bb.seamLengths['Back Side Seam']!]);
    }
    const slv = by.get('sleeve');
    if (slv) {
      const armTot = (fb.seamLengths['Front Armhole'] ?? 0) + (bb.seamLengths['Back Armhole'] ?? 0);
      if ('Sleeve Cap' in slv.seamLengths && armTot > 1) {
        pairs.push(['Sleeve Cap vs Armhole', slv.seamLengths['Sleeve Cap']!, armTot]);
      }
    }
  }
  const fc = by.get('front_center_princess');
  const fs = by.get('front_side_princess');
  if (fc && fs) {
    pairs.push(['Princess Seam (CF vs SF)', fc.seamLengths['Princess Seam'] ?? 0, fs.seamLengths['Princess Seam'] ?? 0]);
  }
  const fk = by.get('front_skirt');
  const bk = by.get('back_skirt');
  if (fk && bk && 'Front Skirt Side Seam' in fk.seamLengths && 'Back Skirt Side Seam' in bk.seamLengths) {
    pairs.push(['Skirt Side (F vs B)', fk.seamLengths['Front Skirt Side Seam']!, bk.seamLengths['Back Skirt Side Seam']!]);
  }
  const fp = by.get('front_pant');
  const bp = by.get('back_pant');
  if (fp && bp && 'Front Inseam' in fp.seamLengths && 'Back Inseam' in bp.seamLengths) {
    pairs.push(['Leg Inseam (F vs B)', fp.seamLengths['Front Inseam']!, bp.seamLengths['Back Inseam']!]);
  }
  return pairs;
}
