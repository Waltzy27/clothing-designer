// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { AccessoriesEngine } from './accessories';
import { formatHardwareAndCutoutBom } from './bom';
import { COMPRESSION_LEVELS, FABRIC_PROFILES, WOVEN_OCCASIONS } from './catalogs';
import { crochetTable } from './crochet';
import { drapexdPhysicsCheatSheet } from './drapexd';
import { createGenerationResult } from './factories';
import { computeLiveSeamDeltas } from './geometry';
import { PerformanceEngine } from './performance';
import { pyAdd, pyAnd, pyAny, pyEnumerate, pyFmt, pyGet, pyIn, pyList, pyMax, pyMin, pyMod, pyNext, pyOr, pyRound, pyStr, truthy } from './pyrt';
import { SloperEngine } from './sloper';

export function resolveLengthCm(m: any, lengthName: any, isTop: any = false): any {
  if (isTop) {
    return pyGet({"Bralette / Crop": -10, "Natural Waist": 0, "High-Hip": 10, "Low-Hip": m.waistToHip, "Tunic": m.waistToHip + 15}, lengthName, 10);
  }
  return pyGet({"Micro-Mini": m.waistToKnee * 0.58, "Mini": m.waistToKnee * 0.74, "Knee": m.waistToKnee, "Midi": m.waistToKnee + 18, "Maxi": m.waistToFloor - 6, "Floor / Gala": m.waistToFloor + 2}, lengthName, m.waistToKnee);
}


