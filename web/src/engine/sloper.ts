// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { cubicBezier, makeGrainline, polylineLength } from './geometry';
import { offsetPolygon } from './polygon';
import { pyAdd, pyFmt, pyGet, pyIn, pyList, pyMax, pyMin, pyReversed, pySlice, truthy } from './pyrt';
import { createPatternPiece, cupDiffCm, estimatedCupLabel, frameBust } from './types';

export class SloperEngine {
  static applyBiasPhysics(easeW: any, lengthCm: any, grainAngle: any): any {
    return (Math.abs(grainAngle - 45) < 1 ? [(easeW * 0.85) - 1, lengthCm * 1.02] : [easeW, lengthCm]);
  }

  static draftBodiceFront(m: any, easeBust: any, easeWaist: any, neckline: any = "Scoop", sleeveless: any = false, grainAngle: any = 0, saCm: any = 1.5, onFold: any = true, lengthOffset: any = 0): any {
    let fLen: any, qFrame: any, qFull: any, bustDartIntake: any, qBust: any, qWaist: any, neckW: any, neckD: any, shX: any, shDrop: any, armholeD: any, waistDartW: any, sideWaistX: any, pts: any, neckCurve: any, ranges: any, shStart: any, armStart: any, armCurve: any, armEnd: any, armLen: any, sideEnd: any, darts: any, drillHoles: any, apexX: any, apexY: any, sideYMid: any, halfD: any;
    if (neckline === "Cowl (Bias Drape)") {
      grainAngle = 45;
    }
    ;[easeBust, fLen] = SloperEngine.applyBiasPhysics(easeBust, m.frontWaistLen + lengthOffset, grainAngle);
    ;[qFrame, qFull] = [(((frameBust(m)) + easeBust) / 4) + 0.5, ((m.fullBust + easeBust) / 4) + 0.5];
    bustDartIntake = Math.max(0, (qFull - qFrame) * 1.6);
    ;[qBust, qWaist] = [Math.max(qFrame, qFull), ((m.waist + easeWaist) / 4) + 0.5];
    neckW = ((m.neckBase / 6) + 0.5) + (neckline === "Boat" ? 3.5 : 0);
    neckD = pyGet({"Crew": neckW + 1, "Scoop": neckW + 5, "V-Neck": neckW + 8.5, "Sweetheart": neckW + 7.5, "Square": neckW + 6, "Boat": neckW - 1.5, "Halter": neckW + 3, "Strapless / Bandeau": m.bustDepth * 0.65, "Cowl (Bias Drape)": -6.5}, neckline, neckW + 4);
    shX = (neckline === "Halter" ? neckW + 2 : Math.min(m.shoulderWidth / 2, qBust - 1));
    ;[shDrop, armholeD] = [3.8, m.bustDepth - (sleeveless ? 3 : 2)];
    waistDartW = (easeBust >= 0 ? Math.max(0, Math.min(3.5, (qBust - qWaist) * 0.55)) : 0);
    sideWaistX = qWaist + waistDartW;
    pts = [];
    if (neckline === "V-Neck") {
      neckCurve = [[0, neckD], [neckW, 0]];
    } else if (neckline === "Square") {
      neckCurve = [[0, neckD], [neckW, neckD], [neckW, 0]];
    } else if (neckline === "Cowl (Bias Drape)") {
      neckCurve = [[0, neckD], [neckW * 0.75, neckD], [neckW, 0]];
    } else if (neckline === "Strapless / Bandeau") {
      neckCurve = cubicBezier([0, neckD], [qBust * 0.35, neckD - 2.5], [qBust * 0.7, neckD - 1], [qBust, armholeD], 14);
    } else {
      neckCurve = cubicBezier([0, neckD], [neckW * 0.55, neckD], [neckW, neckD * 0.45], [neckW, 0], 14);
    }
    pts.push(...neckCurve);
    ranges = {};
    if (neckline !== "Strapless / Bandeau") {
      shStart = pts.length - 1;
      pts.push([shX, shDrop]);
      armStart = pts.length - 1;
      ranges["Front Shoulder"] = [shStart, armStart];
      armCurve = cubicBezier([shX, shDrop], [shX - 0.8, shDrop + ((armholeD - shDrop) * 0.55)], [m.acrossFront / 2, armholeD], [qBust, armholeD], 16);
      pts.push(...pySlice(armCurve, 1, undefined));
      armEnd = pts.length - 1;
      ranges["Front Armhole"] = [armStart, armEnd];
      armLen = polylineLength(armCurve);
    } else {
      ;[armEnd, armLen] = [pts.length - 1, 0];
    }
    pts.push([sideWaistX, fLen]);
    sideEnd = pts.length - 1;
    ranges["Front Side Seam"] = [armEnd, sideEnd];
    pts.push([0, fLen]);
    ranges["Front Waist (net)"] = [sideEnd, pts.length - 1];
    pts.push(pts[0]);
    ;[darts, drillHoles] = [[], []];
    ;[apexX, apexY] = [m.apexToApex / 2, m.bustDepth];
    if ((waistDartW > 0.6 && neckline !== "Cowl (Bias Drape)")) {
      darts.push([[apexX - (waistDartW / 2), fLen], [apexX, apexY + 2.5], [apexX + (waistDartW / 2), fLen]]);
      drillHoles.push([apexX, apexY + 3.5]);
    }
    if ((bustDartIntake > 0.8 && easeBust >= -1 && neckline !== "Cowl (Bias Drape)")) {
      ;[sideYMid, halfD] = [armholeD + 5.5, Math.min(3, bustDartIntake / 2)];
      darts.push([[qBust, sideYMid - halfD], [apexX + 2, apexY], [qBust, sideYMid + halfD]]);
      drillHoles.push([apexX + 3, apexY]);
    }
    return createPatternPiece({name: "Front Bodice", category: "Main", cutQty: (onFold ? "Cut 1 on Fold" : "Cut 2 (Mirrored)"), onFold: onFold, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, onFold), darts: darts, internalLines: (neckline === "Cowl (Bias Drape)" ? [[[0, 0], [neckW, 0]]] : []), notches: [[qBust, armholeD + 2.5, -1, 0]], drillHoles: drillHoles, grainline: makeGrainline(pts, grainAngle), foldLine: (onFold ? [[0, neckD], [0, fLen]] : null), notes: `Cup: ${estimatedCupLabel(m)} | Grain: ${pyFmt(grainAngle, ".0f")}°`, seamLengths: {"Front Armhole": armLen, "Front Side Seam": Math.hypot(sideWaistX - qBust, fLen - armholeD), "Front Waist (net)": sideWaistX}, seamIndexRanges: ranges, role: "front_bodice", saCm: saCm, grainAngle: grainAngle});
  }

  static draftBodiceBack(m: any, easeBust: any, easeWaist: any, neckline: any = "Scoop", sleeveless: any = false, grainAngle: any = 0, saCm: any = 1.5, onFold: any = false, lengthOffset: any = 0): any {
    let bLen: any, qBust: any, qWaist: any, neckW: any, neckD: any, shX: any, shDrop: any, armholeD: any, waistDartW: any, sideWaistX: any, pts: any, ranges: any, armEnd: any, armLen: any, shStart: any, armStart: any, armCurve: any, sideEnd: any, darts: any, drillHoles: any, dx: any;
    ;[easeBust, bLen] = SloperEngine.applyBiasPhysics(easeBust, m.backWaistLen + lengthOffset, grainAngle);
    ;[qBust, qWaist] = [(((frameBust(m)) + easeBust) / 4) - 0.5, ((m.waist + easeWaist) / 4) - 0.5];
    neckW = ((m.neckBase / 6) + 0.5) + (neckline === "Boat" ? 3.5 : 0);
    neckD = (neckline !== "Strapless / Bandeau" ? 2.2 : m.bustDepth * 0.62);
    ;[shX, shDrop, armholeD] = [Math.min(m.shoulderWidth / 2, qBust - 0.8), 3.2, m.bustDepth - (sleeveless ? 4.5 : 3.5)];
    waistDartW = (easeBust >= 0 ? Math.max(0, Math.min(3, (qBust - qWaist) * 0.5)) : 0);
    sideWaistX = qWaist + waistDartW;
    pts = [];
    ranges = {};
    if (neckline === "Strapless / Bandeau") {
      pts.push(...[[0, neckD], [qBust, armholeD]]);
      ;[armEnd, armLen] = [pts.length - 1, 0];
    } else {
      pts.push(...cubicBezier([0, neckD], [neckW * 0.5, neckD], [neckW, neckD * 0.35], [neckW, 0], 12));
      shStart = pts.length - 1;
      pts.push([shX, shDrop]);
      armStart = pts.length - 1;
      ranges["Back Shoulder"] = [shStart, armStart];
      armCurve = cubicBezier([shX, shDrop], [shX - 0.5, pyAdd(shDrop, (armholeD - shDrop) * 0.5)], [m.acrossBack / 2, armholeD], [qBust, armholeD], 16);
      pts.push(...pySlice(armCurve, 1, undefined));
      armEnd = pts.length - 1;
      ranges["Back Armhole"] = [armStart, armEnd];
      armLen = polylineLength(armCurve);
    }
    pts.push([sideWaistX, bLen]);
    sideEnd = pts.length - 1;
    ranges["Back Side Seam"] = [armEnd, sideEnd];
    pts.push([0, bLen]);
    ranges["Back Waist (net)"] = [sideEnd, pts.length - 1];
    pts.push(pts[0]);
    ;[darts, drillHoles] = [[], []];
    if (waistDartW > 0.6) {
      dx = qWaist * 0.45;
      darts.push([[dx - (waistDartW / 2), bLen], [dx, pyAdd(armholeD, 2)], [dx + (waistDartW / 2), bLen]]);
      drillHoles.push([dx, pyAdd(armholeD, 3)]);
    }
    return createPatternPiece({name: "Back Bodice", category: "Main", cutQty: (onFold ? "Cut 1 on Fold" : "Cut 2 (CB Seam/Zip)"), onFold: onFold, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, onFold), darts: darts, notches: [[qBust, pyAdd(armholeD, 2.5), -1, 0], [qBust, pyAdd(armholeD, 3.8), -1, 0]], drillHoles: drillHoles, grainline: makeGrainline(pts, grainAngle), foldLine: (onFold ? [[0, neckD], [0, bLen]] : null), notes: `Back Block | Grain: ${pyFmt(grainAngle, ".0f")}°`, seamLengths: {"Back Armhole": armLen, "Back Side Seam": Math.hypot(sideWaistX - qBust, bLen - armholeD), "Back Waist (net)": sideWaistX}, seamIndexRanges: ranges, role: "back_bodice", saCm: saCm, grainAngle: grainAngle});
  }

  static convertBodiceToPrincessSeams(m: any, easeBust: any, easeWaist: any, mode: any, neckline: any, saCm: any, grainAngle: any = 0, lengthOffset: any = 0): any {
    let isArmhole: any, fLen: any, bLen: any, qBust: any, qWaist: any, apexX: any, apexY: any, neckW: any, neckD: any, shX: any, shDrop: any, armD: any, waistIntake: any, cupCurve: any, pTop: any, cfNeck: any, cfTop: any, cfSeam: any, cfPts: any, cfP: any, sfSeam: any, sfArm: any, sfPts: any, sfMinX: any, sfPtsN: any, sfP: any, bBust: any, bWaist: any, bx: any, bpTop: any, cbTop: any, cbSeam: any, cbPts: any, cbP: any, sbSeam: any, sbPts: any, sbMinX: any, sbPtsN: any, sbP: any;
    isArmhole = pyIn("Armhole", mode);
    ;[fLen, bLen] = [m.frontWaistLen + lengthOffset, m.backWaistLen + lengthOffset];
    ;[qBust, qWaist] = [((m.fullBust + easeBust) / 4) + 0.5, ((m.waist + easeWaist) / 4) + 0.5];
    ;[apexX, apexY] = [Math.max(6.5, m.apexToApex / 2), m.bustDepth];
    neckW = (m.neckBase / 6) + 0.5;
    neckD = (neckline !== "Strapless / Bandeau" ? neckW + 6 : apexY * 0.65);
    ;[shX, shDrop, armD] = [Math.min(m.shoulderWidth / 2, qBust - 1), 3.8, m.bustDepth - 2.5];
    ;[waistIntake, cupCurve] = [Math.max(1.2, Math.min(4.2, (qBust - qWaist) * 0.65)), Math.max(1, (cupDiffCm(m)) * 0.28)];
    pTop = (isArmhole ? [qBust * 0.88, armD * 0.68] : [(pyAdd(neckW, shX)) * 0.52, shDrop * 0.52]);
    cfNeck = cubicBezier([0, neckD], [neckW * 0.5, neckD], [neckW, neckD * 0.4], [neckW, 0], 12);
    cfTop = pyAdd(pyList(cfNeck), (isArmhole ? pyAdd([[shX, shDrop]], pySlice(cubicBezier([shX, shDrop], [shX - 0.5, pyAdd(shDrop, 4)], [(pTop[0]) - 0.5, (pTop[1]) - 2], pTop, 8), 1, undefined)) : [pTop]));
    cfSeam = cubicBezier(pTop, [apexX + (cupCurve * 0.6), apexY - 4], [apexX + (cupCurve * 0.9), apexY + 2], [apexX - (waistIntake * 0.45), fLen], 18);
    cfPts = pyAdd(pyAdd(cfTop, pySlice(cfSeam, 1, undefined)), [[0, fLen], cfTop[0]]);
    cfP = createPatternPiece({name: "Center Front Princess", category: "Main", cutQty: "Cut 1 on Fold", onFold: true, sewOutline: cfPts, cutOutline: offsetPolygon(cfPts, saCm, true), notches: [[apexX + (cupCurve * 0.5), apexY, -1, 0]], grainline: makeGrainline(cfPts, grainAngle), foldLine: [[0, neckD], [0, fLen]], seamLengths: {"Princess Seam": polylineLength(cfSeam)}, role: "front_center_princess", saCm: saCm, grainAngle: grainAngle});
    sfSeam = cubicBezier(pTop, [apexX - (cupCurve * 0.15), apexY - 3.5], [apexX + (cupCurve * 0.75), apexY + 2.5], [apexX + (waistIntake * 0.55), fLen], 18);
    sfArm = (isArmhole ? cubicBezier(pTop, [qBust * 0.94, armD * 0.88], [qBust, armD], [qBust, armD], 10) : pyAdd([pTop, [shX, shDrop]], pySlice(cubicBezier([shX, shDrop], [shX - 0.8, armD * 0.6], [qBust * 0.9, armD], [qBust, armD], 12), 1, undefined)));
    sfPts = pyAdd(pyAdd(pyList(sfArm), [[qWaist + (waistIntake * 0.55), fLen]]), pyList(pyReversed(sfSeam)));
    sfMinX = pyMin((() => { const _r: any[] = []; for (const pt of sfPts) { _r.push(pt[0]); } return _r; })());
    sfPtsN = (() => { const _r: any[] = []; for (const [x, y] of sfPts) { _r.push([x - sfMinX, y]); } return _r; })();
    sfP = createPatternPiece({name: "Side Front Princess", category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, sewOutline: sfPtsN, cutOutline: offsetPolygon(sfPtsN, saCm, false), notches: [[(apexX + (cupCurve * 0.35)) - sfMinX, apexY, 1, 0]], grainline: makeGrainline(sfPtsN, grainAngle), seamLengths: {"Princess Seam": polylineLength(sfSeam)}, role: "front_side_princess", saCm: saCm, grainAngle: grainAngle});
    ;[bBust, bWaist] = [(((frameBust(m)) + easeBust) / 4) - 0.5, ((m.waist + easeWaist) / 4) - 0.5];
    bx = bWaist * 0.48;
    bpTop = (isArmhole ? [bBust * 0.88, armD * 0.65] : [(pyAdd(neckW, shX)) * 0.5, 3]);
    cbTop = pyAdd(pyList(cubicBezier([0, 2.2], [neckW * 0.5, 2.2], [neckW, 0.8], [neckW, 0], 10)), (isArmhole ? [[shX, 3.2], bpTop] : [bpTop]));
    cbSeam = cubicBezier(bpTop, [bx + 1, pyAdd(armD, 2)], [bx + 0.4, bLen * 0.72], [bx - 0.9, bLen], 16);
    cbPts = pyAdd(pyAdd(cbTop, pySlice(cbSeam, 1, undefined)), [[0, bLen], cbTop[0]]);
    cbP = createPatternPiece({name: "Center Back Princess", category: "Main", cutQty: "Cut 2 (CB Zip / Lacing)", onFold: false, sewOutline: cbPts, cutOutline: offsetPolygon(cbPts, saCm, false), grainline: makeGrainline(cbPts, grainAngle), seamLengths: {"Back Princess Seam": polylineLength(cbSeam)}, role: "back_center_princess", saCm: saCm, grainAngle: grainAngle});
    sbSeam = cubicBezier(bpTop, [bx + 1.2, pyAdd(armD, 2)], [bx + 1, bLen * 0.72], [bx + 0.9, bLen], 16);
    sbPts = pyAdd([bpTop, [bBust, armD], [bWaist + 0.9, bLen]], pyList(pyReversed(sbSeam)));
    sbMinX = pyMin((() => { const _r: any[] = []; for (const pt of sbPts) { _r.push(pt[0]); } return _r; })());
    sbPtsN = (() => { const _r: any[] = []; for (const [x, y] of sbPts) { _r.push([x - sbMinX, y]); } return _r; })();
    sbP = createPatternPiece({name: "Side Back Princess", category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, sewOutline: sbPtsN, cutOutline: offsetPolygon(sbPtsN, saCm, false), grainline: makeGrainline(sbPtsN, grainAngle), seamLengths: {"Back Princess Seam": polylineLength(sbSeam)}, role: "back_side_princess", saCm: saCm, grainAngle: grainAngle});
    return [cfP, sfP, cbP, sbP];
  }

  static draftAsymmetricBodiceFront(m: any, easeBust: any, easeWaist: any, asymType: any, saCm: any = 1.5, grainAngle: any = 0, lengthOffset: any = 0): any {
    let fLen: any, qBust: any, qWaist: any, neckW: any, shX: any, shDrop: any, armD: any, rArm: any, diag: any, rawPts: any, minX: any, pts: any, wrapExt: any, surplice: any;
    fLen = m.frontWaistLen + lengthOffset;
    ;[qBust, qWaist, neckW] = [((m.fullBust + easeBust) / 4) + 0.5, ((m.waist + easeWaist) / 4) + 0.5, (m.neckBase / 6) + 0.5];
    ;[shX, shDrop, armD] = [Math.min(m.shoulderWidth / 2, qBust - 1), 3.8, m.bustDepth - 2.5];
    rArm = cubicBezier([shX, shDrop], [shX - 0.8, armD * 0.6], [qBust * 0.9, armD], [qBust, armD], 14);
    if (pyIn("One-Shoulder", asymType)) {
      diag = cubicBezier([-qBust, armD], [-qBust * 0.3, armD * 0.72], [neckW * 0.4, armD * 0.32], [neckW, 0], 18);
      rawPts = pyAdd(pyAdd(pyAdd(pyList(diag), [[shX, shDrop]]), pyList(pySlice(rArm, 1, undefined))), [[qWaist, fLen], [-qWaist, fLen], [-qBust, armD]]);
      minX = pyMin((() => { const _r: any[] = []; for (const pt of rawPts) { _r.push(pt[0]); } return _r; })());
      pts = (() => { const _r: any[] = []; for (const [x, y] of rawPts) { _r.push([x - minX, y]); } return _r; })();
      return createPatternPiece({name: "One-Shoulder Front Bodice (Full)", category: "Main", cutQty: "Cut 1 (Do NOT Fold)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), grainline: makeGrainline(pts, grainAngle), role: "front_bodice", saCm: saCm, grainAngle: grainAngle});
    }
    wrapExt = qWaist * 0.58;
    surplice = cubicBezier([-wrapExt, fLen], [-wrapExt * 0.25, fLen * 0.55], [neckW * 0.45, fLen * 0.22], [neckW, 0], 18);
    rawPts = pyAdd(pyAdd(pyAdd(pyList(surplice), [[shX, shDrop]]), pyList(pySlice(rArm, 1, undefined))), [[qWaist, fLen], [-wrapExt, fLen]]);
    minX = pyMin((() => { const _r: any[] = []; for (const pt of rawPts) { _r.push(pt[0]); } return _r; })());
    pts = (() => { const _r: any[] = []; for (const [x, y] of rawPts) { _r.push([x - minX, y]); } return _r; })();
    return createPatternPiece({name: "Wrap / Surplice Bodice Front", category: "Main", cutQty: "Cut 2 (Left & Right Overlap)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), internalLines: [[[-minX, fLen * 0.35], [-minX, fLen]]], grainline: makeGrainline(pts, grainAngle), role: "front_bodice", saCm: saCm, grainAngle: grainAngle});
  }

  static draftSkirtPanel(m: any, side: any, easeWaist: any, easeHip: any, skirtLen: any, silhouette: any = "A-Line", grainAngle: any = 0, saCm: any = 1.5, onFold: any = true, skirtMod: any = "Standard Hem"): any {
    let biasAdj: any, qWaist: any, qHip: any, hipD: any, dartW: any, waistX: any, flare: any, hemX: any, cfLen: any, sideHemY: any, slitY: any, slitX: any, rawPts: any, minX: any, pts: any, waistDrop: any, waistEnd: any, sideEnd: any, darts: any, drillHoles: any, dx: any, dLen: any;
    ;[easeHip, skirtLen] = SloperEngine.applyBiasPhysics(easeHip, skirtLen, grainAngle);
    biasAdj = (side === "Front" ? 0.5 : -0.5);
    ;[qWaist, qHip, hipD] = [((m.waist + easeWaist) / 4) + biasAdj, ((m.fullHip + easeHip) / 4) + biasAdj, m.waistToHip];
    dartW = (easeHip >= 0 ? Math.max(0, Math.min(3.2, (qHip - qWaist) * 0.45)) : 0);
    waistX = pyAdd(qWaist, dartW);
    flare = pyGet({"Pencil": -2, "Straight": 0, "Bodycon": -2.5, "Sheath": -1, "A-Line": skirtLen * 0.16, "Fit-and-Flare": skirtLen * 0.28, "Half-Circle": skirtLen * 0.55, "Full-Circle": skirtLen * 0.85, "Ballgown": skirtLen * 0.95, "Gathered / Dirndl": qHip * 0.6, "Pleated": qHip * 0.75, "Mermaid": skirtLen * 0.35, "Wrap": 8, "Tiered": qHip * 0.45}, silhouette, skirtLen * 0.12);
    if (pyIn(silhouette, ["Gathered / Dirndl", "Pleated"])) {
      ;[waistX, dartW, hemX] = [qWaist * 1.75, 0, pyAdd(qWaist * 1.75, 4)];
    } else {
      hemX = pyMax(qHip * 0.78, pyAdd(qHip, flare));
    }
    if (skirtMod === "High-Low Hem") {
      ;[cfLen, sideHemY] = [skirtLen * (side === "Front" ? 0.68 : 1.24), skirtLen * 0.96];
    } else if (skirtMod === "Handkerchief Hem") {
      ;[cfLen, sideHemY] = [skirtLen * 0.82, skirtLen * 1.18];
    } else {
      ;[cfLen, sideHemY] = [skirtLen + 1, skirtLen];
    }
    if ((skirtMod === "Asymmetrical Side Slit" && side === "Front")) {
      ;[slitY, slitX] = [pyMax(pyAdd(hipD, 6), skirtLen * 0.42), qHip * 0.62];
      rawPts = pyAdd(cubicBezier([-waistX, 0], [-waistX * 0.4, 1], [waistX * 0.4, 1], [waistX, 0], 16), [[qHip, hipD], [hemX, skirtLen], [pyAdd(slitX, 2.5), skirtLen], [slitX, slitY], [slitX - 2.5, skirtLen], [-hemX, skirtLen], [-qHip, hipD], [-waistX, 0]]);
      minX = pyMin((() => { const _r: any[] = []; for (const pt of rawPts) { _r.push(pt[0]); } return _r; })());
      pts = (() => { const _r: any[] = []; for (const [x, y] of rawPts) { _r.push([x - minX, y]); } return _r; })();
      return createPatternPiece({name: "Front Skirt (Side Slit, Full)", category: "Main", cutQty: "Cut 1 (Do NOT Fold)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), grainline: makeGrainline(pts, grainAngle), role: "front_skirt", saCm: saCm, grainAngle: grainAngle});
    }
    waistDrop = (side === "Front" ? 1 : 1.2);
    pts = pyList(cubicBezier([0, waistDrop], [waistX * 0.45, waistDrop], [waistX * 0.8, 0.2], [waistX, 0], 12));
    waistEnd = pts.length - 1;
    pts.push(...pySlice(cubicBezier([waistX, 0], [qHip, hipD * 0.35], [qHip, hipD * 0.75], [qHip, hipD], 14), 1, undefined));
    if (silhouette === "Mermaid") {
      pts.push([qHip - 3, Math.min(sideHemY - 10, m.waistToKnee)]);
    }
    pts.push([hemX, sideHemY]);
    sideEnd = pts.length - 1;
    pts.push(...pySlice(cubicBezier([hemX, sideHemY], [hemX * 0.55, (sideHemY + cfLen) * 0.52], [hemX * 0.22, cfLen], [0, cfLen], 14), 1, undefined));
    pts.push(pts[0]);
    ;[darts, drillHoles] = [[], []];
    if (dartW > 0.6) {
      ;[dx, dLen] = [qWaist * 0.45, (side === "Front" ? 10 : 13)];
      darts.push([[dx - (dartW / 2), 0.5], [dx, dLen], [pyAdd(dx, dartW / 2), 0.5]]);
      drillHoles.push([dx, pyAdd(dLen, 1)]);
    }
    return createPatternPiece({name: `${side} Skirt`, category: "Main", cutQty: (onFold ? "Cut 1 on Fold" : "Cut 2"), onFold: onFold, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, onFold), darts: darts, notches: [[qHip, hipD, -1, 0]], drillHoles: drillHoles, grainline: makeGrainline(pts, grainAngle), foldLine: (onFold ? [[0, waistDrop], [0, cfLen]] : null), notes: `${silhouette} | ${skirtMod}`, seamLengths: {[`${side} Skirt Waist`]: polylineLength(pySlice(pts, undefined, waistEnd + 1)), [`${side} Skirt Side Seam`]: polylineLength(pySlice(pts, waistEnd, sideEnd + 1))}, seamIndexRanges: {[`${side} Skirt Waist`]: [0, waistEnd], [`${side} Skirt Side Seam`]: [waistEnd, sideEnd]}, role: (side === "Front" ? "front_skirt" : "back_skirt"), saCm: saCm, grainAngle: grainAngle});
  }

  static draftGodetInsert(skirtLen: any, saCm: any = 1.5): any {
    let gH: any, gW: any, hw: any, hem: any, pts: any;
    ;[gH, gW] = [Math.max(24, skirtLen * 0.55), Math.max(14, skirtLen * 0.26)];
    hw = gW * 0.5;
    hem = cubicBezier([hw, gH], [hw * 0.4, gH + 2.5], [-hw * 0.4, gH + 2.5], [-hw, gH], 12);
    pts = pyAdd(pyAdd([[hw, 0], [gW, gH]], (() => { const _r: any[] = []; for (const [x, y] of pySlice(hem, 1, undefined)) { _r.push([x + hw, y]); } return _r; })()), [[hw, 0]]);
    return createPatternPiece({name: "Skirt Godet Flare Insert", category: "Support", cutQty: "Cut 4 to 6 Panels", onFold: false, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), grainline: makeGrainline(pts, 0), role: "godet", saCm: saCm});
  }

  static draftSleeve(m: any, armscyeCirc: any, sleeveStyle: any, easeBicep: any, saCm: any = 1.5): any {
    let sLen: any, capH: any, bicepW: any, support: any, wristW: any, hw: any, ww: any, capPts: any, capEnd: any, pts: any, capLen: any, slv: any;
    sLen = pyGet({"Cap": 11, "Short": 22, "Elbow": m.armLen * 0.52, "3/4": m.armLen * 0.72, "Long": m.armLen, "Puff": 26, "Bell": m.armLen * 0.78, "Bishop (With Cuff)": m.armLen + 3, "Flutter": 20, "Raglan": m.armLen * 0.82, "Dolman / Batwing": m.armLen * 0.65, "Cold-Shoulder": m.armLen * 0.62}, sleeveStyle, 22);
    ;[capH, bicepW, support] = [Math.max(10, armscyeCirc * 0.3), m.bicep + (Math.max(2, easeBicep)), []];
    if (sleeveStyle === "Puff") {
      bicepW *= 1.38;
      capH = pyAdd(capH, 3.5);
      wristW = bicepW * 0.72;
    } else if (sleeveStyle === "Bell") {
      wristW = bicepW * 1.5;
    } else if (sleeveStyle === "Bishop (With Cuff)") {
      bicepW *= 1.15;
      wristW = bicepW * 1.65;
      support.push(SloperEngine.makeRectSupportPiece("Bishop Sleeve Cuff", m.wrist + 4.5, 9, "Cut 2 (+ Interfacing)", saCm));
    } else if (sleeveStyle === "Flutter") {
      bicepW *= 1.25;
      wristW = bicepW * 1.9;
    } else if (sleeveStyle === "Dolman / Batwing") {
      bicepW *= 1.75;
      capH *= 0.65;
      wristW = m.wrist + 5;
    } else if (sleeveStyle === "Raglan") {
      capH = pyAdd(capH, 9.5);
      wristW = m.wrist + 4;
    } else {
      wristW = (sLen > m.armLen * 0.6 ? m.wrist + 3 : bicepW * 0.88);
    }
    ;[hw, ww] = [bicepW / 2, wristW / 2];
    if (sleeveStyle === "Raglan") {
      capPts = pyAdd(pyList(cubicBezier([-hw, capH], [-hw * 0.55, capH * 0.55], [-3.5, 2], [-2.2, 0], 14)), pyList(cubicBezier([2.2, 0], [3.5, 2], [hw * 0.55, capH * 0.55], [hw, capH], 14)));
    } else if (sleeveStyle === "Cold-Shoulder") {
      capPts = pyAdd(pyAdd(pyList(cubicBezier([-hw, capH], [-hw * 0.75, capH * 0.45], [-hw * 0.42, 4.5], [-hw * 0.32, 6.5], 10)), pySlice(pyList(cubicBezier([-hw * 0.32, 6.5], [0, 12.5], [0, 12.5], [hw * 0.32, 6.5], 10)), 1, undefined)), pySlice(pyList(cubicBezier([hw * 0.32, 6.5], [hw * 0.42, 4.5], [hw * 0.75, capH * 0.45], [hw, capH], 10)), 1, undefined));
    } else {
      capPts = pyAdd(pyList(cubicBezier([-hw, capH], [-hw * 0.65, capH], [-hw * 0.45, 0], [0, 0], 14)), pySlice(pyList(cubicBezier([0, 0], [hw * 0.45, 0], [hw * 0.65, capH], [hw, capH], 14)), 1, undefined));
    }
    capEnd = capPts.length - 1;
    pts = (() => { const _r: any[] = []; for (const [x, y] of pyAdd(capPts, [[ww, sLen], [-ww, sLen], [-hw, capH]])) { _r.push([pyAdd(x, hw), y]); } return _r; })();
    capLen = polylineLength(pySlice(pts, undefined, capEnd + 1));
    slv = createPatternPiece({name: `${sleeveStyle} Sleeve`, category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), grainline: makeGrainline(pts, 0), seamLengths: {"Sleeve Cap": capLen, "Armscye Target": armscyeCirc}, seamIndexRanges: {"Sleeve Cap": [0, capEnd]}, role: "sleeve", saCm: saCm});
    return pyAdd([slv], support);
  }

  static draftBikiniCup(m: any, cupStyle: any, negEasePct: any = -0.1, saCm: any = 0.8): any {
    let cupW: any, cupH: any, darts: any, internalLines: any, halfW: any, bandH: any, pts: any, dartW: any, apexX: any;
    cupW = Math.max(12, ((m.fullBust * 0.195) + ((cupDiffCm(m)) * 0.42)) * (1 + (negEasePct * 0.35)));
    cupH = Math.max(12, (cupW * 0.96) + ((cupDiffCm(m)) * 0.28));
    ;[darts, internalLines] = [[], []];
    if (pyIn("Bandeau", cupStyle)) {
      ;[halfW, bandH] = [((m.fullBust * (1 + negEasePct)) / 4) + 1.5, Math.max(11, cupH * 0.78)];
      pts = pyAdd(pyAdd(pyAdd(cubicBezier([0, 1.5], [halfW * 0.35, 0], [halfW * 0.75, 0], [halfW, 2], 12), [[halfW, bandH - 1.5]]), pySlice(cubicBezier([halfW, bandH - 1.5], [halfW * 0.6, bandH], [halfW * 0.3, bandH], [0, bandH], 12), 1, undefined)), [[0, 1.5]]);
      return createPatternPiece({name: "Bandeau Front Top", category: "Main", cutQty: "Cut 1 on Fold (+1 Lining)", onFold: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, true), grainline: makeGrainline(pts, 0), foldLine: [[0, 1.5], [0, bandH]], role: "bandeau", saCm: saCm});
    }
    if ((pyIn("Balconette", cupStyle) || pyIn("Underwire", cupStyle))) {
      pts = pyAdd(pyAdd(cubicBezier([0, cupH * 0.32], [cupW * 0.35, 0], [cupW * 0.75, 0], [cupW, cupH * 0.25], 12), pySlice(cubicBezier([cupW, cupH * 0.25], [cupW * 1.02, cupH * 0.75], [cupW * 0.72, cupH], [cupW * 0.5, cupH], 12), 1, undefined)), pySlice(cubicBezier([cupW * 0.5, cupH], [cupW * 0.22, cupH], [-0.4, cupH * 0.75], [0, cupH * 0.32], 12), 1, undefined));
      dartW = Math.max(1.8, (cupDiffCm(m)) * 0.45);
      darts.push([[(cupW * 0.5) - (dartW * 0.5), cupH], [cupW * 0.5, cupH * 0.48], [(cupW * 0.5) + (dartW * 0.5), cupH]]);
      return createPatternPiece({name: "Balconette / Underwire Cup", category: "Main", cutQty: "Cut 2 Main + 2 Lining", onFold: false, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), darts: darts, grainline: makeGrainline(pts, 0), role: "cup", saCm: saCm});
    }
    apexX = cupW * 0.48;
    pts = pyAdd(pyAdd(cubicBezier([apexX, 0], [cupW * 0.72, cupH * 0.38], [cupW * 0.94, cupH * 0.72], [cupW, cupH], 14), [[0, cupH]]), pySlice(cubicBezier([0, cupH], [cupW * 0.1, cupH * 0.65], [cupW * 0.28, cupH * 0.32], [apexX, 0], 14), 1, undefined));
    if ((pyIn("Triangle", cupStyle) && !pyIn("Bralette", cupStyle))) {
      internalLines.push([[0.5, cupH - 1.8], [cupW - 0.5, cupH - 1.8]]);
    } else {
      dartW = Math.max(1.4, (cupDiffCm(m)) * 0.35);
      darts.push([[apexX - (dartW * 0.5), cupH], [apexX, cupH * 0.52], [apexX + (dartW * 0.5), cupH]]);
    }
    return createPatternPiece({name: `${cupStyle} Cup`, category: "Main", cutQty: "Cut 2 Main + 2 Lining", onFold: false, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, false), darts: darts, internalLines: internalLines, grainline: makeGrainline(pts, 0), role: "cup", saCm: saCm});
  }

  static draftUnderwearBottoms(m: any, styleName: any, coverage: any, fastening: any, negEasePct: any = -0.14, saCm: any = 0.7): any {
    let isHw: any, isBs: any, isTh: any, isCh: any, isHc: any, isTie: any, qHip: any, qWaist: any, halfGus: any, fr: any, br: any, topX: any, sideLen: any, fTop: any, fSb: any, fLeg: any, fPts: any, fp: any, bTop: any, bSb: any, bLeg: any, bGus: any, bPts: any, bp: any, gusLen: any, gPts: any, gp: any;
    ;[isHw, isBs, isTh, isCh, isHc] = [(pyIn("High-Waisted", styleName) || pyIn("High-Waist", styleName)), (pyIn("Boyshort", styleName) || coverage === "Boyshort"), (pyIn("Thong", styleName) || coverage === "Thong / G-String"), (pyIn("Cheeky", styleName) || coverage === "Cheeky / Brazilian"), coverage === "High-Cut Leg (80s)"];
    isTie = (pyIn("Tie-Side", styleName) || pyIn("Tie-Sides", fastening) || pyIn("O-Ring", fastening));
    ;[qHip, qWaist, halfGus] = [(m.fullHip * (1 + negEasePct)) / 4, (m.waist * (1 + negEasePct)) / 4, m.gussetWidth / 2];
    if (truthy(isHw)) {
      ;[fr, br, topX, sideLen] = [m.crotchLength * 0.44, m.crotchLength * 0.46, qWaist, m.waistToHip * 0.58];
    } else if (truthy(isBs)) {
      ;[fr, br, topX, sideLen] = [m.crotchLength * 0.34, m.crotchLength * 0.37, qHip * 0.94, m.waistToHip * 0.78];
    } else if (isTie) {
      ;[fr, br, topX, sideLen] = [m.crotchLength * 0.29, m.crotchLength * 0.32, qHip * 0.86, 2];
    } else {
      ;[fr, br, topX, sideLen] = [m.crotchLength * 0.32, m.crotchLength * 0.35, qHip * 0.92, (!(truthy(isHc)) ? 4.5 : 2.8)];
    }
    fTop = cubicBezier([0, (!(truthy(isHw)) ? 1.5 : 0.8)], [topX * 0.45, (!(truthy(isHw)) ? 1.5 : 0.8)], [topX * 0.8, 0.2], [topX, 0], 12);
    fSb = [pyAdd(topX, (truthy(isHw) ? 1.2 : 0)), sideLen];
    fLeg = (truthy(isBs) ? cubicBezier(fSb, [(fSb[0]) - 1, pyAdd(fr, 2)], [pyAdd(halfGus, 3), pyAdd(fr, 1)], [halfGus, fr], 14) : cubicBezier(fSb, [(fSb[0]) * 0.72, pyAdd(sideLen, 2.5)], [pyAdd(halfGus, (topX - halfGus) * ((truthy(isHc) ? 0.28 : 0.42))), pyAdd(sideLen, (fr - sideLen) * ((truthy(isHc) ? 0.45 : 0.62)))], [halfGus, fr], 16));
    fPts = pyAdd(pyAdd(pyAdd(pyList(fTop), [fSb]), pyList(pySlice(fLeg, 1, undefined))), [[0, fr], fTop[0]]);
    fp = createPatternPiece({name: "Bottoms Front Panel", category: "Main", cutQty: "Cut 1 on Fold (+ Lining)", onFold: true, sewOutline: fPts, cutOutline: offsetPolygon(fPts, saCm, true), grainline: makeGrainline(fPts, 0), foldLine: [[0, 1.2], [0, fr]], seamLengths: {"Front Leg Opening (half)": polylineLength(fLeg), "Front Waist (half)": polylineLength(fTop)}, role: "front_bottom", saCm: saCm});
    bTop = cubicBezier([0, 0.8], [topX * 0.45, 0.8], [topX * 0.8, 0.2], [topX, 0], 12);
    bSb = [pyAdd(topX, (truthy(isHw) ? 1.2 : 0)), sideLen];
    if (truthy(isTh)) {
      bLeg = cubicBezier(bSb, [topX * 0.35, pyAdd(sideLen, 2)], [halfGus * 0.65, br * 0.55], [halfGus * 0.75, br], 16);
    } else if (truthy(isCh)) {
      bLeg = cubicBezier(bSb, [(bSb[0]) * 0.75, pyAdd(sideLen, 4)], [pyAdd(halfGus, 2.5), br * 0.75], [halfGus, br], 16);
    } else if (truthy(isBs)) {
      bLeg = cubicBezier(bSb, [(bSb[0]) - 0.5, pyAdd(br, 3)], [pyAdd(halfGus, 4), pyAdd(br, 2)], [halfGus, br], 16);
    } else {
      bLeg = cubicBezier(bSb, [(bSb[0]) * 0.96, pyAdd(sideLen, (br - sideLen) * 0.55)], [pyAdd(halfGus, 6.5), pyAdd(br, 0.5)], [halfGus, br], 16);
    }
    bGus = (truthy(isTh) ? halfGus * 0.75 : halfGus);
    bPts = pyAdd(pyAdd(pyAdd(pyList(bTop), [bSb]), pyList(pySlice(bLeg, 1, undefined))), [[0, br], bTop[0]]);
    bp = createPatternPiece({name: "Bottoms Back Panel", category: "Main", cutQty: "Cut 1 on Fold (+ Lining)", onFold: true, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm, true), grainline: makeGrainline(bPts, 0), foldLine: [[0, 0.8], [0, br]], seamLengths: {"Back Leg Opening (half)": polylineLength(bLeg), "Back Waist (half)": polylineLength(bTop)}, role: "back_bottom", saCm: saCm});
    gusLen = (!(truthy(isTh)) ? 12 : 11);
    gPts = pyAdd(pyAdd([[0, 0], [halfGus, 0]], pySlice(cubicBezier([halfGus, 0], [halfGus * 0.85, gusLen * 0.45], [halfGus * 0.85, gusLen * 0.65], [bGus, gusLen], 12), 1, undefined)), [[0, gusLen], [0, 0]]);
    gp = createPatternPiece({name: "Crotch Gusset", category: "Support", cutQty: "Cut 1 Main + 1 Lining (On Fold)", onFold: true, sewOutline: gPts, cutOutline: offsetPolygon(gPts, saCm, true), grainline: makeGrainline(gPts, 0), foldLine: [[0, 0], [0, gusLen]], role: "gusset", saCm: saCm});
    return [fp, bp, gp];
  }

  static draftOnePieceSwimsuit(m: any, styleName: any, coverage: any, negEasePct: any = -0.16, saCm: any = 0.8): any {
    let halfTorso: any, qBust: any, qWaist: any, qHip: any, halfGus: any, neckW: any, neckD: any, shX: any, armD: any, waistY: any, legY: any, swX: any, fLeg: any, fPts: any, front: any, bNd: any, isCh: any, bLeg: any, bPts: any, back: any;
    halfTorso = (m.torsoGirth * 0.5) * 0.9;
    ;[qBust, qWaist, qHip, halfGus] = [(m.fullBust * (1 + negEasePct)) / 4, (m.waist * (1 + negEasePct)) / 4, (m.fullHip * (1 + negEasePct)) / 4, m.gussetWidth / 2];
    ;[neckW, neckD] = [(m.neckBase / 6) + 1.5, ((pyIn("Plunge", styleName) || pyIn("Monokini", styleName)) ? 14 : 9)];
    ;[shX, armD, waistY] = [Math.min((m.shoulderWidth / 2) - 2, qBust - 1.5), m.bustDepth - 2.5, halfTorso * 0.56];
    legY = halfTorso * (((pyIn("High-Leg", styleName) || coverage === "High-Cut Leg (80s)") ? 0.68 : 0.76));
    swX = qWaist * ((pyIn("Monokini", styleName) ? 0.72 : 1));
    fLeg = cubicBezier([qHip, legY], [qHip * 0.62, legY + 4], [pyAdd(halfGus, 3.5), halfTorso - 4], [halfGus, halfTorso], 16);
    fPts = pyAdd(pyAdd(pyAdd(pyAdd(pyAdd(cubicBezier([0, neckD], [neckW * 0.5, neckD], [neckW, neckD * 0.4], [neckW, 0], 12), [[shX, 2.5]]), pySlice(cubicBezier([shX, 2.5], [shX - 1.5, armD * 0.65], [qBust * 0.85, armD], [qBust, armD], 14), 1, undefined)), pySlice(cubicBezier([qBust, armD], [swX, waistY * 0.85], [swX, waistY], [qHip, legY], 14), 1, undefined)), pySlice(fLeg, 1, undefined)), [[0, halfTorso], [0, neckD]]);
    front = createPatternPiece({name: "One-Piece Front Panel", category: "Main", cutQty: "Cut 1 on Fold (+ Lining)", onFold: true, sewOutline: fPts, cutOutline: offsetPolygon(fPts, saCm, true), grainline: makeGrainline(fPts, 0), foldLine: [[0, neckD], [0, halfTorso]], seamLengths: {"Front Leg Opening (half)": polylineLength(fLeg)}, role: "front_onepiece", saCm: saCm});
    bNd = pyAdd(armD, 7.5);
    isCh = pyIn(coverage, ["Cheeky / Brazilian", "Thong / G-String"]);
    bLeg = cubicBezier([qHip, legY], [qHip * (isCh ? 0.7 : 0.94), legY + ((halfTorso - legY) * 0.55)], [pyAdd(halfGus, (isCh ? 2.5 : 6)), halfTorso + 0.5], [halfGus, halfTorso], 16);
    bPts = pyAdd(pyAdd(pyAdd(pyAdd(cubicBezier([0, bNd], [neckW * 0.6, bNd], [shX - 1, bNd * 0.55], [shX, 2.5], 14), pySlice(cubicBezier([shX, 2.5], [shX, armD * 0.65], [qBust * 0.9, armD], [qBust, armD], 14), 1, undefined)), pySlice(cubicBezier([qBust, armD], [swX, waistY], [qHip, legY], [qHip, legY], 10), 1, undefined)), pySlice(bLeg, 1, undefined)), [[0, halfTorso], [0, bNd]]);
    back = createPatternPiece({name: "One-Piece Back Panel", category: "Main", cutQty: "Cut 1 on Fold (+ Lining)", onFold: true, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm, true), grainline: makeGrainline(bPts, 0), foldLine: [[0, bNd], [0, halfTorso]], seamLengths: {"Back Leg Opening (half)": polylineLength(bLeg), "Elastic Cut: Each Leg Opening (86%)": ((polylineLength(fLeg)) + (polylineLength(bLeg))) * 0.86}, role: "back_onepiece", saCm: saCm});
    return [front, back, SloperEngine.makeRectSupportPiece("Crotch Gusset Liner", halfGus, 12, "Cut 1 on Fold", saCm, true)];
  }

  static generateFasteningAndStrapPieces(m: any, strapStyle: any, fastening: any, hasTop: any, hasBottom: any, saCm: any = 0.7): any {
    let support: any, ubLen: any;
    ;[support, ubLen] = [[], m.underbust * 0.88];
    if (hasTop) {
      if (pyIn("Spaghetti", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("Halter String Ties", 52, 3, "Cut 2 (Tube-Turn)", 0));
      } else if (pyIn("Adjustable", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("Adjustable Straps", 44, 2.8, "Cut 2 (+Rings/Sliders)", 0));
      } else if (pyIn("Cross-Back", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("Cross-Back Straps", 54, 3.2, "Cut 2", 0));
      } else if (pyIn("Fixed Wide", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("Fixed Wide Straps", 36, 5, "Cut 2 (+ Elastic)", saCm));
      } else if (pyIn("One-Shoulder", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("One-Shoulder Strap", 38, 6, "Cut 1 (+ Elastic)", saCm));
      } else if (pyIn("Multi-Way", strapStyle)) {
        support.push(SloperEngine.makeRectSupportPiece("Multi-Way Wrap Ties", 115, 3.5, "Cut 2 Long Ties", 0));
      }
      if (pyIn("String Tie-Back", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Underbust Back Tie", pyAdd(ubLen, 55), 3.2, "Cut 1 Continuous Tie", 0));
      } else if (pyIn("G-Hook", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Underbust Band (G-Hook)", pyAdd(ubLen, 3), 6, "Cut 2 (+ G-Hook)", saCm));
      } else if (pyIn("Hook-and-Eye", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Underbust Band (Hook-Eye)", ubLen - 3, 6.5, "Cut 1 (+ Tape)", saCm));
      } else if (pyIn("Front Tie", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Center-Front Tie Cords", 45, 3, "Cut 2 Ties", 0));
      } else if (pyIn("Pullover", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Pull-On Underbust Band", ubLen, 6.5, "Cut 1 on Fold", saCm, true));
      }
    }
    if (hasBottom) {
      if (pyIn("Tie-Sides", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("Bottoms Side Ties", 42, 2.8, "Cut 4 Tie Cords", 0));
      } else if (pyIn("O-Ring", fastening)) {
        support.push(SloperEngine.makeRectSupportPiece("O-Ring Side Tabs", 8, 4, "Cut 4 Tabs (+2 O-Rings)", saCm));
      }
    }
    return support;
  }

  static makeRectSupportPiece(name: any, widthCm: any, heightCm: any, cutQty: any, saCm: any, onFold: any = false, grainAngle: any = 0, notes: any = ""): any {
    let pts: any;
    pts = [[0, 0], [widthCm, 0], [widthCm, heightCm], [0, heightCm], [0, 0]];
    return createPatternPiece({name: name, category: "Support", cutQty: cutQty, onFold: onFold, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, onFold), grainline: makeGrainline(pts, grainAngle), foldLine: (onFold ? [[0, 0], [0, heightCm]] : null), notes: notes, saCm: saCm, grainAngle: grainAngle});
  }

  static makeNeckFacing(bodice: any, widthCm: any = 4.5, saCm: any = 1): any {
    let neckPts: any, pt: any, pts: any;
    neckPts = [];
    for (pt of bodice.sewOutline) {
      neckPts.push(pt);
      if ((Math.abs(pt[1]) < 0.001 && neckPts.length >= 2)) {
        break;
      }
    }
    if (neckPts.length < 2) {
      neckPts = pySlice(bodice.sewOutline, undefined, 4);
    }
    pts = pyAdd(pyAdd(pyList(neckPts), (() => { const _r: any[] = []; for (const [x, y] of pyReversed(neckPts)) { _r.push([x, y + widthCm]); } return _r; })()), [neckPts[0]]);
    return createPatternPiece({name: `${bodice.name} Neck Facing`, category: "Support", cutQty: `${bodice.cutQty} (+ Interfacing)`, onFold: bodice.onFold, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, bodice.onFold), grainline: makeGrainline(pts, 0), foldLine: (bodice.onFold ? [[0, (neckPts[0])[1]], [0, ((neckPts[0])[1]) + widthCm]] : null), saCm: saCm});
  }

}

