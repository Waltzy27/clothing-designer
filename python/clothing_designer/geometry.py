"""geometry (split from the single-file script)."""
import math
from typing import List, Tuple

from shapely import affinity
from shapely.geometry import Polygon, box as shapely_box
import numpy as np

from .models import CutoutFeature, GenerationResult, HardwareAnchor, PatternPiece, Point2D


CUTOUT_SHAPES = ["Keyhole", "Teardrop", "Diamond", "Oval", "Arch / Bridge", "Side-Waist / Rib"]


HARDWARE_TYPES = [
    "Metal Neckpiece / Collar Bar", "O-Ring Connector", "D-Ring Anchor",
    "U-Bar / V-Wire Separator", "Chain Strap Anchor",
    "Grommet / Eyelet Lacing Row", "Boning Channel", "Underwire Channel",
]


ATTACHMENT_MODES = [
    "Loop / Casing Tab (+2.5 cm)", "Gathered Edge (1.6x Width)",
    "Direct Cord Mount (Lark's Head)", "Surface Mount / Sew-In",
]


PRINCESS_MODES = [
    "Standard Darts (No Split)",
    "Armhole Princess Seams (Corset / Gown)",
    "Shoulder Princess Seams (Tailored)",
]


ADVANCED_SLEEVES = [
    "Sleeveless", "Cap", "Short", "Elbow", "3/4", "Long",
    "Puff", "Bell", "Bishop (With Cuff)", "Flutter",
    "Raglan", "Dolman / Batwing", "Cold-Shoulder",
]


SKIRT_MODIFIERS = [
    "Standard Hem", "High-Low Hem", "Handkerchief Hem",
    "Asymmetrical Side Slit", "Godet Flare Inserts (4x)",
]


def cubic_bezier(p0: Point2D, p1: Point2D, p2: Point2D, p3: Point2D, n: int = 18) -> List[Point2D]:
    t = np.linspace(0.0, 1.0, n)
    pts = []
    for ti in t:
        u = 1.0 - ti
        x = u**3 * p0[0] + 3 * u**2 * ti * p1[0] + 3 * u * ti**2 * p2[0] + ti**3 * p3[0]
        y = u**3 * p0[1] + 3 * u**2 * ti * p1[1] + 3 * u * ti**2 * p2[1] + ti**3 * p3[1]
        pts.append((float(x), float(y)))
    return pts


def polyline_length(pts: List[Point2D]) -> float:
    return sum(math.hypot(pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]) for i in range(len(pts) - 1))


def offset_polygon(pts: List[Point2D], allowance_cm: float, on_fold: bool = False) -> List[Point2D]:
    if allowance_cm <= 0.001 or len(pts) < 3:
        return list(pts)
    try:
        poly = Polygon(pts)
        if not poly.is_valid: poly = poly.buffer(0)
        buffered = poly.buffer(allowance_cm, join_style=2, mitre_limit=2.5)
        if on_fold:
            minx, miny, maxx, maxy = buffered.bounds
            buffered = buffered.intersection(shapely_box(0.0, miny - 5.0, maxx + 5.0, maxy + 5.0))
        if buffered.geom_type == "MultiPolygon":
            buffered = max(buffered.geoms, key=lambda g: g.area)
        return [(float(x), float(y)) for x, y in buffered.exterior.coords]
    except Exception:
        return list(pts)


def solve_catenary_curve(p1: Point2D, p2: Point2D, sag_cm: float, n: int = 24) -> Tuple[List[Point2D], float]:
    """
    Solves a gravity-hung catenary curve y(u) = chord_y + sag * (1 - (cosh(k*(2u-1)) - 1)/(cosh(k) - 1))
    passing cleanly through p1 and p2 with exact vertical drop `sag_cm` (+Y is downward in CAD).
    Returns sampled 2D points and exact arc length in cm.
    """
    span = max(0.5, abs(p2[0] - p1[0]))
    sag = max(0.5, sag_cm)
    # Approximate catenary stiffness k from sag/span ratio via hyperbolic cosine relation
    ratio = sag / (span * 0.5)
    k = max(0.25, min(4.5, math.asinh(ratio * 1.45) * 1.35))
    denom = max(1e-6, math.cosh(k) - 1.0)
    pts: List[Point2D] = []
    for i in range(n):
        u = i / (n - 1)
        x = p1[0] + (p2[0] - p1[0]) * u
        y_chord = p1[1] + (p2[1] - p1[1]) * u
        # 0 at endpoints (u=0,1), +sag at midpoint (u=0.5)
        drop = sag * (1.0 - (math.cosh(k * (2.0 * u - 1.0)) - 1.0) / denom)
        pts.append((float(x), float(y_chord + drop)))
    return pts, polyline_length(pts)


