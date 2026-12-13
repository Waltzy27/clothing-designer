"""export (split from Clothes_Designer_v8.py)."""
import math
import os
from typing import List, Tuple

from reportlab.lib.units import mm as RL_MM
from reportlab.pdfgen import canvas as rl_canvas
import ezdxf

from .geometry import _dedupe_closed_ring
from .models import GenerationResult, PatternPiece, Point2D


def layout_pieces(pieces: List[PatternPiece], gap_cm: float = 6.0, max_row_w: float = 140.0) -> List[Tuple[PatternPiece, float, float]]:
    placed, cur_x, cur_y, row_h = [], 2.0, 2.0, 0.0
    for p in pieces:
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        xs, ys = [pt[0] for pt in pts], [pt[1] for pt in pts]
        min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
        w, h = max_x - min_x, max_y - min_y
        if cur_x + w > max_row_w and cur_x > 2.0:
            cur_x, cur_y, row_h = 2.0, cur_y + row_h + gap_cm, 0.0
        placed.append((p, cur_x - min_x, cur_y - min_y))
        cur_x += w + gap_cm; row_h = max(row_h, h)
    return placed


def export_dxf_aama(result: GenerationResult, filepath: str, net_for_drapexd: bool = True):
    MM_SCALE = 10.0
    doc = ezdxf.new("R2000")
    doc.header["$INSUNITS"], doc.header["$MEASUREMENT"] = 4, 1
    msp = doc.modelspace()
    for layer_num, color in [(1, 7), (4, 1), (6, 4), (7, 3), (8, 5), (13, 6), (14, 2), (15, 7)]:
        doc.layers.add(str(layer_num), color=color)

    for idx, (p, ox, oy) in enumerate(layout_pieces(result.pieces, gap_cm=8.0, max_row_w=160.0)):
        blk_name = f"PIECE_{idx + 1}_{''.join(c for c in p.name if c.isalnum())[:16]}"
        blk = doc.blocks.new(name=blk_name)

        def tx(pt: Point2D) -> Point2D:
            return (pt[0] * MM_SCALE, -pt[1] * MM_SCALE)

        sew_eff = p.effective_sew_outline or p.sew_outline
        boundary = _dedupe_closed_ring(sew_eff if net_for_drapexd or not p.cut_outline else p.cut_outline)
        if len(boundary) >= 3: blk.add_lwpolyline([tx(pt) for pt in boundary], close=True, dxfattribs={"layer": "1"})
        if not net_for_drapexd and p.cut_outline:
            sew_ring = _dedupe_closed_ring(sew_eff)
            if len(sew_ring) >= 3: blk.add_lwpolyline([tx(pt) for pt in sew_ring], close=True, dxfattribs={"layer": "14"})

        for h_ring in p.computed_holes:
            hr = _dedupe_closed_ring(h_ring)
            if len(hr) >= 3: blk.add_lwpolyline([tx(pt) for pt in hr], close=True, dxfattribs={"layer": "1" if net_for_drapexd else "14"})
        if not net_for_drapexd:
            for ch_ring in p.computed_cut_holes:
                chr_clean = _dedupe_closed_ring(ch_ring)
                if len(chr_clean) >= 3: blk.add_lwpolyline([tx(pt) for pt in chr_clean], close=True, dxfattribs={"layer": "1"})

        for d in p.darts: blk.add_lwpolyline([tx(pt) for pt in d], close=False, dxfattribs={"layer": "8"})
        for il in p.internal_lines + p.hw_internal_lines: blk.add_lwpolyline([tx(pt) for pt in il], close=False, dxfattribs={"layer": "8"})
        for nx, ny, dx, dy in p.notches: blk.add_line(tx((nx, ny)), tx((nx + dx * 0.6, ny + dy * 0.6)), dxfattribs={"layer": "4"})
        for dh in p.drill_holes + p.hw_drill_holes: blk.add_point(tx(dh), dxfattribs={"layer": "13"})
        if p.grainline: blk.add_line(tx(p.grainline[0]), tx(p.grainline[1]), dxfattribs={"layer": "7"})
        if p.fold_line: blk.add_line(tx(p.fold_line[0]), tx(p.fold_line[1]), dxfattribs={"layer": "6"})

        xs, ys = [pt[0] for pt in boundary], [pt[1] for pt in boundary]
        cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
        blk.add_text(f"{p.name} ({p.cut_qty})", dxfattribs={"layer": "15", "height": 10.0, "insert": tx((cx - 4.0, cy))})
        for hw in p.hardware: blk.add_text(f"HW: {hw.hw_type}", dxfattribs={"layer": "15", "height": 6.5, "insert": tx((hw.cx_cm, hw.cy_cm))})
        msp.add_blockref(blk_name, (ox * MM_SCALE, -oy * MM_SCALE))

    doc.saveas(filepath)
    with open(os.path.splitext(filepath)[0] + "_seam_map.txt", "w", encoding="utf-8") as f:
        f.write(result.seam_map_text)


