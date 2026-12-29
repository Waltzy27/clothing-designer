import { boundsOf } from '../engine/clip';
import type { Shape } from '../engine/clip';
import { solveCatenaryCurve } from '../engine/drapexd';
import { cubicBezier, generateHardwareGeometry } from '../engine/geometry';
import { buildPieceShape, mirrorPieceShapes } from '../engine/polygon';
import type { BodyMeasurements, GenerationResult, PatternPiece, Point2D } from '../engine/types';

/** One drawable thing in the assembled view. Coordinates are centimetres; items are listed back to front. */
export type AssemblyItem =
  | { kind: 'croquis'; body: Point2D[]; head: { cx: number; cy: number; rx: number; ry: number }; guides: Array<[Point2D, Point2D]>; markers: Point2D[] }
  | { kind: 'title'; text: string; x: number; y: number }
  | { kind: 'shape'; shapes: Shape[]; piece: PatternPiece }
  | { kind: 'hardware'; lines: Point2D[][]; drills: Point2D[] }
  | { kind: 'catenary'; pts: Point2D[]; material: string }
  | { kind: 'pleat'; a: Point2D; b: Point2D }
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

/** The mannequin outline drawn behind a garment, scaled from the body measurements. Mirrors _draw_parametric_body_croquis. */
function croquis(m: BodyMeasurements, cx: number, yHps: number, isBack: boolean): AssemblyItem {
  const shX = m.shoulderWidth * 0.5;
  const neckX = m.neckBase / 6;
  const bustX = m.fullBust * 0.165;
  const waistX = m.waist * 0.155;
  const hipX = m.fullHip * 0.168;
  const thighX = hipX * 0.52;
  const kneeX = thighX * 0.65;
  const yShoulder = yHps + 3.2;
  const yBust = yHps + m.bustDepth;
  const yWaist = yHps + m.frontWaistLen;
  const yHip = yWaist + m.waistToHip;
  const yCrotch = yWaist + m.crotchLength * 0.44;
  const yKnee = yWaist + m.waistToKnee;
  const yAnkle = yWaist + m.waistToFloor - 5;

  const right: Point2D[] = [
    [neckX * 0.85, yHps - 7],
    [neckX, yHps],
    [shX, yShoulder],
    ...cubicBezier([shX, yShoulder], [bustX + 1, yBust * 0.72], [bustX, yBust], [waistX, yWaist], 14).slice(1),
    ...cubicBezier([waistX, yWaist], [waistX + 1.5, yWaist + 7], [hipX, yHip - 4], [hipX, yHip], 12).slice(1),
    ...cubicBezier([hipX, yHip], [hipX * 0.96, yCrotch + 4], [kneeX + 3.5, yKnee], [kneeX + 1.5, yAnkle], 14).slice(1),
    [2.2, yAnkle],
    ...cubicBezier([2.2, yAnkle], [3, yKnee], [2.2, yCrotch + 6], [0, yCrotch], 12).slice(1),
  ];
  const left: Point2D[] = right.slice(0, -1).reverse().map(([x, y]) => [-x, y] as Point2D);
  const full = [...right, ...left].map(([x, y]) => [x + cx, y] as Point2D);

  const guides: Array<[Point2D, Point2D]> = [
    [[cx - waistX, yWaist], [cx + waistX, yWaist]],
    [[cx - hipX, yHip], [cx + hipX, yHip]],
  ];
  const markers: Point2D[] = [];
  if (!isBack) {
    const ax = m.apexToApex * 0.5;
    for (const sgn of [-1, 1]) markers.push([cx + sgn * ax, yBust]);
  }
  return { kind: 'croquis', body: full, head: { cx, cy: yHps - 24.5 + 17.5 / 2, rx: 6.5, ry: 17.5 / 2 }, guides, markers };
}

