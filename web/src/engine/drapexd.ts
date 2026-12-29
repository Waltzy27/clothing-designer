// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { cubicBezier, dedupeClosedRing, linspace, makeGrainline, polylineLength } from './geometry';
import { offsetPolygon } from './polygon';
import { pyAdd, pyDegrees, pyFmt, pyGet, pyIn, pyMax, pyMin, pyMod, pyRange, pyRound, pySlice, pyStr, truthy } from './pyrt';
import { createPatternPiece } from './types';

export function solveCatenaryCurve(p1: any, p2: any, sagCm: any, n: any = 24): any {
  let span: any, sag: any, ratio: any, k: any, denom: any, pts: any, i: any, u: any, x: any, yChord: any, drop: any;
  span = Math.max(0.5, Math.abs((p2[0]) - (p1[0])));
  sag = Math.max(0.5, sagCm);
  ratio = sag / (span * 0.5);
  k = Math.max(0.25, Math.min(4.5, (Math.asinh(ratio * 1.45)) * 1.35));
  denom = Math.max(1e-06, (Math.cosh(k)) - 1);
  pts = [];
  for (i of pyRange(n)) {
    u = i / (n - 1);
    x = (p1[0]) + (((p2[0]) - (p1[0])) * u);
    yChord = (p1[1]) + (((p2[1]) - (p1[1])) * u);
    drop = sag * (1 - (((Math.cosh(k * ((2 * u) - 1))) - 1) / denom));
    pts.push([x, yChord + drop]);
  }
  return [pts, polylineLength(pts)];
}


export function rotateBodiceDart(p: any, target: any): any {
  let xs: any, ys: any, minX: any, maxX: any, minY: any, maxY: any, w: any, h: any, apex: any, shX: any;
  ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[1]); } return _r; })()];
  ;[minX, maxX, minY, maxY] = [pyMin(xs), pyMax(xs), pyMin(ys), pyMax(ys)];
  ;[w, h] = [maxX - minX, maxY - minY];
  apex = [pyAdd(minX, w * 0.44), pyAdd(minY, h * 0.56)];
  if (pyIn("French", target)) {
    p.darts = [[[maxX, maxY - 3.5], [pyAdd(apex[0], 1.5), pyAdd(apex[1], 0.5)], [maxX, maxY - 0.5]]];
    p.drillHoles = [[pyAdd(apex[0], 2.2), pyAdd(apex[1], 1)]];
    p.notes = "Rotated to French Dart (diagonal side-waist to bust apex)";
  } else if (pyIn("Shoulder", target)) {
    shX = pyAdd(minX, w * 0.52);
    p.darts = [[[shX - 1.5, pyAdd(minY, 1.5)], [apex[0], (apex[1]) - 2], [pyAdd(shX, 1.5), pyAdd(minY, 1.5)]]];
    p.drillHoles = [[apex[0], (apex[1]) - 1]];
    p.notes = "Rotated to Shoulder Dart";
  } else if (pyIn("Center-Front", target)) {
    p.darts = [[[minX, (apex[1]) - 1.5], [(apex[0]) - 2, apex[1]], [minX, pyAdd(apex[1], 1.5)]]];
    p.drillHoles = [[(apex[0]) - 2.8, apex[1]]];
    p.notes = "Rotated to Center-Front Bust Dart";
  } else {
    p.darts = [];
    p.drillHoles = [];
    p.internalLines.push([[pyAdd(minX, 1), maxY - 1.5], [maxX - 1, maxY - 1.5]]);
    p.notes = "Dart intake converted to Neckline / Waist Gathers (baste & pull to fit)";
  }
  return p.notes;
}