def generate_cutout_polygon(c: CutoutFeature) -> Polygon:
    rx, ry = max(0.6, c.width_cm * 0.5), max(0.6, c.height_cm * 0.5)
    if c.shape == "Diamond":
        pts = [(0.0, -ry), (rx, 0.0), (0.0, ry), (-rx, 0.0)]
    elif c.shape == "Oval":
        pts = [(rx * math.cos(a), ry * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 32, endpoint=False)]
    elif c.shape == "Teardrop":
        pts = cubic_bezier((0.0, -ry), (rx * 0.45, -ry * 0.35), (rx * 1.15, ry * 0.55), (0.0, ry), 16) + cubic_bezier((0.0, ry), (-rx * 1.15, ry * 0.55), (-rx * 0.45, -ry * 0.35), (0.0, -ry), 16)[1:-1]
    elif c.shape == "Keyhole":
        pts = cubic_bezier((rx * 0.22, -ry), (rx * 0.25, -ry * 0.25), (rx * 1.12, ry * 0.35), (0.0, ry), 18) + cubic_bezier((0.0, ry), (-rx * 1.12, ry * 0.35), (-rx * 0.25, -ry * 0.25), (-rx * 0.22, -ry), 18)[1:]
    elif c.shape == "Arch / Bridge":
        pts = [(rx * math.cos(a), -ry * 0.1 + ry * 0.9 * math.sin(a)) for a in np.linspace(math.pi, 2 * math.pi, 20)] + [(rx, ry), (-rx, ry)]
    else:
        pts = cubic_bezier((-rx, 0.0), (-rx * 0.4, -ry * 1.15), (rx * 0.4, -ry * 1.15), (rx, 0.0), 16) + cubic_bezier((rx, 0.0), (rx * 0.4, ry * 1.15), (-rx * 0.4, ry * 1.15), (-rx, 0.0), 16)[1:-1]
    poly = Polygon(pts).buffer(0)
    if abs(c.angle_deg) > 0.1: poly = affinity.rotate(poly, c.angle_deg, origin=(0.0, 0.0))
    return affinity.translate(poly, xoff=c.cx_cm, yoff=c.cy_cm)


