"""drapexd (split from the single-file script)."""
import copy
import math
from typing import List, Optional, Tuple

from shapely.geometry import LineString, Polygon
import numpy as np

from .geometry import _dedupe_closed_ring, cubic_bezier, generate_hardware_geometry, make_grainline, mirror_piece_to_shapely, offset_polygon, polyline_length
from .models import GenerationResult, PatternPiece, Point2D


def notch_darts_into_perimeter(ext_pts: List[Point2D], darts: List[List[Point2D]]) -> List[Point2D]:
    """Boolean-carves V-dart triangles cleanly out of the outer perimeter for 2-click DrapeXD sewing."""
    if not darts or len(ext_pts) < 3:
        return list(ext_pts)
    poly = Polygon(ext_pts).buffer(0)
    for d in darts:
        if len(d) != 3:
            continue
        p0, apex, p2 = d[0], d[1], d[2]
        # Extend base legs slightly outward (0.4 cm) so Shapely boolean cut slices cleanly through the boundary
        vx0, vy0 = p0[0] - apex[0], p0[1] - apex[1]
        vx2, vy2 = p2[0] - apex[0], p2[1] - apex[1]
        l0, l2 = max(1e-3, math.hypot(vx0, vy0)), max(1e-3, math.hypot(vx2, vy2))
        e0 = (p0[0] + (vx0 / l0) * 0.45, p0[1] + (vy0 / l0) * 0.45)
        e2 = (p2[0] + (vx2 / l2) * 0.45, p2[1] + (vy2 / l2) * 0.45)
        try:
            tri = Polygon([e0, apex, e2]).buffer(0)
            diff = poly.difference(tri)
            if diff.geom_type == "MultiPolygon":
                diff = max(diff.geoms, key=lambda g: g.area)
            if not diff.is_empty and diff.geom_type == "Polygon":
                poly = diff
        except Exception:
            pass
    return [(float(x), float(y)) for x, y in poly.exterior.coords]


