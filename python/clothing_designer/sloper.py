"""sloper (split from the single-file script)."""
import math
from typing import Dict, List, Tuple

from .geometry import cubic_bezier, make_grainline, offset_polygon, polyline_length
from .models import BodyMeasurements, PatternPiece, Point2D


class SloperEngine:
    @staticmethod
    def apply_bias_physics(ease_w: float, length_cm: float, grain_angle: float) -> Tuple[float, float]:
        return (ease_w * 0.85 - 1.0, length_cm * 1.02) if abs(grain_angle - 45.0) < 1.0 else (ease_w, length_cm)

    @staticmethod
    def draft_bodice_front(m: BodyMeasurements, ease_bust: float, ease_waist: float, neckline: str = "Scoop", sleeveless: bool = False, grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = True, length_offset: float = 0.0) -> PatternPiece:
        if neckline == "Cowl (Bias Drape)": grain_angle = 45.0
        ease_bust, f_len = SloperEngine.apply_bias_physics(ease_bust, m.front_waist_len + length_offset, grain_angle)
        q_frame, q_full = (m.frame_bust + ease_bust) / 4.0 + 0.5, (m.full_bust + ease_bust) / 4.0 + 0.5
        bust_dart_intake = max(0.0, (q_full - q_frame) * 1.6)
        q_bust, q_waist = max(q_frame, q_full), (m.waist + ease_waist) / 4.0 + 0.5
        neck_w = m.neck_base / 6.0 + 0.5 + (3.5 if neckline == "Boat" else 0.0)
        neck_d = {"Crew": neck_w + 1.0, "Scoop": neck_w + 5.0, "V-Neck": neck_w + 8.5, "Sweetheart": neck_w + 7.5, "Square": neck_w + 6.0, "Boat": neck_w - 1.5, "Halter": neck_w + 3.0, "Strapless / Bandeau": m.bust_depth * 0.65, "Cowl (Bias Drape)": -6.5}.get(neckline, neck_w + 4.0)
        sh_x = neck_w + 2.0 if neckline == "Halter" else min(m.shoulder_width / 2.0, q_bust - 1.0)
        sh_drop, armhole_d = 3.8, m.bust_depth - (3.0 if sleeveless else 2.0)
        waist_dart_w = max(0.0, min(3.5, (q_bust - q_waist) * 0.55)) if ease_bust >= 0 else 0.0
        side_waist_x = q_waist + waist_dart_w

        pts: List[Point2D] = []
        if neckline == "V-Neck": neck_curve = [(0.0, neck_d), (neck_w, 0.0)]
        elif neckline == "Square": neck_curve = [(0.0, neck_d), (neck_w, neck_d), (neck_w, 0.0)]
        elif neckline == "Cowl (Bias Drape)": neck_curve = [(0.0, neck_d), (neck_w * 0.75, neck_d), (neck_w, 0.0)]
        elif neckline == "Strapless / Bandeau": neck_curve = cubic_bezier((0.0, neck_d), (q_bust * 0.35, neck_d - 2.5), (q_bust * 0.7, neck_d - 1.0), (q_bust, armhole_d), 14)
        else: neck_curve = cubic_bezier((0.0, neck_d), (neck_w * 0.55, neck_d), (neck_w, neck_d * 0.45), (neck_w, 0.0), 14)
        pts.extend(neck_curve)

        ranges: Dict[str, Tuple[int, int]] = {}
        if neckline != "Strapless / Bandeau":
            sh_start = len(pts) - 1
            pts.append((sh_x, sh_drop)); arm_start = len(pts) - 1
            ranges["Front Shoulder"] = (sh_start, arm_start)
            arm_curve = cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, sh_drop + (armhole_d - sh_drop) * 0.55), (m.across_front / 2.0, armhole_d), (q_bust, armhole_d), 16)
            pts.extend(arm_curve[1:]); arm_end = len(pts) - 1
            ranges["Front Armhole"] = (arm_start, arm_end); arm_len = polyline_length(arm_curve)
        else:
            arm_end, arm_len = len(pts) - 1, 0.0

        pts.append((side_waist_x, f_len)); side_end = len(pts) - 1
        ranges["Front Side Seam"] = (arm_end, side_end)
        pts.append((0.0, f_len)); ranges["Front Waist (net)"] = (side_end, len(pts) - 1); pts.append(pts[0])

        darts, drill_holes = [], []
        apex_x, apex_y = m.apex_to_apex / 2.0, m.bust_depth
        if waist_dart_w > 0.6 and neckline != "Cowl (Bias Drape)":
            darts.append([(apex_x - waist_dart_w / 2.0, f_len), (apex_x, apex_y + 2.5), (apex_x + waist_dart_w / 2.0, f_len)])
            drill_holes.append((apex_x, apex_y + 3.5))
        if bust_dart_intake > 0.8 and ease_bust >= -1.0 and neckline != "Cowl (Bias Drape)":
            side_y_mid, half_d = armhole_d + 5.5, min(3.0, bust_dart_intake / 2.0)
            darts.append([(q_bust, side_y_mid - half_d), (apex_x + 2.0, apex_y), (q_bust, side_y_mid + half_d)])
            drill_holes.append((apex_x + 3.0, apex_y))

        return PatternPiece(
            name="Front Bodice", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2 (Mirrored)",
            on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold),
            darts=darts, internal_lines=[[(0.0, 0.0), (neck_w, 0.0)]] if neckline == "Cowl (Bias Drape)" else [],
            notches=[(q_bust, armhole_d + 2.5, -1.0, 0.0)], drill_holes=drill_holes,
            grainline=make_grainline(pts, grain_angle), fold_line=((0.0, neck_d), (0.0, f_len)) if on_fold else None,
            notes=f"Cup: {m.estimated_cup_label} | Grain: {grain_angle:.0f}°",
            seam_lengths={"Front Armhole": arm_len, "Front Side Seam": math.hypot(side_waist_x - q_bust, f_len - armhole_d), "Front Waist (net)": side_waist_x},
            seam_index_ranges=ranges, role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle,
        )

    @staticmethod
    def draft_bodice_back(m: BodyMeasurements, ease_bust: float, ease_waist: float, neckline: str = "Scoop", sleeveless: bool = False, grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = False, length_offset: float = 0.0) -> PatternPiece:
        ease_bust, b_len = SloperEngine.apply_bias_physics(ease_bust, m.back_waist_len + length_offset, grain_angle)
        q_bust, q_waist = (m.frame_bust + ease_bust) / 4.0 - 0.5, (m.waist + ease_waist) / 4.0 - 0.5
        neck_w = m.neck_base / 6.0 + 0.5 + (3.5 if neckline == "Boat" else 0.0)
        neck_d = 2.2 if neckline != "Strapless / Bandeau" else m.bust_depth * 0.62
        sh_x, sh_drop, armhole_d = min(m.shoulder_width / 2.0, q_bust - 0.8), 3.2, m.bust_depth - (4.5 if sleeveless else 3.5)
        waist_dart_w = max(0.0, min(3.0, (q_bust - q_waist) * 0.5)) if ease_bust >= 0 else 0.0
        side_waist_x = q_waist + waist_dart_w

        pts: List[Point2D] = []
        ranges: Dict[str, Tuple[int, int]] = {}
        if neckline == "Strapless / Bandeau":
            pts.extend([(0.0, neck_d), (q_bust, armhole_d)]); arm_end, arm_len = len(pts) - 1, 0.0
        else:
            pts.extend(cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.35), (neck_w, 0.0), 12))
            sh_start = len(pts) - 1
            pts.append((sh_x, sh_drop)); arm_start = len(pts) - 1
            ranges["Back Shoulder"] = (sh_start, arm_start)
            arm_curve = cubic_bezier((sh_x, sh_drop), (sh_x - 0.5, sh_drop + (armhole_d - sh_drop) * 0.5), (m.across_back / 2.0, armhole_d), (q_bust, armhole_d), 16)
            pts.extend(arm_curve[1:]); arm_end = len(pts) - 1
            ranges["Back Armhole"] = (arm_start, arm_end); arm_len = polyline_length(arm_curve)
        pts.append((side_waist_x, b_len)); side_end = len(pts) - 1
        ranges["Back Side Seam"] = (arm_end, side_end)
        pts.append((0.0, b_len)); ranges["Back Waist (net)"] = (side_end, len(pts) - 1); pts.append(pts[0])

        darts, drill_holes = [], []
        if waist_dart_w > 0.6:
            dx = q_waist * 0.45
            darts.append([(dx - waist_dart_w / 2.0, b_len), (dx, armhole_d + 2.0), (dx + waist_dart_w / 2.0, b_len)])
            drill_holes.append((dx, armhole_d + 3.0))

        return PatternPiece(
            name="Back Bodice", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2 (CB Seam/Zip)",
            on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold),
            darts=darts, notches=[(q_bust, armhole_d + 2.5, -1.0, 0.0), (q_bust, armhole_d + 3.8, -1.0, 0.0)],
            drill_holes=drill_holes, grainline=make_grainline(pts, grain_angle),
            fold_line=((0.0, neck_d), (0.0, b_len)) if on_fold else None, notes=f"Back Block | Grain: {grain_angle:.0f}°",
            seam_lengths={"Back Armhole": arm_len, "Back Side Seam": math.hypot(side_waist_x - q_bust, b_len - armhole_d), "Back Waist (net)": side_waist_x},
            seam_index_ranges=ranges, role="back_bodice", sa_cm=sa_cm, grain_angle=grain_angle,
        )

    @staticmethod
    def convert_bodice_to_princess_seams(m: BodyMeasurements, ease_bust: float, ease_waist: float, mode: str, neckline: str, sa_cm: float, grain_angle: float = 0.0, length_offset: float = 0.0) -> List[PatternPiece]:
        is_armhole = "Armhole" in mode
        f_len, b_len = m.front_waist_len + length_offset, m.back_waist_len + length_offset
        q_bust, q_waist = (m.full_bust + ease_bust) / 4.0 + 0.5, (m.waist + ease_waist) / 4.0 + 0.5
        apex_x, apex_y = max(6.5, m.apex_to_apex / 2.0), m.bust_depth
        neck_w = m.neck_base / 6.0 + 0.5
        neck_d = neck_w + 6.0 if neckline != "Strapless / Bandeau" else apex_y * 0.65
        sh_x, sh_drop, arm_d = min(m.shoulder_width / 2.0, q_bust - 1.0), 3.8, m.bust_depth - 2.5
        waist_intake, cup_curve = max(1.2, min(4.2, (q_bust - q_waist) * 0.65)), max(1.0, m.cup_diff_cm * 0.28)
        p_top = (q_bust * 0.88, arm_d * 0.68) if is_armhole else ((neck_w + sh_x) * 0.52, sh_drop * 0.52)

        cf_neck = cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.4), (neck_w, 0.0), 12)
        cf_top = list(cf_neck) + ([(sh_x, sh_drop)] + cubic_bezier((sh_x, sh_drop), (sh_x - 0.5, sh_drop + 4.0), (p_top[0] - 0.5, p_top[1] - 2.0), p_top, 8)[1:] if is_armhole else [p_top])
        cf_seam = cubic_bezier(p_top, (apex_x + cup_curve * 0.6, apex_y - 4.0), (apex_x + cup_curve * 0.9, apex_y + 2.0), (apex_x - waist_intake * 0.45, f_len), 18)
        cf_pts = cf_top + cf_seam[1:] + [(0.0, f_len), cf_top[0]]
        cf_p = PatternPiece(name="Center Front Princess", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=cf_pts, cut_outline=offset_polygon(cf_pts, sa_cm, on_fold=True), notches=[(apex_x + cup_curve * 0.5, apex_y, -1.0, 0.0)], grainline=make_grainline(cf_pts, grain_angle), fold_line=((0.0, neck_d), (0.0, f_len)), seam_lengths={"Princess Seam": polyline_length(cf_seam)}, role="front_center_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        sf_seam = cubic_bezier(p_top, (apex_x - cup_curve * 0.15, apex_y - 3.5), (apex_x + cup_curve * 0.75, apex_y + 2.5), (apex_x + waist_intake * 0.55, f_len), 18)
        sf_arm = cubic_bezier(p_top, (q_bust * 0.94, arm_d * 0.88), (q_bust, arm_d), (q_bust, arm_d), 10) if is_armhole else [p_top, (sh_x, sh_drop)] + cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, arm_d * 0.6), (q_bust * 0.9, arm_d), (q_bust, arm_d), 12)[1:]
        sf_pts = list(sf_arm) + [(q_waist + waist_intake * 0.55, f_len)] + list(reversed(sf_seam))
        sf_min_x = min(pt[0] for pt in sf_pts)
        sf_pts_n = [(x - sf_min_x, y) for x, y in sf_pts]
        sf_p = PatternPiece(name="Side Front Princess", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=sf_pts_n, cut_outline=offset_polygon(sf_pts_n, sa_cm, on_fold=False), notches=[(apex_x + cup_curve * 0.35 - sf_min_x, apex_y, 1.0, 0.0)], grainline=make_grainline(sf_pts_n, grain_angle), seam_lengths={"Princess Seam": polyline_length(sf_seam)}, role="front_side_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        b_bust, b_waist = (m.frame_bust + ease_bust) / 4.0 - 0.5, (m.waist + ease_waist) / 4.0 - 0.5
        bx = b_waist * 0.48
        bp_top = (b_bust * 0.88, arm_d * 0.65) if is_armhole else ((neck_w + sh_x) * 0.5, 3.0)
        cb_top = list(cubic_bezier((0.0, 2.2), (neck_w * 0.5, 2.2), (neck_w, 0.8), (neck_w, 0.0), 10)) + ([(sh_x, 3.2), bp_top] if is_armhole else [bp_top])
        cb_seam = cubic_bezier(bp_top, (bx + 1.0, arm_d + 2.0), (bx + 0.4, b_len * 0.72), (bx - 0.9, b_len), 16)
        cb_pts = cb_top + cb_seam[1:] + [(0.0, b_len), cb_top[0]]
        cb_p = PatternPiece(name="Center Back Princess", category="Main", cut_qty="Cut 2 (CB Zip / Lacing)", on_fold=False, sew_outline=cb_pts, cut_outline=offset_polygon(cb_pts, sa_cm, on_fold=False), grainline=make_grainline(cb_pts, grain_angle), seam_lengths={"Back Princess Seam": polyline_length(cb_seam)}, role="back_center_princess", sa_cm=sa_cm, grain_angle=grain_angle)

        sb_seam = cubic_bezier(bp_top, (bx + 1.2, arm_d + 2.0), (bx + 1.0, b_len * 0.72), (bx + 0.9, b_len), 16)
        sb_pts = [bp_top, (b_bust, arm_d), (b_waist + 0.9, b_len)] + list(reversed(sb_seam))
        sb_min_x = min(pt[0] for pt in sb_pts)
        sb_pts_n = [(x - sb_min_x, y) for x, y in sb_pts]
        sb_p = PatternPiece(name="Side Back Princess", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=sb_pts_n, cut_outline=offset_polygon(sb_pts_n, sa_cm, on_fold=False), grainline=make_grainline(sb_pts_n, grain_angle), seam_lengths={"Back Princess Seam": polyline_length(sb_seam)}, role="back_side_princess", sa_cm=sa_cm, grain_angle=grain_angle)
        return [cf_p, sf_p, cb_p, sb_p]

    @staticmethod
    def draft_asymmetric_bodice_front(m: BodyMeasurements, ease_bust: float, ease_waist: float, asym_type: str, sa_cm: float = 1.5, grain_angle: float = 0.0, length_offset: float = 0.0) -> PatternPiece:
        f_len = m.front_waist_len + length_offset
        q_bust, q_waist, neck_w = (m.full_bust + ease_bust) / 4.0 + 0.5, (m.waist + ease_waist) / 4.0 + 0.5, m.neck_base / 6.0 + 0.5
        sh_x, sh_drop, arm_d = min(m.shoulder_width / 2.0, q_bust - 1.0), 3.8, m.bust_depth - 2.5
        r_arm = cubic_bezier((sh_x, sh_drop), (sh_x - 0.8, arm_d * 0.6), (q_bust * 0.9, arm_d), (q_bust, arm_d), 14)
        if "One-Shoulder" in asym_type:
            diag = cubic_bezier((-q_bust, arm_d), (-q_bust * 0.3, arm_d * 0.72), (neck_w * 0.4, arm_d * 0.32), (neck_w, 0.0), 18)
            raw_pts = list(diag) + [(sh_x, sh_drop)] + list(r_arm[1:]) + [(q_waist, f_len), (-q_waist, f_len), (-q_bust, arm_d)]
            min_x = min(pt[0] for pt in raw_pts)
            pts = [(x - min_x, y) for x, y in raw_pts]
            return PatternPiece(name="One-Shoulder Front Bodice (Full)", category="Main", cut_qty="Cut 1 (Do NOT Fold)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, grain_angle), role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle)
        wrap_ext = q_waist * 0.58
        surplice = cubic_bezier((-wrap_ext, f_len), (-wrap_ext * 0.25, f_len * 0.55), (neck_w * 0.45, f_len * 0.22), (neck_w, 0.0), 18)
        raw_pts = list(surplice) + [(sh_x, sh_drop)] + list(r_arm[1:]) + [(q_waist, f_len), (-wrap_ext, f_len)]
        min_x = min(pt[0] for pt in raw_pts)
        pts = [(x - min_x, y) for x, y in raw_pts]
        return PatternPiece(name="Wrap / Surplice Bodice Front", category="Main", cut_qty="Cut 2 (Left & Right Overlap)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), internal_lines=[[(-min_x, f_len * 0.35), (-min_x, f_len)]], grainline=make_grainline(pts, grain_angle), role="front_bodice", sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def draft_skirt_panel(m: BodyMeasurements, side: str, ease_waist: float, ease_hip: float, skirt_len: float, silhouette: str = "A-Line", grain_angle: float = 0.0, sa_cm: float = 1.5, on_fold: bool = True, skirt_mod: str = "Standard Hem") -> PatternPiece:
        ease_hip, skirt_len = SloperEngine.apply_bias_physics(ease_hip, skirt_len, grain_angle)
        bias_adj = 0.5 if side == "Front" else -0.5
        q_waist, q_hip, hip_d = (m.waist + ease_waist) / 4.0 + bias_adj, (m.full_hip + ease_hip) / 4.0 + bias_adj, m.waist_to_hip
        dart_w = max(0.0, min(3.2, (q_hip - q_waist) * 0.45)) if ease_hip >= 0 else 0.0
        waist_x = q_waist + dart_w
        flare = {"Pencil": -2.0, "Straight": 0.0, "Bodycon": -2.5, "Sheath": -1.0, "A-Line": skirt_len * 0.16, "Fit-and-Flare": skirt_len * 0.28, "Half-Circle": skirt_len * 0.55, "Full-Circle": skirt_len * 0.85, "Ballgown": skirt_len * 0.95, "Gathered / Dirndl": q_hip * 0.6, "Pleated": q_hip * 0.75, "Mermaid": skirt_len * 0.35, "Wrap": 8.0, "Tiered": q_hip * 0.45}.get(silhouette, skirt_len * 0.12)
        if silhouette in ("Gathered / Dirndl", "Pleated"):
            waist_x, dart_w, hem_x = q_waist * 1.75, 0.0, q_waist * 1.75 + 4.0
        else:
            hem_x = max(q_hip * 0.78, q_hip + flare)
        if skirt_mod == "High-Low Hem": cf_len, side_hem_y = skirt_len * (0.68 if side == "Front" else 1.24), skirt_len * 0.96
        elif skirt_mod == "Handkerchief Hem": cf_len, side_hem_y = skirt_len * 0.82, skirt_len * 1.18
        else: cf_len, side_hem_y = skirt_len + 1.0, skirt_len

        if skirt_mod == "Asymmetrical Side Slit" and side == "Front":
            slit_y, slit_x = max(hip_d + 6.0, skirt_len * 0.42), q_hip * 0.62
            raw_pts = cubic_bezier((-waist_x, 0.0), (-waist_x * 0.4, 1.0), (waist_x * 0.4, 1.0), (waist_x, 0.0), 16) + [(q_hip, hip_d), (hem_x, skirt_len), (slit_x + 2.5, skirt_len), (slit_x, slit_y), (slit_x - 2.5, skirt_len), (-hem_x, skirt_len), (-q_hip, hip_d), (-waist_x, 0.0)]
            min_x = min(pt[0] for pt in raw_pts)
            pts = [(x - min_x, y) for x, y in raw_pts]
            return PatternPiece(name="Front Skirt (Side Slit, Full)", category="Main", cut_qty="Cut 1 (Do NOT Fold)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, grain_angle), role="front_skirt", sa_cm=sa_cm, grain_angle=grain_angle)

        waist_drop = 1.0 if side == "Front" else 1.2
        pts = list(cubic_bezier((0.0, waist_drop), (waist_x * 0.45, waist_drop), (waist_x * 0.8, 0.2), (waist_x, 0.0), 12))
        waist_end = len(pts) - 1
        pts.extend(cubic_bezier((waist_x, 0.0), (q_hip, hip_d * 0.35), (q_hip, hip_d * 0.75), (q_hip, hip_d), 14)[1:])
        if silhouette == "Mermaid": pts.append((q_hip - 3.0, min(side_hem_y - 10.0, m.waist_to_knee)))
        pts.append((hem_x, side_hem_y)); side_end = len(pts) - 1
        pts.extend(cubic_bezier((hem_x, side_hem_y), (hem_x * 0.55, (side_hem_y + cf_len) * 0.52), (hem_x * 0.22, cf_len), (0.0, cf_len), 14)[1:])
        pts.append(pts[0])
        darts, drill_holes = [], []
        if dart_w > 0.6:
            dx, d_len = q_waist * 0.45, (10.0 if side == "Front" else 13.0)
            darts.append([(dx - dart_w / 2.0, 0.5), (dx, d_len), (dx + dart_w / 2.0, 0.5)]); drill_holes.append((dx, d_len + 1.0))
        return PatternPiece(name=f"{side} Skirt", category="Main", cut_qty="Cut 1 on Fold" if on_fold else "Cut 2", on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold), darts=darts, notches=[(q_hip, hip_d, -1.0, 0.0)], drill_holes=drill_holes, grainline=make_grainline(pts, grain_angle), fold_line=((0.0, waist_drop), (0.0, cf_len)) if on_fold else None, notes=f"{silhouette} | {skirt_mod}", seam_lengths={f"{side} Skirt Waist": polyline_length(pts[: waist_end + 1]), f"{side} Skirt Side Seam": polyline_length(pts[waist_end : side_end + 1])}, seam_index_ranges={f"{side} Skirt Waist": (0, waist_end), f"{side} Skirt Side Seam": (waist_end, side_end)}, role="front_skirt" if side == "Front" else "back_skirt", sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def draft_godet_insert(skirt_len: float, sa_cm: float = 1.5) -> PatternPiece:
        g_h, g_w = max(24.0, skirt_len * 0.55), max(14.0, skirt_len * 0.26)
        hw = g_w * 0.5
        hem = cubic_bezier((hw, g_h), (hw * 0.4, g_h + 2.5), (-hw * 0.4, g_h + 2.5), (-hw, g_h), 12)
        pts = [(hw, 0.0), (g_w, g_h)] + [(x + hw, y) for x, y in hem[1:]] + [(hw, 0.0)]
        return PatternPiece(name="Skirt Godet Flare Insert", category="Support", cut_qty="Cut 4 to 6 Panels", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, 0.0), role="godet", sa_cm=sa_cm)

    @staticmethod
    def draft_sleeve(m: BodyMeasurements, armscye_circ: float, sleeve_style: str, ease_bicep: float, sa_cm: float = 1.5) -> List[PatternPiece]:
        s_len = {"Cap": 11.0, "Short": 22.0, "Elbow": m.arm_len * 0.52, "3/4": m.arm_len * 0.72, "Long": m.arm_len, "Puff": 26.0, "Bell": m.arm_len * 0.78, "Bishop (With Cuff)": m.arm_len + 3.0, "Flutter": 20.0, "Raglan": m.arm_len * 0.82, "Dolman / Batwing": m.arm_len * 0.65, "Cold-Shoulder": m.arm_len * 0.62}.get(sleeve_style, 22.0)
        cap_h, bicep_w, support = max(10.0, armscye_circ * 0.30), m.bicep + max(2.0, ease_bicep), []
        if sleeve_style == "Puff": bicep_w *= 1.38; cap_h += 3.5; wrist_w = bicep_w * 0.72
        elif sleeve_style == "Bell": wrist_w = bicep_w * 1.50
        elif sleeve_style == "Bishop (With Cuff)":
            bicep_w *= 1.15; wrist_w = bicep_w * 1.65
            support.append(SloperEngine.make_rect_support_piece("Bishop Sleeve Cuff", m.wrist + 4.5, 9.0, "Cut 2 (+ Interfacing)", sa_cm))
        elif sleeve_style == "Flutter": bicep_w *= 1.25; wrist_w = bicep_w * 1.90
        elif sleeve_style == "Dolman / Batwing": bicep_w *= 1.75; cap_h *= 0.65; wrist_w = m.wrist + 5.0
        elif sleeve_style == "Raglan": cap_h += 9.5; wrist_w = m.wrist + 4.0
        else: wrist_w = m.wrist + 3.0 if s_len > m.arm_len * 0.6 else bicep_w * 0.88

        hw, ww = bicep_w / 2.0, wrist_w / 2.0
        if sleeve_style == "Raglan":
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.55, cap_h * 0.55), (-3.5, 2.0), (-2.2, 0.0), 14)) + list(cubic_bezier((2.2, 0.0), (3.5, 2.0), (hw * 0.55, cap_h * 0.55), (hw, cap_h), 14))
        elif sleeve_style == "Cold-Shoulder":
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.75, cap_h * 0.45), (-hw * 0.42, 4.5), (-hw * 0.32, 6.5), 10)) + list(cubic_bezier((-hw * 0.32, 6.5), (0.0, 12.5), (0.0, 12.5), (hw * 0.32, 6.5), 10))[1:] + list(cubic_bezier((hw * 0.32, 6.5), (hw * 0.42, 4.5), (hw * 0.75, cap_h * 0.45), (hw, cap_h), 10))[1:]
        else:
            cap_pts = list(cubic_bezier((-hw, cap_h), (-hw * 0.65, cap_h), (-hw * 0.45, 0.0), (0.0, 0.0), 14)) + list(cubic_bezier((0.0, 0.0), (hw * 0.45, 0.0), (hw * 0.65, cap_h), (hw, cap_h), 14))[1:]
        cap_end = len(cap_pts) - 1
        pts = [(x + hw, y) for x, y in (cap_pts + [(ww, s_len), (-ww, s_len), (-hw, cap_h)])]
        cap_len = polyline_length(pts[: cap_end + 1])
        slv = PatternPiece(name=f"{sleeve_style} Sleeve", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), grainline=make_grainline(pts, 0.0), seam_lengths={"Sleeve Cap": cap_len, "Armscye Target": armscye_circ}, seam_index_ranges={"Sleeve Cap": (0, cap_end)}, role="sleeve", sa_cm=sa_cm)
        return [slv] + support

    @staticmethod
    def draft_bikini_cup(m: BodyMeasurements, cup_style: str, neg_ease_pct: float = -0.10, sa_cm: float = 0.8) -> PatternPiece:
        cup_w = max(12.0, (m.full_bust * 0.195 + m.cup_diff_cm * 0.42) * (1.0 + neg_ease_pct * 0.35))
        cup_h = max(12.0, cup_w * 0.96 + m.cup_diff_cm * 0.28)
        darts, internal_lines = [], []
        if "Bandeau" in cup_style:
            half_w, band_h = (m.full_bust * (1.0 + neg_ease_pct)) / 4.0 + 1.5, max(11.0, cup_h * 0.78)
            pts = cubic_bezier((0.0, 1.5), (half_w * 0.35, 0.0), (half_w * 0.75, 0.0), (half_w, 2.0), 12) + [(half_w, band_h - 1.5)] + cubic_bezier((half_w, band_h - 1.5), (half_w * 0.6, band_h), (half_w * 0.3, band_h), (0.0, band_h), 12)[1:] + [(0.0, 1.5)]
            return PatternPiece(name="Bandeau Front Top", category="Main", cut_qty="Cut 1 on Fold (+1 Lining)", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 1.5), (0.0, band_h)), role="bandeau", sa_cm=sa_cm)
        if "Balconette" in cup_style or "Underwire" in cup_style:
            pts = cubic_bezier((0.0, cup_h * 0.32), (cup_w * 0.35, 0.0), (cup_w * 0.75, 0.0), (cup_w, cup_h * 0.25), 12) + cubic_bezier((cup_w, cup_h * 0.25), (cup_w * 1.02, cup_h * 0.75), (cup_w * 0.72, cup_h), (cup_w * 0.5, cup_h), 12)[1:] + cubic_bezier((cup_w * 0.5, cup_h), (cup_w * 0.22, cup_h), (-0.4, cup_h * 0.75), (0.0, cup_h * 0.32), 12)[1:]
            dart_w = max(1.8, m.cup_diff_cm * 0.45)
            darts.append([(cup_w * 0.5 - dart_w * 0.5, cup_h), (cup_w * 0.5, cup_h * 0.48), (cup_w * 0.5 + dart_w * 0.5, cup_h)])
            return PatternPiece(name="Balconette / Underwire Cup", category="Main", cut_qty="Cut 2 Main + 2 Lining", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), darts=darts, grainline=make_grainline(pts, 0.0), role="cup", sa_cm=sa_cm)
        apex_x = cup_w * 0.48
        pts = cubic_bezier((apex_x, 0.0), (cup_w * 0.72, cup_h * 0.38), (cup_w * 0.94, cup_h * 0.72), (cup_w, cup_h), 14) + [(0.0, cup_h)] + cubic_bezier((0.0, cup_h), (cup_w * 0.10, cup_h * 0.65), (cup_w * 0.28, cup_h * 0.32), (apex_x, 0.0), 14)[1:]
        if "Triangle" in cup_style and "Bralette" not in cup_style: internal_lines.append([(0.5, cup_h - 1.8), (cup_w - 0.5, cup_h - 1.8)])
        else:
            dart_w = max(1.4, m.cup_diff_cm * 0.35)
            darts.append([(apex_x - dart_w * 0.5, cup_h), (apex_x, cup_h * 0.52), (apex_x + dart_w * 0.5, cup_h)])
        return PatternPiece(name=f"{cup_style} Cup", category="Main", cut_qty="Cut 2 Main + 2 Lining", on_fold=False, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=False), darts=darts, internal_lines=internal_lines, grainline=make_grainline(pts, 0.0), role="cup", sa_cm=sa_cm)

    @staticmethod
    def draft_underwear_bottoms(m: BodyMeasurements, style_name: str, coverage: str, fastening: str, neg_ease_pct: float = -0.14, sa_cm: float = 0.7) -> List[PatternPiece]:
        is_hw, is_bs, is_th, is_ch, is_hc = "High-Waisted" in style_name or "High-Waist" in style_name, ("Boyshort" in style_name or coverage == "Boyshort"), ("Thong" in style_name or coverage == "Thong / G-String"), ("Cheeky" in style_name or coverage == "Cheeky / Brazilian"), (coverage == "High-Cut Leg (80s)")
        is_tie = "Tie-Side" in style_name or "Tie-Sides" in fastening or "O-Ring" in fastening
        q_hip, q_waist, half_gus = (m.full_hip * (1.0 + neg_ease_pct)) / 4.0, (m.waist * (1.0 + neg_ease_pct)) / 4.0, m.gusset_width / 2.0
        if is_hw: fr, br, top_x, side_len = m.crotch_length * 0.44, m.crotch_length * 0.46, q_waist, m.waist_to_hip * 0.58
        elif is_bs: fr, br, top_x, side_len = m.crotch_length * 0.34, m.crotch_length * 0.37, q_hip * 0.94, m.waist_to_hip * 0.78
        elif is_tie: fr, br, top_x, side_len = m.crotch_length * 0.29, m.crotch_length * 0.32, q_hip * 0.86, 2.0
        else: fr, br, top_x, side_len = m.crotch_length * 0.32, m.crotch_length * 0.35, q_hip * 0.92, (4.5 if not is_hc else 2.8)

        f_top = cubic_bezier((0.0, 1.5 if not is_hw else 0.8), (top_x * 0.45, 1.5 if not is_hw else 0.8), (top_x * 0.8, 0.2), (top_x, 0.0), 12)
        f_sb = (top_x + (1.2 if is_hw else 0.0), side_len)
        f_leg = cubic_bezier(f_sb, (f_sb[0] - 1.0, fr + 2.0), (half_gus + 3.0, fr + 1.0), (half_gus, fr), 14) if is_bs else cubic_bezier(f_sb, (f_sb[0] * 0.72, side_len + 2.5), (half_gus + (top_x - half_gus) * (0.28 if is_hc else 0.42), side_len + (fr - side_len) * (0.45 if is_hc else 0.62)), (half_gus, fr), 16)
        f_pts = list(f_top) + [f_sb] + list(f_leg[1:]) + [(0.0, fr), f_top[0]]
        fp = PatternPiece(name="Bottoms Front Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, 1.2), (0.0, fr)), seam_lengths={"Front Leg Opening (half)": polyline_length(f_leg), "Front Waist (half)": polyline_length(f_top)}, role="front_bottom", sa_cm=sa_cm)

        b_top = cubic_bezier((0.0, 0.8), (top_x * 0.45, 0.8), (top_x * 0.8, 0.2), (top_x, 0.0), 12)
        b_sb = (top_x + (1.2 if is_hw else 0.0), side_len)
        if is_th: b_leg = cubic_bezier(b_sb, (top_x * 0.35, side_len + 2.0), (half_gus * 0.65, br * 0.55), (half_gus * 0.75, br), 16)
        elif is_ch: b_leg = cubic_bezier(b_sb, (b_sb[0] * 0.75, side_len + 4.0), (half_gus + 2.5, br * 0.75), (half_gus, br), 16)
        elif is_bs: b_leg = cubic_bezier(b_sb, (b_sb[0] - 0.5, br + 3.0), (half_gus + 4.0, br + 2.0), (half_gus, br), 16)
        else: b_leg = cubic_bezier(b_sb, (b_sb[0] * 0.96, side_len + (br - side_len) * 0.55), (half_gus + 6.5, br + 0.5), (half_gus, br), 16)
        b_gus = half_gus * 0.75 if is_th else half_gus
        b_pts = list(b_top) + [b_sb] + list(b_leg[1:]) + [(0.0, br), b_top[0]]
        bp = PatternPiece(name="Bottoms Back Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, 0.8), (0.0, br)), seam_lengths={"Back Leg Opening (half)": polyline_length(b_leg), "Back Waist (half)": polyline_length(b_top)}, role="back_bottom", sa_cm=sa_cm)

        gus_len = 12.0 if not is_th else 11.0
        g_pts = [(0.0, 0.0), (half_gus, 0.0)] + cubic_bezier((half_gus, 0.0), (half_gus * 0.85, gus_len * 0.45), (half_gus * 0.85, gus_len * 0.65), (b_gus, gus_len), 12)[1:] + [(0.0, gus_len), (0.0, 0.0)]
        gp = PatternPiece(name="Crotch Gusset", category="Support", cut_qty="Cut 1 Main + 1 Lining (On Fold)", on_fold=True, sew_outline=g_pts, cut_outline=offset_polygon(g_pts, sa_cm, on_fold=True), grainline=make_grainline(g_pts, 0.0), fold_line=((0.0, 0.0), (0.0, gus_len)), role="gusset", sa_cm=sa_cm)
        return [fp, bp, gp]

    @staticmethod
    def draft_one_piece_swimsuit(m: BodyMeasurements, style_name: str, coverage: str, neg_ease_pct: float = -0.16, sa_cm: float = 0.8) -> List[PatternPiece]:
        half_torso = (m.torso_girth * 0.5) * 0.90
        q_bust, q_waist, q_hip, half_gus = (m.full_bust * (1.0 + neg_ease_pct)) / 4.0, (m.waist * (1.0 + neg_ease_pct)) / 4.0, (m.full_hip * (1.0 + neg_ease_pct)) / 4.0, m.gusset_width / 2.0
        neck_w, neck_d = m.neck_base / 6.0 + 1.5, (14.0 if "Plunge" in style_name or "Monokini" in style_name else 9.0)
        sh_x, arm_d, waist_y = min(m.shoulder_width / 2.0 - 2.0, q_bust - 1.5), m.bust_depth - 2.5, half_torso * 0.56
        leg_y = half_torso * (0.68 if "High-Leg" in style_name or coverage == "High-Cut Leg (80s)" else 0.76)
        sw_x = q_waist * (0.72 if "Monokini" in style_name else 1.0)

        f_leg = cubic_bezier((q_hip, leg_y), (q_hip * 0.62, leg_y + 4.0), (half_gus + 3.5, half_torso - 4.0), (half_gus, half_torso), 16)
        f_pts = cubic_bezier((0.0, neck_d), (neck_w * 0.5, neck_d), (neck_w, neck_d * 0.4), (neck_w, 0.0), 12) + [(sh_x, 2.5)] + cubic_bezier((sh_x, 2.5), (sh_x - 1.5, arm_d * 0.65), (q_bust * 0.85, arm_d), (q_bust, arm_d), 14)[1:] + cubic_bezier((q_bust, arm_d), (sw_x, waist_y * 0.85), (sw_x, waist_y), (q_hip, leg_y), 14)[1:] + f_leg[1:] + [(0.0, half_torso), (0.0, neck_d)]
        front = PatternPiece(name="One-Piece Front Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, neck_d), (0.0, half_torso)), seam_lengths={"Front Leg Opening (half)": polyline_length(f_leg)}, role="front_onepiece", sa_cm=sa_cm)

        b_nd = arm_d + 7.5
        is_ch = coverage in ("Cheeky / Brazilian", "Thong / G-String")
        b_leg = cubic_bezier((q_hip, leg_y), (q_hip * (0.70 if is_ch else 0.94), leg_y + (half_torso - leg_y) * 0.55), (half_gus + (2.5 if is_ch else 6.0), half_torso + 0.5), (half_gus, half_torso), 16)
        b_pts = cubic_bezier((0.0, b_nd), (neck_w * 0.6, b_nd), (sh_x - 1.0, b_nd * 0.55), (sh_x, 2.5), 14) + cubic_bezier((sh_x, 2.5), (sh_x, arm_d * 0.65), (q_bust * 0.9, arm_d), (q_bust, arm_d), 14)[1:] + cubic_bezier((q_bust, arm_d), (sw_x, waist_y), (q_hip, leg_y), (q_hip, leg_y), 10)[1:] + b_leg[1:] + [(0.0, half_torso), (0.0, b_nd)]
        back = PatternPiece(name="One-Piece Back Panel", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, b_nd), (0.0, half_torso)), seam_lengths={"Back Leg Opening (half)": polyline_length(b_leg), "Elastic Cut: Each Leg Opening (86%)": (polyline_length(f_leg) + polyline_length(b_leg)) * 0.86}, role="back_onepiece", sa_cm=sa_cm)
        return [front, back, SloperEngine.make_rect_support_piece("Crotch Gusset Liner", half_gus, 12.0, "Cut 1 on Fold", sa_cm, on_fold=True)]

    @staticmethod
    def generate_fastening_and_strap_pieces(m: BodyMeasurements, strap_style: str, fastening: str, has_top: bool, has_bottom: bool, sa_cm: float = 0.7) -> List[PatternPiece]:
        support, ub_len = [], m.underbust * 0.88
        if has_top:
            if "Spaghetti" in strap_style: support.append(SloperEngine.make_rect_support_piece("Halter String Ties", 52.0, 3.0, "Cut 2 (Tube-Turn)", 0.0))
            elif "Adjustable" in strap_style: support.append(SloperEngine.make_rect_support_piece("Adjustable Straps", 44.0, 2.8, "Cut 2 (+Rings/Sliders)", 0.0))
            elif "Cross-Back" in strap_style: support.append(SloperEngine.make_rect_support_piece("Cross-Back Straps", 54.0, 3.2, "Cut 2", 0.0))
            elif "Fixed Wide" in strap_style: support.append(SloperEngine.make_rect_support_piece("Fixed Wide Straps", 36.0, 5.0, "Cut 2 (+ Elastic)", sa_cm))
            elif "One-Shoulder" in strap_style: support.append(SloperEngine.make_rect_support_piece("One-Shoulder Strap", 38.0, 6.0, "Cut 1 (+ Elastic)", sa_cm))
            elif "Multi-Way" in strap_style: support.append(SloperEngine.make_rect_support_piece("Multi-Way Wrap Ties", 115.0, 3.5, "Cut 2 Long Ties", 0.0))
            if "String Tie-Back" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Back Tie", ub_len + 55.0, 3.2, "Cut 1 Continuous Tie", 0.0))
            elif "G-Hook" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Band (G-Hook)", ub_len + 3.0, 6.0, "Cut 2 (+ G-Hook)", sa_cm))
            elif "Hook-and-Eye" in fastening: support.append(SloperEngine.make_rect_support_piece("Underbust Band (Hook-Eye)", ub_len - 3.0, 6.5, "Cut 1 (+ Tape)", sa_cm))
            elif "Front Tie" in fastening: support.append(SloperEngine.make_rect_support_piece("Center-Front Tie Cords", 45.0, 3.0, "Cut 2 Ties", 0.0))
            elif "Pullover" in fastening: support.append(SloperEngine.make_rect_support_piece("Pull-On Underbust Band", ub_len, 6.5, "Cut 1 on Fold", sa_cm, on_fold=True))
        if has_bottom:
            if "Tie-Sides" in fastening: support.append(SloperEngine.make_rect_support_piece("Bottoms Side Ties", 42.0, 2.8, "Cut 4 Tie Cords", 0.0))
            elif "O-Ring" in fastening: support.append(SloperEngine.make_rect_support_piece("O-Ring Side Tabs", 8.0, 4.0, "Cut 4 Tabs (+2 O-Rings)", sa_cm))
        return support

    @staticmethod
    def make_rect_support_piece(name: str, width_cm: float, height_cm: float, cut_qty: str, sa_cm: float, on_fold: bool = False, grain_angle: float = 0.0, notes: str = "") -> PatternPiece:
        pts = [(0.0, 0.0), (width_cm, 0.0), (width_cm, height_cm), (0.0, height_cm), (0.0, 0.0)]
        return PatternPiece(name=name, category="Support", cut_qty=cut_qty, on_fold=on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=on_fold), grainline=make_grainline(pts, grain_angle), fold_line=((0.0, 0.0), (0.0, height_cm)) if on_fold else None, notes=notes, sa_cm=sa_cm, grain_angle=grain_angle)

    @staticmethod
    def make_neck_facing(bodice: PatternPiece, width_cm: float = 4.5, sa_cm: float = 1.0) -> PatternPiece:
        neck_pts = []
        for pt in bodice.sew_outline:
            neck_pts.append(pt)
            if abs(pt[1]) < 1e-3 and len(neck_pts) >= 2: break
        if len(neck_pts) < 2: neck_pts = bodice.sew_outline[:4]
        pts = list(neck_pts) + [(x, y + width_cm) for x, y in reversed(neck_pts)] + [neck_pts[0]]
        return PatternPiece(name=f"{bodice.name} Neck Facing", category="Support", cut_qty=f"{bodice.cut_qty} (+ Interfacing)", on_fold=bodice.on_fold, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=bodice.on_fold), grainline=make_grainline(pts, 0.0), fold_line=((0.0, neck_pts[0][1]), (0.0, neck_pts[0][1] + width_cm)) if bodice.on_fold else None, sa_cm=sa_cm)