def generate_hardware_geometry(hw: HardwareAnchor) -> Tuple[List[List[Point2D]], List[Point2D]]:
    lines, drills = [], []
    rad = math.radians(hw.angle_deg)
    ca, sa = math.cos(rad), math.sin(rad)

    def xform(x: float, y: float) -> Point2D:
        return (hw.cx_cm + x * ca - y * sa, hw.cy_cm + x * sa + y * ca)

    if "Metal Neckpiece" in hw.hw_type:
        hw_w, hw_h = max(4.0, hw.width_cm), max(1.5, hw.height_cm)
        curve = cubic_bezier((-hw_w * 0.5, -hw_h * 0.4), (-hw_w * 0.25, hw_h * 0.55), (hw_w * 0.25, hw_h * 0.55), (hw_w * 0.5, -hw_h * 0.4), 16)
        lines.extend([[xform(x, y) for x, y in curve], [xform(x, y + 2.2) for x, y in curve]])
        drills.extend([xform(-hw_w * 0.5, -hw_h * 0.4), xform(hw_w * 0.5, -hw_h * 0.4)])
    elif "O-Ring" in hw.hw_type:
        r = max(0.8, hw.width_cm * 0.5)
        ring = [xform(r * math.cos(a), r * math.sin(a)) for a in np.linspace(0, 2 * math.pi, 24)]
        ring.append(ring[0]); lines.append(ring); drills.append(xform(0.0, 0.0))
    elif "D-Ring" in hw.hw_type:
        r = max(0.8, hw.width_cm * 0.5)
        arc = [xform(r * math.cos(a), r * math.sin(a)) for a in np.linspace(-math.pi * 0.5, math.pi * 0.5, 14)]
        arc.append(arc[0]); lines.append(arc); drills.append(xform(0.0, 0.0))
    elif "U-Bar" in hw.hw_type:
        uw, uh = max(2.0, hw.width_cm * 0.5), max(3.0, hw.height_cm)
        lines.append([xform(-uw, -uh * 0.5)] + [xform(uw * math.cos(a), uh * 0.2 + uw * 0.9 * math.sin(a)) for a in np.linspace(math.pi, 0.0, 14)] + [xform(uw, -uh * 0.5)])
        drills.extend([xform(-uw, -uh * 0.5), xform(uw, -uh * 0.5)])
    elif "Chain Strap" in hw.hw_type:
        drills.append(xform(0.0, 0.0))
        lines.extend([[xform(-0.8, 0.0), xform(0.8, 0.0)], [xform(0.0, -0.8), xform(0.0, 0.8)]])
    elif "Grommet" in hw.hw_type:
        span, cnt = max(4.0, hw.height_cm), max(2, hw.count)
        lines.append([xform(0.0, -span * 0.5), xform(0.0, span * 0.5)])
        for i in range(cnt): drills.append(xform(0.0, -span * 0.5 + span * (i / max(1, cnt - 1))))
    elif "Boning Channel" in hw.hw_type:
        blen = max(6.0, hw.height_cm)
        lines.extend([[xform(-0.55, -blen * 0.5), xform(-0.55, blen * 0.5)], [xform(0.55, -blen * 0.5), xform(0.55, blen * 0.5)]])
        drills.extend([xform(0.0, -blen * 0.5), xform(0.0, blen * 0.5)])
    elif "Underwire Channel" in hw.hw_type:
        rw, rh = max(5.0, hw.width_cm * 0.5), max(3.0, hw.height_cm)
        lines.append([xform(x, y) for x, y in cubic_bezier((-rw, -rh * 0.4), (-rw * 0.65, rh * 0.65), (rw * 0.65, rh * 0.65), (rw, -rh * 0.4), 18)])
        drills.extend([xform(-rw, -rh * 0.4), xform(rw, -rh * 0.4)])
    return lines, drills


def build_piece_shapely_polygon(p: PatternPiece) -> Polygon:
    ext = p.effective_sew_outline if p.effective_sew_outline else p.sew_outline
    try:
        poly = Polygon(ext, p.computed_holes)
        return poly if poly.is_valid else poly.buffer(0)
    except Exception:
        return Polygon(p.sew_outline).buffer(0)


def mirror_piece_to_shapely(p: PatternPiece) -> Polygon:
    poly_r = build_piece_shapely_polygon(p)
    if p.is_full_width:
        cx = (poly_r.bounds[0] + poly_r.bounds[2]) * 0.5
        return affinity.translate(poly_r, xoff=-cx)
    ext_l = [(-x, y) for x, y in (p.effective_sew_outline or p.sew_outline)]
    holes_l = [[(-x, y) for x, y in h] for h in p.computed_holes]
    try:
        poly_l = Polygon(ext_l, holes_l)
        if not poly_l.is_valid: poly_l = poly_l.buffer(0)
        merged = poly_r.union(poly_l)
        return max(merged.geoms, key=lambda g: g.area) if merged.geom_type == "MultiPolygon" else merged
    except Exception:
        return poly_r


