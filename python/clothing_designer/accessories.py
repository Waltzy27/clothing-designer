"""accessories (split from the single-file script)."""
import math
from typing import List

import numpy as np

from .geometry import cubic_bezier, make_grainline, offset_polygon, polyline_length
from .models import AccessoryMeasurements, BodyMeasurements, PatternPiece, Point2D
from .sloper import SloperEngine


class AccessoriesEngine:
    @staticmethod
    def draft_hand_armwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, neg_ease: float = -0.10, sa_cm: float = 0.6) -> List[PatternPiece]:
        scale_e = 1.0 + neg_ease
        if "Detachable" in style:
            slvs = SloperEngine.draft_sleeve(m, m.bicep * 1.35, "Bishop (With Cuff)" if "Bishop" in style else "Puff", 4.0, sa_cm=1.0)
            slvs.append(SloperEngine.make_rect_support_piece("Upper-Arm Silicone Gripper Band", m.bicep * 0.90, 3.0, "Cut 2 (+ Silicone Elastic)", 0.0))
            return slvs
        if "Arm Warmers" in style:
            top_w, wrist_w, arm_h = m.bicep * scale_e, m.wrist * scale_e, a.glove_len_from_wrist
            hw, ww = top_w * 0.5, wrist_w * 0.5
            pts = [(x + hw, y) for x, y in [(-ww, 0.0), (ww, 0.0), (hw, arm_h), (-hw, arm_h), (-ww, 0.0)]]
            return [PatternPiece(name="Arm Warmer Sleeve", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=[[(hw - ww * 0.3, 4.0), (hw - ww * 0.3, 7.5)]], grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Top Gripper Cuff", top_w * 0.92, 5.0, "Cut 2", sa_cm)]

        is_fingerless, is_mousquetaire = ("Fingerless" in style or "Gauntlet" in style), ("Mousquetaire" in style)
        palm_w, wrist_w, forearm_w = a.palm_girth * scale_e, m.wrist * scale_e, a.forearm_girth * scale_e
        top_girth = (m.bicep if a.glove_len_from_wrist > 30 else a.forearm_girth) * scale_e
        glove_len = 48.0 if "20-Button" in style else (a.glove_len_from_wrist if "Opera" in style else 28.0)
        mid_f, palm_h = a.middle_finger_len, a.middle_finger_len * 1.15
        f_lens = [1.8, 1.8, 1.8, 1.6] if is_fingerless else [mid_f * 0.90, mid_f, mid_f * 0.93, mid_f * 0.74]
        half_w, fw, y_base = palm_w * 0.5, (palm_w * 0.5) / 4.0, mid_f + 1.0
        pts: List[Point2D] = [(0.0, y_base)]
        for i, fl in enumerate(f_lens + list(reversed(f_lens))):
            x0, x1, xc, tip_y = i * fw, (i + 1) * fw, (i + 0.5) * fw, y_base - fl
            pts.extend(cubic_bezier((x0 + 0.15, y_base), (x0 + 0.1, tip_y + 1.2), (x0 + 0.25, tip_y), (xc, tip_y), 6))
            pts.extend(cubic_bezier((xc, tip_y), (x1 - 0.25, tip_y), (x1 - 0.1, tip_y + 1.2), (x1 - 0.15, y_base), 6)[1:])
        wrist_y, forearm_y, top_y = y_base + palm_h, y_base + palm_h + glove_len * 0.48, y_base + palm_h + glove_len
        dx_w, dx_f, dx_t = (palm_w - wrist_w) * 0.5, (palm_w - forearm_w) * 0.5, (palm_w - top_girth) * 0.5
        pts.extend(cubic_bezier((palm_w, y_base), (palm_w - dx_w * 0.5, wrist_y * 0.75), (palm_w - dx_w, wrist_y), (palm_w - dx_w, wrist_y), 8)[1:])
        pts.extend(cubic_bezier((palm_w - dx_w, wrist_y), (palm_w - dx_f, forearm_y), (palm_w - dx_t, top_y * 0.85), (palm_w - dx_t, top_y), 10)[1:])
        pts.append((dx_t, top_y))
        pts.extend(cubic_bezier((dx_t, top_y), (dx_t, top_y * 0.85), (dx_f, forearm_y), (dx_w, wrist_y), 10)[1:])
        pts.extend(cubic_bezier((dx_w, wrist_y), (dx_w * 0.5, wrist_y * 0.75), (0.0, y_base), (0.0, y_base), 8)[1:])
        min_x = min(pt[0] for pt in pts)
        pts = [(x - min_x, y) for x, y in pts]

        th_cx, th_cy = fw * 1.4 - min_x, y_base + palm_h * 0.52
        thumb_hole = [(th_cx + 1.6 * math.cos(a_), th_cy + 2.6 * math.sin(a_)) for a_ in np.linspace(0, 2 * math.pi, 20)]
        internal_lines = [thumb_hole + [thumb_hole[0]]] + ([[(half_w * 0.5 - min_x, wrist_y - 2.0), (half_w * 0.5 - min_x, wrist_y + 5.5)]] if is_mousquetaire else [])
        trank = PatternPiece(name=f"{style} Main Trank", category="Main", cut_qty="Cut 2 (Left & Right Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=internal_lines, grainline=make_grainline(pts, 0.0), seam_lengths={"Upper Arm Hem": top_girth, "Wrist Girth": wrist_w}, role="accessory_main", sa_cm=sa_cm)
        pieces = [trank]
        if not is_fingerless:
            th_h, th_w = mid_f * 1.05, fw * 2.1
            th_pts = cubic_bezier((0.0, th_h * 0.65), (0.0, 0.8), (th_w * 0.25, 0.0), (th_w * 0.5, 0.0), 10) + cubic_bezier((th_w * 0.5, 0.0), (th_w * 0.75, 0.0), (th_w, 0.8), (th_w, th_h * 0.65), 10)[1:] + cubic_bezier((th_w, th_h * 0.65), (th_w * 1.15, th_h * 1.15), (th_w * 0.45, th_h * 1.35), (0.0, th_h * 0.95), 10)[1:] + [(0.0, th_h * 0.65)]
            pieces.append(PatternPiece(name="Bolton Thumb Piece", category="Support", cut_qty="Cut 2 (Mirrored)", on_fold=False, sew_outline=th_pts, cut_outline=offset_polygon(th_pts, sa_cm), grainline=make_grainline(th_pts, 0.0), role="accessory_support", sa_cm=sa_cm))
            pieces.append(SloperEngine.make_rect_support_piece("Finger Fourchettes", 1.6, mid_f * 1.05, "Cut 12 (6/Glove)", 0.4))
        pieces.append(SloperEngine.make_rect_support_piece("Silicone Gripper Band", top_girth * 0.92, 2.2, "Cut 2 (+ Silicone Elastic)", 0.0))
        return pieces

    @staticmethod
    def draft_legwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, neg_ease: float = -0.14, sa_cm: float = 0.7) -> List[PatternPiece]:
        sc = 1.0 + neg_ease
        if "Garter Belt" in style:
            q_w, q_h = (m.waist * (1.0 + neg_ease * 0.5)) / 4.0, (m.high_hip * (1.0 + neg_ease * 0.5)) / 4.0
            f_pts = [(0.0, 0.0), (q_w, 0.0), (q_h, 13.0)] + cubic_bezier((q_h, 13.0), (q_h * 0.5, 16.0), (q_w * 0.3, 18.0), (0.0, 18.0), 12)[1:] + [(0.0, 0.0)]
            b_pts = [(0.0, 0.0), (q_w, 0.0), (q_h, 13.0), (0.0, 9.5), (0.0, 0.0)]
            return [PatternPiece(name="Garter Belt Front", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm, on_fold=True), grainline=make_grainline(f_pts, 0.0), fold_line=((0.0, 0.0), (0.0, 18.0)), role="accessory_front", sa_cm=sa_cm), PatternPiece(name="Garter Belt Back", category="Main", cut_qty="Cut 2 (Hook & Eye)", on_fold=False, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm), grainline=make_grainline(b_pts, 0.0), role="accessory_back", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Garter Suspender Straps", 26.0, 1.8, "Cut 6 (+ Clips/Sliders)", 0.0)]
        if "Barefoot Sandals" in style:
            pts = [(5.0, 0.0), (10.0, 13.0), (0.0, 13.0), (5.0, 0.0)]
            return [PatternPiece(name="Barefoot Sandal Motif", category="Main", cut_qty="Make 2", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=pts, grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=0.0), SloperEngine.make_rect_support_piece("Ankle Wrap Ties", a.ankle_girth + 38.0, 1.5, "Make 2 Pairs", 0.0)]
        is_spat, is_warmer = "Spats" in style, "Leg Warmers" in style
        leg_h = 22.0 if is_spat else (44.0 if is_warmer else a.inseam_len * 0.90)
        top_w = (a.calf_girth if is_spat else (a.knee_girth * 1.05 if is_warmer else a.thigh_girth)) * sc * 0.5
        mid_w, bot_w = (a.ankle_girth * 1.1 if is_spat else a.calf_girth) * sc * 0.5, a.ankle_girth * sc * 0.5
        pts = [(x + top_w, y) for x, y in ([(-top_w, 0.0), (top_w, 0.0)] + cubic_bezier((top_w, 0.0), (top_w * 0.9, leg_h * 0.42), (mid_w, leg_h * 0.65), (bot_w, leg_h), 16)[1:] + [(-bot_w, leg_h)] + cubic_bezier((-bot_w, leg_h), (-mid_w, leg_h * 0.65), (-top_w * 0.9, leg_h * 0.42), (-top_w, 0.0), 16)[1:])]
        pieces = [PatternPiece(name=f"{style} Leg Panel", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), grainline=make_grainline(pts, 0.0), role="accessory_main", sa_cm=sa_cm)]
        if "Thigh-High" in style:
            pieces.extend([SloperEngine.make_rect_support_piece("Silicone Lace Top Band", top_w * 1.88, 6.5, "Cut 2", 0.0), SloperEngine.make_rect_support_piece("Foot Sole Gusset", 9.0, 23.0, "Cut 2", sa_cm)])
        elif "Stirrup" in style or is_spat:
            pieces.append(SloperEngine.make_rect_support_piece("Under-Foot Elastic Stirrup", 16.0, 3.2, "Cut 2", 0.0))
        return pieces

    @staticmethod
    def draft_outerwear_cape(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.5) -> List[PatternPiece]:
        if "Bolero" in style:
            fb = SloperEngine.draft_bodice_front(m, 8.0, 8.0, "Scoop", False, 0.0, sa_cm, on_fold=False, length_offset=-14.0)
            bb = SloperEngine.draft_bodice_back(m, 8.0, 8.0, "Scoop", False, 0.0, sa_cm, on_fold=True, length_offset=-14.0)
            fb.name, bb.name = "Bolero Front", "Bolero Back"
            return [fb, bb] + SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 21.0) + bb.seam_lengths.get("Back Armhole", 21.0), "3/4", 5.0, sa_cm)
        if "Kimono" in style:
            k_len, wb = a.cape_len * 0.88, (m.full_hip + 22.0) / 4.0
            rect = [(0.0, 0.0), (wb, 0.0), (wb, k_len), (0.0, k_len), (0.0, 0.0)]
            fb = PatternPiece(name="Kimono Front", category="Main", cut_qty="Cut 2", on_fold=False, sew_outline=rect, cut_outline=offset_polygon(rect, sa_cm), grainline=make_grainline(rect, 0.0), role="front_bodice", sa_cm=sa_cm)
            bb = PatternPiece(name="Kimono Back", category="Main", cut_qty="Cut 1 on Fold", on_fold=True, sew_outline=rect, cut_outline=offset_polygon(rect, sa_cm, on_fold=True), grainline=make_grainline(rect, 0.0), fold_line=((0.0, 0.0), (0.0, k_len)), role="back_bodice", sa_cm=sa_cm)
            slv = SloperEngine.make_rect_support_piece("Kimono Wide Sleeve", 46.0, 42.0, "Cut 2", sa_cm); slv.category, slv.role = "Main", "sleeve"
            return [fb, bb, slv, SloperEngine.make_rect_support_piece("Kimono Neck Band", k_len * 2.0 + 35.0, 12.0, "Cut 1", sa_cm)]
        if "Detachable Overskirt" in style:
            fs = SloperEngine.draft_skirt_panel(m, "Back", 6.0, 14.0, a.cape_len, "Full-Circle", 0.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
            fs.name = "Detachable Train / Overskirt"
            return [fs, SloperEngine.make_rect_support_piece("Detachable Waist Belt", m.waist + 10.0, 7.0, "Cut 1", sa_cm)]
        is_capelet, is_full = "Capelet" in style, "Full-Circle" in style
        c_len = 38.0 if is_capelet else a.cape_len
        r_neck = (m.neck_base + 4.0) / (2.0 * math.pi if is_full else math.pi)
        r_hem, arc_angle = r_neck + c_len, math.pi * (0.5 if is_full else 0.42)
        neck_arc = [(r_neck * math.sin(t), r_neck * math.cos(t) - r_neck) for t in np.linspace(0.0, arc_angle, 16)]
        hem_arc = [(r_hem * math.sin(t), r_hem * math.cos(t) - r_neck) for t in np.linspace(arc_angle, 0.0, 24)]
        cape_pts = neck_arc + hem_arc + [neck_arc[0]]
        pieces = [PatternPiece(name=f"{style} Main Panel", category="Main", cut_qty="Cut 2 on Fold" if is_full else "Cut 1 Back + 2 Front", on_fold=True, sew_outline=cape_pts, cut_outline=offset_polygon(cape_pts, sa_cm, on_fold=True), grainline=make_grainline(cape_pts, 0.0), fold_line=((0.0, 0.0), (0.0, c_len)), role="accessory_main", sa_cm=sa_cm)]
        if "Hooded" in style:
            h_d, h_h = a.crown_depth + 9.0, a.head_circ * 0.58 + 5.0
            h_pts = [(0.0, 0.0)] + cubic_bezier((0.0, 0.0), (h_d * 0.75, -1.5), (h_d, h_h * 0.25), (h_d, h_h * 0.65), 14)[1:] + cubic_bezier((h_d, h_h * 0.65), (h_d * 0.85, h_h), (h_d * 0.35, h_h), (0.0, h_h * 0.92), 12)[1:] + [(0.0, 0.0)]
            pieces.extend([PatternPiece(name="3-Piece Hood Side", category="Support", cut_qty="Cut 2 + 2 Lining", on_fold=False, sew_outline=h_pts, cut_outline=offset_polygon(h_pts, sa_cm), grainline=make_grainline(h_pts, 0.0), role="accessory_support", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Hood Center Gusset", 10.0, h_h * 1.15, "Cut 1 + 1 Lining", sa_cm)])
        return pieces

    @staticmethod
    def draft_corset_and_harness(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.2) -> List[PatternPiece]:
        if "Obi Belt" in style:
            wl = m.waist + 6.0
            pts = [(0.0, 0.0)] + cubic_bezier((0.0, 0.0), (wl * 0.25, 0.0), (wl * 0.42, 2.0), (wl * 0.5, 4.0), 12)[1:] + [(wl * 0.5, 11.0)] + cubic_bezier((wl * 0.5, 11.0), (wl * 0.42, 13.0), (wl * 0.25, 15.0), (0.0, 15.0), 12)[1:] + [(0.0, 0.0)]
            return [PatternPiece(name="Obi Belt Sash", category="Main", cut_qty="Cut 2 on Fold", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, 15.0)), role="accessory_main", sa_cm=sa_cm), SloperEngine.make_rect_support_piece("Obi Wrap Ties", 105.0, 7.5, "Cut 4", sa_cm)]
        if "Harness" in style:
            sw = 2.4
            pieces = [SloperEngine.make_rect_support_piece("Harness Waist Belt", m.waist + 12.0, sw, "Cut 1 (+ Buckle)", 0.0), SloperEngine.make_rect_support_piece("Harness Underbust Strap", m.underbust + 10.0, sw, "Cut 1", 0.0), SloperEngine.make_rect_support_piece("Harness Chest Straps", m.front_waist_len * 1.85, sw, "Cut 2 (+ O-Rings)", 0.0)]
            if "Thigh" in style or "Full-Body" in style:
                pieces.extend([SloperEngine.make_rect_support_piece("Harness Thigh Garters", a.thigh_girth + 8.0, sw, "Cut 2 (+ Buckles)", 0.0), SloperEngine.make_rect_support_piece("Thigh Connectors", 28.0, sw, "Cut 4 (+ O-Rings)", 0.0)])
            pieces[0].category, pieces[0].role = "Main", "accessory_main"
            return pieces

        is_ob, is_cin = "Overbust" in style, "Cincher" in style
        n_half = max(3, min(6, a.corset_panels // 2))
        target_w = max(48.0, m.waist - a.waist_reduction)
        half_top, half_w, half_bot = ((m.full_bust - 2.0 if is_ob else m.underbust - 1.5) - 5.0) * 0.5, (target_w - 5.0) * 0.5, ((m.high_hip - 1.0 if is_cin else m.full_hip - 2.0) - 5.0) * 0.5
        above_w, below_w = (m.front_waist_len * 0.52 if is_ob else (11.0 if is_cin else 15.0)), (10.0 if is_cin else 15.5)
        tot_h, pieces = above_w + below_w, []
        for i in range(n_half):
            wt_w, tp_w, bt_w = half_w / n_half, (half_top / n_half) * (1.18 if is_ob and i == 1 else 1.0), (half_bot / n_half) * (1.15 if i == n_half - 2 else 1.0)
            ytl, ytr = (1.5 if i == 0 and is_ob else (0.0 if i == 1 else 2.2)), (0.0 if i == 0 and is_ob else 2.2)
            ybl, ybr = tot_h + (2.5 if i == 0 else 0.0), tot_h + (1.0 if i == 0 else 0.0)
            hwt, hww, hwb = tp_w * 0.5, wt_w * 0.5, bt_w * 0.5
            raw_pts = [(-hwt, ytl), (hwt, ytr)] + cubic_bezier((hwt, ytr), (hww, above_w * 0.65), (hww, above_w + below_w * 0.35), (hwb, ybr), 14)[1:] + [(-hwb, ybl)] + cubic_bezier((-hwb, ybl), (-hww, above_w + below_w * 0.35), (-hww, above_w * 0.65), (-hwt, ytl), 14)[1:]
            mx = min(pt[0] for pt in raw_pts)
            pts = [(x - mx, y) for x, y in raw_pts]
            drills = [(max(pt[0] for pt in pts) - 1.2, ytr + 1.5 + (ybr - ytr - 3.0) * (k / 11.0)) for k in range(12)] if i == n_half - 1 else []
            pieces.append(PatternPiece(name=f"Corset Panel {i+1}", category="Main", cut_qty="Cut 2 Shell + 2 Coutil", on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), internal_lines=[[(0.0, above_w), (max(pt[0] for pt in pts), above_w)], [(-mx, ytl + 1.5), (-mx, ybl - 1.5)]], drill_holes=drills, grainline=make_grainline(pts, 0.0), role=f"corset_p{i+1}", sa_cm=sa_cm))
        pieces.extend([SloperEngine.make_rect_support_piece("CB Modesty Panel", 12.0, tot_h - 1.0, "Cut 2", sa_cm), SloperEngine.make_rect_support_piece("Internal Waist Stay", target_w, 2.5, "Cut 1 Grosgrain", 0.0)])
        return pieces

    @staticmethod
    def draft_headwear_neckwear(m: BodyMeasurements, a: AccessoryMeasurements, style: str, sa_cm: float = 1.0) -> List[PatternPiece]:
        if "Collar" in style or "Choker" in style:
            hn = m.neck_base * 0.5 + 1.0
            if "Choker" in style:
                r = [(0.0, 0.0), (hn, 0.0), (hn, 3.8), (0.0, 3.8), (0.0, 0.0)]
                return [PatternPiece(name="Contoured Choker", category="Main", cut_qty="Cut 2 (+ Clasp)", on_fold=True, sew_outline=r, cut_outline=offset_polygon(r, sa_cm, on_fold=True), grainline=make_grainline(r, 0.0), fold_line=((0.0, 0.0), (0.0, 3.8)), role="accessory_main", sa_cm=sa_cm)]
            cw = 10.5 if "Medici" in style else 7.5
            ri = hn / (math.pi * 0.65); ro = ri + cw
            pts = [(ri * math.sin(t), ri * (1.0 - math.cos(t))) for t in np.linspace(0.0, math.pi * 0.65, 16)] + [(ro * math.sin(t), ro * (1.0 - math.cos(t)) + cw * 0.35) for t in np.linspace(math.pi * 0.65, 0.0, 18)] + [(0.0, 0.0)]
            return [PatternPiece(name=style, category="Main", cut_qty="Cut 2 on Fold (+ Interfacing)", on_fold=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm, on_fold=True), grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, cw * 1.35)), role="accessory_main", sa_cm=sa_cm)]
        if "Veil" in style:
            vl = 260.0 if "Cathedral" in style else (45.0 if "Birdcage" in style else (75.0 if "Blusher" in style else a.veil_len))
            hw = 30.0 if "Birdcage" in style else 74.0
            pts = [(0.0, 0.0), (hw, 0.0)] + cubic_bezier((hw, 0.0), (hw, vl * 0.72), (hw * 0.65, vl), (0.0, vl), 20)[1:] + [(0.0, 0.0)]
            return [PatternPiece(name=style, category="Main", cut_qty="Cut 1 on Fold (Tulle)", on_fold=True, sew_outline=pts, cut_outline=pts, grainline=make_grainline(pts, 0.0), fold_line=((0.0, 0.0), (0.0, vl)), role="accessory_main", sa_cm=0.0)]
        rc = (a.head_circ + 1.5) / (2.0 * math.pi)
        c_pts = [(rc + rc * math.cos(t), rc + rc * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 32)] + [(2 * rc, rc)]
        crown = PatternPiece(name=f"{style} Crown", category="Main", cut_qty="Cut 1 + 1 Lining", on_fold=False, is_full_width=True, sew_outline=c_pts, cut_outline=offset_polygon(c_pts, sa_cm), grainline=make_grainline(c_pts, 0.0), role="accessory_main", sa_cm=sa_cm)
        band = SloperEngine.make_rect_support_piece("Hat Side Band", a.head_circ + 1.5, 9.5, "Cut 1 + 1 Lining", sa_cm)
        if "Beret" in style: return [crown, band, SloperEngine.make_rect_support_piece("Beret Headband", a.head_circ, 4.5, "Cut 1 Bias", sa_cm, grain_angle=45.0)]
        ri, ro = rc * 1.05, rc * 1.05 + a.brim_width
        b_pts = [(ri * math.sin(t), ro - ri * math.cos(t)) for t in np.linspace(0.0, math.pi, 20)] + [(ro * math.sin(t), ro - ro * math.cos(t)) for t in np.linspace(math.pi, 0.0, 24)] + [(0.0, ro - ri)]
        return [crown, band, PatternPiece(name="Sun Hat Brim", category="Main", cut_qty="Cut 2 on Fold (+ Wire)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), role="accessory_support", sa_cm=sa_cm)]

    @staticmethod
    def draft_pants_jumpsuit(m: BodyMeasurements, a: AccessoryMeasurements, style: str, ease_hip: float = 4.0, sa_cm: float = 1.5) -> List[PatternPiece]:
        is_short, is_pal, is_fl, is_tight = ("Shorts" in style or "Romper" in style), ("Palazzo" in style), ("Flare" in style), ("Catsuit" in style or "Leotard" in style)
        if is_tight: ease_hip = -m.full_hip * 0.14
        if "Leotard" in style: return SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", -0.14, 0.8)
        q_w, q_h, cd = (m.waist + ease_hip * 0.5) / 4.0, (m.full_hip + ease_hip) / 4.0, a.crotch_depth
        out_len, knee_y = (cd + 11.0 if is_short else cd + a.inseam_len), cd + a.inseam_len * 0.45
        fce, bce = max(3.5, (m.full_hip / 20.0) * (0.85 if is_tight else 1.0)), max(6.5, (m.full_hip / 10.0 + 1.5) * (0.85 if is_tight else 1.0))
        if is_pal: khw, hhw = q_h * 0.72, q_h * 0.88
        elif is_fl: khw, hhw = a.knee_girth * 0.27, q_h * 0.80
        elif is_tight: khw, hhw = a.knee_girth * 0.22, a.ankle_girth * 0.22
        elif is_short: khw, hhw = (q_h + fce) * 0.52, (q_h + fce) * 0.54
        else: khw, hhw = a.knee_girth * 0.29, a.ankle_girth * 0.34

        fhs = (q_h + fce) * 0.5; fix, fox = -fhs, fhs; fwi, fwo = fix + fce, fix + fce + q_w + (0.0 if is_tight else 2.2)
        fj = cubic_bezier((fwi, 1.0), (fwi, cd * 0.72), (fwi - fce * 0.35, cd), (fix, cd), 14)
        fin = [(fix, cd), (-hhw, out_len)] if is_short else cubic_bezier((fix, cd), (-khw, knee_y), (-khw, knee_y), (-hhw, out_len), 12)
        fout = [(hhw, out_len), (fox, cd), (fwo, 0.0)] if is_short else list(cubic_bezier((hhw, out_len), (khw, knee_y), (fox, cd), (fox, cd), 12)) + list(cubic_bezier((fox, cd), (fox, cd * 0.45), (fwo, 0.0), (fwo, 0.0), 10))[1:]
        f_raw = list(fj) + list(fin[1:]) + [(hhw, out_len)] + list(fout[1:]) + [(fwi, 1.0)]
        fmx = min(pt[0] for pt in f_raw); f_pts = [(x - fmx, y) for x, y in f_raw]
        fp = PatternPiece(name=f"{style} Front Leg", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=f_pts, cut_outline=offset_polygon(f_pts, sa_cm), grainline=make_grainline(f_pts, 0.0), seam_lengths={"Front Inseam": polyline_length(fin)}, seam_index_ranges={"Front Inseam": (len(fj) - 1, len(fj) + len(fin) - 2)}, role="front_pant", sa_cm=sa_cm)

        bhs = (q_h + bce) * 0.5 + 0.8; bix, box = -bhs, bhs; bwi, bwo, bry = bix + bce + 2.0, bix + bce + 2.0 + q_w + (0.0 if is_tight else 3.0), -3.2
        bj = cubic_bezier((bwi, bry), (bwi - 1.2, cd * 0.65), (bwi - bce * 0.55, cd + 1.0), (bix, cd + 0.8), 14)
        bin_ = [(bix, cd + 0.8), (-hhw - 1.0, out_len)] if is_short else cubic_bezier((bix, cd + 0.8), (-khw - 1.0, knee_y), (-khw - 1.0, knee_y), (-hhw - 1.0, out_len), 12)
        bout = [(hhw + 1.0, out_len), (box, cd), (bwo, 0.0)] if is_short else list(cubic_bezier((hhw + 1.0, out_len), (khw + 1.0, knee_y), (box, cd), (box, cd), 12)) + list(cubic_bezier((box, cd), (box, cd * 0.45), (bwo, 0.0), (bwo, 0.0), 10))[1:]
        b_raw = list(bj) + list(bin_[1:]) + [(hhw + 1.0, out_len)] + list(bout[1:]) + [(bwi, bry)]
        bmx = min(pt[0] for pt in b_raw); b_pts = [(x - bmx, y - bry) for x, y in b_raw]
        bp = PatternPiece(name=f"{style} Back Leg", category="Main", cut_qty="Cut 2 (Mirrored)", on_fold=False, is_full_width=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm), grainline=make_grainline(b_pts, 0.0), seam_lengths={"Back Inseam": polyline_length(bin_)}, seam_index_ranges={"Back Inseam": (len(bj) - 1, len(bj) + len(bin_) - 2)}, role="back_pant", sa_cm=sa_cm)

        pieces = [fp, bp]
        if any(k in style for k in ("Jumpsuit", "Romper", "Catsuit")):
            eb, ew = (-m.full_bust * 0.14 if is_tight else 4.0), (-m.waist * 0.14 if is_tight else 3.0)
            fb = SloperEngine.draft_bodice_front(m, eb, ew, "V-Neck" if not is_tight else "Crew", not is_tight, 0.0, sa_cm, on_fold=True)
            bb = SloperEngine.draft_bodice_back(m, eb, ew, "V-Neck" if not is_tight else "Crew", not is_tight, 0.0, sa_cm, on_fold=False)
            pieces = [fb, bb] + pieces
            if is_tight: pieces.extend(SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 20.0) + bb.seam_lengths.get("Back Armhole", 20.0), "Long", -2.0, sa_cm))
        else:
            pieces.extend([SloperEngine.make_rect_support_piece("Trouser Waistband", m.waist + 8.0, 8.5, "Cut 1", sa_cm), SloperEngine.make_rect_support_piece("Front Fly Facing", 6.5, 19.0, "Cut 2", sa_cm)])
        return pieces