export function recomputeResultTablesAndManifest(result: any): any {
  let vp: any, disc: any, bomTxt: any, physTxt: any, cordMm: any, knotSpacing: any, takeup: any, fringeCm: any, autoCords: any, manualCords: any, tieCords: any, baseSpacingCm: any, rowsOut: any, grandTotalM: any, idxP: any, p: any, ext: any, xs: any, ys: any, spanW: any, finLen: any, numCords: any, cutLenCm: any, secTotalM: any, lines: any, tags: any, tagStr: any, k: any, v: any, deltas: any, name: any, a: any, b: any;
  ;[vp, disc] = [result.vizParams, result.discipline];
  bomTxt = formatHardwareAndCutoutBom(result);
  physTxt = drapexdPhysicsCheatSheet(result);
  if ((disc === "Crochet" && truthy(result.pieces))) {
    crochetTable(result, bomTxt, physTxt);
  } else if ((disc === "Macramé" && truthy(result.pieces))) {
    ;[cordMm, knotSpacing, takeup, fringeCm] = [pyGet(vp, "cord_mm", 3), pyGet(vp, "knot_spacing", 1.1), pyGet(vp, "takeup", 4.2), pyGet(vp, "fringe_cm", 10)];
    ;[autoCords, manualCords, tieCords] = [pyGet(vp, "auto_cords", true), pyGet(vp, "manual_cords", 24), pyGet(vp, "tie_strands", 4)];
    baseSpacingCm = pyMax(0.8, ((cordMm / 10) * 4) * knotSpacing);
    ;[rowsOut, grandTotalM] = [[], 0];
    for ([idxP, p] of pyEnumerate(result.pieces)) {
      if (p.category !== "Main") {
        continue;
      }
      ext = pyOr(p.effectiveSewOutline, () => p.sewOutline);
      ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of ext) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of ext) { _r.push(pt[1]); } return _r; })()];
      ;[spanW, finLen] = [((pyMax(xs)) - (pyMin(xs))) * (p.onFold ? 2 : 1), (pyMax(ys)) - (pyMin(ys))];
      numCords = (truthy(autoCords) ? Math.max(6, Math.trunc(pyRound(spanW / baseSpacingCm))) : pyMax(4, manualCords));
      if (pyMod(numCords, 2) !== 0) {
        numCords = pyAdd(numCords, 1);
      }
      if (idxP === 0) {
        ;[vp["pair_spacing_cm"], vp["working_cords"]] = [spanW / (pyMax(1, numCords)), numCords];
      }
      cutLenCm = 2 * (pyAdd(finLen * takeup, fringeCm));
      secTotalM = ((numCords * cutLenCm) / 100) * (((pyIn("Cup", p.name) || pyIn("Cut 2", p.cutQty)) ? 2 : 1));
      grandTotalM = pyAdd(grandTotalM, secTotalM);
      rowsOut.push([p.name, `${pyFmt(spanW, ".1f")}`, `${pyFmt(finLen, ".1f")}`, `${pyStr(numCords)} folded (${pyStr(numCords * 2)} strands)`, `${pyFmt(cutLenCm, ".0f")}`, `${pyFmt(secTotalM, ".1f")}`]);
    }
    grandTotalM = pyAdd(grandTotalM, tieCords * 1.4);
    result.craftTableHeaders = ["Section", "Span Width (cm)", "Finished Len (cm)", "Working Cords (Lark's Head)", "Cut Len / Cord (cm)", "Total Cord (m)"];
    result.craftTableRows = rowsOut;
    result.seamMapText = ((`MACRAMÉ CORD & KNOT ENGINEERING — ${result.styleTitle}
Cord: ${pyFmt(cordMm, ".1f")} mm | Knot: ${pyStr(pyGet(vp, "knot_type", ""))} (Take-Up: ${pyFmt(takeup, ".1f")}x)
Total Cord Required (+10%): ${pyFmt(grandTotalM * 1.1, ".1f")} m (${pyFmt((grandTotalM * 1.1) * 1.0936, ".1f")} yd)`) + bomTxt) + physTxt;
  } else {
    lines = [`=== DRAPEXD / CLO3D LIVE SEAM MANIFEST — ${result.styleTitle} ===`, `Total Pieces: ${pyStr(result.pieces.length)} | DXF Export Units: Millimeters (mm)`, "", "PIECE ZONES, OVERRIDES & SEAM LENGTHS:"];
    for (p of result.pieces) {
      tags = (() => { const _r: any[] = []; for (const t of [p.craftOverride, p.colorOverride, p.weaveOverride]) { if ((truthy(t) && t !== "Default (Global)")) { _r.push(t); } } return _r; })();
      tagStr = (truthy(tags) ? ` [${tags.join(" | ")}]` : "");
      if (truthy(p.seamLengths)) {
        for ([k, v] of Object.entries(p.seamLengths)) {
          lines.push(`  • ${p.name}${tagStr} — ${pyStr(k)}: ${pyFmt(v, ".2f")} cm`);
        }
      } else if (p.notes) {
        lines.push(`  • ${p.name}${tagStr} — ${p.cutQty} (${p.notes})`);
      }
    }
    deltas = computeLiveSeamDeltas(result.pieces);
    if (truthy(deltas)) {
      lines.push("");
      lines.push("MATING SEAM CHECK:");
      for ([name, a, b] of deltas) {
        lines.push(`  • ${pyStr(name)}: ${pyFmt(a, ".2f")} cm vs ${pyFmt(b, ".2f")} cm (Δ ${pyFmt(a - b, "+.2f")} cm)`);
      }
    }
    result.seamMapText = ((lines.join("\n")) + bomTxt) + physTxt;
  }
}