def make_grainline(pts: List[Point2D], angle_deg: float = 0.0) -> Tuple[Point2D, Point2D]:
    xs, ys = [p[0] for p in pts], [p[1] for p in pts]
    cx, cy = (min(xs) + max(xs)) * 0.5, (min(ys) + max(ys)) * 0.5
    span = max(1.5, min(min(max(xs) - min(xs), max(ys) - min(ys)) * 0.30, 14.0))
    rad = math.radians(angle_deg)
    return ((cx - math.sin(rad) * span, cy - math.cos(rad) * span), (cx + math.sin(rad) * span, cy + math.cos(rad) * span))


def _dedupe_closed_ring(pts: List[Point2D], tol: float = 1e-4) -> List[Point2D]:
    if not pts: return []
    cleaned = [pts[0]]
    for pt in pts[1:]:
        if math.hypot(pt[0] - cleaned[-1][0], pt[1] - cleaned[-1][1]) > tol: cleaned.append(pt)
    if len(cleaned) > 1 and math.hypot(cleaned[0][0] - cleaned[-1][0], cleaned[0][1] - cleaned[-1][1]) <= tol: cleaned.pop()
    return cleaned


def extract_control_indices(sew_outline: List[Point2D], min_dist_cm: float = 5.5) -> List[int]:
    if len(sew_outline) < 4: return list(range(len(sew_outline)))
    n = len(sew_outline) - 1 if sew_outline[0] == sew_outline[-1] else len(sew_outline)
    if n <= 8: return list(range(n))
    corners = []
    for i in range(n):
        p_prev, p_curr, p_next = sew_outline[(i - 1) % n], sew_outline[i], sew_outline[(i + 1) % n]
        v1, v2 = (p_curr[0] - p_prev[0], p_curr[1] - p_prev[1]), (p_next[0] - p_curr[0], p_next[1] - p_curr[1])
        l1, l2 = math.hypot(*v1), math.hypot(*v2)
        if l1 < 1e-4 or l2 < 1e-4: continue
        cos_a = max(-1.0, min(1.0, (v1[0] * v2[0] + v1[1] * v2[1]) / (l1 * l2)))
        if math.degrees(math.acos(cos_a)) > 18.0 or i == 0: corners.append(i)
    if not corners: corners = [0]
    result_idx = []
    for k in range(len(corners)):
        a, b = corners[k], corners[(k + 1) % len(corners)]
        result_idx.append(a)
        between, idx = [], (a + 1) % n
        while idx != b: between.append(idx); idx = (idx + 1) % n
        if between:
            arc_len = polyline_length([sew_outline[a]] + [sew_outline[j] for j in between] + [sew_outline[b]])
            if arc_len >= min_dist_cm * 1.5:
                sub_count = min(3, max(1, int(arc_len // (min_dist_cm * 1.6))))
                for s in range(1, sub_count + 1):
                    pos = max(0, min(len(between) - 1, int(round(s * len(between) / (sub_count + 1)))))
                    if between[pos] not in result_idx: result_idx.append(between[pos])
    return sorted(set(result_idx))


def deform_piece_smooth(base_outline: List[Point2D], control_indices: List[int], ctrl_pos: int, dx: float, dy: float, on_fold: bool) -> List[Point2D]:
    closed = len(base_outline) > 1 and base_outline[0] == base_outline[-1]
    ring = list(base_outline[:-1]) if closed else list(base_outline)
    n = len(ring)
    if n < 3 or not control_indices: return list(base_outline)
    c_idx, prev_c, next_c = control_indices[ctrl_pos], control_indices[(ctrl_pos - 1) % len(control_indices)], control_indices[(ctrl_pos + 1) % len(control_indices)]

    def ring_steps(start: int, end: int) -> List[int]:
        steps, i = [], start
        while i != end: steps.append(i); i = (i + 1) % n
        return steps

    fwd, bwd = ring_steps(c_idx, next_c), list(reversed(ring_steps(prev_c, c_idx)))
    new_ring = list(ring)

    def apply_delta(v_idx: int, weight: float):
        ox, oy = ring[v_idx]
        nx, ny = ox + dx * weight, oy + dy * weight
        if on_fold: nx = 0.0 if abs(ox) < 1e-3 else max(0.0, nx)
        new_ring[v_idx] = (nx, ny)

    apply_delta(c_idx, 1.0)
    for step_i, v_idx in enumerate(fwd[1:], start=1): apply_delta(v_idx, 0.5 * (1.0 + math.cos(math.pi * (step_i / len(fwd)))))
    for step_i, v_idx in enumerate(bwd, start=1):
        if v_idx != prev_c: apply_delta(v_idx, 0.5 * (1.0 + math.cos(math.pi * (step_i / (len(bwd) + 1)))))
    return new_ring + [new_ring[0]] if closed else new_ring


def recompute_piece_geometry(p: PatternPiece):
    base_poly = Polygon(p.sew_outline).buffer(0)
    orig_area = max(1e-3, base_poly.area)
    eff_poly = base_poly
    for c in p.cutouts:
        try:
            diff = eff_poly.difference(generate_cutout_polygon(c))
            if diff.geom_type == "MultiPolygon": diff = max(diff.geoms, key=lambda g: g.area)
            if not diff.is_empty and diff.area > orig_area * 0.08: eff_poly = diff
        except Exception:
            pass
    if eff_poly.geom_type == "Polygon" and not eff_poly.is_empty:
        p.effective_sew_outline = [(float(x), float(y)) for x, y in eff_poly.exterior.coords]
        p.computed_holes = [[(float(x), float(y)) for x, y in ring.coords] for ring in eff_poly.interiors]
    else:
        p.effective_sew_outline, p.computed_holes = list(p.sew_outline), []

    p.cut_outline = offset_polygon(p.effective_sew_outline, p.sa_cm, on_fold=p.on_fold)
    p.computed_cut_holes = []
    if p.sa_cm > 0.05:
        inward_sa = min(p.sa_cm, 0.8)
        for h_ring in p.computed_holes:
            try:
                hp = Polygon(h_ring).buffer(-inward_sa, join_style=2)
                if hp.geom_type == "MultiPolygon": hp = max(hp.geoms, key=lambda g: g.area)
                if not hp.is_empty and hp.geom_type == "Polygon":
                    p.computed_cut_holes.append([(float(x), float(y)) for x, y in hp.exterior.coords])
            except Exception:
                pass
    p.hw_internal_lines, p.hw_drill_holes = [], []
    for hw in p.hardware:
        h_lines, h_drills = generate_hardware_geometry(hw)
        p.hw_internal_lines.extend(h_lines); p.hw_drill_holes.extend(h_drills)
    p.grainline = make_grainline(p.effective_sew_outline, p.grain_angle)
    if p.on_fold:
        fold_ys = [pt[1] for pt in p.effective_sew_outline if abs(pt[0]) < 0.05]
        if len(fold_ys) >= 2: p.fold_line = ((0.0, min(fold_ys)), (0.0, max(fold_ys)))
    for label, (i0, i1) in p.seam_index_ranges.items():
        if 0 <= i0 < i1 < len(p.sew_outline):
            p.seam_lengths[label] = polyline_length(p.sew_outline[i0 : i1 + 1])


def compute_live_seam_deltas(result: GenerationResult) -> List[Tuple[str, float, float]]:
    by_role = {p.role: p for p in result.pieces if p.role}
    pairs = []
    if "front_bodice" in by_role and "back_bodice" in by_role:
        fb, bb = by_role["front_bodice"], by_role["back_bodice"]
        if "Front Side Seam" in fb.seam_lengths and "Back Side Seam" in bb.seam_lengths:
            pairs.append(("Bodice Side (F vs B)", fb.seam_lengths["Front Side Seam"], bb.seam_lengths["Back Side Seam"]))
        if "sleeve" in by_role:
            slv = by_role["sleeve"]
            arm_tot = fb.seam_lengths.get("Front Armhole", 0.0) + bb.seam_lengths.get("Back Armhole", 0.0)
            if "Sleeve Cap" in slv.seam_lengths and arm_tot > 1.0:
                pairs.append(("Sleeve Cap vs Armhole", slv.seam_lengths["Sleeve Cap"], arm_tot))
    if "front_center_princess" in by_role and "front_side_princess" in by_role:
        fc, fs = by_role["front_center_princess"], by_role["front_side_princess"]
        pairs.append(("Princess Seam (CF vs SF)", fc.seam_lengths.get("Princess Seam", 0.0), fs.seam_lengths.get("Princess Seam", 0.0)))
    if "front_skirt" in by_role and "back_skirt" in by_role:
        fs, bs = by_role["front_skirt"], by_role["back_skirt"]
        if "Front Skirt Side Seam" in fs.seam_lengths and "Back Skirt Side Seam" in bs.seam_lengths:
            pairs.append(("Skirt Side (F vs B)", fs.seam_lengths["Front Skirt Side Seam"], bs.seam_lengths["Back Skirt Side Seam"]))
    if "front_pant" in by_role and "back_pant" in by_role:
        fp, bp = by_role["front_pant"], by_role["back_pant"]
        if "Front Inseam" in fp.seam_lengths and "Back Inseam" in bp.seam_lengths:
            pairs.append(("Leg Inseam (F vs B)", fp.seam_lengths["Front Inseam"], bp.seam_lengths["Back Inseam"]))
    return pairs


def format_hardware_and_cutout_bom(result: GenerationResult) -> str:
    hw_lines, cut_lines, cat_lines = [], [], []
    for p in result.pieces:
        mult = 2 if ("Cut 2" in p.cut_qty or "2 Cups" in p.cut_qty) else 1
        for hw in p.hardware:
            sym_mult = 2 if (p.on_fold and hw.cx_cm > 1.5) else mult
            if "Grommet" in hw.hw_type: spec = f"{hw.count * sym_mult} grommets (spacing {hw.height_cm / max(1, hw.count - 1):.1f} cm)"
            elif "Metal Neckpiece" in hw.hw_type: spec = f"{sym_mult}x Curved Bar ({hw.width_cm:.1f} cm span) | {hw.attachment_mode}"
            elif "O-Ring" in hw.hw_type or "D-Ring" in hw.hw_type: spec = f"{sym_mult}x {hw.width_cm * 10:.0f} mm Ring | {hw.attachment_mode}"
            elif "Chain Strap" in hw.hw_type: spec = f"{sym_mult}x Chain ({max(25.0, hw.width_cm):.0f} cm + {sym_mult * 2} jump rings)"
            elif "Boning" in hw.hw_type or "Underwire" in hw.hw_type: spec = f"{sym_mult}x {max(hw.width_cm, hw.height_cm):.1f} cm Rigging + Channel Tape"
            else: spec = f"{sym_mult}x ({hw.width_cm:.1f} × {hw.height_cm:.1f} cm) | {hw.attachment_mode}"
            hw_lines.append(f"  • [{p.name}] {hw.hw_type}: {spec}")
        for c in p.cutouts:
            perim = generate_cutout_polygon(c).length
            sym_mult = 2 if (p.on_fold and c.cx_cm > c.width_cm * 0.45) else mult
            cut_lines.append(f"  • [{p.name}] {c.shape} Cutout ({c.width_cm:.1f}×{c.height_cm:.1f} cm): {sym_mult}x | Binding: {perim + 3.0:.1f} cm")
        for cat in p.catenaries:
            _, arc_len = solve_catenary_curve((cat.x1_cm, cat.y1_cm), (cat.x2_cm, cat.y2_cm), cat.sag_cm)
            cat_lines.append(f"  • [{p.name}] Catenary {cat.material} (Sag {cat.sag_cm:.1f} cm): Cut Length = {arc_len + 2.0:.1f} cm (+2 cm clasp allowance)")
    if not (hw_lines or cut_lines or cat_lines): return ""
    out = ["", "=== NON-FIBER HARDWARE, CUTOUT & CATENARY BOM ==="]
    if hw_lines: out.append("HARDWARE ITEMS:"); out.extend(hw_lines)
    if cut_lines: out.append("CUTOUTS & BINDING STRIPS:"); out.extend(cut_lines)
    if cat_lines: out.append("CATENARY DRAPED CHAINS / CORDS:"); out.extend(cat_lines)
    return "\n".join(out)
