// GENERATED from Clothes_Designer_v8.py by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { RL_MM, ezdxf, rlCanvas } from './exportShims';
import { dedupeClosedRing } from './geometry';
import { pyAdd, pyEnumerate, pyIsAlnum, pyMax, pyMin, pyOr, pyRange, pySlice, pyStr, truthy } from './pyrt';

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


export function exportDxfAama(result: any, filepath: any, netForDrapexd: any = true): any {
  let MM_SCALE: any, doc: any, msp: any, layerNum: any, color: any, idx: any, p: any, ox: any, oy: any, blkName: any, blk: any, sewEff: any, boundary: any, sewRing: any, hRing: any, hr: any, chRing: any, chrClean: any, d: any, il: any, nx: any, ny: any, dx: any, dy: any, dh: any, xs: any, ys: any, cx: any, cy: any, hw: any;
  MM_SCALE = 10;
  doc = ezdxf.new_("R2000");
  ;[doc.header["$INSUNITS"], doc.header["$MEASUREMENT"]] = [4, 1];
  msp = doc.modelspace();
  for ([layerNum, color] of [[1, 7], [4, 1], [6, 4], [7, 3], [8, 5], [13, 6], [14, 2], [15, 7]]) {
    doc.layers.add(pyStr(layerNum), {color: color});
  }
  for ([idx, [p, ox, oy]] of pyEnumerate(layoutPieces(result.pieces, 8, 160))) {
    blkName = `PIECE_${pyStr(idx + 1)}_${pyStr(pySlice((() => { const _r: any[] = []; for (const c of p.name) { if (truthy(pyIsAlnum(c))) { _r.push(c); } } return _r; })().join(""), undefined, 16))}`;
    blk = doc.blocks.new_({name: blkName});
    function tx(pt: any): any {
      return [(pt[0]) * MM_SCALE, (-(pt[1])) * MM_SCALE];
    }
    sewEff = pyOr(p.effectiveSewOutline, () => p.sewOutline);
    boundary = dedupeClosedRing(((netForDrapexd || !(truthy(p.cutOutline))) ? sewEff : p.cutOutline));
    if (boundary.length >= 3) {
      blk.addLwpolyline((() => { const _r: any[] = []; for (const pt of boundary) { _r.push(tx(pt)); } return _r; })(), {close: true, dxfattribs: {"layer": "1"}});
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
    blk.addText(`${pyStr(p.name)} (${pyStr(p.cutQty)})`, {dxfattribs: {"layer": "15", "height": 10, "insert": tx([cx - 4, cy])}});
    for (hw of p.hardware) {
      blk.addText(`HW: ${pyStr(hw.hwType)}`, {dxfattribs: {"layer": "15", "height": 6.5, "insert": tx([hw.cxCm, hw.cyCm])}});
    }
    msp.addBlockref(blkName, [ox * MM_SCALE, -oy * MM_SCALE]);
  }
  return doc;
}


export function drawPieceOnPdf(c: any, p: any, oxCm: any, oyCm: any, pageHMm: any, originXMm: any, originYMm: any): any {
  let sewEff: any, ch: any, h: any, d: any, hl: any, dh: any, cx: any, cy: any, lx: any, ly: any;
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
  c.setStrokeColorRGB(0.65, 0.45, 0.05);
  for (hl of p.hwInternalLines) {
    drawPoly(hl, false);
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