export function generateFlounceOrRuffleForPiece(p: any, mode: any): any {
  let xs: any, ys: any, hemSpan: any, rIn: any, flW: any, rOut: any, inArc: any, outArc: any, pts: any, rLen: any;
  ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[1]); } return _r; })()];
  hemSpan = ((pyMax(xs)) - (pyMin(xs))) * (p.onFold ? 2 : 1);
  if (pyIn("Flounce", mode)) {
    rIn = Math.max(4, hemSpan / (2 * Math.PI));
    flW = 12;
    rOut = rIn + flW;
    inArc = (() => { const _r: any[] = []; for (const t of linspace(0, Math.PI * 1.5, 22, true)) { _r.push([rOut + (rIn * (Math.cos(t))), rOut + (rIn * (Math.sin(t)))]); } return _r; })();
    outArc = (() => { const _r: any[] = []; for (const t of linspace(Math.PI * 1.5, 0, 26, true)) { _r.push([rOut + (rOut * (Math.cos(t))), rOut + (rOut * (Math.sin(t)))]); } return _r; })();
    pts = pyAdd(pyAdd(inArc, outArc), [inArc[0]]);
    return createPatternPiece({name: `${p.name} Circular Flounce`, category: "Support", cutQty: "Cut 2 (Join into Spiral Flounce)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, 0.8), grainline: makeGrainline(pts, 45), notes: `Inner arc matched to ${pyFmt(hemSpan, ".1f")} cm edge | Flounce width: 12 cm`, saCm: 0.8, grainAngle: 45});
  }
  if (pyIn("Ruffle", mode)) {
    rLen = hemSpan * 2;
    pts = [[0, 0], [rLen, 0], [rLen, 11], [0, 11], [0, 0]];
    return createPatternPiece({name: `${p.name} Gathered Ruffle (2.0x)`, category: "Support", cutQty: "Cut 1 Strip (Gather 2:1)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, 0.8), internalLines: [[[0, 1], [rLen, 1]]], grainline: makeGrainline(pts, 0), notes: `2.0x gather ratio for ${pyFmt(hemSpan, ".1f")} cm edge (cut length ${pyFmt(rLen, ".1f")} cm)`, saCm: 0.8});
  }
  return null;
}


export function applyPleatsOrScallopsToPiece(p: any, mode: any): any {
  let xs: any, ys: any, minX: any, maxX: any, minY: any, maxY: any, isBox: any, factor: any, newMaxX: any, nPleats: any, step: any, i: any, px: any, vx: any, scW: any, scPts: any, nSc: any, actualW: any, x0: any, x1: any, xm: any, newRing: any;
  ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of p.sewOutline) { _r.push(pt[1]); } return _r; })()];
  ;[minX, maxX, minY, maxY] = [pyMin(xs), pyMax(xs), pyMin(ys), pyMax(ys)];
  if (pyIn("Pleats", mode)) {
    isBox = pyIn("Box", mode);
    factor = (isBox ? 2.5 : 2.2);
    p.sewOutline = (() => { const _r: any[] = []; for (const [x, y] of p.sewOutline) { _r.push([pyAdd(minX, (x - minX) * factor), y]); } return _r; })();
    newMaxX = pyAdd(minX, (maxX - minX) * factor);
    nPleats = (isBox ? 5 : 6);
    step = (newMaxX - minX) / nPleats;
    p.pleatLines = [];
    for (i of pyRange(1, nPleats)) {
      px = pyAdd(minX, i * step);
      p.pleatLines.push([[px, pyAdd(minY, 0.8)], [px, maxY - 0.8], "M"]);
      vx = pyAdd(px, step * (isBox ? 0.35 : 0.45));
      if (vx < newMaxX - 0.5) {
        p.pleatLines.push([[vx, pyAdd(minY, 0.8)], [vx, maxY - 0.8], "V"]);
      }
    }
    p.notes = `${(isBox ? "Box" : "Knife")} Pleat Expansion (${pyFmt(factor, ".1f")}x) | M=Mountain, V=Valley fold lines`;
  } else if (pyIn("Scallop", mode)) {
    scW = Math.max(2.8, (maxX - minX) / 6);
    scPts = [];
    nSc = Math.max(3, Math.trunc(pyRound((maxX - minX) / scW)));
    actualW = (maxX - minX) / nSc;
    for (i of pyRange(nSc)) {
      ;[x0, x1] = [maxX - (i * actualW), maxX - ((i + 1) * actualW)];
      xm = (x0 + x1) * 0.5;
      scPts.push(...cubicBezier([x0, maxY], [x0 - (actualW * 0.15), pyAdd(maxY, 1.8)], [xm + (actualW * 0.15), pyAdd(maxY, 1.8)], [xm, pyAdd(maxY, 1.8)], 5));
      scPts.push(...pySlice(cubicBezier([xm, pyAdd(maxY, 1.8)], [xm - (actualW * 0.15), pyAdd(maxY, 1.8)], [x1 + (actualW * 0.15), maxY], [x1, maxY], 5), 1, undefined));
    }
    newRing = (() => { const _r: any[] = []; for (const pt of pySlice(p.sewOutline, undefined, -1)) { if (pt[1] < maxY - 1.5) { _r.push(pt); } } return _r; })();
    newRing.push(...scPts);
    if (truthy(newRing)) {
      newRing.push(newRing[0]);
      p.sewOutline = newRing;
    }
    p.notes = `Scalloped Hem Edge (${pyStr(nSc)} arches × ${pyFmt(actualW, ".1f")} cm)`;
  }
}


