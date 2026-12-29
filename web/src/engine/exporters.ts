// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { SEAM_BADGE_MAP } from './catalogs';
import { extractCornerPoints, solveCatenaryCurve } from './drapexd';
import { unfoldPieceFor3d } from './drapexdHand';
import { RL_MM, ezdxf, rlCanvas } from './exportShims';
import { dedupeClosedRing } from './geometry';
import { pyAdd, pyEnumerate, pyGet, pyId, pyIdMap, pyIn, pyIsAlnum, pyLen, pyList, pyMax, pyMin, pyOr, pyRange, pySlice, pyStr, truthy } from './pyrt';

export function layoutPieces(pieces: any, gapCm: any = 6, maxRowW: any = 140): any {
  let placed: any, curX: any, curY: any, rowH: any, p: any, pts: any, xs: any, ys: any, minX: any, maxX: any, minY: any, maxY: any, w: any, h: any;
  ;[placed, curX, curY, rowH] = [[], 2, 2, 0];
  for (p of pieces) {
    pts = (truthy(p.cutOutline) ? p.cutOutline : pyOr(p.effectiveSewOutline, () => p.sewOutline));
    ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[1]); } return _r; })()];
    ;[minX, maxX, minY, maxY] = [pyMin(xs), pyMax(xs), pyMin(ys), pyMax(ys)];
    ;[w, h] = [maxX - minX, maxY - minY];
    if ((pyAdd(curX, w) > maxRowW && curX > 2)) {
      ;[curX, curY, rowH] = [2, pyAdd(pyAdd(curY, rowH), gapCm), 0];
    }
    placed.push([p, curX - minX, curY - minY]);
    curX = pyAdd(curX, w + gapCm);
    rowH = pyMax(rowH, h);
  }
  return placed;
}


export function layoutPiecesDrapexdAnatomical(pieces: any, gapCm: any = 8): any {
  let frontTop: any, frontBot: any, backTop: any, backBot: any, extras: any, p: any, r: any, placed: any, ftPl: any, ftMaxX: any, ftH: any, fbPl: any, fbMaxX: any, _: any, backX: any, btPl: any, btMaxX: any, btH: any, bbPl: any, bbMaxX: any, extraX: any;
  ;[frontTop, frontBot, backTop, backBot, extras] = [[], [], [], [], []];
  for (p of pieces) {
    r = pyOr(p.role, () => "");
    if (pyIn(r, ["front_bodice", "front_center_princess", "front_side_princess", "front_onepiece", "front_mesh_yoke", "cup", "bandeau"])) {
      frontTop.push(p);
    } else if (pyIn(r, ["front_skirt", "front_bottom", "front_pant"])) {
      frontBot.push(p);
    } else if (pyIn(r, ["back_bodice", "back_center_princess", "back_side_princess", "back_onepiece"])) {
      backTop.push(p);
    } else if (pyIn(r, ["back_skirt", "back_bottom", "back_pant"])) {
      backBot.push(p);
    } else {
      extras.push(p);
    }
  }
  if (!((truthy(frontTop) || truthy(backTop) || truthy(frontBot) || truthy(backBot)))) {
    return layoutPieces(pieces, gapCm, 160);
  }
  function boundsOf(piece: any): any {
    let pts: any, xs: any, ys: any;
    pts = pyOr(piece.effectiveSewOutline, () => piece.sewOutline);
    ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[1]); } return _r; })()];
    return [pyMin(xs), pyMin(ys), pyMax(xs), pyMax(ys)];
  }
  function stackRow(plist: any, startX: any, startY: any): any {
    let out: any, cx: any, maxH: any, pc: any, mnx: any, mny: any, mxx: any, mxy: any;
    ;[out, cx, maxH] = [[], startX, 0];
    for (pc of plist) {
      ;[mnx, mny, mxx, mxy] = boundsOf(pc);
      out.push([pc, cx - mnx, startY - mny]);
      cx = pyAdd(cx, (mxx - mnx) + (gapCm * 0.7));
      maxH = pyMax(maxH, mxy - mny);
    }
    return [out, Math.max(startX, cx - (gapCm * 0.7)), maxH];
  }
  placed = [];
  ;[ftPl, ftMaxX, ftH] = stackRow(frontTop, 4, 4);
  placed.push(...ftPl);
  ;[fbPl, fbMaxX, _] = stackRow(frontBot, 4, (truthy(frontTop) ? pyAdd(pyAdd(4, ftH), gapCm) : 4));
  placed.push(...fbPl);
  backX = pyAdd(pyMax(ftMaxX, fbMaxX, 40), gapCm * 1.5);
  ;[btPl, btMaxX, btH] = stackRow(backTop, backX, 4);
  placed.push(...btPl);
  ;[bbPl, bbMaxX, _] = stackRow(backBot, backX, (truthy(backTop) ? pyAdd(pyAdd(4, btH), gapCm) : 4));
  placed.push(...bbPl);
  extraX = pyAdd(pyMax(btMaxX, bbMaxX, pyAdd(backX, 40)), gapCm * 1.5);
  placed.push(...(stackRow(extras, extraX, 4))[0]);
  return placed;
}