def auto_matched_arc_notches(p: PatternPiece) -> List[Tuple[float, float, float, float]]:
    """Generates matched alignment notches along long seams (every 12 cm) for smooth DrapeXD segment sewing."""
    extra: List[Tuple[float, float, float, float]] = []
    for label, (i0, i1) in p.seam_index_ranges.items():
        if 0 <= i0 < i1 < len(p.sew_outline):
            seg = p.sew_outline[i0 : i1 + 1]
            length = polyline_length(seg)
            if length < 16.0:
                continue
            ls = LineString(seg)
            n_marks = max(1, min(3, int(length // 14.0)))
            for k in range(1, n_marks + 1):
                frac = k / (n_marks + 1)
                pt = ls.interpolate(frac, normalized=True)
                pt_b = ls.interpolate(min(1.0, frac + 0.02), normalized=True)
                tx, ty = pt_b.x - pt.x, pt_b.y - pt.y
                tl = max(1e-4, math.hypot(tx, ty))
                # Inward normal
                nx, ny = -ty / tl, tx / tl
                extra.append((float(pt.x), float(pt.y), float(nx), float(ny)))
    return extra


def unfold_piece_for_3d(p: PatternPiece, v_cut_darts: bool = False) -> PatternPiece:
    """
    Creates a full left+right unfolded PatternPiece ready for DrapeXD 3D draping:
    mirrors exterior, cutouts, darts, internal lines, notches, drills, hardware, and pleat lines.
    Optionally notches darts directly into the outer perimeter (True V-Cut Darts).
    """
    base = copy.deepcopy(p)
    base.notches = list(base.notches) + auto_matched_arc_notches(base)

    if not base.on_fold or base.is_full_width:
        ext = list(base.effective_sew_outline or base.sew_outline)
        if v_cut_darts and base.darts:
            ext = notch_darts_into_perimeter(ext, base.darts)
            base.darts = []
        base.sew_outline = ext
        base.effective_sew_outline = ext
        base.cut_outline = []
        return base

    full_poly = mirror_piece_to_shapely(base)
    ext = [(float(x), float(y)) for x, y in full_poly.exterior.coords]
    holes = [[(float(x), float(y)) for x, y in ring.coords] for ring in full_poly.interiors]
    min_y, max_y = full_poly.bounds[1], full_poly.bounds[3]

    darts = list(base.darts) + [[(-x, y) for x, y in d] for d in base.darts]
    if v_cut_darts and darts:
        ext = notch_darts_into_perimeter(ext, darts)
        darts = []

    int_lines = list(base.internal_lines) + [[(-x, y) for x, y in il] for il in base.internal_lines]
    pleats = list(base.pleat_lines) + [((-p0[0], p0[1]), (-p1[0], p1[1]), mv) for p0, p1, mv in base.pleat_lines]
    notches = list(base.notches) + [(-nx, ny, -dx, dy) for nx, ny, dx, dy in base.notches if abs(nx) > 0.05]
    drills = list(base.drill_holes) + [(-x, y) for x, y in base.drill_holes if abs(x) > 0.05]

    hw_lines, hw_drills = [], []
    for hw in base.hardware:
        hl, hd = generate_hardware_geometry(hw)
        hw_lines.extend(hl); hw_drills.extend(hd)
        if abs(hw.cx_cm) >= 1.2:
            hw_lines.extend([[(-x, y) for x, y in line] for line in hl])
            hw_drills.extend([(-x, y) for x, y in hd])

    base.on_fold = False
    base.is_full_width = True
    base.sew_outline = ext
    base.effective_sew_outline = ext
    base.cut_outline = []
    base.computed_holes = holes
    base.computed_cut_holes = []
    base.darts = darts
    base.internal_lines = int_lines
    base.pleat_lines = pleats
    base.hw_internal_lines = hw_lines
    base.notches = notches
    base.drill_holes = drills
    base.hw_drill_holes = hw_drills
    base.fold_line = ((0.0, min_y), (0.0, max_y))
    base.grainline = make_grainline(ext, base.grain_angle)
    base.cut_qty = base.cut_qty.replace("on Fold", "(Unfolded 3D Shell)")
    return base


def rotate_bodice_dart(p: PatternPiece, target: str) -> str:
    """Pivots bust/waist dart intake into French, Shoulder, Center-Front, or Gather volume."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    w, h = max_x - min_x, max_y - min_y
    apex = (min_x + w * 0.44, min_y + h * 0.56)

    if "French" in target:
        p.darts = [[(max_x, max_y - 3.5), (apex[0] + 1.5, apex[1] + 0.5), (max_x, max_y - 0.5)]]
        p.drill_holes = [(apex[0] + 2.2, apex[1] + 1.0)]
        p.notes = "Rotated to French Dart (diagonal side-waist to bust apex)"
    elif "Shoulder" in target:
        sh_x = min_x + w * 0.52
        p.darts = [[(sh_x - 1.5, min_y + 1.5), (apex[0], apex[1] - 2.0), (sh_x + 1.5, min_y + 1.5)]]
        p.drill_holes = [(apex[0], apex[1] - 1.0)]
        p.notes = "Rotated to Shoulder Dart"
    elif "Center-Front" in target:
        p.darts = [[(min_x, apex[1] - 1.5), (apex[0] - 2.0, apex[1]), (min_x, apex[1] + 1.5)]]
        p.drill_holes = [(apex[0] - 2.8, apex[1])]
        p.notes = "Rotated to Center-Front Bust Dart"
    else:
        p.darts = []
        p.drill_holes = []
        p.internal_lines.append([(min_x + 1.0, max_y - 1.5), (max_x - 1.0, max_y - 1.5)])
        p.notes = "Dart intake converted to Neckline / Waist Gathers (baste & pull to fit)"
    return p.notes


def generate_flounce_or_ruffle_for_piece(p: PatternPiece, mode: str) -> Optional[PatternPiece]:
    """Generates a matched Circular Spiral Flounce or Gathered Ruffle Strip for the selected piece's hem."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    hem_span = (max(xs) - min(xs)) * (2.0 if p.on_fold else 1.0)
    if "Flounce" in mode:
        r_in = max(4.0, hem_span / (2.0 * math.pi))
        fl_w = 12.0
        r_out = r_in + fl_w
        in_arc = [(r_out + r_in * math.cos(t), r_out + r_in * math.sin(t)) for t in np.linspace(0.0, math.pi * 1.5, 22)]
        out_arc = [(r_out + r_out * math.cos(t), r_out + r_out * math.sin(t)) for t in np.linspace(math.pi * 1.5, 0.0, 26)]
        pts = in_arc + out_arc + [in_arc[0]]
        return PatternPiece(
            name=f"{p.name} Circular Flounce", category="Support", cut_qty="Cut 2 (Join into Spiral Flounce)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, 0.8),
            grainline=make_grainline(pts, 45.0), notes=f"Inner arc matched to {hem_span:.1f} cm edge | Flounce width: 12 cm",
            sa_cm=0.8, grain_angle=45.0,
        )
    if "Ruffle" in mode:
        r_len = hem_span * 2.0
        pts = [(0.0, 0.0), (r_len, 0.0), (r_len, 11.0), (0.0, 11.0), (0.0, 0.0)]
        return PatternPiece(
            name=f"{p.name} Gathered Ruffle (2.0x)", category="Support", cut_qty="Cut 1 Strip (Gather 2:1)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, 0.8),
            internal_lines=[[(0.0, 1.0), (r_len, 1.0)]], grainline=make_grainline(pts, 0.0),
            notes=f"2.0x gather ratio for {hem_span:.1f} cm edge (cut length {r_len:.1f} cm)", sa_cm=0.8,
        )
    return None


def apply_pleats_or_scallops_to_piece(p: PatternPiece, mode: str):
    """Expands a piece into Knife/Box Pleats (with M/V fold lines on Layer 8) or carves a Scalloped Hem."""
    xs, ys = [pt[0] for pt in p.sew_outline], [pt[1] for pt in p.sew_outline]
    min_x, max_x, min_y, max_y = min(xs), max(xs), min(ys), max(ys)
    if "Pleats" in mode:
        is_box = "Box" in mode
        factor = 2.5 if is_box else 2.2
        p.sew_outline = [(min_x + (x - min_x) * factor, y) for x, y in p.sew_outline]
        new_max_x = min_x + (max_x - min_x) * factor
        n_pleats = 5 if is_box else 6
        step = (new_max_x - min_x) / n_pleats
        p.pleat_lines = []
        for i in range(1, n_pleats):
            px = min_x + i * step
            p.pleat_lines.append(((px, min_y + 0.8), (px, max_y - 0.8), "M"))
            vx = px + step * (0.35 if is_box else 0.45)
            if vx < new_max_x - 0.5:
                p.pleat_lines.append(((vx, min_y + 0.8), (vx, max_y - 0.8), "V"))
        p.notes = f"{'Box' if is_box else 'Knife'} Pleat Expansion ({factor:.1f}x) | M=Mountain, V=Valley fold lines"
    elif "Scallop" in mode:
        # Carve soft scalloped arches along the bottom hem (y near max_y)
        sc_w = max(2.8, (max_x - min_x) / 6.0)
        sc_pts = []
        n_sc = max(3, int(round((max_x - min_x) / sc_w)))
        actual_w = (max_x - min_x) / n_sc
        for i in range(n_sc):
            x0, x1 = max_x - i * actual_w, max_x - (i + 1) * actual_w
            xm = (x0 + x1) * 0.5
            sc_pts.extend(cubic_bezier((x0, max_y), (x0 - actual_w * 0.15, max_y + 1.8), (xm + actual_w * 0.15, max_y + 1.8), (xm, max_y + 1.8), 5))
            sc_pts.extend(cubic_bezier((xm, max_y + 1.8), (xm - actual_w * 0.15, max_y + 1.8), (x1 + actual_w * 0.15, max_y), (x1, max_y), 5)[1:])
        # Replace bottom segment points near max_y
        new_ring = [pt for pt in p.sew_outline[:-1] if pt[1] < max_y - 1.5]
        new_ring.extend(sc_pts)
        if new_ring:
            new_ring.append(new_ring[0])
            p.sew_outline = new_ring
        p.notes = f"Scalloped Hem Edge ({n_sc} arches × {actual_w:.1f} cm)"


def calculate_bolt_nesting(result: GenerationResult, bolt_width_cm: float = 152.0, gap_cm: float = 1.8) -> str:
    """
    Packs all pattern pieces (expanding Cut 2 pieces into 2 instances, keeping on_fold at selvedge)
    into a standard fabric bolt width to calculate exact linear yardage/meters and waste %.
    """
    items: List[Tuple[str, float, float, float, bool]] = []  # (name, w, h, area, on_fold)
    for p in result.pieces:
        if "Reference Note" in p.name:
            continue
        pts = p.cut_outline if p.cut_outline else (p.effective_sew_outline or p.sew_outline)
        poly = Polygon(pts).buffer(0)
        min_x, min_y, max_x, max_y = poly.bounds
        w, h = max_x - min_x, max_y - min_y
        qty = 2 if ("Cut 2" in p.cut_qty or "2 Cups" in p.cut_qty) else (4 if "Cut 4" in p.cut_qty else 1)
        for q in range(qty):
            # If piece is wider than bolt, allow 90 deg rotation only if cross-grain permitted
            pw, ph = (w, h) if w <= bolt_width_cm - 2.0 else (h, w)
            items.append((f"{p.name} #{q+1}" if qty > 1 else p.name, pw, ph, poly.area, p.on_fold))

    # First-Fit Decreasing Height (FFDH) shelf packing along bolt length (Y = fabric length, X = bolt width)
    items.sort(key=lambda x: (-int(x[4]), -x[2], -x[1]))
    shelves: List[Tuple[float, float, List[str]]] = []  # (used_x, shelf_h, names)
    total_piece_area = 0.0

    for name, w, h, area, on_fold in items:
        total_piece_area += area
        placed = False
        for idx, (ux, sh, names) in enumerate(shelves):
            if ux + w + gap_cm <= bolt_width_cm and h <= sh * 1.15:
                shelves[idx] = (ux + w + gap_cm, max(sh, h), names + [name])
                placed = True
                break
        if not placed:
            shelves.append((w + gap_cm, h, [name]))

    total_len_cm = sum(sh + gap_cm for _, sh, _ in shelves) + 10.0  # +10 cm shrinkage/squaring buffer
    total_len_m = total_len_cm / 100.0
    total_len_yd = total_len_m * 1.09361
    bolt_area = max(1.0, bolt_width_cm * total_len_cm)
    eff_pct = min(98.0, (total_piece_area / bolt_area) * 100.0)
    waste_pct = max(2.0, 100.0 - eff_pct)

    lines = [
        f"=== FABRIC BOLT NESTING & YARDAGE REPORT ({bolt_width_cm:.0f} cm / {bolt_width_cm/2.54:.0f}\" Bolt) ===",
        f"Total Cut Instances Packed: {len(items)} | Grain-Locked Shelves: {len(shelves)}",
        f"REQUIRED FABRIC LENGTH: {total_len_m:.2f} meters ({total_len_yd:.2f} yards) [includes 10 cm squaring buffer]",
        f"Marker Efficiency: {eff_pct:.1f}%  |  Estimated Offcut Waste: {waste_pct:.1f}%",
        "",
        "SHELF CUTTING LAYOUT (Selvedge to Selvedge):",
    ]
    for i, (ux, sh, names) in enumerate(shelves, start=1):
        lines.append(f"  Row {i} (Height {sh:.1f} cm, Width {ux:.1f}/{bolt_width_cm:.0f} cm): {', '.join(names)}")
    return "\n".join(lines)


def drapexd_physics_cheat_sheet(result: GenerationResult) -> str:
    """Outputs recommended DrapeXD / CLO3D cloth simulation physics presets based on craft & weave."""
    vp = result.viz_params
    disc = result.discipline
    weave = vp.get("weave", "woven")
    if disc == "Macramé":
        preset = "Weight: 320–450 GSM | Stretch (Warp/Weft): 2% / 8% | Bending: Medium-High (55) | Friction: 0.75 (cotton cord)"
    elif disc == "Crochet":
        preset = "Weight: 240–360 GSM | Stretch (Warp/Weft): 8% / 14% | Bending: Medium (40) | Friction: 0.65 (yarn grip)"
    elif disc == "Performance & Activewear" or weave == "knit":
        preset = "Weight: 210–260 GSM | Stretch (Warp/Weft): 55% / 60% | Bending: Low (18) | Recovery: High | Friction: 0.45"
    elif weave == "sheer_mesh":
        preset = "Weight: 75–110 GSM | Stretch (Warp/Weft): 45% / 45% | Bending: Very Low (10) | Friction: 0.35"
    elif weave == "satin":
        preset = "Weight: 95–135 GSM | Stretch (Warp/Weft): 1% / 3% (Bias: 22%) | Bending: Very Low (12) | Friction: 0.22"
    elif weave == "twill":
        preset = "Weight: 310–420 GSM | Stretch (Warp/Weft): 0% / 1% | Bending: High (78) | Friction: 0.65 (coutil/denim)"
    else:
        preset = "Weight: 145–190 GSM | Stretch (Warp/Weft): 1% / 2% | Bending: Medium (42) | Friction: 0.45"
    return f"\n=== DRAPEXD / CLO3D RECOMMENDED FABRIC PHYSICS ===\n  • {preset}"


def extract_corner_points(pts: List[Point2D], angle_thresh_deg: float = 24.0) -> List[Point2D]:
    ring = _dedupe_closed_ring(pts)
    n = len(ring)
    if n < 3: return ring
    corners: List[Point2D] = []
    for i in range(n):
        p0, p1, p2 = ring[(i - 1) % n], ring[i], ring[(i + 1) % n]
        v1, v2 = (p1[0] - p0[0], p1[1] - p0[1]), (p2[0] - p1[0], p2[1] - p1[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4: continue
        cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        if math.degrees(math.acos(cos_a)) >= angle_thresh_deg:
            corners.append(p1)
    return corners
