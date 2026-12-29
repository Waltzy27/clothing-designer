// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { cubicBezier, linspace, makeGrainline, polylineLength } from './geometry';
import { offsetPolygon } from './polygon';
import { pyAdd, pyAny, pyEnumerate, pyGet, pyIn, pyLen, pyList, pyMax, pyMin, pyRange, pyReversed, pySlice, pyStr, truthy } from './pyrt';
import { SloperEngine } from './sloper';
import { createPatternPiece } from './types';

export class AccessoriesEngine {
  static draftHandArmwear(m: any, a: any, style: any, negEase: any = -0.1, saCm: any = 0.6): any {
    let scaleE: any, slvs: any, topW: any, wristW: any, armH: any, hw: any, ww: any, pts: any, isFingerless: any, isMousquetaire: any, palmW: any, forearmW: any, topGirth: any, gloveLen: any, midF: any, palmH: any, fLens: any, halfW: any, fw: any, yBase: any, i: any, fl: any, x0: any, x1: any, xc: any, tipY: any, wristY: any, forearmY: any, topY: any, dxW: any, dxF: any, dxT: any, minX: any, thCx: any, thCy: any, thumbHole: any, internalLines: any, trank: any, pieces: any, thH: any, thW: any, thPts: any;
    scaleE = 1 + negEase;
    if (pyIn("Detachable", style)) {
      slvs = SloperEngine.draftSleeve(m, m.bicep * 1.35, (pyIn("Bishop", style) ? "Bishop (With Cuff)" : "Puff"), 4, 1);
      slvs.push(SloperEngine.makeRectSupportPiece("Upper-Arm Silicone Gripper Band", m.bicep * 0.9, 3, "Cut 2 (+ Silicone Elastic)", 0));
      return slvs;
    }
    if (pyIn("Arm Warmers", style)) {
      ;[topW, wristW, armH] = [m.bicep * scaleE, m.wrist * scaleE, a.gloveLenFromWrist];
      ;[hw, ww] = [topW * 0.5, wristW * 0.5];
      pts = (() => { const _r: any[] = []; for (const [x, y] of [[-ww, 0], [ww, 0], [hw, armH], [-hw, armH], [-ww, 0]]) { _r.push([pyAdd(x, hw), y]); } return _r; })();
      return [createPatternPiece({name: "Arm Warmer Sleeve", category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), internalLines: [[[hw - (ww * 0.3), 4], [hw - (ww * 0.3), 7.5]]], grainline: makeGrainline(pts, 0), role: "accessory_main", saCm: saCm}), SloperEngine.makeRectSupportPiece("Top Gripper Cuff", topW * 0.92, 5, "Cut 2", saCm)];
    }
    ;[isFingerless, isMousquetaire] = [(pyIn("Fingerless", style) || pyIn("Gauntlet", style)), pyIn("Mousquetaire", style)];
    ;[palmW, wristW, forearmW] = [a.palmGirth * scaleE, m.wrist * scaleE, a.forearmGirth * scaleE];
    topGirth = (a.gloveLenFromWrist > 30 ? m.bicep : a.forearmGirth) * scaleE;
    gloveLen = (pyIn("20-Button", style) ? 48 : (pyIn("Opera", style) ? a.gloveLenFromWrist : 28));
    ;[midF, palmH] = [a.middleFingerLen, a.middleFingerLen * 1.15];
    fLens = (truthy(isFingerless) ? [1.8, 1.8, 1.8, 1.6] : [midF * 0.9, midF, midF * 0.93, midF * 0.74]);
    ;[halfW, fw, yBase] = [palmW * 0.5, (palmW * 0.5) / 4, midF + 1];
    pts = [[0, yBase]];
    for ([i, fl] of pyEnumerate(pyAdd(fLens, pyList(pyReversed(fLens))))) {
      ;[x0, x1, xc, tipY] = [i * fw, (i + 1) * fw, (i + 0.5) * fw, yBase - fl];
      pts.push(...cubicBezier([pyAdd(x0, 0.15), yBase], [pyAdd(x0, 0.1), pyAdd(tipY, 1.2)], [pyAdd(x0, 0.25), tipY], [xc, tipY], 6));
      pts.push(...pySlice(cubicBezier([xc, tipY], [x1 - 0.25, tipY], [x1 - 0.1, pyAdd(tipY, 1.2)], [x1 - 0.15, yBase], 6), 1, undefined));
    }
    ;[wristY, forearmY, topY] = [pyAdd(yBase, palmH), pyAdd(pyAdd(yBase, palmH), gloveLen * 0.48), pyAdd(pyAdd(yBase, palmH), gloveLen)];
    ;[dxW, dxF, dxT] = [(palmW - wristW) * 0.5, (palmW - forearmW) * 0.5, (palmW - topGirth) * 0.5];
    pts.push(...pySlice(cubicBezier([palmW, yBase], [palmW - (dxW * 0.5), wristY * 0.75], [palmW - dxW, wristY], [palmW - dxW, wristY], 8), 1, undefined));
    pts.push(...pySlice(cubicBezier([palmW - dxW, wristY], [palmW - dxF, forearmY], [palmW - dxT, topY * 0.85], [palmW - dxT, topY], 10), 1, undefined));
    pts.push([dxT, topY]);
    pts.push(...pySlice(cubicBezier([dxT, topY], [dxT, topY * 0.85], [dxF, forearmY], [dxW, wristY], 10), 1, undefined));
    pts.push(...pySlice(cubicBezier([dxW, wristY], [dxW * 0.5, wristY * 0.75], [0, yBase], [0, yBase], 8), 1, undefined));
    minX = pyMin((() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })());
    pts = (() => { const _r: any[] = []; for (const [x, y] of pts) { _r.push([x - minX, y]); } return _r; })();
    ;[thCx, thCy] = [(fw * 1.4) - minX, pyAdd(yBase, palmH * 0.52)];
    thumbHole = (() => { const _r: any[] = []; for (const a of linspace(0, 2 * Math.PI, 20, true)) { _r.push([pyAdd(thCx, 1.6 * (Math.cos(a))), pyAdd(thCy, 2.6 * (Math.sin(a)))]); } return _r; })();
    internalLines = pyAdd([pyAdd(thumbHole, [thumbHole[0]])], (truthy(isMousquetaire) ? [[[(halfW * 0.5) - minX, wristY - 2], [(halfW * 0.5) - minX, pyAdd(wristY, 5.5)]]] : []));
    trank = createPatternPiece({name: `${style} Main Trank`, category: "Main", cutQty: "Cut 2 (Left & Right Mirrored)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), internalLines: internalLines, grainline: makeGrainline(pts, 0), seamLengths: {"Upper Arm Hem": topGirth, "Wrist Girth": wristW}, role: "accessory_main", saCm: saCm});
    pieces = [trank];
    if (!(truthy(isFingerless))) {
      ;[thH, thW] = [midF * 1.05, fw * 2.1];
      thPts = pyAdd(pyAdd(pyAdd(cubicBezier([0, thH * 0.65], [0, 0.8], [thW * 0.25, 0], [thW * 0.5, 0], 10), pySlice(cubicBezier([thW * 0.5, 0], [thW * 0.75, 0], [thW, 0.8], [thW, thH * 0.65], 10), 1, undefined)), pySlice(cubicBezier([thW, thH * 0.65], [thW * 1.15, thH * 1.15], [thW * 0.45, thH * 1.35], [0, thH * 0.95], 10), 1, undefined)), [[0, thH * 0.65]]);
      pieces.push(createPatternPiece({name: "Bolton Thumb Piece", category: "Support", cutQty: "Cut 2 (Mirrored)", onFold: false, sewOutline: thPts, cutOutline: offsetPolygon(thPts, saCm), grainline: makeGrainline(thPts, 0), role: "accessory_support", saCm: saCm}));
      pieces.push(SloperEngine.makeRectSupportPiece("Finger Fourchettes", 1.6, midF * 1.05, "Cut 12 (6/Glove)", 0.4));
    }
    pieces.push(SloperEngine.makeRectSupportPiece("Silicone Gripper Band", topGirth * 0.92, 2.2, "Cut 2 (+ Silicone Elastic)", 0));
    return pieces;
  }

  static draftLegwear(m: any, a: any, style: any, negEase: any = -0.14, saCm: any = 0.7): any {
    let sc: any, qW: any, qH: any, fPts: any, bPts: any, pts: any, isSpat: any, isWarmer: any, legH: any, topW: any, midW: any, botW: any, pieces: any;
    sc = 1 + negEase;
    if (pyIn("Garter Belt", style)) {
      ;[qW, qH] = [(m.waist * (1 + (negEase * 0.5))) / 4, (m.highHip * (1 + (negEase * 0.5))) / 4];
      fPts = pyAdd(pyAdd([[0, 0], [qW, 0], [qH, 13]], pySlice(cubicBezier([qH, 13], [qH * 0.5, 16], [qW * 0.3, 18], [0, 18], 12), 1, undefined)), [[0, 0]]);
      bPts = [[0, 0], [qW, 0], [qH, 13], [0, 9.5], [0, 0]];
      return [createPatternPiece({name: "Garter Belt Front", category: "Main", cutQty: "Cut 1 on Fold", onFold: true, sewOutline: fPts, cutOutline: offsetPolygon(fPts, saCm, true), grainline: makeGrainline(fPts, 0), foldLine: [[0, 0], [0, 18]], role: "accessory_front", saCm: saCm}), createPatternPiece({name: "Garter Belt Back", category: "Main", cutQty: "Cut 2 (Hook & Eye)", onFold: false, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm), grainline: makeGrainline(bPts, 0), role: "accessory_back", saCm: saCm}), SloperEngine.makeRectSupportPiece("Garter Suspender Straps", 26, 1.8, "Cut 6 (+ Clips/Sliders)", 0)];
    }
    if (pyIn("Barefoot Sandals", style)) {
      pts = [[5, 0], [10, 13], [0, 13], [5, 0]];
      return [createPatternPiece({name: "Barefoot Sandal Motif", category: "Main", cutQty: "Make 2", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: pts, grainline: makeGrainline(pts, 0), role: "accessory_main", saCm: 0}), SloperEngine.makeRectSupportPiece("Ankle Wrap Ties", a.ankleGirth + 38, 1.5, "Make 2 Pairs", 0)];
    }
    ;[isSpat, isWarmer] = [pyIn("Spats", style), pyIn("Leg Warmers", style)];
    legH = (truthy(isSpat) ? 22 : (truthy(isWarmer) ? 44 : a.inseamLen * 0.9));
    topW = (((truthy(isSpat) ? a.calfGirth : (truthy(isWarmer) ? a.kneeGirth * 1.05 : a.thighGirth))) * sc) * 0.5;
    ;[midW, botW] = [(((truthy(isSpat) ? a.ankleGirth * 1.1 : a.calfGirth)) * sc) * 0.5, (a.ankleGirth * sc) * 0.5];
    pts = (() => { const _r: any[] = []; for (const [x, y] of pyAdd(pyAdd(pyAdd([[-topW, 0], [topW, 0]], pySlice(cubicBezier([topW, 0], [topW * 0.9, legH * 0.42], [midW, legH * 0.65], [botW, legH], 16), 1, undefined)), [[-botW, legH]]), pySlice(cubicBezier([-botW, legH], [-midW, legH * 0.65], [-topW * 0.9, legH * 0.42], [-topW, 0], 16), 1, undefined))) { _r.push([x + topW, y]); } return _r; })();
    pieces = [createPatternPiece({name: `${style} Leg Panel`, category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), grainline: makeGrainline(pts, 0), role: "accessory_main", saCm: saCm})];
    if (pyIn("Thigh-High", style)) {
      pieces.push(...[SloperEngine.makeRectSupportPiece("Silicone Lace Top Band", topW * 1.88, 6.5, "Cut 2", 0), SloperEngine.makeRectSupportPiece("Foot Sole Gusset", 9, 23, "Cut 2", saCm)]);
    } else if ((pyIn("Stirrup", style) || truthy(isSpat))) {
      pieces.push(SloperEngine.makeRectSupportPiece("Under-Foot Elastic Stirrup", 16, 3.2, "Cut 2", 0));
    }
    return pieces;
  }

  static draftOuterwearCape(m: any, a: any, style: any, saCm: any = 1.5): any {
    let fb: any, bb: any, kLen: any, wb: any, rect: any, slv: any, fs: any, isCapelet: any, isFull: any, cLen: any, rNeck: any, rHem: any, arcAngle: any, neckArc: any, hemArc: any, capePts: any, pieces: any, hD: any, hH: any, hPts: any;
    if (pyIn("Bolero", style)) {
      fb = SloperEngine.draftBodiceFront(m, 8, 8, "Scoop", false, 0, saCm, false, -14);
      bb = SloperEngine.draftBodiceBack(m, 8, 8, "Scoop", false, 0, saCm, true, -14);
      ;[fb.name, bb.name] = ["Bolero Front", "Bolero Back"];
      return pyAdd([fb, bb], SloperEngine.draftSleeve(m, pyAdd(pyGet(fb.seamLengths, "Front Armhole", 21), pyGet(bb.seamLengths, "Back Armhole", 21)), "3/4", 5, saCm));
    }
    if (pyIn("Kimono", style)) {
      ;[kLen, wb] = [a.capeLen * 0.88, (m.fullHip + 22) / 4];
      rect = [[0, 0], [wb, 0], [wb, kLen], [0, kLen], [0, 0]];
      fb = createPatternPiece({name: "Kimono Front", category: "Main", cutQty: "Cut 2", onFold: false, sewOutline: rect, cutOutline: offsetPolygon(rect, saCm), grainline: makeGrainline(rect, 0), role: "front_bodice", saCm: saCm});
      bb = createPatternPiece({name: "Kimono Back", category: "Main", cutQty: "Cut 1 on Fold", onFold: true, sewOutline: rect, cutOutline: offsetPolygon(rect, saCm, true), grainline: makeGrainline(rect, 0), foldLine: [[0, 0], [0, kLen]], role: "back_bodice", saCm: saCm});
      slv = SloperEngine.makeRectSupportPiece("Kimono Wide Sleeve", 46, 42, "Cut 2", saCm);
      ;[slv.category, slv.role] = ["Main", "sleeve"];
      return [fb, bb, slv, SloperEngine.makeRectSupportPiece("Kimono Neck Band", (kLen * 2) + 35, 12, "Cut 1", saCm)];
    }
    if (pyIn("Detachable Overskirt", style)) {
      fs = SloperEngine.draftSkirtPanel(m, "Back", 6, 14, a.capeLen, "Full-Circle", 0, saCm, true, "High-Low Hem");
      fs.name = "Detachable Train / Overskirt";
      return [fs, SloperEngine.makeRectSupportPiece("Detachable Waist Belt", m.waist + 10, 7, "Cut 1", saCm)];
    }
    ;[isCapelet, isFull] = [pyIn("Capelet", style), pyIn("Full-Circle", style)];
    cLen = (truthy(isCapelet) ? 38 : a.capeLen);
    rNeck = (m.neckBase + 4) / ((truthy(isFull) ? 2 * Math.PI : Math.PI));
    ;[rHem, arcAngle] = [rNeck + cLen, Math.PI * ((truthy(isFull) ? 0.5 : 0.42))];
    neckArc = (() => { const _r: any[] = []; for (const t of linspace(0, arcAngle, 16, true)) { _r.push([rNeck * (Math.sin(t)), (rNeck * (Math.cos(t))) - rNeck]); } return _r; })();
    hemArc = (() => { const _r: any[] = []; for (const t of linspace(arcAngle, 0, 24, true)) { _r.push([rHem * (Math.sin(t)), (rHem * (Math.cos(t))) - rNeck]); } return _r; })();
    capePts = pyAdd(pyAdd(neckArc, hemArc), [neckArc[0]]);
    pieces = [createPatternPiece({name: `${style} Main Panel`, category: "Main", cutQty: (truthy(isFull) ? "Cut 2 on Fold" : "Cut 1 Back + 2 Front"), onFold: true, sewOutline: capePts, cutOutline: offsetPolygon(capePts, saCm, true), grainline: makeGrainline(capePts, 0), foldLine: [[0, 0], [0, cLen]], role: "accessory_main", saCm: saCm})];
    if (pyIn("Hooded", style)) {
      ;[hD, hH] = [a.crownDepth + 9, (a.headCirc * 0.58) + 5];
      hPts = pyAdd(pyAdd(pyAdd([[0, 0]], pySlice(cubicBezier([0, 0], [hD * 0.75, -1.5], [hD, hH * 0.25], [hD, hH * 0.65], 14), 1, undefined)), pySlice(cubicBezier([hD, hH * 0.65], [hD * 0.85, hH], [hD * 0.35, hH], [0, hH * 0.92], 12), 1, undefined)), [[0, 0]]);
      pieces.push(...[createPatternPiece({name: "3-Piece Hood Side", category: "Support", cutQty: "Cut 2 + 2 Lining", onFold: false, sewOutline: hPts, cutOutline: offsetPolygon(hPts, saCm), grainline: makeGrainline(hPts, 0), role: "accessory_support", saCm: saCm}), SloperEngine.makeRectSupportPiece("Hood Center Gusset", 10, hH * 1.15, "Cut 1 + 1 Lining", saCm)]);
    }
    return pieces;
  }

  static draftCorsetAndHarness(m: any, a: any, style: any, saCm: any = 1.2): any {
    let wl: any, pts: any, sw: any, pieces: any, isOb: any, isCin: any, nHalf: any, targetW: any, halfTop: any, halfW: any, halfBot: any, aboveW: any, belowW: any, totH: any, i: any, wtW: any, tpW: any, btW: any, ytl: any, ytr: any, ybl: any, ybr: any, hwt: any, hww: any, hwb: any, rawPts: any, mx: any, drills: any;
    if (pyIn("Obi Belt", style)) {
      wl = m.waist + 6;
      pts = pyAdd(pyAdd(pyAdd(pyAdd([[0, 0]], pySlice(cubicBezier([0, 0], [wl * 0.25, 0], [wl * 0.42, 2], [wl * 0.5, 4], 12), 1, undefined)), [[wl * 0.5, 11]]), pySlice(cubicBezier([wl * 0.5, 11], [wl * 0.42, 13], [wl * 0.25, 15], [0, 15], 12), 1, undefined)), [[0, 0]]);
      return [createPatternPiece({name: "Obi Belt Sash", category: "Main", cutQty: "Cut 2 on Fold", onFold: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, true), grainline: makeGrainline(pts, 0), foldLine: [[0, 0], [0, 15]], role: "accessory_main", saCm: saCm}), SloperEngine.makeRectSupportPiece("Obi Wrap Ties", 105, 7.5, "Cut 4", saCm)];
    }
    if (pyIn("Harness", style)) {
      sw = 2.4;
      pieces = [SloperEngine.makeRectSupportPiece("Harness Waist Belt", m.waist + 12, sw, "Cut 1 (+ Buckle)", 0), SloperEngine.makeRectSupportPiece("Harness Underbust Strap", m.underbust + 10, sw, "Cut 1", 0), SloperEngine.makeRectSupportPiece("Harness Chest Straps", m.frontWaistLen * 1.85, sw, "Cut 2 (+ O-Rings)", 0)];
      if ((pyIn("Thigh", style) || pyIn("Full-Body", style))) {
        pieces.push(...[SloperEngine.makeRectSupportPiece("Harness Thigh Garters", a.thighGirth + 8, sw, "Cut 2 (+ Buckles)", 0), SloperEngine.makeRectSupportPiece("Thigh Connectors", 28, sw, "Cut 4 (+ O-Rings)", 0)]);
      }
      ;[(pieces[0]).category, (pieces[0]).role] = ["Main", "accessory_main"];
      return pieces;
    }
    ;[isOb, isCin] = [pyIn("Overbust", style), pyIn("Cincher", style)];
    nHalf = Math.max(3, Math.min(6, Math.floor(a.corsetPanels / 2)));
    targetW = Math.max(48, m.waist - a.waistReduction);
    ;[halfTop, halfW, halfBot] = [(((truthy(isOb) ? m.fullBust - 2 : m.underbust - 1.5)) - 5) * 0.5, (targetW - 5) * 0.5, (((truthy(isCin) ? m.highHip - 1 : m.fullHip - 2)) - 5) * 0.5];
    ;[aboveW, belowW] = [(truthy(isOb) ? m.frontWaistLen * 0.52 : (truthy(isCin) ? 11 : 15)), (truthy(isCin) ? 10 : 15.5)];
    ;[totH, pieces] = [aboveW + belowW, []];
    for (i of pyRange(nHalf)) {
      ;[wtW, tpW, btW] = [halfW / nHalf, (halfTop / nHalf) * (((truthy(isOb) && i === 1) ? 1.18 : 1)), (halfBot / nHalf) * (i === nHalf - 2 ? 1.15 : 1)];
      ;[ytl, ytr] = [((i === 0 && truthy(isOb)) ? 1.5 : (i === 1 ? 0 : 2.2)), ((i === 0 && truthy(isOb)) ? 0 : 2.2)];
      ;[ybl, ybr] = [pyAdd(totH, (i === 0 ? 2.5 : 0)), pyAdd(totH, (i === 0 ? 1 : 0))];
      ;[hwt, hww, hwb] = [tpW * 0.5, wtW * 0.5, btW * 0.5];
      rawPts = pyAdd(pyAdd(pyAdd([[-hwt, ytl], [hwt, ytr]], pySlice(cubicBezier([hwt, ytr], [hww, aboveW * 0.65], [hww, aboveW + (belowW * 0.35)], [hwb, ybr], 14), 1, undefined)), [[-hwb, ybl]]), pySlice(cubicBezier([-hwb, ybl], [-hww, aboveW + (belowW * 0.35)], [-hww, aboveW * 0.65], [-hwt, ytl], 14), 1, undefined));
      mx = pyMin((() => { const _r: any[] = []; for (const pt of rawPts) { _r.push(pt[0]); } return _r; })());
      pts = (() => { const _r: any[] = []; for (const [x, y] of rawPts) { _r.push([x - mx, y]); } return _r; })();
      drills = (i === nHalf - 1 ? (() => { const _r: any[] = []; for (const k of pyRange(12)) { _r.push([(pyMax((() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })())) - 1.2, (ytr + 1.5) + (((ybr - ytr) - 3) * (k / 11))]); } return _r; })() : []);
      pieces.push(createPatternPiece({name: `Corset Panel ${pyStr(i + 1)}`, category: "Main", cutQty: "Cut 2 Shell + 2 Coutil", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), internalLines: [[[0, aboveW], [pyMax((() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })()), aboveW]], [[-mx, ytl + 1.5], [-mx, ybl - 1.5]]], drillHoles: drills, grainline: makeGrainline(pts, 0), role: `corset_p${pyStr(i + 1)}`, saCm: saCm}));
    }
    pieces.push(...[SloperEngine.makeRectSupportPiece("CB Modesty Panel", 12, totH - 1, "Cut 2", saCm), SloperEngine.makeRectSupportPiece("Internal Waist Stay", targetW, 2.5, "Cut 1 Grosgrain", 0)]);
    return pieces;
  }

  static draftHeadwearNeckwear(m: any, a: any, style: any, saCm: any = 1): any {
    let hn: any, r: any, cw: any, ri: any, ro: any, pts: any, vl: any, hw: any, rc: any, cPts: any, crown: any, band: any, bPts: any;
    if ((pyIn("Collar", style) || pyIn("Choker", style))) {
      hn = (m.neckBase * 0.5) + 1;
      if (pyIn("Choker", style)) {
        r = [[0, 0], [hn, 0], [hn, 3.8], [0, 3.8], [0, 0]];
        return [createPatternPiece({name: "Contoured Choker", category: "Main", cutQty: "Cut 2 (+ Clasp)", onFold: true, sewOutline: r, cutOutline: offsetPolygon(r, saCm, true), grainline: makeGrainline(r, 0), foldLine: [[0, 0], [0, 3.8]], role: "accessory_main", saCm: saCm})];
      }
      cw = (pyIn("Medici", style) ? 10.5 : 7.5);
      ri = hn / (Math.PI * 0.65);
      ro = ri + cw;
      pts = pyAdd(pyAdd((() => { const _r: any[] = []; for (const t of linspace(0, Math.PI * 0.65, 16, true)) { _r.push([ri * (Math.sin(t)), ri * (1 - (Math.cos(t)))]); } return _r; })(), (() => { const _r: any[] = []; for (const t of linspace(Math.PI * 0.65, 0, 18, true)) { _r.push([ro * (Math.sin(t)), (ro * (1 - (Math.cos(t)))) + (cw * 0.35)]); } return _r; })()), [[0, 0]]);
      return [createPatternPiece({name: style, category: "Main", cutQty: "Cut 2 on Fold (+ Interfacing)", onFold: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm, true), grainline: makeGrainline(pts, 0), foldLine: [[0, 0], [0, cw * 1.35]], role: "accessory_main", saCm: saCm})];
    }
    if (pyIn("Veil", style)) {
      vl = (pyIn("Cathedral", style) ? 260 : (pyIn("Birdcage", style) ? 45 : (pyIn("Blusher", style) ? 75 : a.veilLen)));
      hw = (pyIn("Birdcage", style) ? 30 : 74);
      pts = pyAdd(pyAdd([[0, 0], [hw, 0]], pySlice(cubicBezier([hw, 0], [hw, vl * 0.72], [hw * 0.65, vl], [0, vl], 20), 1, undefined)), [[0, 0]]);
      return [createPatternPiece({name: style, category: "Main", cutQty: "Cut 1 on Fold (Tulle)", onFold: true, sewOutline: pts, cutOutline: pts, grainline: makeGrainline(pts, 0), foldLine: [[0, 0], [0, vl]], role: "accessory_main", saCm: 0})];
    }
    rc = (a.headCirc + 1.5) / (2 * Math.PI);
    cPts = pyAdd((() => { const _r: any[] = []; for (const t of linspace(0, 2 * Math.PI, 32, true)) { _r.push([rc + (rc * (Math.cos(t))), rc + (rc * (Math.sin(t)))]); } return _r; })(), [[2 * rc, rc]]);
    crown = createPatternPiece({name: `${style} Crown`, category: "Main", cutQty: "Cut 1 + 1 Lining", onFold: false, isFullWidth: true, sewOutline: cPts, cutOutline: offsetPolygon(cPts, saCm), grainline: makeGrainline(cPts, 0), role: "accessory_main", saCm: saCm});
    band = SloperEngine.makeRectSupportPiece("Hat Side Band", a.headCirc + 1.5, 9.5, "Cut 1 + 1 Lining", saCm);
    if (pyIn("Beret", style)) {
      return [crown, band, SloperEngine.makeRectSupportPiece("Beret Headband", a.headCirc, 4.5, "Cut 1 Bias", saCm, undefined, 45)];
    }
    ;[ri, ro] = [rc * 1.05, (rc * 1.05) + a.brimWidth];
    bPts = pyAdd(pyAdd((() => { const _r: any[] = []; for (const t of linspace(0, Math.PI, 20, true)) { _r.push([ri * (Math.sin(t)), ro - (ri * (Math.cos(t)))]); } return _r; })(), (() => { const _r: any[] = []; for (const t of linspace(Math.PI, 0, 24, true)) { _r.push([ro * (Math.sin(t)), ro - (ro * (Math.cos(t)))]); } return _r; })()), [[0, ro - ri]]);
    return [crown, band, createPatternPiece({name: "Sun Hat Brim", category: "Main", cutQty: "Cut 2 on Fold (+ Wire)", onFold: true, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm, true), grainline: makeGrainline(bPts, 0), role: "accessory_support", saCm: saCm})];
  }

  static draftPantsJumpsuit(m: any, a: any, style: any, easeHip: any = 4, saCm: any = 1.5): any {
    let isShort: any, isPal: any, isFl: any, isTight: any, qW: any, qH: any, cd: any, outLen: any, kneeY: any, fce: any, bce: any, khw: any, hhw: any, fhs: any, fix: any, fox: any, fwi: any, fwo: any, fj: any, fin: any, fout: any, fRaw: any, fmx: any, fPts: any, fp: any, bhs: any, bix: any, box: any, bwi: any, bwo: any, bry: any, bj: any, bin: any, bout: any, bRaw: any, bmx: any, bPts: any, bp: any, pieces: any, eb: any, ew: any, fb: any, bb: any;
    ;[isShort, isPal, isFl, isTight] = [(pyIn("Shorts", style) || pyIn("Romper", style)), pyIn("Palazzo", style), pyIn("Flare", style), (pyIn("Catsuit", style) || pyIn("Leotard", style))];
    if (truthy(isTight)) {
      easeHip = -m.fullHip * 0.14;
    }
    if (pyIn("Leotard", style)) {
      return SloperEngine.draftOnePieceSwimsuit(m, "Classic One-Piece Maillot", "Full Coverage", -0.14, 0.8);
    }
    ;[qW, qH, cd] = [(m.waist + (easeHip * 0.5)) / 4, (m.fullHip + easeHip) / 4, a.crotchDepth];
    ;[outLen, kneeY] = [(truthy(isShort) ? pyAdd(cd, 11) : pyAdd(cd, a.inseamLen)), pyAdd(cd, a.inseamLen * 0.45)];
    ;[fce, bce] = [Math.max(3.5, (m.fullHip / 20) * ((truthy(isTight) ? 0.85 : 1))), Math.max(6.5, ((m.fullHip / 10) + 1.5) * ((truthy(isTight) ? 0.85 : 1)))];
    if (truthy(isPal)) {
      ;[khw, hhw] = [qH * 0.72, qH * 0.88];
    } else if (truthy(isFl)) {
      ;[khw, hhw] = [a.kneeGirth * 0.27, qH * 0.8];
    } else if (truthy(isTight)) {
      ;[khw, hhw] = [a.kneeGirth * 0.22, a.ankleGirth * 0.22];
    } else if (truthy(isShort)) {
      ;[khw, hhw] = [(pyAdd(qH, fce)) * 0.52, (pyAdd(qH, fce)) * 0.54];
    } else {
      ;[khw, hhw] = [a.kneeGirth * 0.29, a.ankleGirth * 0.34];
    }
    fhs = (pyAdd(qH, fce)) * 0.5;
    ;[fix, fox] = [-fhs, fhs];
    ;[fwi, fwo] = [pyAdd(fix, fce), pyAdd(pyAdd(pyAdd(fix, fce), qW), (truthy(isTight) ? 0 : 2.2))];
    fj = cubicBezier([fwi, 1], [fwi, cd * 0.72], [fwi - (fce * 0.35), cd], [fix, cd], 14);
    fin = (truthy(isShort) ? [[fix, cd], [-hhw, outLen]] : cubicBezier([fix, cd], [-khw, kneeY], [-khw, kneeY], [-hhw, outLen], 12));
    fout = (truthy(isShort) ? [[hhw, outLen], [fox, cd], [fwo, 0]] : pyAdd(pyList(cubicBezier([hhw, outLen], [khw, kneeY], [fox, cd], [fox, cd], 12)), pySlice(pyList(cubicBezier([fox, cd], [fox, cd * 0.45], [fwo, 0], [fwo, 0], 10)), 1, undefined)));
    fRaw = pyAdd(pyAdd(pyAdd(pyAdd(pyList(fj), pyList(pySlice(fin, 1, undefined))), [[hhw, outLen]]), pyList(pySlice(fout, 1, undefined))), [[fwi, 1]]);
    fmx = pyMin((() => { const _r: any[] = []; for (const pt of fRaw) { _r.push(pt[0]); } return _r; })());
    fPts = (() => { const _r: any[] = []; for (const [x, y] of fRaw) { _r.push([x - fmx, y]); } return _r; })();
    fp = createPatternPiece({name: `${style} Front Leg`, category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, isFullWidth: true, sewOutline: fPts, cutOutline: offsetPolygon(fPts, saCm), grainline: makeGrainline(fPts, 0), seamLengths: {"Front Inseam": polylineLength(fin)}, seamIndexRanges: {"Front Inseam": [fj.length - 1, (fj.length + (pyLen(fin))) - 2]}, role: "front_pant", saCm: saCm});
    bhs = pyAdd((pyAdd(qH, bce)) * 0.5, 0.8);
    ;[bix, box] = [-bhs, bhs];
    ;[bwi, bwo, bry] = [pyAdd(pyAdd(bix, bce), 2), pyAdd(pyAdd(pyAdd(pyAdd(bix, bce), 2), qW), (truthy(isTight) ? 0 : 3)), -3.2];
    bj = cubicBezier([bwi, bry], [bwi - 1.2, cd * 0.65], [bwi - (bce * 0.55), pyAdd(cd, 1)], [bix, pyAdd(cd, 0.8)], 14);
    bin = (truthy(isShort) ? [[bix, pyAdd(cd, 0.8)], [-hhw - 1, outLen]] : cubicBezier([bix, pyAdd(cd, 0.8)], [-khw - 1, kneeY], [-khw - 1, kneeY], [-hhw - 1, outLen], 12));
    bout = (truthy(isShort) ? [[hhw + 1, outLen], [box, cd], [bwo, 0]] : pyAdd(pyList(cubicBezier([hhw + 1, outLen], [khw + 1, kneeY], [box, cd], [box, cd], 12)), pySlice(pyList(cubicBezier([box, cd], [box, cd * 0.45], [bwo, 0], [bwo, 0], 10)), 1, undefined)));
    bRaw = pyAdd(pyAdd(pyAdd(pyAdd(pyList(bj), pyList(pySlice(bin, 1, undefined))), [[hhw + 1, outLen]]), pyList(pySlice(bout, 1, undefined))), [[bwi, bry]]);
    bmx = pyMin((() => { const _r: any[] = []; for (const pt of bRaw) { _r.push(pt[0]); } return _r; })());
    bPts = (() => { const _r: any[] = []; for (const [x, y] of bRaw) { _r.push([x - bmx, y - bry]); } return _r; })();
    bp = createPatternPiece({name: `${style} Back Leg`, category: "Main", cutQty: "Cut 2 (Mirrored)", onFold: false, isFullWidth: true, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm), grainline: makeGrainline(bPts, 0), seamLengths: {"Back Inseam": polylineLength(bin)}, seamIndexRanges: {"Back Inseam": [bj.length - 1, (bj.length + (pyLen(bin))) - 2]}, role: "back_pant", saCm: saCm});
    pieces = [fp, bp];
    if (truthy(pyAny((() => { const _r: any[] = []; for (const k of ["Jumpsuit", "Romper", "Catsuit"]) { _r.push(pyIn(k, style)); } return _r; })()))) {
      ;[eb, ew] = [(truthy(isTight) ? -m.fullBust * 0.14 : 4), (truthy(isTight) ? -m.waist * 0.14 : 3)];
      fb = SloperEngine.draftBodiceFront(m, eb, ew, (!(truthy(isTight)) ? "V-Neck" : "Crew"), !(truthy(isTight)), 0, saCm, true);
      bb = SloperEngine.draftBodiceBack(m, eb, ew, (!(truthy(isTight)) ? "V-Neck" : "Crew"), !(truthy(isTight)), 0, saCm, false);
      pieces = pyAdd([fb, bb], pieces);
      if (truthy(isTight)) {
        pieces.push(...SloperEngine.draftSleeve(m, pyAdd(pyGet(fb.seamLengths, "Front Armhole", 20), pyGet(bb.seamLengths, "Back Armhole", 20)), "Long", -2, saCm));
      }
    } else {
      pieces.push(...[SloperEngine.makeRectSupportPiece("Trouser Waistband", m.waist + 8, 8.5, "Cut 1", saCm), SloperEngine.makeRectSupportPiece("Front Fly Facing", 6.5, 19, "Cut 2", saCm)]);
    }
    return pieces;
  }

}