export function exportDxfAama(result: any, filepath: any, netForDrapexd: any = true, unfoldFor3d: any = false, shellOnly: any = false, anatomicalLayout: any = false, vCutDarts: any = false): any {
  let MM_SCALE: any, doc: any, msp: any, layerNum: any, color: any, rawPieces: any, exportPairs: any, placed: any, origById: any, idx: any, p: any, ox: any, oy: any, origP: any, blkName: any, blk: any, sewEff: any, boundary: any, cornerPt: any, sewRing: any, hRing: any, hr: any, chRing: any, chrClean: any, d: any, il: any, p0: any, p1: any, mv: any, cat: any, cPts: any, _: any, nx: any, ny: any, dx: any, dy: any, dh: any, xs: any, ys: any, cx: any, cy: any, hw: any, seamName: any, i0: any, i1: any, badge: any, midPt: any, ix: any, iy: any;
  MM_SCALE = 10;
  doc = ezdxf.new_("R2000");
  ;[doc.header["$INSUNITS"], doc.header["$MEASUREMENT"]] = [4, 1];
  msp = doc.modelspace();
  for ([layerNum, color] of [[1, 7], [2, 1], [4, 1], [6, 4], [7, 3], [8, 5], [13, 6], [14, 2], [15, 7]]) {
    doc.layers.add(pyStr(layerNum), {color: color});
  }
  rawPieces = (() => { const _r: any[] = []; for (const p of result.pieces) { if ((!shellOnly || p.category === "Main")) { _r.push(p); } } return _r; })();
  if (!(truthy(rawPieces))) {
    rawPieces = pyList(result.pieces);
  }
  exportPairs = (() => { const _r: any[] = []; for (const p of rawPieces) { _r.push([(unfoldFor3d ? unfoldPieceFor3d(p, vCutDarts) : p), p]); } return _r; })();
  placed = (anatomicalLayout ? layoutPiecesDrapexdAnatomical((() => { const _r: any[] = []; for (const [ep, _] of exportPairs) { _r.push(ep); } return _r; })(), 8) : layoutPieces((() => { const _r: any[] = []; for (const [ep, _] of exportPairs) { _r.push(ep); } return _r; })(), 8, 160));
  origById = pyIdMap(exportPairs);
  for ([idx, [p, ox, oy]] of pyEnumerate(placed)) {
    origP = pyGet(origById, pyId(p), p);
    blkName = `PIECE_${pyStr(idx + 1)}_${pyStr(pySlice((() => { const _r: any[] = []; for (const c of p.name) { if (truthy(pyIsAlnum(c))) { _r.push(c); } } return _r; })().join(""), undefined, 16))}`;
    blk = doc.blocks.new_({name: blkName});
    function tx(pt: any): any {
      return [(pt[0]) * MM_SCALE, (-(pt[1])) * MM_SCALE];
    }
    sewEff = pyOr(p.effectiveSewOutline, () => p.sewOutline);
    boundary = dedupeClosedRing(((netForDrapexd || !(truthy(p.cutOutline))) ? sewEff : p.cutOutline));
    if (boundary.length >= 3) {
      blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of boundary) { _r.push(tx(pt)); } return _r; })(), {close: true, dxfattribs: {"layer": "1"}});
      for (cornerPt of extractCornerPoints(boundary, 24)) {
        blk.addPoint(tx(cornerPt), {dxfattribs: {"layer": "2"}});
      }
    }
    if ((!netForDrapexd && truthy(p.cutOutline))) {
      sewRing = dedupeClosedRing(sewEff);
      if (sewRing.length >= 3) {
        blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of sewRing) { _r.push(tx(pt)); } return _r; })(), {close: true, dxfattribs: {"layer": "14"}});
      }
    }
    for (hRing of p.computedHoles) {
      hr = dedupeClosedRing(hRing);
      if (hr.length >= 3) {
        blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of hr) { _r.push(tx(pt)); } return _r; })(), {close: true, dxfattribs: {"layer": (netForDrapexd ? "1" : "14")}});
      }
    }
    if (!netForDrapexd) {
      for (chRing of p.computedCutHoles) {
        chrClean = dedupeClosedRing(chRing);
        if (chrClean.length >= 3) {
          blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of chrClean) { _r.push(tx(pt)); } return _r; })(), {close: true, dxfattribs: {"layer": "1"}});
        }
      }
    }
    for (d of p.darts) {
      blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of d) { _r.push(tx(pt)); } return _r; })(), {close: false, dxfattribs: {"layer": "8"}});
    }
    for (il of pyAdd(p.internalLines, p.hwInternalLines)) {
      blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of il) { _r.push(tx(pt)); } return _r; })(), {close: false, dxfattribs: {"layer": "8"}});
    }
    for ([p0, p1, mv] of p.pleatLines) {
      blk.addLine(tx(p0), tx(p1), {dxfattribs: {"layer": "8"}});
      blk.addText(mv, {dxfattribs: {"layer": "15", "height": 5.5, "insert": tx([(pyAdd(p0[0], p1[0])) * 0.5, pyAdd(p0[1], 2)])}});
    }
    for (cat of p.catenaries) {
      ;[cPts, _] = solveCatenaryCurve([cat.x1Cm, cat.y1Cm], [cat.x2Cm, cat.y2Cm], cat.sagCm);
      blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of cPts) { _r.push(tx(pt)); } return _r; })(), {close: false, dxfattribs: {"layer": "8"}});
    }
    for ([nx, ny, dx, dy] of p.notches) {
      blk.addLine(tx([nx, ny]), tx([pyAdd(nx, dx * 0.6), pyAdd(ny, dy * 0.6)]), {dxfattribs: {"layer": "4"}});
    }
    for (dh of pyAdd(p.drillHoles, p.hwDrillHoles)) {
      blk.addPoint(tx(dh), {dxfattribs: {"layer": "13"}});
    }
    if (truthy(p.grainline)) {
      blk.addLine(tx(p.grainline[0]), tx(p.grainline[1]), {dxfattribs: {"layer": "7"}});
    }
    if (truthy(p.foldLine)) {
      blk.addLine(tx(p.foldLine[0]), tx(p.foldLine[1]), {dxfattribs: {"layer": "6"}});
    }
    ;[xs, ys] = [(() => { const _r: any[] = []; for (const pt of boundary) { _r.push(pt[0]); } return _r; })(), (() => { const _r: any[] = []; for (const pt of boundary) { _r.push(pt[1]); } return _r; })()];
    ;[cx, cy] = [(pyAdd(pyMin(xs), pyMax(xs))) * 0.5, (pyAdd(pyMin(ys), pyMax(ys))) * 0.5];
    blk.addText(`${pyStr(p.name)} (${pyStr(p.cutQty)})`, {dxfattribs: {"layer": "15", "height": 9.5, "insert": tx([cx - 4, cy])}});
    for (hw of p.hardware) {
      blk.addText(`HW: ${pyStr(hw.hwType)}`, {dxfattribs: {"layer": "15", "height": 6, "insert": tx([hw.cxCm, hw.cyCm])}});
    }
    if (netForDrapexd) {
      for ([seamName, [i0, i1]] of Object.entries(origP.seamIndexRanges)) {
        badge = pyGet(SEAM_BADGE_MAP, seamName);
        if ((truthy(badge) && 0 <= i0 && i0 < i1 && i1 < pyLen(origP.sewOutline))) {
          midPt = origP.sewOutline[Math.floor((pyAdd(i0, i1)) / 2)];
          ix = pyAdd(midPt[0], (cx - (midPt[0])) * 0.16);
          iy = pyAdd(midPt[1], (cy - (midPt[1])) * 0.16);
          blk.addText(badge, {dxfattribs: {"layer": "15", "height": 6.5, "insert": tx([ix, iy])}});
          if ((unfoldFor3d && truthy(origP.onFold) && Math.abs(midPt[0]) > 1)) {
            blk.addText(badge, {dxfattribs: {"layer": "15", "height": 6.5, "insert": tx([-ix, iy])}});
          }
        }
      }
    }
    msp.addBlockref(blkName, [ox * MM_SCALE, -oy * MM_SCALE]);
  }
  return doc;
}