def _draw_piece_on_pdf(c: rl_canvas.Canvas, p: PatternPiece, ox_cm: float, oy_cm: float, page_h_mm: float, origin_x_mm: float, origin_y_mm: float):
    def to_pdf(pt: Point2D) -> Tuple[float, float]:
        return (((pt[0] + ox_cm) * 10.0 - origin_x_mm) * RL_MM, (page_h_mm - ((pt[1] + oy_cm) * 10.0 - origin_y_mm)) * RL_MM)

    def draw_poly(pts: List[Point2D], closed: bool = True):
        if len(pts) < 2: return
        path = c.beginPath(); path.moveTo(*to_pdf(pts[0]))
        for pt in pts[1:]: path.lineTo(*to_pdf(pt))
        if closed: path.close()
        c.drawPath(path, stroke=1, fill=0)

    sew_eff = p.effective_sew_outline or p.sew_outline
    c.setStrokeColorRGB(0.05, 0.05, 0.05); c.setLineWidth(1.0); c.setDash()
    draw_poly(p.cut_outline if p.cut_outline else sew_eff, True)
    for ch in p.computed_cut_holes: draw_poly(ch, True)
    if p.cut_outline:
        c.setStrokeColorRGB(0.1, 0.35, 0.8); c.setLineWidth(0.6); c.setDash(4, 3)
        draw_poly(sew_eff, True)
        for h in p.computed_holes: draw_poly(h, True)
    c.setStrokeColorRGB(0.8, 0.15, 0.15); c.setDash()
    for d in p.darts: draw_poly(d, False)
    c.setStrokeColorRGB(0.65, 0.45, 0.05)
    for hl in p.hw_internal_lines: draw_poly(hl, False)
    for dh in p.hw_drill_holes: c.circle(*to_pdf(dh), 2.2, stroke=1, fill=0)
    if p.grainline: c.setStrokeColorRGB(0.1, 0.6, 0.25); draw_poly([p.grainline[0], p.grainline[1]], False)
    cx = (min(pt[0] for pt in sew_eff) + max(pt[0] for pt in sew_eff)) * 0.5
    cy = (min(pt[1] for pt in sew_eff) + max(pt[1] for pt in sew_eff)) * 0.5
    lx, ly = to_pdf((cx - 4.0, cy))
    c.setFillColorRGB(0.1, 0.1, 0.1); c.setFont("Helvetica-Bold", 8); c.drawString(lx, ly, p.name)
    c.setFont("Helvetica", 7); c.drawString(lx, ly - 10, p.cut_qty)


def export_pdf_a0(result: GenerationResult, filepath: str):
    w_mm, h_mm = 841.0, 1189.0
    c = rl_canvas.Canvas(filepath, pagesize=(w_mm * RL_MM, h_mm * RL_MM))
    c.setStrokeColorRGB(0, 0, 0); c.rect(20 * RL_MM, (h_mm - 70) * RL_MM, 50 * RL_MM, 50 * RL_MM)
    c.setFont("Helvetica-Bold", 9); c.drawString(22 * RL_MM, (h_mm - 45) * RL_MM, "5 cm x 5 cm"); c.drawString(22 * RL_MM, (h_mm - 56) * RL_MM, "TEST SQUARE")
    c.drawString(80 * RL_MM, (h_mm - 35) * RL_MM, f"{result.style_title} — 1:1 Scale A0 Plotter Sheet")
    for p, ox, oy in layout_pieces(result.pieces, gap_cm=4.0, max_row_w=78.0):
        _draw_piece_on_pdf(c, p, ox + 2.0, oy + 9.0, h_mm, 0.0, 0.0)
    c.showPage(); c.save()


def export_pdf_tiled(result: GenerationResult, filepath: str, paper: str = "US Letter"):
    w_mm, h_mm = (215.9, 279.4) if paper == "US Letter" else (210.0, 297.0)
    margin_mm = 12.0
    usable_w, usable_h = w_mm - 2 * margin_mm, h_mm - 2 * margin_mm
    placed = layout_pieces(result.pieces, gap_cm=4.0, max_row_w=100.0)
    max_x_mm, max_y_mm = 100.0, 100.0
    for p, ox, oy in placed:
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        max_x_mm = max(max_x_mm, (max(pt[0] for pt in pts) + ox + 4.0) * 10.0)
        max_y_mm = max(max_y_mm, (max(pt[1] for pt in pts) + oy + 10.0) * 10.0)
    cols, rows = max(1, math.ceil(max_x_mm / usable_w)), max(1, math.ceil(max_y_mm / usable_h))
    c = rl_canvas.Canvas(filepath, pagesize=(w_mm * RL_MM, h_mm * RL_MM))
    for r in range(rows):
        for col in range(cols):
            ox_mm, oy_mm = col * usable_w - margin_mm, r * usable_h - margin_mm
            c.saveState(); clip = c.beginPath(); clip.rect(margin_mm * RL_MM, margin_mm * RL_MM, usable_w * RL_MM, usable_h * RL_MM); c.clipPath(clip, stroke=1, fill=0)
            for p, px, py in placed: _draw_piece_on_pdf(c, p, px + 2.0, py + 8.0, h_mm, ox_mm, oy_mm)
            c.restoreState()
            c.setFont("Helvetica-Bold", 8); c.setFillColorRGB(0.2, 0.2, 0.2)
            c.drawString(margin_mm * RL_MM, 5 * RL_MM, f"{result.style_title} | Tile R{r+1}C{col+1} ({paper} 1:1)")
            if r == 0 and col == 0:
                c.setStrokeColorRGB(0, 0, 0); c.rect((margin_mm + 5) * RL_MM, (h_mm - margin_mm - 55) * RL_MM, 50 * RL_MM, 50 * RL_MM)
                c.drawString((margin_mm + 8) * RL_MM, (h_mm - margin_mm - 32) * RL_MM, "5x5 cm CAL")
            c.showPage()
    c.save()
