import { boundsOf } from '../engine/clip';
import type { Shape } from '../engine/clip';
import { generateHardwareGeometry } from '../engine/geometry';
import { buildPieceShape, mirrorPieceShapes } from '../engine/polygon';
import type { GenerationResult, PatternPiece, Point2D } from '../engine/types';

/** One drawable thing in the assembled view. Coordinates are centimetres; items are listed back to front. */
export type AssemblyItem =
  | { kind: 'title'; text: string; x: number; y: number }
  | { kind: 'shape'; shapes: Shape[]; piece: PatternPiece }
  | { kind: 'hardware'; lines: Point2D[][]; drills: Point2D[] }
  | { kind: 'tie'; a: Point2D; b: Point2D }
  | { kind: 'fringe'; x: number; y1: number; y2: number; cordMm: number; piece: PatternPiece };

export interface AssemblyScene {
  items: AssemblyItem[];
}

type Params = Record<string, unknown>;

// ---------------------------------------------------------------------------------------------- shape helpers
const mapShape = (s: Shape, f: (p: Point2D) => Point2D): Shape => ({ outer: s.outer.map(f), holes: s.holes.map((h) => h.map(f)) });
const translate = (ss: Shape[], dx: number, dy: number): Shape[] => ss.map((s) => mapShape(s, ([x, y]) => [x + dx, y + dy]));
const mirrorX = (ss: Shape[]): Shape[] => ss.map((s) => mapShape(s, ([x, y]) => [-x, y]));
const rotate = (ss: Shape[], deg: number): Shape[] => {
  const r = (deg * Math.PI) / 180;
  const c = Math.cos(r);
  const s = Math.sin(r);
  return ss.map((sh) => mapShape(sh, ([x, y]) => [x * c - y * s, x * s + y * c]));
};

interface Bounds { minX: number; minY: number; maxX: number; maxY: number }
const bounds = (ss: Shape[]): Bounds => {
  const all = ss.flatMap((s) => s.outer);
  return all.length > 0 ? boundsOf(all) : { minX: 0, minY: 0, maxX: 0, maxY: 0 };
};
const one = (s: Shape): Shape[] => (s.outer.length > 0 ? [s] : []);

const num = (v: unknown, d: number): number => (typeof v === 'number' ? v : d);