export function drawPieceOnPdf(c: any, p: any, oxCm: any, oyCm: any, pageHMm: any, originXMm: any, originYMm: any): any {
  let sewEff: any, ch: any, h: any, d: any, p0: any, p1: any, mv: any, hl: any, cat: any, cPts: any, _: any, dh: any, cx: any, cy: any, lx: any, ly: any;
  function toPdf(pt: any): any {
    return [((((pt[0]) + oxCm) * 10) - originXMm) * RL_MM, (pageHMm - ((((pt[1]) + oyCm) * 10) - originYMm)) * RL_MM];
  }
  function drawPoly(pts: any, closed: any = true): any {
    let path: any, pt: any;
    if (pts.length < 2) {
      return;
    }
    path = c.beginPath();
    path.moveTo(...toPdf(pts[0]));
    for (pt of pySlice(pts, 1, undefined)) {
      path.lineTo(...toPdf(pt));
    }
    if (closed) {
      path.close();
    }
    c.drawPath(path, {stroke: 1, fill: 0});
  }
  sewEff = pyOr(p.effectiveSewOutline, () => p.sewOutline);
  c.setStrokeColorRGB(0.05, 0.05, 0.05);
  c.setLineWidth(1);
  c.setDash();
  drawPoly((truthy(p.cutOutline) ? p.cutOutline : sewEff), true);
  for (ch of p.computedCutHoles) {
    drawPoly(ch, true);
  }
  if (truthy(p.cutOutline)) {
    c.setStrokeColorRGB(0.1, 0.35, 0.8);
    c.setLineWidth(0.6);
    c.setDash(4, 3);
    drawPoly(sewEff, true);
    for (h of p.computedHoles) {
      drawPoly(h, true);
    }
  }
  c.setStrokeColorRGB(0.8, 0.15, 0.15);
  c.setDash();
  for (d of p.darts) {
    drawPoly(d, false);
  }
  c.setStrokeColorRGB(0.45, 0.2, 0.75);
  for ([p0, p1, mv] of p.pleatLines) {
    (mv === "V" ? c.setDash(3, 2) : c.setDash());
    drawPoly([p0, p1], false);
  }
  c.setStrokeColorRGB(0.65, 0.45, 0.05);
  c.setDash();
  for (hl of p.hwInternalLines) {
    drawPoly(hl, false);
  }
  for (cat of p.catenaries) {
    ;[cPts, _] = solveCatenaryCurve([cat.x1Cm, cat.y1Cm], [cat.x2Cm, cat.y2Cm], cat.sagCm);
    drawPoly(cPts, false);
  }
  for (dh of p.hwDrillHoles) {
    c.circle(...toPdf(dh), 2.2, {stroke: 1, fill: 0});
  }
  if (truthy(p.grainline)) {
    c.setStrokeColorRGB(0.1, 0.6, 0.25);
    drawPoly([p.grainline[0], p.grainline[1]], false);
  }
  cx = (pyAdd(pyMin((() => { const _r: any[] = []; for (const pt of sewEff) { _r.push(pt[0]); } return _r; })()), pyMax((() => { const _r: any[] = []; for (const pt of sewEff) { _r.push(pt[0]); } return _r; })()))) * 0.5;
  cy = (pyAdd(pyMin((() => { const _r: any[] = []; for (const pt of sewEff) { _r.push(pt[1]); } return _r; })()), pyMax((() => { const _r: any[] = []; for (const pt of sewEff) { _r.push(pt[1]); } return _r; })()))) * 0.5;
  ;[lx, ly] = toPdf([cx - 4, cy]);
  c.setFillColorRGB(0.1, 0.1, 0.1);
  c.setFont("Helvetica-Bold", 8);
  c.drawString(lx, ly, p.name);
  c.setFont("Helvetica", 7);
  c.drawString(lx, ly - 10, p.cutQty);
}