export function drapexdPhysicsCheatSheet(result: any): any {
  let vp: any, disc: any, weave: any, preset: any;
  vp = result.vizParams;
  disc = result.discipline;
  weave = pyGet(vp, "weave", "woven");
  if (disc === "Macramé") {
    preset = "Weight: 320–450 GSM | Stretch (Warp/Weft): 2% / 8% | Bending: Medium-High (55) | Friction: 0.75 (cotton cord)";
  } else if (disc === "Crochet") {
    preset = "Weight: 240–360 GSM | Stretch (Warp/Weft): 8% / 14% | Bending: Medium (40) | Friction: 0.65 (yarn grip)";
  } else if ((disc === "Performance & Activewear" || weave === "knit")) {
    preset = "Weight: 210–260 GSM | Stretch (Warp/Weft): 55% / 60% | Bending: Low (18) | Recovery: High | Friction: 0.45";
  } else if (weave === "sheer_mesh") {
    preset = "Weight: 75–110 GSM | Stretch (Warp/Weft): 45% / 45% | Bending: Very Low (10) | Friction: 0.35";
  } else if (weave === "satin") {
    preset = "Weight: 95–135 GSM | Stretch (Warp/Weft): 1% / 3% (Bias: 22%) | Bending: Very Low (12) | Friction: 0.22";
  } else if (weave === "twill") {
    preset = "Weight: 310–420 GSM | Stretch (Warp/Weft): 0% / 1% | Bending: High (78) | Friction: 0.65 (coutil/denim)";
  } else {
    preset = "Weight: 145–190 GSM | Stretch (Warp/Weft): 1% / 2% | Bending: Medium (42) | Friction: 0.45";
  }
  return `
=== DRAPEXD / CLO3D RECOMMENDED FABRIC PHYSICS ===
  • ${preset}`;
}


export function extractCornerPoints(pts: any, angleThreshDeg: any = 24): any {
  let ring: any, n: any, corners: any, i: any, p0: any, p1: any, p2: any, v1: any, v2: any, l1: any, l2: any, cosA: any;
  ring = dedupeClosedRing(pts);
  n = ring.length;
  if (n < 3) {
    return ring;
  }
  corners = [];
  for (i of pyRange(n)) {
    ;[p0, p1, p2] = [ring[pyMod(i - 1, n)], ring[i], ring[pyMod(i + 1, n)]];
    ;[v1, v2] = [[(p1[0]) - (p0[0]), (p1[1]) - (p0[1])], [(p2[0]) - (p1[0]), (p2[1]) - (p1[1])]];
    ;[l1, l2] = [Math.hypot(...v1), Math.hypot(...v2)];
    if ((l1 < 0.0001 || l2 < 0.0001)) {
      continue;
    }
    cosA = Math.max(-1, Math.min(1, (pyAdd((v1[0]) * (v2[0]), (v1[1]) * (v2[1]))) / (l1 * l2)));
    if (pyDegrees(Math.acos(cosA)) >= angleThreshDeg) {
      corners.push(p1);
    }
  }
  return corners;
}