/** Build the flat-lay "assembled garment" scene. Mirrors Python AssembledVisualizerView.render_assembled (v10). */
export function buildAssembly(result: GenerationResult, body: BodyMeasurements | null = null, showCroquis = true): AssemblyScene {
  const vp = result.vizParams as Params;
  const items: AssemblyItem[] = [];
  const byRole = new Map<string, PatternPiece>();
  for (const p of result.pieces) if (p.role) byRole.set(p.role, p);
  const has = (r: string): boolean => byRole.has(r);
  const get = (r: string): PatternPiece => byRole.get(r)!;
  const useBody = showCroquis && body !== null;

  const title = (text: string, x: number, y: number): void => void items.push({ kind: 'title', text, x, y });
  const addShapes = (ss: Shape[], cx: number, oy: number, piece: PatternPiece): void => {
    if (ss.length === 0) return;
    items.push({ kind: 'shape', shapes: translate(ss, cx, oy), piece });
  };
  const tie = (a: Point2D, b: Point2D): void => void items.push({ kind: 'tie', a, b });

  /** Hardware, catenary chains and pleat lines for a piece (mirrored across the fold where the piece sits on it). */
  const addDetails = (piece: PatternPiece, cx: number, oy: number, mirror = true, xShift = 0): void => {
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
    for (const cat of piece.catenaries) {
      const [curve] = solveCatenaryCurve([cat.x1Cm, cat.y1Cm], [cat.x2Cm, cat.y2Cm], cat.sagCm) as [Point2D[], number];
      for (const sgn of signs) {
        items.push({ kind: 'catenary', material: cat.material, pts: curve.map(([x, y]): Point2D => [sgn * (x + xShift) + cx, y + oy]) });
      }
    }
    for (const [p0, p1] of piece.pleatLines) {
      for (const sgn of signs) {
        items.push({ kind: 'pleat', a: [sgn * (p0[0] + xShift) + cx, p0[1] + oy], b: [sgn * (p1[0] + xShift) + cx, p1[1] + oy] });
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
  let slvExtra = 0;
  if (has('sleeve')) {
    const sb = bounds(one(buildPieceShape(get('sleeve'))));
    slvExtra = (sb.maxX - sb.minX) * 1.5 + 35;
  }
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
      addDetails(af, frontCx, 0);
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
      addDetails(am, frontCx - cxS, 0, am.onFold);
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
  const hasUpper = ['front_bodice', 'front_center_princess', 'front_onepiece', 'cup', 'bandeau'].some(has);
  if (useBody && body) {
    const yHps = hasUpper ? 0 : -body.frontWaistLen;
    items.push(croquis(body, frontCx, yHps, false));
    items.push(croquis(body, backCx, yHps, true));
  }
  const titleY = useBody && hasUpper ? -28 : -10;
  title('FRONT ASSEMBLY', frontCx, titleY);
  title('BACK ASSEMBLY', backCx, titleY);

  if (has('front_onepiece')) {
    const fp = get('front_onepiece');
    const fFull = mirrorPieceShapes(fp);
    addShapes(fFull, frontCx, 0, fp);
    addDetails(fp, frontCx, 0);
    addFringe(fFull, fp, frontCx, 0);
    if (has('front_mesh_yoke')) {
      const yk = get('front_mesh_yoke');
      addShapes(mirrorPieceShapes(yk), frontCx, 0, yk);
    }
    if (has('back_onepiece')) {
      const bp = get('back_onepiece');
      addShapes(mirrorPieceShapes(bp), backCx, 0, bp);
      addDetails(bp, backCx, 0);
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
      const yCup = useBody && body ? body.bustDepth - ch * 0.55 : 6;
      const rPoly = translate(cPoly, 1.2, 0);
      const lPoly = translate(mirrorX(cPoly), -1.2, 0);
      addShapes(rPoly, frontCx, yCup, cup);
      addShapes(lPoly, frontCx, yCup, cup);
      addDetails(cup, frontCx, yCup, false, 1.2);
      addFringe(rPoly, cup, frontCx, yCup);
      addFringe(lPoly, cup, frontCx, yCup);
      fWaistY = bWaistY = useBody && body ? body.frontWaistLen : yCup + ch + 8;
      if (!String(vp['strap'] ?? '').includes('Strapless')) {
        const ax = 1.2 + cw * 0.48;
        tie([frontCx + ax, yCup], [frontCx + 3.5, 0]);
        tie([frontCx - ax, yCup], [frontCx - 3.5, 0]);
      }
      const byBand = yCup + ch - 0.8;
      tie([frontCx - cw - 3.5, byBand], [frontCx + cw + 3.5, byBand]);
      tie([backCx - 16, byBand], [backCx + 16, byBand]);
    } else if (has('bandeau')) {
      const bd = get('bandeau');
      const bFull = mirrorPieceShapes(bd);
      const yBd = useBody && body ? body.bustDepth - 6 : 8;
      addShapes(bFull, frontCx, yBd, bd);
      fWaistY = bWaistY = useBody && body ? body.frontWaistLen : yBd + bounds(bFull).maxY + 8;
    }

    if (has('front_center_princess')) {
      const fc = get('front_center_princess');
      const fs = get('front_side_princess');
      const fcFull = mirrorPieceShapes(fc);
      addShapes(fcFull, frontCx, 0, fc);
      addDetails(fc, frontCx, 0);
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
      addDetails(fb, frontCx, 0);
      const b = bounds(fbFull);
      fWaistY = b.maxY;
      bodiceHalfW = b.maxX;
      if (!has('front_skirt') && !has('front_pant') && !has('front_bottom')) addFringe(fbFull, fb, frontCx, 0);
    }
    if (has('back_bodice')) {
      const bb = get('back_bodice');
      const bbFull = mirrorPieceShapes(bb);
      addShapes(bbFull, backCx, 0, bb);
      addDetails(bb, backCx, 0);
      bWaistY = bounds(bbFull).maxY;
    }

    if (has('sleeve') && fWaistY > 0) {
      const slv = get('sleeve');
      const slvPoly = one(buildPieceShape(slv));
      const sb = bounds(slvPoly);
      const slvC = translate(slvPoly, -(sb.minX + sb.maxX) * 0.5, 0);
      for (const cxV of [frontCx, backCx]) {
        for (const [sgn, ang] of [[1, -32], [-1, 32]] as const) {
          addShapes(translate(rotate(slvC, ang), sgn * (bodiceHalfW + 9), 4.5), cxV, 0, slv);
        }
      }
    }

    if (has('front_bottom')) {
      const botY = fWaistY > 0 ? fWaistY + 4 : 4;
      const fb = get('front_bottom');
      const fbFull = mirrorPieceShapes(fb);
      addShapes(fbFull, frontCx, botY, fb);
      addDetails(fb, frontCx, botY);
      addFringe(fbFull, fb, frontCx, botY);
      if (has('back_bottom')) {
        const bb = get('back_bottom');
        addShapes(mirrorPieceShapes(bb), backCx, botY, bb);
        addDetails(bb, backCx, botY);
      }
    }

    if (has('front_skirt')) {
      const fs = get('front_skirt');
      const fsFull = mirrorPieceShapes(fs);
      addShapes(fsFull, frontCx, fWaistY, fs);
      addDetails(fs, frontCx, fWaistY);
      addFringe(fsFull, fs, frontCx, fWaistY);
    }
    if (has('back_skirt')) {
      const bs = get('back_skirt');
      const bsFull = mirrorPieceShapes(bs);
      addShapes(bsFull, backCx, bWaistY, bs);
      addDetails(bs, backCx, bWaistY);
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