export function exportPdfA0(result: any, filepath: any): any {
  let wMm: any, hMm: any, c: any, p: any, ox: any, oy: any;
  ;[wMm, hMm] = [841, 1189];
  c = rlCanvas.Canvas(filepath, {pagesize: [wMm * RL_MM, hMm * RL_MM]});
  c.setStrokeColorRGB(0, 0, 0);
  c.rect(20 * RL_MM, (hMm - 70) * RL_MM, 50 * RL_MM, 50 * RL_MM);
  c.setFont("Helvetica-Bold", 9);
  c.drawString(22 * RL_MM, (hMm - 45) * RL_MM, "5 cm x 5 cm");
  c.drawString(22 * RL_MM, (hMm - 56) * RL_MM, "TEST SQUARE");
  c.drawString(80 * RL_MM, (hMm - 35) * RL_MM, `${result.styleTitle} — 1:1 Scale A0 Plotter Sheet`);
  for ([p, ox, oy] of layoutPieces(result.pieces, 4, 78)) {
    drawPieceOnPdf(c, p, pyAdd(ox, 2), pyAdd(oy, 9), hMm, 0, 0);
  }
  c.showPage();
  c.save();
  return c;
}


export function exportPdfTiled(result: any, filepath: any, paper: any = "US Letter"): any {
  let wMm: any, hMm: any, marginMm: any, usableW: any, usableH: any, placed: any, maxXMm: any, maxYMm: any, p: any, ox: any, oy: any, pts: any, cols: any, rows: any, c: any, r: any, col: any, oxMm: any, oyMm: any, clip: any, px: any, py: any;
  ;[wMm, hMm] = (paper === "US Letter" ? [215.9, 279.4] : [210, 297]);
  marginMm = 12;
  ;[usableW, usableH] = [wMm - (2 * marginMm), hMm - (2 * marginMm)];
  placed = layoutPieces(result.pieces, 4, 100);
  ;[maxXMm, maxYMm] = [100, 100];
  for ([p, ox, oy] of placed) {
    pts = (truthy(p.cutOutline) ? p.cutOutline : pyOr(p.effectiveSewOutline, () => p.sewOutline));
    maxXMm = pyMax(maxXMm, (pyAdd(pyAdd(pyMax((() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[0]); } return _r; })()), ox), 4)) * 10);
    maxYMm = pyMax(maxYMm, (pyAdd(pyAdd(pyMax((() => { const _r: any[] = []; for (const pt of pts) { _r.push(pt[1]); } return _r; })()), oy), 10)) * 10);
  }
  ;[cols, rows] = [Math.max(1, Math.ceil(maxXMm / usableW)), Math.max(1, Math.ceil(maxYMm / usableH))];
  c = rlCanvas.Canvas(filepath, {pagesize: [wMm * RL_MM, hMm * RL_MM]});
  for (r of pyRange(rows)) {
    for (col of pyRange(cols)) {
      ;[oxMm, oyMm] = [(col * usableW) - marginMm, (r * usableH) - marginMm];
      c.saveState();
      clip = c.beginPath();
      clip.rect(marginMm * RL_MM, marginMm * RL_MM, usableW * RL_MM, usableH * RL_MM);
      c.clipPath(clip, {stroke: 1, fill: 0});
      for ([p, px, py] of placed) {
        drawPieceOnPdf(c, p, pyAdd(px, 2), pyAdd(py, 8), hMm, oxMm, oyMm);
      }
      c.restoreState();
      c.setFont("Helvetica-Bold", 8);
      c.setFillColorRGB(0.2, 0.2, 0.2);
      c.drawString(marginMm * RL_MM, 5 * RL_MM, `${result.styleTitle} | Tile R${pyStr(r + 1)}C${pyStr(col + 1)} (${paper} 1:1)`);
      if ((r === 0 && col === 0)) {
        c.setStrokeColorRGB(0, 0, 0);
        c.rect((marginMm + 5) * RL_MM, ((hMm - marginMm) - 55) * RL_MM, 50 * RL_MM, 50 * RL_MM);
        c.drawString((marginMm + 8) * RL_MM, ((hMm - marginMm) - 32) * RL_MM, "5x5 cm CAL");
      }
      c.showPage();
    }
  }
  c.save();
  return c;
}

