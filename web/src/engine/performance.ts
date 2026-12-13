// GENERATED from Clothes_Designer_v8.py by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { createCutoutFeature } from './factories';
import { cubicBezier, makeGrainline, polylineLength } from './geometry';
import { offsetPolygon, recomputePieceGeometry } from './polygon';
import { pyAdd, pyFmt, pyGet, pyIn, pyList, pyMin, pySlice } from './pyrt';
import { SloperEngine } from './sloper';
import { createPatternPiece } from './types';

export class PerformanceEngine {
  static draftDiamondGusset(name: any, lengthCm: any, widthCm: any, cutQty: any, saCm: any = 0.6, notes: any = ""): any {
    let hl: any, hw: any, pts: any;
    ;[hl, hw] = [lengthCm * 0.5, widthCm * 0.5];
    pts = pyAdd(pyAdd(pyAdd(cubicBezier([hw, 0], [widthCm * 0.78, hl * 0.45], [widthCm, hl * 0.8], [widthCm, hl], 10), pySlice(cubicBezier([widthCm, hl], [widthCm, hl * 1.2], [widthCm * 0.78, hl * 1.55], [hw, lengthCm], 10), 1, undefined)), pySlice(cubicBezier([hw, lengthCm], [widthCm * 0.22, hl * 1.55], [0, hl * 1.2], [0, hl], 10), 1, undefined)), pySlice(cubicBezier([0, hl], [0, hl * 0.8], [widthCm * 0.22, hl * 0.45], [hw, 0], 10), 1, undefined));
    return createPatternPiece({name: name, category: "Support", cutQty: cutQty, onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), grainline: makeGrainline(pts, 0), notes: notes, seamLengths: {"Gusset Side Edge": Math.hypot(hw, hl)}, role: "gusset", saCm: saCm});
  }

  static draftSportsBraOrPoleTop(m: any, style: any, compPct: any, saCm: any = 0.6): any {
    let eb: any, ew: any, isRacer: any, isCage: any, cropOff: any, fb: any, qUb: any, bLen: any, neckW: any, armD: any, bPts: any, bb: any, ubBand: any, pieces: any;
    ;[eb, ew] = [m.fullBust * compPct, m.underbust * compPct];
    isRacer = (pyIn("Racerback", style) || pyIn("Sports Bra", style));
    isCage = (pyIn("Strappy", style) || pyIn("Pole", style));
    cropOff = -((m.frontWaistLen - m.bustDepth) - 6.5);
    fb = SloperEngine.draftBodiceFront(m, eb, ew, (isCage ? "Sweetheart" : "Scoop"), true, 0, saCm, true, cropOff);
    fb.name = `${style} Front`;
    fb.cutQty = "Cut 1 on Fold Main + 1 Power-Mesh Encapsulation Lining";
    fb.notes = `Compression: ${pyFmt(compPct * 100, ".0f")}% | 6 mm flatlock/serger seams`;
    qUb = (m.underbust * (1 + compPct)) / 4;
    bLen = m.backWaistLen + cropOff;
    neckW = (m.neckBase / 6) + 1;
    armD = m.bustDepth - 4;
    if (isRacer) {
      bPts = pyAdd(pyAdd(pyAdd(cubicBezier([0, 4.5], [neckW * 0.5, 4.5], [neckW, 1.5], [neckW, 0], 10), [[neckW + 3.2, 2]]), pySlice(cubicBezier([neckW + 3.2, 2], [neckW * 0.45, armD * 0.52], [qUb * 0.85, armD], [qUb + 1, armD], 14), 1, undefined)), [[qUb, bLen], [0, bLen], [0, 4.5]]);
      bb = createPatternPiece({name: "Racerback Top Back", category: "Main", cutQty: "Cut 1 on Fold (+ Lining)", onFold: true, sewOutline: bPts, cutOutline: offsetPolygon(bPts, saCm, true), grainline: makeGrainline(bPts, 0), foldLine: [[0, 4.5], [0, bLen]], role: "back_bodice", saCm: saCm});
    } else {
      bb = SloperEngine.draftBodiceBack(m, eb, ew, "Strapless / Bandeau", true, 0, saCm, true, cropOff);
      bb.name = "Pole Top Low Band Back";
    }
    ubBand = SloperEngine.makeRectSupportPiece("Compression Underbust Elastic Band", m.underbust * 0.86, 7, "Cut 1 on Fold (+ 3.5 cm Heavy Plush Elastic)", saCm, true);
    pieces = [fb, bb, ubBand];
    if (isCage) {
      pieces.push(SloperEngine.makeRectSupportPiece("Cage / Cross-Front Elastic Straps", 46, 2.2, "Cut 4 Straps (+ 10 mm Clear Elastic Core)", 0, undefined, undefined, "Anchor to chest neckline & O-rings"));
      pieces.push(SloperEngine.makeRectSupportPiece("Silicone Gripper Trim (Pole Hold)", m.underbust * 0.88, 1.5, "Cut 1 (Sew Inside Underband)", 0));
    }
    return pieces;
  }

  static draftCompressionLeggings(m: any, a: any, style: any, compPct: any, includePockets: any, saCm: any = 0.6): any {
    let isBiker: any, isStirrup: any, sc: any, qW: any, qH: any, cd: any, legLen: any, outLen: any, kneeY: any, fCe: any, bCe: any, fwW: any, bwW: any, fhW: any, bhW: any, fkW: any, bkW: any, faW: any, baW: any, fJ: any, fIn: any, bIn: any, bJ: any, raw: any, mx: any, pts: any, legP: any, wb: any, gus: any, pieces: any;
    isBiker = (pyIn("Biker", style) || pyIn("Skort", style));
    isStirrup = pyIn("Stirrup", style);
    sc = 1 + compPct;
    ;[qW, qH, cd] = [(m.waist * sc) / 4, (m.fullHip * sc) / 4, a.crotchDepth * 0.94];
    legLen = (isBiker ? 22 : a.inseamLen * 0.94);
    outLen = pyAdd(cd, legLen);
    kneeY = pyAdd(cd, a.inseamLen * 0.44);
    ;[fCe, bCe] = [Math.max(2.8, m.fullHip * 0.042), Math.max(5.2, m.fullHip * 0.075)];
    ;[fwW, bwW] = [qW, pyAdd(qW, 0.8)];
    ;[fhW, bhW] = [pyAdd(qH, fCe), pyAdd(qH, bCe)];
    ;[fkW, bkW] = [(a.kneeGirth * sc) * 0.24, (a.kneeGirth * sc) * 0.26];
    ;[faW, baW] = [(isBiker ? (a.thighGirth * sc) * 0.24 : (a.ankleGirth * sc) * 0.24), (isBiker ? (a.thighGirth * sc) * 0.26 : (a.ankleGirth * sc) * 0.26)];
    fJ = cubicBezier([-fwW, 1], [-fwW, cd * 0.68], [-fhW * 0.88, cd], [-fhW, cd], 12);
    fIn = (isBiker ? [[-fhW, cd], [-faW, outLen]] : cubicBezier([-fhW, cd], [-fkW, kneeY], [-fkW, kneeY], [-faW, outLen], 12));
    bIn = (isBiker ? [[baW, outLen], [bhW, cd]] : cubicBezier([baW, outLen], [bkW, kneeY], [bkW, kneeY], [bhW, cd], 12));
    bJ = cubicBezier([bhW, cd], [bhW * 0.85, cd * 0.95], [pyAdd(bwW, 1), cd * 0.55], [bwW, -2.5], 14);
    raw = pyAdd(pyAdd(pyAdd(pyAdd(pyAdd(pyList(fJ), pyList(pySlice(fIn, 1, undefined))), [[baW, outLen]]), pyList(pySlice(bIn, 1, undefined))), pyList(pySlice(bJ, 1, undefined))), [[-fwW, 1]]);
    mx = pyMin((() => { const _r: any[] = []; for (const pt of raw) { _r.push(pt[0]); } return _r; })());
    pts = (() => { const _r: any[] = []; for (const [x, y] of raw) { _r.push([x - mx, pyAdd(y, 2.5)]); } return _r; })();
    legP = createPatternPiece({name: `${style} One-Piece Leg (Zero Outseam)`, category: "Main", cutQty: "Cut 2 (Mirrored, 4-Way Stretch)", onFold: false, isFullWidth: true, sewOutline: pts, cutOutline: offsetPolygon(pts, saCm), internalLines: [[[-mx, 2.5], [-mx, pyAdd(outLen, 2.5)]]], grainline: makeGrainline(pts, 0), notes: `Compression: ${pyFmt(compPct * 100, ".0f")}% | Outseam fold line marked at x=${pyFmt(-mx, ".1f")} cm`, seamLengths: {"Front Inseam": polylineLength(fIn), "Back Inseam": polylineLength(bIn)}, role: "front_pant", saCm: saCm});
    wb = SloperEngine.makeRectSupportPiece("High-Waist Folded Yoga Waistband", m.waist * (sc + 0.02), 18, "Cut 1 (Folded to 9 cm High-Waist)", saCm, undefined, undefined, "Optional internal 1 cm clear elastic at top fold");
    gus = PerformanceEngine.draftDiamondGusset("Diamond Mobility Crotch Gusset", 16, 9.5, "Cut 1 Main + 1 Cotton Liner", saCm, "Eliminates center-crotch seam chafing during splits/squats");
    pieces = [legP, wb, gus];
    if (includePockets) {
      pieces.push(SloperEngine.makeRectSupportPiece("Side Thigh Compression Phone Pocket", 11.5, 20, "Cut 2 (Topstitch Along Outseam)", saCm, undefined, undefined, "Position 14 cm below waistband"));
    }
    if (isStirrup) {
      pieces.push(SloperEngine.makeRectSupportPiece("Heel Foot Stirrup Band", 15, 4, "Cut 2 (Heavy Elastic / Self)", saCm));
    }
    return pieces;
  }

  static draftPerformanceGarment(m: any, a: any, cat: any, style: any, compPct: any, meshYoke: any, scrunchBack: any, pockets: any, saCm: any = 0.6): any {
    let sheerViz: any, opaqueViz: any, pieces: any, bots: any, eb: any, ew: any, fb: any, bb: any, slvs: any, legs: any, armGus: any, qB: any, yPts: any, yoke: any, leo: any, fs: any, bs: any, shorts: any, inner: any;
    sheerViz = {"discipline": "Woven & Knit", "weave": "sheer_mesh"};
    opaqueViz = {"discipline": "Woven & Knit", "weave": "knit"};
    if (cat === "Pole Wear") {
      if (pyIn("Monokini", style)) {
        pieces = SloperEngine.draftOnePieceSwimsuit(m, "Cut-Out Monokini", "High-Cut Leg (80s)", compPct, saCm);
        ((pieces[0]).cutouts).push(createCutoutFeature({shape: "Side-Waist / Rib", cxCm: 14, cyCm: 34, widthCm: 9, heightCm: 12, angleDeg: 0, edgeFinish: "10 mm Swim Elastic"}));
        recomputePieceGeometry(pieces[0]);
        pieces.push(PerformanceEngine.draftDiamondGusset("Pole Inversion Crotch Gusset", 13, 7.5, "Cut 1 Main + 1 Liner", saCm));
        return pieces;
      }
      if (pyIn("Garters", style)) {
        return [SloperEngine.makeRectSupportPiece("Silicone-Grip Pole Thigh Garter", a.thighGirth * 0.88, 4.5, "Cut 2 (+ Silicone Gripper Elastic)", saCm), SloperEngine.makeRectSupportPiece("Adjustable Leg Harness Straps", 34, 2, "Cut 4 (+ 4x O-Rings & Sliders)", 0)];
      }
      pieces = [];
      if ((pyIn("Top", style) || pyIn("Set", style))) {
        pieces.push(...PerformanceEngine.draftSportsBraOrPoleTop(m, style, compPct, saCm));
      }
      if ((pyIn("Shorts", style) || pyIn("Set", style))) {
        bots = SloperEngine.draftUnderwearBottoms(m, "High-Waisted Retro Bikini Set", "Cheeky / Brazilian", "Pullover / Pull-On (Elasticated)", compPct, saCm);
        if ((scrunchBack || pyIn("Scrunch", style))) {
          (bots[1]).onFold = false;
          (bots[1]).cutQty = "Cut 2 (CB Ruched Scrunch Seam + 10 cm Stretched Elastic)";
          (bots[1]).notes = "Stretch 10 cm of 6 mm elastic along CB seam to create scrunch gather";
        }
        pieces.push(...bots);
      }
      return pieces;
    }
    if (cat === "Aerial & Acro") {
      if (pyIn("Unitard", style)) {
        ;[eb, ew] = [m.fullBust * compPct, m.waist * compPct];
        fb = SloperEngine.draftBodiceFront(m, eb, ew, "Crew", false, 0, saCm, true);
        bb = SloperEngine.draftBodiceBack(m, eb, ew, "Crew", false, 0, saCm, false);
        ;[fb.name, bb.name] = ["Aerial Unitard Front Bodice", "Aerial Unitard Back Bodice (CB Zip)"];
        slvs = SloperEngine.draftSleeve(m, pyAdd(pyGet(fb.seamLengths, "Front Armhole", 20), pyGet(bb.seamLengths, "Back Armhole", 20)), "Long", -3, saCm);
        legs = PerformanceEngine.draftCompressionLeggings(m, a, "Aerial Unitard Stirrup Leg", compPct, false, saCm);
        armGus = PerformanceEngine.draftDiamondGusset("Underarm Aerial Reach Gusset", 14, 7.5, "Cut 2 (Set Into Underarm Seam)", saCm, "Prevents sleeve pull during overhead silks/lyra hangs");
        return pyAdd(pyAdd(pyAdd([fb, bb], slvs), legs), [armGus]);
      }
      pieces = SloperEngine.draftOnePieceSwimsuit(m, "Classic One-Piece Maillot", "Full Coverage", compPct, saCm);
      ;[(pieces[0]).vizOverride, (pieces[1]).vizOverride] = [opaqueViz, opaqueViz];
      if ((pyIn("Illusion-Mesh", style) || meshYoke)) {
        (pieces[0]).name = "Leotard Front Lower (Opaque Spandex)";
        qB = (m.fullBust * (1 + compPct)) / 4;
        yPts = [[0, 4], [7, 0], [14.5, 2.5], [qB, 16.5], [0, 19.5], [0, 4]];
        yoke = createPatternPiece({name: "Illusion Power-Mesh Chest Yoke", category: "Main", cutQty: "Cut 1 on Fold (4-Way Power Mesh)", onFold: true, sewOutline: yPts, cutOutline: offsetPolygon(yPts, saCm, true), grainline: makeGrainline(yPts, 0), foldLine: [[0, 4], [0, 19.5]], notes: "Match stretch direction with opaque bodice", role: "front_mesh_yoke", vizOverride: sheerViz, saCm: saCm});
        pieces.splice(1, 0, yoke);
      }
      if (pyIn("Back-Protection", style)) {
        (pieces[1]).cutQty = "Cut 2 on Fold (Double-Layer Silks Burn Protection)";
        (pieces[1]).notes = "Reinforced double-layer back & waist to protect against aerial silk wraps";
      }
      pieces.push(PerformanceEngine.draftDiamondGusset("Aerial Split Mobility Gusset", 14, 8, "Cut 1 Main + 1 Cotton Liner", saCm));
      return pieces;
    }
    if (cat === "Dance & Lyrical") {
      if (pyIn("Lyrical", style)) {
        leo = SloperEngine.draftOnePieceSwimsuit(m, "Classic One-Piece Maillot", "Full Coverage", compPct, saCm);
        ;[(leo[0]).vizOverride, (leo[1]).vizOverride] = [opaqueViz, opaqueViz];
        fs = SloperEngine.draftSkirtPanel(m, "Front", 0, 8, 42, "Half-Circle", 45, saCm, true, "High-Low Hem");
        bs = SloperEngine.draftSkirtPanel(m, "Back", 0, 8, 42, "Half-Circle", 45, saCm, true, "High-Low Hem");
        ;[fs.name, bs.name] = ["Lyrical Sheer Mesh Skirt Front", "Lyrical Sheer Mesh Skirt Back"];
        ;[fs.vizOverride, bs.vizOverride] = [sheerViz, sheerViz];
        return pyAdd(leo, [fs, bs]);
      }
      if (pyIn("Contemporary", style)) {
        fb = SloperEngine.draftBodiceFront(m, 6, 6, "Cowl (Bias Drape)", true, 45, saCm, true, -6);
        bb = SloperEngine.draftBodiceBack(m, 6, 6, "Scoop", true, 0, saCm, true, -6);
        shorts = SloperEngine.draftUnderwearBottoms(m, "Boyshorts", "Boyshort", "Pullover / Pull-On (Elasticated)", compPct, saCm);
        return pyAdd([fb, bb], shorts);
      }
      leo = SloperEngine.draftOnePieceSwimsuit(m, "Classic One-Piece Maillot", "Full Coverage", compPct, saCm);
      ;[(leo[0]).name, (leo[0]).notes] = ["Ballet Pinch-Front Leotard Front", "Add 4 cm center-front vertical gather/pinch"];
      leo.push(SloperEngine.makeRectSupportPiece("Ballet Camisole Straps", 38, 1.8, "Cut 2 (+ 6 mm Swim Elastic)", 0));
      return leo;
    }
    if (pyIn("Sports Bra", style)) {
      return PerformanceEngine.draftSportsBraOrPoleTop(m, style, compPct, saCm);
    }
    if (pyIn("Tennis Skort", style)) {
      fs = SloperEngine.draftSkirtPanel(m, "Front", 0, 6, 36, "Pleated", 0, saCm, true);
      bs = SloperEngine.draftSkirtPanel(m, "Back", 0, 6, 36, "Pleated", 0, saCm, true);
      ;[fs.name, bs.name] = ["Tennis Skort Pleated Front", "Tennis Skort Pleated Back"];
      inner = PerformanceEngine.draftCompressionLeggings(m, a, "Skort Inner Biker Shorts", compPct, pockets, saCm);
      return pyAdd([fs, bs], inner);
    }
    return PerformanceEngine.draftCompressionLeggings(m, a, style, compPct, pockets, saCm);
  }

}

