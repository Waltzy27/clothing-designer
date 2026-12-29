"""export (split from the single-file script)."""
import math
import os
from typing import Dict, List, Tuple

from reportlab.lib.units import mm as RL_MM
from reportlab.pdfgen import canvas as rl_canvas
import ezdxf

from .catalogs import SEAM_BADGE_MAP
from .drapexd import extract_corner_points, unfold_piece_for_3d
from .geometry import _dedupe_closed_ring, build_piece_shapely_polygon, solve_catenary_curve
from .models import BodyMeasurements, GenerationResult, PatternPiece, Point2D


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


def layout_pieces_drapexd_anatomical(pieces: List[PatternPiece], gap_cm: float = 8.0) -> List[Tuple[PatternPiece, float, float]]:
    front_top, front_bot, back_top, back_bot, extras = [], [], [], [], []
    for p in pieces:
        r = p.role or ""
        if r in ("front_bodice", "front_center_princess", "front_side_princess", "front_onepiece", "front_mesh_yoke", "cup", "bandeau"): front_top.append(p)
        elif r in ("front_skirt", "front_bottom", "front_pant"): front_bot.append(p)
        elif r in ("back_bodice", "back_center_princess", "back_side_princess", "back_onepiece"): back_top.append(p)
        elif r in ("back_skirt", "back_bottom", "back_pant"): back_bot.append(p)
        else: extras.append(p)

    if not (front_top or back_top or front_bot or back_bot):
        return layout_pieces(pieces, gap_cm=gap_cm, max_row_w=160.0)

    def bounds_of(piece: PatternPiece) -> Tuple[float, float, float, float]:
        pts = piece.effective_sew_outline or piece.sew_outline
        xs, ys = [pt[0] for pt in pts], [pt[1] for pt in pts]
        return min(xs), min(ys), max(xs), max(ys)

    def stack_row(plist: List[PatternPiece], start_x: float, start_y: float):
        out, cx, max_h = [], start_x, 0.0
        for pc in plist:
            mnx, mny, mxx, mxy = bounds_of(pc)
            out.append((pc, cx - mnx, start_y - mny))
            cx += (mxx - mnx) + gap_cm * 0.7
            max_h = max(max_h, mxy - mny)
        return out, max(start_x, cx - gap_cm * 0.7), max_h

    placed: List[Tuple[PatternPiece, float, float]] = []
    ft_pl, ft_max_x, ft_h = stack_row(front_top, 4.0, 4.0); placed.extend(ft_pl)
    fb_pl, fb_max_x, _ = stack_row(front_bot, 4.0, (4.0 + ft_h + gap_cm) if front_top else 4.0); placed.extend(fb_pl)
    back_x = max(ft_max_x, fb_max_x, 40.0) + gap_cm * 1.5
    bt_pl, bt_max_x, bt_h = stack_row(back_top, back_x, 4.0); placed.extend(bt_pl)
    bb_pl, bb_max_x, _ = stack_row(back_bot, back_x, (4.0 + bt_h + gap_cm) if back_top else 4.0); placed.extend(bb_pl)
    extra_x = max(bt_max_x, bb_max_x, back_x + 40.0) + gap_cm * 1.5
    placed.extend(stack_row(extras, extra_x, 4.0)[0])
    return placed


