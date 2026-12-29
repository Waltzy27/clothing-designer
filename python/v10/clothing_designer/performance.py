"""performance (split from the single-file script)."""
import math
from typing import List

from .geometry import cubic_bezier, make_grainline, offset_polygon, polyline_length, recompute_piece_geometry
from .models import AccessoryMeasurements, BodyMeasurements, CutoutFeature, PatternPiece
from .sloper import SloperEngine


class PerformanceEngine:
    @staticmethod
    def draft_diamond_gusset(name: str, length_cm: float, width_cm: float, cut_qty: str, sa_cm: float = 0.6, notes: str = "") -> PatternPiece:
        hl, hw = length_cm * 0.5, width_cm * 0.5
        pts = (
            cubic_bezier((hw, 0.0), (width_cm * 0.78, hl * 0.45), (width_cm, hl * 0.8), (width_cm, hl), 10)
            + cubic_bezier((width_cm, hl), (width_cm, hl * 1.2), (width_cm * 0.78, hl * 1.55), (hw, length_cm), 10)[1:]
            + cubic_bezier((hw, length_cm), (width_cm * 0.22, hl * 1.55), (0.0, hl * 1.2), (0.0, hl), 10)[1:]
            + cubic_bezier((0.0, hl), (0.0, hl * 0.8), (width_cm * 0.22, hl * 0.45), (hw, 0.0), 10)[1:]
        )
        return PatternPiece(
            name=name, category="Support", cut_qty=cut_qty, on_fold=False, is_full_width=True,
            sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm), grainline=make_grainline(pts, 0.0),
            notes=notes, seam_lengths={"Gusset Side Edge": math.hypot(hw, hl)}, role="gusset", sa_cm=sa_cm,
        )

    @staticmethod
    def draft_sports_bra_or_pole_top(m: BodyMeasurements, style: str, comp_pct: float, sa_cm: float = 0.6) -> List[PatternPiece]:
        eb, ew = m.full_bust * comp_pct, m.underbust * comp_pct
        is_racer, is_cage = ("Racerback" in style or "Sports Bra" in style), ("Strappy" in style or "Pole" in style)
        crop_off = -(m.front_waist_len - m.bust_depth - 6.5)
        fb = SloperEngine.draft_bodice_front(m, eb, ew, "Sweetheart" if is_cage else "Scoop", True, 0.0, sa_cm, on_fold=True, length_offset=crop_off)
        fb.name = f"{style} Front"
        fb.cut_qty = "Cut 1 on Fold Main + 1 Power-Mesh Lining"
        fb.notes = f"Compression: {comp_pct*100:.0f}% | 6 mm flatlock/serger seams"

        q_ub, b_len, neck_w, arm_d = (m.underbust * (1.0 + comp_pct)) / 4.0, m.back_waist_len + crop_off, m.neck_base / 6.0 + 1.0, m.bust_depth - 4.0
        if is_racer:
            b_pts = cubic_bezier((0.0, 4.5), (neck_w * 0.5, 4.5), (neck_w, 1.5), (neck_w, 0.0), 10) + [(neck_w + 3.2, 2.0)] + cubic_bezier((neck_w + 3.2, 2.0), (neck_w * 0.45, arm_d * 0.52), (q_ub * 0.85, arm_d), (q_ub + 1.0, arm_d), 14)[1:] + [(q_ub, b_len), (0.0, b_len), (0.0, 4.5)]
            bb = PatternPiece(name="Racerback Top Back", category="Main", cut_qty="Cut 1 on Fold (+ Lining)", on_fold=True, sew_outline=b_pts, cut_outline=offset_polygon(b_pts, sa_cm, on_fold=True), grainline=make_grainline(b_pts, 0.0), fold_line=((0.0, 4.5), (0.0, b_len)), role="back_bodice", sa_cm=sa_cm)
        else:
            bb = SloperEngine.draft_bodice_back(m, eb, ew, "Strapless / Bandeau", True, 0.0, sa_cm, on_fold=True, length_offset=crop_off)
            bb.name = "Pole Top Low Band Back"

        pieces = [fb, bb, SloperEngine.make_rect_support_piece("Compression Underbust Band", m.underbust * 0.86, 7.0, "Cut 1 on Fold (+ 3.5 cm Plush Elastic)", sa_cm, on_fold=True)]
        if is_cage:
            pieces.extend([
                SloperEngine.make_rect_support_piece("Cage / Cross-Front Elastic Straps", 46.0, 2.2, "Cut 4 Straps (+ 10 mm Clear Elastic)", 0.0),
                SloperEngine.make_rect_support_piece("Silicone Gripper Trim (Pole Hold)", m.underbust * 0.88, 1.5, "Cut 1 (Sew Inside Underband)", 0.0),
            ])
        return pieces

    @staticmethod
    def draft_compression_leggings(m: BodyMeasurements, a: AccessoryMeasurements, style: str, comp_pct: float, include_pockets: bool, sa_cm: float = 0.6) -> List[PatternPiece]:
        is_biker, is_stirrup = ("Biker" in style or "Skort" in style), ("Stirrup" in style)
        sc = 1.0 + comp_pct
        q_w, q_h, cd = (m.waist * sc) / 4.0, (m.full_hip * sc) / 4.0, a.crotch_depth * 0.94
        leg_len = 22.0 if is_biker else a.inseam_len * 0.94
        out_len, knee_y = cd + leg_len, cd + a.inseam_len * 0.44
        f_ce, b_ce = max(2.8, m.full_hip * 0.042), max(5.2, m.full_hip * 0.075)
        fw_w, bw_w, fh_w, bh_w = q_w, q_w + 0.8, q_h + f_ce, q_h + b_ce
        fk_w, bk_w = (a.knee_girth * sc) * 0.24, (a.knee_girth * sc) * 0.26
        fa_w = (a.thigh_girth * sc) * 0.24 if is_biker else (a.ankle_girth * sc) * 0.24
        ba_w = (a.thigh_girth * sc) * 0.26 if is_biker else (a.ankle_girth * sc) * 0.26

        f_j = cubic_bezier((-fw_w, 1.0), (-fw_w, cd * 0.68), (-fh_w * 0.88, cd), (-fh_w, cd), 12)
        f_in = [(-fh_w, cd), (-fa_w, out_len)] if is_biker else cubic_bezier((-fh_w, cd), (-fk_w, knee_y), (-fk_w, knee_y), (-fa_w, out_len), 12)
        b_in = [(ba_w, out_len), (bh_w, cd)] if is_biker else cubic_bezier((ba_w, out_len), (bk_w, knee_y), (bk_w, knee_y), (bh_w, cd), 12)
        b_j = cubic_bezier((bh_w, cd), (bh_w * 0.85, cd * 0.95), (bw_w + 1.0, cd * 0.55), (bw_w, -2.5), 14)

        raw = list(f_j) + list(f_in[1:]) + [(ba_w, out_len)] + list(b_in[1:]) + list(b_j[1:]) + [(-fw_w, 1.0)]
        mx = min(pt[0] for pt in raw)
        pts = [(x - mx, y + 2.5) for x, y in raw]
        leg_p = PatternPiece(
            name=f"{style} One-Piece Leg (Zero Outseam)", category="Main", cut_qty="Cut 2 (Mirrored, 4-Way Stretch)",
            on_fold=False, is_full_width=True, sew_outline=pts, cut_outline=offset_polygon(pts, sa_cm),
            internal_lines=[[(-mx, 2.5), (-mx, out_len + 2.5)]], grainline=make_grainline(pts, 0.0),
            notes=f"Compression: {comp_pct*100:.0f}% | Outseam fold line marked",
            seam_lengths={"Front Inseam": polyline_length(f_in), "Back Inseam": polyline_length(b_in)},
            role="front_pant", sa_cm=sa_cm,
        )
        pieces = [
            leg_p,
            SloperEngine.make_rect_support_piece("High-Waist Folded Yoga Waistband", m.waist * (sc + 0.02), 18.0, "Cut 1 (Folded to 9 cm)", sa_cm),
            PerformanceEngine.draft_diamond_gusset("Diamond Mobility Crotch Gusset", 16.0, 9.5, "Cut 1 Main + 1 Cotton Liner", sa_cm),
        ]
        if include_pockets: pieces.append(SloperEngine.make_rect_support_piece("Side Thigh Compression Phone Pocket", 11.5, 20.0, "Cut 2", sa_cm))
        if is_stirrup: pieces.append(SloperEngine.make_rect_support_piece("Heel Foot Stirrup Band", 15.0, 4.0, "Cut 2", sa_cm))
        return pieces

    @staticmethod
    def draft_performance_garment(m: BodyMeasurements, a: AccessoryMeasurements, cat: str, style: str, comp_pct: float, mesh_yoke: bool, scrunch_back: bool, pockets: bool, sa_cm: float = 0.6) -> List[PatternPiece]:
        sheer_viz, opaque_viz = {"discipline": "Woven & Knit", "weave": "sheer_mesh"}, {"discipline": "Woven & Knit", "weave": "knit"}
        if cat == "Pole Wear":
            if "Monokini" in style:
                pieces = SloperEngine.draft_one_piece_swimsuit(m, "Cut-Out Monokini", "High-Cut Leg (80s)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                pieces[0].cutouts.append(CutoutFeature("Side-Waist / Rib", 14.0, 34.0, 9.0, 12.0, 0.0, "10 mm Swim Elastic"))
                recompute_piece_geometry(pieces[0])
                pieces.append(PerformanceEngine.draft_diamond_gusset("Pole Inversion Crotch Gusset", 13.0, 7.5, "Cut 1 Main + 1 Liner", sa_cm))
                return pieces
            if "Garters" in style:
                return [
                    SloperEngine.make_rect_support_piece("Silicone-Grip Pole Thigh Garter", a.thigh_girth * 0.88, 4.5, "Cut 2 (+ Silicone Gripper)", sa_cm),
                    SloperEngine.make_rect_support_piece("Adjustable Leg Harness Straps", 34.0, 2.0, "Cut 4 (+ O-Rings & Sliders)", 0.0),
                ]
            pieces = []
            if "Top" in style or "Set" in style: pieces.extend(PerformanceEngine.draft_sports_bra_or_pole_top(m, style, comp_pct, sa_cm))
            if "Shorts" in style or "Set" in style:
                bots = SloperEngine.draft_underwear_bottoms(m, "High-Waisted Retro Bikini Set", "Cheeky / Brazilian", "Pullover / Pull-On (Elasticated)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                if scrunch_back or "Scrunch" in style:
                    bots[1].on_fold = False; bots[1].cut_qty = "Cut 2 (CB Scrunch Seam + 10 cm Elastic)"
                pieces.extend(bots)
            return pieces

        if cat == "Aerial & Acro":
            if "Unitard" in style:
                eb, ew = m.full_bust * comp_pct, m.waist * comp_pct
                fb = SloperEngine.draft_bodice_front(m, eb, ew, "Crew", False, 0.0, sa_cm, on_fold=True)
                bb = SloperEngine.draft_bodice_back(m, eb, ew, "Crew", False, 0.0, sa_cm, on_fold=False)
                fb.name, bb.name = "Aerial Unitard Front Bodice", "Aerial Unitard Back Bodice"
                slvs = SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 20.0) + bb.seam_lengths.get("Back Armhole", 20.0), "Long", -3.0, sa_cm)
                legs = PerformanceEngine.draft_compression_leggings(m, a, "Aerial Unitard Stirrup Leg", comp_pct, False, sa_cm)
                arm_gus = PerformanceEngine.draft_diamond_gusset("Underarm Aerial Reach Gusset", 14.0, 7.5, "Cut 2", sa_cm)
                return [fb, bb] + slvs + legs + [arm_gus]
            pieces = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            pieces[0].viz_override, pieces[1].viz_override = opaque_viz, opaque_viz
            if "Illusion-Mesh" in style or mesh_yoke:
                pieces[0].name = "Leotard Front Lower (Opaque Spandex)"
                q_b = (m.full_bust * (1.0 + comp_pct)) / 4.0
                y_pts = [(0.0, 4.0), (7.0, 0.0), (14.5, 2.5), (q_b, 16.5), (0.0, 19.5), (0.0, 4.0)]
                pieces.insert(1, PatternPiece(name="Illusion Power-Mesh Chest Yoke", category="Main", cut_qty="Cut 1 on Fold (Power Mesh)", on_fold=True, sew_outline=y_pts, cut_outline=offset_polygon(y_pts, sa_cm, on_fold=True), grainline=make_grainline(y_pts, 0.0), fold_line=((0.0, 4.0), (0.0, 19.5)), role="front_mesh_yoke", viz_override=sheer_viz, sa_cm=sa_cm))
            if "Back-Protection" in style:
                pieces[1].cut_qty = "Cut 2 on Fold (Double-Layer Silks Burn Protection)"
            pieces.append(PerformanceEngine.draft_diamond_gusset("Aerial Split Mobility Gusset", 14.0, 8.0, "Cut 1 Main + 1 Liner", sa_cm))
            return pieces

        if cat == "Dance & Lyrical":
            if "Lyrical" in style:
                leo = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
                leo[0].viz_override, leo[1].viz_override = opaque_viz, opaque_viz
                fs = SloperEngine.draft_skirt_panel(m, "Front", 0.0, 8.0, 42.0, "Half-Circle", 45.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
                bs = SloperEngine.draft_skirt_panel(m, "Back", 0.0, 8.0, 42.0, "Half-Circle", 45.0, sa_cm, on_fold=True, skirt_mod="High-Low Hem")
                fs.name, bs.name, fs.viz_override, bs.viz_override = "Lyrical Sheer Skirt Front", "Lyrical Sheer Skirt Back", sheer_viz, sheer_viz
                return leo + [fs, bs]
            if "Contemporary" in style:
                fb = SloperEngine.draft_bodice_front(m, 6.0, 6.0, "Cowl (Bias Drape)", True, 45.0, sa_cm, on_fold=True, length_offset=-6.0)
                bb = SloperEngine.draft_bodice_back(m, 6.0, 6.0, "Scoop", True, 0.0, sa_cm, on_fold=True, length_offset=-6.0)
                return [fb, bb] + SloperEngine.draft_underwear_bottoms(m, "Boyshorts", "Boyshort", "Pullover / Pull-On (Elasticated)", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            leo = SloperEngine.draft_one_piece_swimsuit(m, "Classic One-Piece Maillot", "Full Coverage", neg_ease_pct=comp_pct, sa_cm=sa_cm)
            leo[0].name = "Ballet Pinch-Front Leotard"
            leo.append(SloperEngine.make_rect_support_piece("Ballet Camisole Straps", 38.0, 1.8, "Cut 2 (+ 6 mm Elastic)", 0.0))
            return leo

        if "Sports Bra" in style: return PerformanceEngine.draft_sports_bra_or_pole_top(m, style, comp_pct, sa_cm)
        if "Tennis Skort" in style:
            fs = SloperEngine.draft_skirt_panel(m, "Front", 0.0, 6.0, 36.0, "Pleated", 0.0, sa_cm, on_fold=True)
            bs = SloperEngine.draft_skirt_panel(m, "Back", 0.0, 6.0, 36.0, "Pleated", 0.0, sa_cm, on_fold=True)
            fs.name, bs.name = "Tennis Skort Front", "Tennis Skort Back"
            return [fs, bs] + PerformanceEngine.draft_compression_leggings(m, a, "Skort Inner Biker Shorts", comp_pct, pockets, sa_cm)
        return PerformanceEngine.draft_compression_leggings(m, a, style, comp_pct, pockets, sa_cm)