/** Build the flat-lay "assembled garment" scene. Mirrors Python AssembledVisualizerView.render_assembled. */
export function buildAssembly(result: GenerationResult): AssemblyScene {
  const vp = result.vizParams as Params;
  const items: AssemblyItem[] = [];
  const byRole = new Map<string, PatternPiece>();
  for (const p of result.pieces) if (p.role) byRole.set(p.role, p);
  const has = (r: string): boolean => byRole.has(r);
  const get = (r: string): PatternPiece => byRole.get(r)!;

  const title = (text: string, x: number, y: number): void => void items.push({ kind: 'title', text, x, y });
  const addShapes = (ss: Shape[], cx: number, oy: number, piece: PatternPiece): void => {
    if (ss.length === 0) return;
    items.push({ kind: 'shape', shapes: translate(ss, cx, oy), piece });
  };
  const tie = (a: Point2D, b: Point2D): void => void items.push({ kind: 'tie', a, b });

  const addHardware = (piece: PatternPiece, cx: number, oy: number, mirror = true, xShift = 0): void => {
    const signs = mirror && piece.onFold && !piece.isFullWidth ? [1, -1] : [1];
    for (const hw of piece.hardware) {
      const use = piece.onFold && Math.abs(hw.cxCm) < 1.2 ? [1] : signs;
      const geo = generateHardwareGeometry(hw);
      for (const sgn of use) {
        items.push({
          kind: 'hardware',
          lines: geo.lines.map((l) => l.map(([x, y]): Point2D => [sgn * (x + xShift) + cx, y + oy])),
          drills: geo.drills.map(([x, y]): Point2D => [sgn * (x + xShift) + cx, y + oy]),
        });
      }
    }
  };

  const addFringe = (ss: Shape[], piece: PatternPiece, cx: number, oy: number): void => {
    const p = (piece.vizOverride ?? vp) as Params;
    const fringe = num(p['fringe_cm'], 0);
    if (fringe <= 0.5 || p['discipline'] !== 'Macramé' || ss.length === 0) return;
    const b = bounds(ss);
    const cords = Math.max(8, num(p['working_cords'], 16) * 2);
    for (let i = 0; i <= cords; i++) {
      const fx = b.minX + (b.maxX - b.minX) * (i / cords);
      items.push({ kind: 'fringe', x: fx + cx, y1: b.maxY + oy, y2: b.maxY + fringe + oy, cordMm: num(p['cord_mm'], 3), piece });
    }
  };

  const corsetPanels = result.pieces.filter((p) => p.role.startsWith('corset_p')).sort((a, b) => (a.role < b.role ? -1 : a.role > b.role ? 1 : 0));
  const mainMax = result.pieces
    .filter((p) => p.category === 'Main')
    .map((p) => Math.max(...(p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline).map((q) => q[0])));
  const maxHalfW = mainMax.length > 0 ? Math.max(...mainMax) : 25;
  const slvExtra = has('sleeve') ? 52 : 0;
  const frontCx = 0;
  const backCx = Math.max(110, maxHalfW * 2.5 + slvExtra);

  // --- CASE A: multi-panel corset flat-lay
  if (corsetPanels.length > 0) {
    title('CORSET FLAT-LAY PANEL ASSEMBLY (CENTER FRONT TO BACK)', 0, -10);
    let curR = 0.3;
    let curL = -0.3;
    for (const cp of corsetPanels) {
      const poly = one(buildPieceShape(cp));
      const b = bounds(poly);
      const w = b.maxX - b.minX;
      addShapes(translate(poly, curR - b.minX, 0), 0, 0, cp);
      addShapes(translate(mirrorX(poly), curL + b.minX, 0), 0, 0, cp);
      curR += w + 0.4;
      curL -= w + 0.4;
    }
    return { items };
  }

  // --- CASE B: standalone accessories
  if (has('accessory_main') || has('accessory_front')) {
    title('PRIMARY ASSEMBLY', frontCx, -10);
    if (has('accessory_front')) {
      const af = get('accessory_front');
      addShapes(mirrorPieceShapes(af), frontCx, 0, af);
      addHardware(af, frontCx, 0);
      if (has('accessory_back')) {
        title('BACK ASSEMBLY', backCx, -10);
        const ab = get('accessory_back');
        addShapes(mirrorPieceShapes(ab), backCx, 0, ab);
      }
    } else {
      const am = get('accessory_main');
      let polyM = am.onFold ? mirrorPieceShapes(am) : one(buildPieceShape(am));
      const bm = bounds(polyM);
      const cxS = (bm.minX + bm.maxX) * 0.5;
      polyM = translate(polyM, -cxS, 0);
      addShapes(polyM, frontCx, 0, am);
      addHardware(am, frontCx - cxS, 0, am.onFold);
      addFringe(polyM, am, frontCx, 0);
      if (has('accessory_support')) {
        const asup = get('accessory_support');
        title(asup.name.toUpperCase(), backCx, -10);
        const psup = asup.onFold ? mirrorPieceShapes(asup) : one(buildPieceShape(asup));
        const bs = bounds(psup);
        addShapes(translate(psup, -(bs.minX + bs.maxX) * 0.5, 0), backCx, 0, asup);
      }
    }
    return { items };
  }

  // --- CASE C: garments, swim, pole, aerial, dance and activewear
  title('FRONT ASSEMBLY', frontCx, -10);
  title('BACK ASSEMBLY', backCx, -10);

  if (has('front_onepiece')) {
    const fp = get('front_onepiece');
    const fFull = mirrorPieceShapes(fp);
    addShapes(fFull, frontCx, 0, fp);
    addHardware(fp, frontCx, 0);
    addFringe(fFull, fp, frontCx, 0);
    if (has('front_mesh_yoke')) {
      const yk = get('front_mesh_yoke');
      addShapes(mirrorPieceShapes(yk), frontCx, 0, yk);
    }
    if (has('back_onepiece')) {
      const bp = get('back_onepiece');
      addShapes(mirrorPieceShapes(bp), backCx, 0, bp);
      addHardware(bp, backCx, 0);
    }
    const waistY = bounds(fFull).maxY * 0.56;
    if (has('front_skirt')) {
      const fs = get('front_skirt');
      addShapes(mirrorPieceShapes(fs), frontCx, waistY, fs);
    }
    if (has('back_skirt')) {
      const bs = get('back_skirt');
      addShapes(mirrorPieceShapes(bs), backCx, waistY, bs);
    }
  } else {
    let fWaistY = 0;
    let bWaistY = 0;
    let bodiceHalfW = 20;

    if (has('cup')) {
      const cup = get('cup');
      const cPoly = one(buildPieceShape(cup));
      const cb = bounds(cPoly);
      const cw = cb.maxX - cb.minX;
      const ch = cb.maxY - cb.minY;
      const rPoly = translate(cPoly, 1.2, 0);
      const lPoly = translate(mirrorX(cPoly), -1.2, 0);
      addShapes(rPoly, frontCx, 6, cup);
      addShapes(lPoly, frontCx, 6, cup);
      addHardware(cup, frontCx, 6, false, 1.2);
      addFringe(rPoly, cup, frontCx, 6);
      addFringe(lPoly, cup, frontCx, 6);
      fWaistY = bWaistY = 6 + ch + 8;
      if (!String(vp['strap'] ?? '').includes('Strapless')) {
        const ax = 1.2 + cw * 0.48;
        tie([frontCx + ax, 6], [frontCx + 3.5, -3.5]);
        tie([frontCx - ax, 6], [frontCx - 3.5, -3.5]);
      }
      const byBand = 6 + ch - 0.8;
      tie([frontCx - cw - 3.5, byBand], [frontCx + cw + 3.5, byBand]);
      tie([backCx - 18, byBand], [backCx + 18, byBand]);
    } else if (has('bandeau')) {
      const bd = get('bandeau');
      const bFull = mirrorPieceShapes(bd);
      addShapes(bFull, frontCx, 8, bd);
      fWaistY = bWaistY = 16 + bounds(bFull).maxY;
    }

    if (has('front_center_princess')) {
      const fc = get('front_center_princess');
      const fs = get('front_side_princess');
      const fcFull = mirrorPieceShapes(fc);
      addShapes(fcFull, frontCx, 0, fc);
      addHardware(fc, frontCx, 0);
      const fsPoly = one(buildPieceShape(fs));
      const rSide = translate(fsPoly, bounds(fcFull).maxX - bounds(fsPoly).minX, 0);
      addShapes(rSide, frontCx, 0, fs);
      addShapes(mirrorX(rSide), frontCx, 0, fs);
      fWaistY = bounds(fcFull).maxY;
      bodiceHalfW = bounds(rSide).maxX;
    }
    if (has('back_center_princess')) {
      const bc = get('back_center_princess');
      const bs = get('back_side_princess');
      const bcFull = mirrorPieceShapes(bc);
      addShapes(bcFull, backCx, 0, bc);
      const bsPoly = one(buildPieceShape(bs));
      const rbSide = translate(bsPoly, bounds(bcFull).maxX - bounds(bsPoly).minX, 0);
      addShapes(rbSide, backCx, 0, bs);
      addShapes(mirrorX(rbSide), backCx, 0, bs);
      bWaistY = bounds(bcFull).maxY;
    }

    if (has('front_bodice')) {
      const fb = get('front_bodice');
      const fbFull = mirrorPieceShapes(fb);
      addShapes(fbFull, frontCx, 0, fb);
      addHardware(fb, frontCx, 0);
      const b = bounds(fbFull);
      fWaistY = b.maxY;
      bodiceHalfW = b.maxX;
      if (!has('front_skirt') && !has('front_pant') && !has('front_bottom')) addFringe(fbFull, fb, frontCx, 0);
    }
    if (has('back_bodice')) {
      const bb = get('back_bodice');
      const bbFull = mirrorPieceShapes(bb);
      addShapes(bbFull, backCx, 0, bb);
      addHardware(bb, backCx, 0);
      bWaistY = bounds(bbFull).maxY;
    }

    if (has('sleeve') && fWaistY > 0) {
      const slv = get('sleeve');
      const slvPoly = one(buildPieceShape(slv));
      const sb = bounds(slvPoly);
      const slvW = sb.maxX - sb.minX;
      const slvC = translate(slvPoly, -(sb.minX + sb.maxX) * 0.5, 0);
      for (const cxV of [frontCx, backCx]) {
        for (const [sgn, ang] of [[1, -32], [-1, 32]] as const) {
          addShapes(translate(rotate(slvC, ang), sgn * (bodiceHalfW + slvW * 0.32), 4.5), cxV, 0, slv);
        }
      }
    }

    if (has('front_bottom')) {
      const botY = fWaistY > 0 ? fWaistY + 8 : 4;
      const fb = get('front_bottom');
      const fbFull = mirrorPieceShapes(fb);
      addShapes(fbFull, frontCx, botY, fb);
      addHardware(fb, frontCx, botY);
      addFringe(fbFull, fb, frontCx, botY);
      if (has('back_bottom')) {
        const bb = get('back_bottom');
        addShapes(mirrorPieceShapes(bb), backCx, botY, bb);
        addHardware(bb, backCx, botY);
      }
    }

    if (has('front_skirt')) {
      const fs = get('front_skirt');
      const fsFull = mirrorPieceShapes(fs);
      addShapes(fsFull, frontCx, fWaistY, fs);
      addHardware(fs, frontCx, fWaistY);
      addFringe(fsFull, fs, frontCx, fWaistY);
    }
    if (has('back_skirt')) {
      const bs = get('back_skirt');
      addShapes(mirrorPieceShapes(bs), backCx, bWaistY, bs);
      addHardware(bs, backCx, bWaistY);
    }

    if (has('front_pant') && !has('front_skirt')) {
      const fp = get('front_pant');
      const fpPoly = one(buildPieceShape(fp));
      const rLeg = translate(fpPoly, -bounds(fpPoly).minX + 0.2, 0);
      addShapes(rLeg, frontCx, fWaistY, fp);
      addShapes(mirrorX(rLeg), frontCx, fWaistY, fp);
    }
    if (has('back_pant')) {
      const bp = get('back_pant');
      const bpPoly = one(buildPieceShape(bp));
      const rLeg = translate(bpPoly, -bounds(bpPoly).minX + 0.2, 0);
      addShapes(rLeg, backCx, bWaistY, bp);
      addShapes(mirrorX(rLeg), backCx, bWaistY, bp);
    }
  }
  return { items };
}