def export_dxf_aama(
    result: GenerationResult,
    filepath: str,
    net_for_drapexd: bool = True,
    unfold_for_3d: bool = False,
    shell_only: bool = False,
    anatomical_layout: bool = False,
    v_cut_darts: bool = False,
):
    MM_SCALE = 10.0
    doc = ezdxf.new("R2000")
    doc.header["$INSUNITS"], doc.header["$MEASUREMENT"] = 4, 1
    msp = doc.modelspace()
    for layer_num, color in [(1, 7), (2, 1), (4, 1), (6, 4), (7, 3), (8, 5), (13, 6), (14, 2), (15, 7)]:
        doc.layers.add(str(layer_num), color=color)

    raw_pieces = [p for p in result.pieces if (not shell_only or p.category == "Main")]
    if not raw_pieces: raw_pieces = list(result.pieces)

    # Keep original seam_index_ranges for edge-anchored seam-match badge placement
    export_pairs = [(unfold_piece_for_3d(p, v_cut_darts=v_cut_darts) if unfold_for_3d else p, p) for p in raw_pieces]
    placed = layout_pieces_drapexd_anatomical([ep for ep, _ in export_pairs], gap_cm=8.0) if anatomical_layout else layout_pieces([ep for ep, _ in export_pairs], gap_cm=8.0, max_row_w=160.0)
    orig_by_id = {id(ep): orig for ep, orig in export_pairs}

    for idx, (p, ox, oy) in enumerate(placed):
        orig_p = orig_by_id.get(id(p), p)
        blk_name = f"PIECE_{idx + 1}_{''.join(c for c in p.name if c.isalnum())[:16]}"
        blk = doc.blocks.new(name=blk_name)

        def tx(pt: Point2D) -> Point2D:
            return (pt[0] * MM_SCALE, -pt[1] * MM_SCALE)

        sew_eff = p.effective_sew_outline or p.sew_outline
        boundary = _dedupe_closed_ring(sew_eff if net_for_drapexd or not p.cut_outline else p.cut_outline)
        if len(boundary) >= 3:
            blk.add_lwpolyline([tx(pt) for pt in boundary], close=True, dxfattribs={"layer": "1"})
            for corner_pt in extract_corner_points(boundary, angle_thresh_deg=24.0):
                blk.add_point(tx(corner_pt), dxfattribs={"layer": "2"})

        if not net_for_drapexd and p.cut_outline:
            sew_ring = _dedupe_closed_ring(sew_eff)
            if len(sew_ring) >= 3:
                blk.add_lwpolyline([tx(pt) for pt in sew_ring], close=True, dxfattribs={"layer": "14"})

        for h_ring in p.computed_holes:
            hr = _dedupe_closed_ring(h_ring)
            if len(hr) >= 3: blk.add_lwpolyline([tx(pt) for pt in hr], close=True, dxfattribs={"layer": "1" if net_for_drapexd else "14"})
        if not net_for_drapexd:
            for ch_ring in p.computed_cut_holes:
                chr_clean = _dedupe_closed_ring(ch_ring)
                if len(chr_clean) >= 3: blk.add_lwpolyline([tx(pt) for pt in chr_clean], close=True, dxfattribs={"layer": "1"})

        for d in p.darts: blk.add_lwpolyline([tx(pt) for pt in d], close=False, dxfattribs={"layer": "8"})
        for il in p.internal_lines + p.hw_internal_lines: blk.add_lwpolyline([tx(pt) for pt in il], close=False, dxfattribs={"layer": "8"})
        for p0, p1, mv in p.pleat_lines:
            blk.add_line(tx(p0), tx(p1), dxfattribs={"layer": "8"})
            blk.add_text(mv, dxfattribs={"layer": "15", "height": 5.5, "insert": tx(((p0[0] + p1[0]) * 0.5, p0[1] + 2.0))})
        for cat in p.catenaries:
            c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
            blk.add_lwpolyline([tx(pt) for pt in c_pts], close=False, dxfattribs={"layer": "8"})
        for nx, ny, dx, dy in p.notches: blk.add_line(tx((nx, ny)), tx((nx + dx * 0.6, ny + dy * 0.6)), dxfattribs={"layer": "4"})
        for dh in p.drill_holes + p.hw_drill_holes: blk.add_point(tx(dh), dxfattribs={"layer": "13"})
        if p.grainline: blk.add_line(tx(p.grainline[0]), tx(p.grainline[1]), dxfattribs={"layer": "7"})
        if p.fold_line: blk.add_line(tx(p.fold_line[0]), tx(p.fold_line[1]), dxfattribs={"layer": "6"})

        xs, ys = [pt[0] for pt in boundary], [pt[1] for pt in boundary]
        cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
        blk.add_text(f"{p.name} ({p.cut_qty})", dxfattribs={"layer": "15", "height": 9.5, "insert": tx((cx - 4.0, cy))})
        for hw in p.hardware: blk.add_text(f"HW: {hw.hw_type}", dxfattribs={"layer": "15", "height": 6.0, "insert": tx((hw.cx_cm, hw.cy_cm))})

        # Edge-Anchored Seam-Match Labels (Layer 15) for fast DrapeXD sewing
        if net_for_drapexd:
            for seam_name, (i0, i1) in orig_p.seam_index_ranges.items():
                badge = SEAM_BADGE_MAP.get(seam_name)
                if badge and 0 <= i0 < i1 < len(orig_p.sew_outline):
                    mid_pt = orig_p.sew_outline[(i0 + i1) // 2]
                    # Pull label slightly inward toward piece center
                    ix = mid_pt[0] + (cx - mid_pt[0]) * 0.16
                    iy = mid_pt[1] + (cy - mid_pt[1]) * 0.16
                    blk.add_text(badge, dxfattribs={"layer": "15", "height": 6.5, "insert": tx((ix, iy))})
                    if unfold_for_3d and orig_p.on_fold and abs(mid_pt[0]) > 1.0:
                        blk.add_text(badge, dxfattribs={"layer": "15", "height": 6.5, "insert": tx((-ix, iy))})

        msp.add_blockref(blk_name, (ox * MM_SCALE, -oy * MM_SCALE))

    doc.saveas(filepath)
    with open(os.path.splitext(filepath)[0] + "_seam_map.txt", "w", encoding="utf-8") as f:
        f.write(result.seam_map_text)


def export_companion_obj_wrapped(result: GenerationResult, m: BodyMeasurements, filepath: str):
    """
    Experimental Pre-Wrapped 3D Companion .OBJ Exporter (units: cm):
    Triangulates unfolded Main Shell pieces and wraps Front panels around +Z,
    Back panels around -Z, and Sleeves around ±X at shoulder height, with 2D pattern UVs (vt).
    """
    from shapely.ops import triangulate

    shell_pieces = [unfold_piece_for_3d(p, v_cut_darts=True) for p in result.pieces if p.category == "Main"]
    if not shell_pieces:
        shell_pieces = [unfold_piece_for_3d(p, v_cut_darts=True) for p in result.pieces]

    radius_torso = max(12.0, (m.full_bust / (2.0 * math.pi)) + 1.2)
    hps_y = m.waist_to_floor + m.front_waist_len  # High-point shoulder height from floor (cm)
    waist_y = m.waist_to_floor

    lines = [
        f"# Pre-Wrapped 3D Garment Companion OBJ — {result.style_title}",
        "# Units: Centimeters (cm) | Y-Up | Front = +Z, Back = -Z",
        "# Paired with DrapeXD 3D-Ready DXF for experimental CLO/3D garment import",
    ]
    v_offset = 1

    for p in shell_pieces:
        poly = build_piece_shapely_polygon(p)
        if poly.is_empty:
            continue
        tris = [t for t in triangulate(poly) if poly.contains(t.representative_point())]
        if not tris:
            continue

        role = p.role or ""
        is_back = "back" in role
        is_sleeve = "sleeve" in role
        is_lower = any(k in role for k in ("skirt", "bottom", "pant"))
        min_x, min_y, max_x, max_y = poly.bounds
        cx = (min_x + max_x) * 0.5
        y_top_world = waist_y if is_lower else hps_y

        def wrap_pt(x_cm: float, y_cm: float) -> Tuple[float, float, float]:
            lx = x_cm - cx
            wy = y_top_world - (y_cm - min_y)
            if is_sleeve:
                theta = lx / 6.5
                sx = (radius_torso + 7.0) + 6.5 * math.sin(theta)
                sz = 6.5 * math.cos(theta)
                return (sx, wy, sz)
            theta = lx / radius_torso
            if is_back:
                return (-radius_torso * math.sin(theta), wy, -radius_torso * math.cos(theta))
            return (radius_torso * math.sin(theta), wy, radius_torso * math.cos(theta))

        grp_name = "".join(c if c.isalnum() else "_" for c in p.name)
        lines.append(f"g {grp_name}")

        vert_map: Dict[Tuple[float, float], int] = {}
        local_verts: List[Tuple[float, float]] = []
        faces: List[Tuple[int, int, int]] = []

        for tri in tris:
            coords = list(tri.exterior.coords)[:3]
            f_idx = []
            for vx, vy in coords:
                key = (round(vx, 3), round(vy, 3))
                if key not in vert_map:
                    vert_map[key] = v_offset + len(local_verts)
                    local_verts.append((vx, vy))
                f_idx.append(vert_map[key])
            faces.append((f_idx[0], f_idx[1], f_idx[2]))

        for vx, vy in local_verts:
            wx, wy, wz = wrap_pt(vx, vy)
            lines.append(f"v {wx:.3f} {wy:.3f} {wz:.3f}")
        for vx, vy in local_verts:
            lines.append(f"vt {vx * 0.01:.4f} {-vy * 0.01:.4f}")
        for a_, b_, c_ in faces:
            lines.append(f"f {a_}/{a_} {b_}/{b_} {c_}/{c_}")
        v_offset += len(local_verts)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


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
    c.setStrokeColorRGB(0.45, 0.2, 0.75)
    for p0, p1, mv in p.pleat_lines:
        c.setDash(3, 2) if mv == "V" else c.setDash()
        draw_poly([p0, p1], False)
    c.setStrokeColorRGB(0.65, 0.45, 0.05); c.setDash()
    for hl in p.hw_internal_lines: draw_poly(hl, False)
    for cat in p.catenaries:
        c_pts, _ = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
        draw_poly(c_pts, False)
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