export function generateWovenKnit(m: any, cfg: any): any {
  let occ: any, fab: any, cat: any, style: any, saCm: any, closure: any, strap: any, coverage: any, princessMode: any, skirtMod: any, pieces: any, negPct: any, swimSa: any, isOnePiece: any, hasTop: any, hasBottom: any, lenOff: any, fb: any, bb: any, res: any, neckline: any, sleeve: any, grainAngle: any, easeB: any, easeW: any, easeH: any, sleeveless: any, backOnFold: any, frontOnFold: any, hasBodice: any, hasSkirt: any, silKey: any, armscyeCirc: any, sLen: any;
  ;[occ, fab] = [WOVEN_OCCASIONS[cfg["occasion"]], FABRIC_PROFILES[cfg["fabric"]]];
  ;[cat, style, saCm, closure, strap, coverage] = [cfg["category"], cfg["style"], cfg["sa_cm"], cfg["closure"], cfg["strap"], cfg["coverage"]];
  ;[princessMode, skirtMod] = [pyGet(cfg, "princess_mode", "Standard Darts (No Split)"), pyGet(cfg, "skirt_mod", "Standard Hem")];
  pieces = [];
  if (pyIn(cat, ["Swimwear & Bikinis", "Underwear & Intimates"])) {
    negPct = (fab["neg_pct"] < 0 ? fab["neg_pct"] : (cat === "Swimwear & Bikinis" ? -0.16 : -0.1));
    swimSa = pyMin(saCm, 0.8);
    isOnePiece = pyAny((() => { const _r: any[] = []; for (const k of ["One-Piece", "Monokini"]) { _r.push(pyIn(k, style)); } return _r; })());
    hasTop = pyAnd(!(truthy(isOnePiece)), () => pyAny((() => { const _r: any[] = []; for (const k of ["Bikini Set", "Tankini", "Bralette", "Bra", "Top"]) { _r.push(pyIn(k, style)); } return _r; })()));
    hasBottom = pyAnd(!(truthy(isOnePiece)), () => pyAny((() => { const _r: any[] = []; for (const k of ["Set", "Bottoms", "Briefs", "Cheeky", "Thong", "Boyshorts", "Hipster"]) { _r.push(pyIn(k, style)); } return _r; })()));
    if (truthy(isOnePiece)) {
      pieces.push(...SloperEngine.draftOnePieceSwimsuit(m, style, coverage, negPct, swimSa));
      pieces.push(...SloperEngine.generateFasteningAndStrapPieces(m, strap, closure, true, false, swimSa));
    } else {
      if (truthy(hasTop)) {
        if ((pyIn("Tankini", style) || pyIn("Sporty Crop", style))) {
          lenOff = (pyIn("Crop", style) ? -8 : 8);
          fb = SloperEngine.draftBodiceFront(m, m.fullBust * negPct, m.waist * negPct, "Scoop", true, 0, swimSa, true, lenOff);
          bb = SloperEngine.draftBodiceBack(m, m.fullBust * negPct, m.waist * negPct, "Scoop", true, 0, swimSa, true, lenOff);
          ;[fb.name, bb.name] = [`${pyStr(style)} Front`, `${pyStr(style)} Back`];
          pieces.push(...[fb, bb]);
        } else {
          pieces.push(SloperEngine.draftBikiniCup(m, style, negPct, swimSa));
        }
      }
      if (truthy(hasBottom)) {
        pieces.push(...SloperEngine.draftUnderwearBottoms(m, style, coverage, closure, negPct, swimSa));
      }
      pieces.push(...SloperEngine.generateFasteningAndStrapPieces(m, strap, closure, hasTop, hasBottom, swimSa));
    }
    res = createGenerationResult({discipline: "Woven & Knit", styleTitle: `${pyStr(style)} (${pyStr(cat)})`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": strap, "fastening": closure, "closure": closure, "apex_to_apex": m.apexToApex, "fringe_cm": 0, "tie_strands": 1}});
    recomputeResultTablesAndManifest(res);
    return res;
  }
  ;[neckline, sleeve, grainAngle] = [cfg["neckline"], cfg["sleeve"], cfg["grain_angle"]];
  ;[easeB, easeW, easeH] = [pyAdd(pyAdd(occ["ease_b"], fab["ease_mod"]), cfg["custom_ease"]), pyAdd(pyAdd(occ["ease_w"], fab["ease_mod"]), cfg["custom_ease"]), pyAdd(pyAdd(occ["ease_h"], fab["ease_mod"]), cfg["custom_ease"])];
  if ((pyIn("Bias-Cut", style) || neckline === "Cowl (Bias Drape)")) {
    grainAngle = 45;
  }
  if (pyIn("Bodycon", style)) {
    ;[easeB, easeW, easeH] = [pyMin(easeB, -6), pyMin(easeW, -5), pyMin(easeH, -6)];
  }
  if ((pyIn("Corset", style) && princessMode.startsWith("Standard"))) {
    princessMode = "Armhole Princess Seams (Corset / Gown)";
  }
  sleeveless = sleeve === "Sleeveless";
  ;[backOnFold, frontOnFold] = [pyIn(closure, ["Pullover / Pull-On (Elasticated)", "Invisible Side Zip"]), closure !== "Button Placket"];
  ;[hasBodice, hasSkirt] = [pyIn(cat, ["Dresses", "Tops"]), pyIn(cat, ["Dresses", "Skirts"])];
  silKey = pyNext((() => { const _r: any[] = []; for (const k of ["Pencil", "Straight", "A-Line", "Half-Circle", "Full-Circle", "Pleated", "Gathered / Dirndl", "Tiered", "Mermaid", "Wrap", "Ballgown", "Bodycon", "Sheath", "Fit-and-Flare"]) { if (pyIn(k, style)) { _r.push(k); } } return _r; })(), "A-Line");
  if (truthy(hasBodice)) {
    ;[lenOff, armscyeCirc] = [(cat === "Tops" ? resolveLengthCm(m, cfg["length"], true) : 0), 42];
    if ((pyIn("One-Shoulder", style) || pyIn("Wrap / Surplice", style))) {
      fb = SloperEngine.draftAsymmetricBodiceFront(m, easeB, easeW, style, saCm, grainAngle, lenOff);
      bb = SloperEngine.draftBodiceBack(m, easeB, easeW, neckline, sleeveless, grainAngle, saCm, backOnFold, lenOff);
      pieces.push(...[fb, bb]);
      armscyeCirc = (pyGet(bb.seamLengths, "Back Armhole", 21)) * 2;
    } else if (!(princessMode.startsWith("Standard"))) {
      pieces.push(...SloperEngine.convertBodiceToPrincessSeams(m, easeB, easeW, princessMode, neckline, saCm, grainAngle, lenOff));
    } else {
      fb = SloperEngine.draftBodiceFront(m, easeB, easeW, neckline, sleeveless, grainAngle, saCm, frontOnFold, lenOff);
      bb = SloperEngine.draftBodiceBack(m, easeB, easeW, neckline, sleeveless, grainAngle, saCm, backOnFold, lenOff);
      pieces.push(...[fb, bb]);
      armscyeCirc = pyAdd(pyGet(fb.seamLengths, "Front Armhole", 0), pyGet(bb.seamLengths, "Back Armhole", 0));
      if (!pyIn(neckline, ["Strapless / Bandeau", "Cowl (Bias Drape)"])) {
        pieces.push(...[SloperEngine.makeNeckFacing(fb, 4.5, saCm), SloperEngine.makeNeckFacing(bb, 4.5, saCm)]);
      }
    }
    if ((sleeveless && armscyeCirc > 5)) {
      pieces.push(SloperEngine.makeRectSupportPiece("Armhole Bias Binding", pyAdd(armscyeCirc, 4), 3.8, "Cut 2 on True Bias", 0, undefined, 45));
    }
    if ((!sleeveless && armscyeCirc > 5)) {
      pieces.push(...SloperEngine.draftSleeve(m, armscyeCirc, sleeve, pyMax(2, easeB * 0.5), saCm));
    }
    if (closure === "Button Placket") {
      pieces.push(SloperEngine.makeRectSupportPiece("Center Front Button Placket", 6.5, m.frontWaistLen + lenOff, "Cut 2 (+ Interfacing)", saCm));
    }
  }
  if (truthy(hasSkirt)) {
    sLen = resolveLengthCm(m, cfg["length"], false);
    pieces.push(SloperEngine.draftSkirtPanel(m, "Front", easeW, easeH, sLen, silKey, grainAngle, saCm, silKey !== "Wrap", skirtMod));
    pieces.push(SloperEngine.draftSkirtPanel(m, "Back", easeW, easeH, sLen, silKey, grainAngle, saCm, backOnFold, skirtMod));
    if (skirtMod === "Godet Flare Inserts (4x)") {
      pieces.push(SloperEngine.draftGodetInsert(sLen, saCm));
    }
    pieces.push(SloperEngine.makeRectSupportPiece("Waistband", pyAdd(pyAdd(m.waist, easeW), (!pyIn("Pullover", closure) ? 4 : 0)), 8, "Cut 1 (+ Interfacing)", saCm));
    if (truthy(cfg["pockets"])) {
      pieces.push(SloperEngine.makeRectSupportPiece("In-Seam Pocket Bag", 16, 24, "Cut 4 (2 Pairs)", saCm));
    }
  }
  if (truthy(occ["lined"])) {
    pieces.push(SloperEngine.makeRectSupportPiece("Lining Reference Note", 22, 10, "Cut Main Blocks in Lining", 0, undefined, undefined, "Shorten hem by 2.5 cm"));
  }
  res = createGenerationResult({discipline: "Woven & Knit", styleTitle: `${pyStr(style)} (${pyStr(cfg["occasion"])})`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": "", "fastening": closure, "closure": closure, "apex_to_apex": m.apexToApex, "fringe_cm": 0, "tie_strands": 1}});
  recomputeResultTablesAndManifest(res);
  return res;
}


export function generateCrochet(m: any, cfg: any): any {
  let cat: any, style: any, stsPerCm: any, ease: any, strap: any, fastening: any, coverage: any, yarnStrands: any, tieStrands: any, pieces: any, isMonokini: any, hasBottom: any, cup: any, b: any, tieLen: any, lenOff: any, fb: any, bb: any, sLen: any, fs: any, bs: any, res: any;
  ;[cat, style, stsPerCm] = [cfg["category"], cfg["style"], (cfg["sts_per_10"]) / 10];
  ;[ease, strap, fastening, coverage, yarnStrands, tieStrands] = [cfg["ease_cm"], cfg["strap"], cfg["fastening"], cfg["coverage"], cfg["yarn_strands"], cfg["tie_strands"]];
  pieces = [];
  if (pyIn(cat, ["Swimwear & Bikinis", "Underwear & Intimates"])) {
    isMonokini = pyIn("Monokini", style);
    hasBottom = (((pyIn("Set", style) || pyIn("Bikini", style)) && !isMonokini && !pyIn("Bralette", style)) || pyIn("Tie-Side Set", style));
    if (isMonokini) {
      pieces.push(...SloperEngine.draftOnePieceSwimsuit(m, style, coverage, -0.06, 0));
    } else {
      cup = SloperEngine.draftBikiniCup(m, style, -0.04, 0);
      ;[cup.name, cup.cutQty] = [`Crochet ${pyStr(style)} Cup`, `Crochet 2 Cups (${pyStr(yarnStrands)}-strand)`];
      pieces.push(cup);
      if (hasBottom) {
        for (b of SloperEngine.draftUnderwearBottoms(m, style, coverage, fastening, -0.06, 0)) {
          ;[b.name, b.cutQty] = [`Crochet ${b.name}`, `Crochet 1 Panel (${pyStr(yarnStrands)}-strand)`];
          pieces.push(b);
        }
      }
    }
    tieLen = ((pyIn("Halter", strap) || pyIn("Spaghetti", strap)) ? 52 : 44);
    pieces.push(SloperEngine.makeRectSupportPiece(`Crochet Straps (${pyStr(strap)})`, tieLen, 2, `2 Straps (${pyStr(tieStrands)}-strand, Ch ${pyStr(Math.trunc(tieLen * stsPerCm))})`, 0));
  } else {
    if (pyIn(cat, ["Dresses", "Tops"])) {
      lenOff = (cat === "Tops" ? resolveLengthCm(m, cfg["length"], true) : 0);
      fb = SloperEngine.draftBodiceFront(m, ease, pyAdd(ease, 2), "Scoop", true, 0, 0, true, lenOff);
      bb = SloperEngine.draftBodiceBack(m, ease, pyAdd(ease, 2), "Scoop", true, 0, 0, true, lenOff);
      ;[fb.name, fb.cutQty, bb.name, bb.cutQty] = ["Crochet Front Panel", `Crochet 1 Panel (${pyStr(yarnStrands)}-strand)`, "Crochet Back Panel", `Crochet 1 Panel (${pyStr(yarnStrands)}-strand)`];
      pieces.push(...[fb, bb, SloperEngine.makeRectSupportPiece("Crochet Shoulder / Halter Ties", 45, 2.5, `2 Straps (${pyStr(tieStrands)}-strand, Ch ${pyStr(Math.trunc(45 * stsPerCm))})`, 0)]);
    }
    if (pyIn(cat, ["Dresses", "Skirts"])) {
      sLen = resolveLengthCm(m, cfg["length"], false);
      fs = SloperEngine.draftSkirtPanel(m, "Front", pyAdd(ease, 2), pyAdd(ease, 4), sLen, "A-Line", 0, 0, true);
      bs = SloperEngine.draftSkirtPanel(m, "Back", pyAdd(ease, 2), pyAdd(ease, 4), sLen, "A-Line", 0, 0, true);
      ;[fs.name, fs.cutQty, bs.name, bs.cutQty] = ["Crochet Front Skirt", `Crochet 1 (${pyStr(yarnStrands)}-strand)`, "Crochet Back Skirt", `Crochet 1 (${pyStr(yarnStrands)}-strand)`];
      pieces.push(...[fs, bs, SloperEngine.makeRectSupportPiece("Crochet Waistband & Drawstring", m.waist + 35, 3, `${pyStr(tieStrands)}-Strand Cord`, 0)]);
    }
  }
  res = createGenerationResult({discipline: "Crochet", styleTitle: `Crochet ${pyStr(style)}`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Crochet", "category": cat, "stitch_pattern": cfg["stitch_pattern"], "sts_per_10": cfg["sts_per_10"], "rows_per_10": cfg["rows_per_10"], "hook_mm": cfg["hook_mm"], "yarn_strands": yarnStrands, "tie_strands": tieStrands, "strap": strap, "fastening": fastening, "apex_to_apex": m.apexToApex, "fringe_cm": 0}});
  recomputeResultTablesAndManifest(res);
  return res;
}


export function generateMacrame(m: any, cfg: any): any {
  let cat: any, style: any, strap: any, fastening: any, coverage: any, takeup: any, pieces: any, cup: any, b: any, lenOff: any, fb: any, bb: any, fs: any, res: any;
  ;[cat, style, strap, fastening, coverage] = [cfg["category"], cfg["style"], cfg["strap"], cfg["fastening"], cfg["coverage"]];
  takeup = pyGet({"Alternating Square Knot Mesh (Open)": 3.8, "Dense Square Knot": 5, "Double Half Hitch (Clove Hitch)": 5.5, "Spiral / Half-Knot Sinnet": 4.5}, cfg["knot_type"], 4.2);
  pieces = [];
  if (cat === "Swimwear & Bikinis") {
    if (pyIn("Monokini", style)) {
      pieces.push(...SloperEngine.draftOnePieceSwimsuit(m, style, coverage, -0.04, 0));
    } else {
      if ((pyIn("Top", style) || pyIn("Set", style))) {
        cup = SloperEngine.draftBikiniCup(m, style, -0.02, 0);
        ;[cup.name, cup.cutQty] = [`Macramé ${pyStr(style)} Cup`, "Knot 2 Cups"];
        pieces.push(cup);
      }
      if ((pyIn("Bottoms", style) || pyIn("Set", style))) {
        for (b of SloperEngine.draftUnderwearBottoms(m, style, coverage, fastening, -0.04, 0)) {
          ;[b.name, b.cutQty] = [`Macramé ${b.name}`, "Knot Panel (+ Swim Lining)"];
          pieces.push(b);
        }
      }
    }
    pieces.push(SloperEngine.makeRectSupportPiece(`Macramé Straps & Ties (${pyStr(strap)})`, 110, 2, `${pyStr(cfg["tie_cords"])} Cords/Tie (${pyStr(fastening)})`, 0));
  } else {
    if (pyIn(cat, ["Dresses", "Tops"])) {
      lenOff = (cat === "Tops" ? resolveLengthCm(m, cfg["length"], true) : 0);
      fb = SloperEngine.draftBodiceFront(m, 4, 6, "Halter", true, 0, 0, true, lenOff);
      bb = SloperEngine.draftBodiceBack(m, 4, 6, "Halter", true, 0, 0, true, lenOff);
      ;[fb.name, fb.cutQty, bb.name, bb.cutQty] = ["Macramé Front Zone", "Knot 1 Front", "Macramé Back Zone", "Knot 1 Back"];
      pieces.push(...[fb, bb]);
    }
    if (pyIn(cat, ["Dresses", "Skirts"])) {
      fs = SloperEngine.draftSkirtPanel(m, "Front", 4, 6, resolveLengthCm(m, cfg["length"], false), "A-Line", 0, 0, true);
      ;[fs.name, fs.cutQty] = ["Macramé Skirt Zone", "Knot in the Round / Wrap"];
      pieces.push(fs);
    }
    pieces.push(SloperEngine.makeRectSupportPiece("Anchor Holding Cord", (cat === "Skirts" ? m.waist + 50 : m.neckBase + 60), 2, `${pyStr(cfg["tie_cords"])} Anchor/Tie Cords`, 0));
  }
  res = createGenerationResult({discipline: "Macramé", styleTitle: `Macramé ${pyStr(style)}`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Macramé", "category": cat, "cord_mm": cfg["cord_mm"], "knot_type": cfg["knot_type"], "takeup": takeup, "fringe_cm": cfg["fringe_cm"], "auto_cords": cfg["auto_cords"], "manual_cords": cfg["manual_cords"], "knot_spacing": cfg["knot_spacing"], "tie_strands": cfg["tie_cords"], "strap": strap, "fastening": fastening, "apex_to_apex": m.apexToApex}});
  recomputeResultTablesAndManifest(res);
  return res;
}


export function generateHybridGarment(m: any, cfg: any): any {
  let base: any, zTop: any, zBot: any, zSlv: any, fab: any, pieces: any, cup: any, b: any, saTop: any, fb: any, bb: any, p: any, s: any, saBot: any, sLen: any, side: any, fold: any, sk: any, res: any;
  ;[base, zTop, zBot, zSlv] = [cfg["base"], cfg["zone_top"], cfg["zone_bot"], cfg["zone_slv"]];
  fab = FABRIC_PROFILES[cfg["fabric"]];
  function makeZoneViz(craftName: any): any {
    if (craftName === "Crochet") {
      return {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 14, "rows_per_10": 10, "hook_mm": 4, "yarn_strands": 1};
    }
    if (craftName === "Macramé") {
      return {"discipline": "Macramé", "cord_mm": 3, "pair_spacing_cm": 1.6, "knot_spacing": 1.1, "knot_type": "Alternating Square Knot Mesh (Open)", "fringe_cm": 10, "working_cords": 22};
    }
    return {"discipline": "Woven & Knit", "weave": fab["weave"]};
  }
  function tagZone(piece: any, craftName: any): any {
    ;[piece.craftOverride, piece.vizOverride] = [craftName, makeZoneViz(craftName)];
    if (pyIn(craftName, ["Crochet", "Macramé"])) {
      ;[piece.saCm, piece.cutOutline, piece.cutQty] = [0, pyList(piece.sewOutline), `${craftName} Zone Panel`];
    }
    piece.name = `${piece.name} [${craftName}]`;
  }
  pieces = [];
  if (pyIn("Bikini", base)) {
    cup = SloperEngine.draftBikiniCup(m, "Triangle Bikini", -0.1, 0.7);
    tagZone(cup, zTop);
    pieces.push(cup);
    for (b of SloperEngine.draftUnderwearBottoms(m, "Triangle Bikini Set", "Moderate / Bikini", "String Tie-Back + Tie-Sides", -0.12, 0.7)) {
      tagZone(b, zBot);
      pieces.push(b);
    }
    pieces.push(...SloperEngine.generateFasteningAndStrapPieces(m, "Spaghetti String Ties (Halter)", "String Tie-Back + Tie-Sides", true, true, 0.7));
  } else {
    saTop = (zTop !== "Woven & Knit" ? 0 : 1.5);
    fb = SloperEngine.draftBodiceFront(m, 4, 3, cfg["neckline"], cfg["sleeve"] === "Sleeveless", 0, saTop, true);
    bb = SloperEngine.draftBodiceBack(m, 4, 3, cfg["neckline"], cfg["sleeve"] === "Sleeveless", 0, saTop, false);
    for (p of [fb, bb]) {
      tagZone(p, zTop);
    }
    pieces.push(...[fb, bb]);
    if (cfg["sleeve"] !== "Sleeveless") {
      for (s of SloperEngine.draftSleeve(m, pyAdd(pyGet(fb.seamLengths, "Front Armhole", 21), pyGet(bb.seamLengths, "Back Armhole", 21)), cfg["sleeve"], 3, (zSlv !== "Woven & Knit" ? 0 : 1.5))) {
        tagZone(s, zSlv);
        pieces.push(s);
      }
    }
    if (pyIn("Dress", base)) {
      saBot = (zBot !== "Woven & Knit" ? 0 : 1.5);
      sLen = resolveLengthCm(m, cfg["length"], false);
      for ([side, fold] of [["Front", true], ["Back", false]]) {
        sk = SloperEngine.draftSkirtPanel(m, side, 3, 6, sLen, cfg["silhouette"], 0, saBot, fold, cfg["skirt_mod"]);
        tagZone(sk, zBot);
        pieces.push(sk);
      }
    }
  }
  res = createGenerationResult({discipline: "Hybrid Multi-Craft", styleTitle: `Hybrid ${pyStr(base)} (Top:${pyStr(zTop)} / Bot:${pyStr(zBot)})`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Hybrid Multi-Craft", "weave": fab["weave"], "strap": "Spaghetti String Ties (Halter)", "fastening": "String Tie-Back + Tie-Sides", "apex_to_apex": m.apexToApex, "fringe_cm": 10, "tie_strands": 2}});
  recomputeResultTablesAndManifest(res);
  return res;
}


export function generateAccessoryGarment(m: any, a: any, cfg: any): any {
  let cat: any, style: any, craft: any, fab: any, saCm: any, negE: any, pieces: any, vp: any, res: any;
  ;[cat, style, craft] = [cfg["category"], cfg["style"], cfg["craft"]];
  fab = FABRIC_PROFILES[cfg["fabric"]];
  saCm = (pyIn(craft, ["Crochet", "Macramé"]) ? 0 : cfg["sa_cm"]);
  negE = (fab["neg_pct"] < 0 ? fab["neg_pct"] : -0.1);
  if (cat === "Hand & Armwear") {
    pieces = AccessoriesEngine.draftHandArmwear(m, a, style, negE, pyMin(saCm, 0.7));
  } else if (cat === "Legwear & Hosiery") {
    pieces = AccessoriesEngine.draftLegwear(m, a, style, negE, pyMin(saCm, 0.7));
  } else if (cat === "Outerwear & Capes") {
    pieces = AccessoriesEngine.draftOuterwearCape(m, a, style, saCm);
  } else if (cat === "Corsetry & Waist") {
    pieces = AccessoriesEngine.draftCorsetAndHarness(m, a, style, pyMin(saCm, 1.2));
  } else if (cat === "Headwear & Bridal") {
    pieces = AccessoriesEngine.draftHeadwearNeckwear(m, a, style, pyMin(saCm, 1));
  } else {
    pieces = AccessoriesEngine.draftPantsJumpsuit(m, a, style, 4, saCm);
  }
  if (craft === "Crochet") {
    vp = {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 16, "rows_per_10": 12, "hook_mm": 3.5, "yarn_strands": 1, "tie_strands": 2};
  } else if (craft === "Macramé") {
    vp = {"discipline": "Macramé", "cord_mm": 2.5, "knot_type": "Alternating Square Knot Mesh (Open)", "takeup": 3.8, "fringe_cm": 6, "auto_cords": true, "manual_cords": 16, "knot_spacing": 1, "tie_strands": 4};
  } else {
    vp = {"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0, "tie_strands": 1};
  }
  res = createGenerationResult({discipline: craft, styleTitle: `${pyStr(style)} (${pyStr(cat)} — ${pyStr(craft)})`, pieces: pieces, seamMapText: "", vizParams: vp});
  recomputeResultTablesAndManifest(res);
  return res;
}


export function generatePerformanceGarment(m: any, a: any, cfg: any): any {
  let cat: any, style: any, compPct: any, fab: any, pieces: any, res: any;
  ;[cat, style, compPct, fab] = [cfg["category"], cfg["style"], COMPRESSION_LEVELS[cfg["compression"]], FABRIC_PROFILES[cfg["fabric"]]];
  pieces = PerformanceEngine.draftPerformanceGarment(m, a, cat, style, compPct, cfg["mesh_yoke"], cfg["scrunch_back"], cfg["pockets"], cfg["sa_cm"]);
  if ((truthy(pieces) && !(truthy(pyAny((() => { const _r: any[] = []; for (const p of pieces) { _r.push(p.role); } return _r; })()))))) {
    ;[(pieces[0]).category, (pieces[0]).role] = ["Main", "accessory_main"];
  }
  res = createGenerationResult({discipline: "Performance & Activewear", styleTitle: `${pyStr(style)} (${pyStr(cat)} | ${pyStr(cfg["compression"])})`, pieces: pieces, seamMapText: "", vizParams: {"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0, "tie_strands": 1}});
  recomputeResultTablesAndManifest(res);
  return res;
}

