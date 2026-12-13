"""generators (split from Clothes_Designer_v8.py)."""
from typing import Any, Dict, List

from shapely.geometry import box as shapely_box

from .accessories import AccessoriesEngine
from .catalogs import COMPRESSION_LEVELS, FABRIC_PROFILES, WOVEN_OCCASIONS
from .geometry import build_piece_shapely_polygon, compute_live_seam_deltas, format_hardware_and_cutout_bom, mirror_piece_to_shapely
from .models import AccessoryMeasurements, BodyMeasurements, GenerationResult, PatternPiece
from .performance import PerformanceEngine
from .sloper import SloperEngine


def resolve_length_cm(m: BodyMeasurements, length_name: str, is_top: bool = False) -> float:
    if is_top:
        return {"Bralette / Crop": -10.0, "Natural Waist": 0.0, "High-Hip": 10.0, "Low-Hip": m.waist_to_hip, "Tunic": m.waist_to_hip + 15.0}.get(length_name, 10.0)
    return {"Micro-Mini": m.waist_to_knee * 0.58, "Mini": m.waist_to_knee * 0.74, "Knee": m.waist_to_knee, "Midi": m.waist_to_knee + 18.0, "Maxi": m.waist_to_floor - 6.0, "Floor / Gala": m.waist_to_floor + 2.0}.get(length_name, m.waist_to_knee)


def recompute_result_tables_and_manifest(result: GenerationResult):
    vp = result.viz_params
    disc = result.discipline
    bom_txt = format_hardware_and_cutout_bom(result)

    if disc == "Crochet" and result.pieces:
        main_panel = result.pieces[0]
        sts_10, rows_10, hook_mm, yarn_strands = vp.get("sts_per_10", 14.0), vp.get("rows_per_10", 10.0), vp.get("hook_mm", 4.0), vp.get("yarn_strands", 1)
        sts_per_cm, rows_per_cm = sts_10 / 10.0, rows_10 / 10.0
        full_poly = mirror_piece_to_shapely(main_panel) if main_panel.on_fold else build_piece_shapely_polygon(main_panel)
        min_x, min_y, max_x, max_y = full_poly.bounds
        total_h = max(1.0, max_y - min_y)
        total_rows = max(4, int(round(total_h * rows_per_cm)))
        rows_out, prev_sts, total_stitches = [], None, 0
        step = max(1, total_rows // 24)

        for r in range(1, total_rows + 1):
            y_curr = max_y - (r / total_rows) * total_h
            inter = full_poly.intersection(shapely_box(min_x - 10, y_curr - 0.12, max_x + 10, y_curr + 0.12))
            if inter.is_empty: continue
            segs = list(inter.geoms) if inter.geom_type == "MultiPolygon" else ([inter] if inter.geom_type == "Polygon" else [])
            segs = sorted([s for s in segs if (s.bounds[2] - s.bounds[0]) > 0.3], key=lambda s: s.bounds[0])
            if not segs: continue
            span_w = sum(s.bounds[2] - s.bounds[0] for s in segs)
            sts = max(3, int(round(span_w * sts_per_cm)))
            total_stitches += sts
            if r == 1 or r == total_rows or r % step == 0 or len(segs) > 1:
                if len(segs) >= 2:
                    l_sts = max(2, int(round((segs[0].bounds[2] - segs[0].bounds[0]) * sts_per_cm)))
                    gap_ch = max(2, int(round(max(0.5, segs[1].bounds[0] - segs[0].bounds[2]) * sts_per_cm)))
                    r_sts = max(2, int(round((segs[-1].bounds[2] - segs[-1].bounds[0]) * sts_per_cm)))
                    action = f"CUTOUT SPLIT: Left {l_sts} sts | Ch {gap_ch} (skip) | Right {r_sts} sts"
                elif prev_sts is None: action = f"Foundation Chain {sts + 2}, work {sts} sts"
                elif sts > prev_sts: action = f"Increase +{sts - prev_sts} sts evenly"
                elif sts < prev_sts: action = f"Decrease -{prev_sts - sts} sts evenly"
                else: action = "Work even"
                if r == 1 or r == total_rows or r % step == 0 or (len(segs) > 1 and r % max(1, step // 2) == 0):
                    rows_out.append([str(r), f"{(r / rows_per_cm):.1f}", f"{span_w:.1f}", str(sts), action])
                prev_sts = sts

        yarn_m = (total_stitches * yarn_strands * max(2.0, len(result.pieces) * 0.7) * (hook_mm / 4.0) * 2.6) / 100.0
        result.craft_table_headers = ["Row #", "Height (cm)", "Panel Width (cm)", "Stitch Count", "Shaping / Cutout Action"]
        result.craft_table_rows = rows_out
        result.seam_map_text = (
            f"CROCHET GAUGE & YARN PLAN — {result.style_title}\n"
            f"Stitch Pattern: {vp.get('stitch_pattern', '')} | Yarn Held: {yarn_strands} strand(s) | Tie Strands: {vp.get('tie_strands', 2)}\n"
            f"Gauge: {sts_10:.1f} sts × {rows_10:.1f} rows per 10 cm | Hook: {hook_mm:.1f} mm\n"
            f"Estimated Total Yarn: {yarn_m:.0f} m ({yarn_m * 1.0936:.0f} yd)" + bom_txt
        )

    elif disc == "Macramé" and result.pieces:
        cord_mm, knot_spacing, takeup, fringe_cm = vp.get("cord_mm", 3.0), vp.get("knot_spacing", 1.1), vp.get("takeup", 4.2), vp.get("fringe_cm", 10.0)
        auto_cords, manual_cords, tie_cords = vp.get("auto_cords", True), vp.get("manual_cords", 24), vp.get("tie_strands", 4)
        base_spacing_cm = max(0.8, (cord_mm / 10.0) * 4.0 * knot_spacing)
        rows_out, grand_total_m = [], 0.0
        for idx_p, p in enumerate(result.pieces):
            if p.category != "Main": continue
            ext = p.effective_sew_outline or p.sew_outline
            xs, ys = [pt[0] for pt in ext], [pt[1] for pt in ext]
            span_w, fin_len = (max(xs) - min(xs)) * (2.0 if p.on_fold else 1.0), max(ys) - min(ys)
            num_cords = max(6, int(round(span_w / base_spacing_cm))) if auto_cords else max(4, manual_cords)
            if num_cords % 2 != 0: num_cords += 1
            if idx_p == 0: vp["pair_spacing_cm"], vp["working_cords"] = span_w / max(1, num_cords), num_cords
            cut_len_cm = 2.0 * (fin_len * takeup + fringe_cm)
            sec_total_m = (num_cords * cut_len_cm) / 100.0 * (2.0 if "Cup" in p.name or "Cut 2" in p.cut_qty else 1.0)
            grand_total_m += sec_total_m
            rows_out.append([p.name, f"{span_w:.1f}", f"{fin_len:.1f}", f"{num_cords} folded ({num_cords * 2} strands)", f"{cut_len_cm:.0f}", f"{sec_total_m:.1f}"])
        grand_total_m += tie_cords * 1.4
        result.craft_table_headers = ["Section", "Span Width (cm)", "Finished Len (cm)", "Working Cords (Lark's Head)", "Cut Len / Cord (cm)", "Total Cord (m)"]
        result.craft_table_rows = rows_out
        result.seam_map_text = (
            f"MACRAMÉ CORD & KNOT ENGINEERING — {result.style_title}\n"
            f"Cord Diameter: {cord_mm:.1f} mm | Knot: {vp.get('knot_type', '')} (Take-Up: {takeup:.1f}x)\n"
            f"Total Cord Required (+10% buffer): {grand_total_m * 1.1:.1f} m ({grand_total_m * 1.1 * 1.0936:.1f} yd)" + bom_txt
        )

    else:
        lines = [
            f"=== DRAPEXD / CLO3D LIVE SEAM MANIFEST — {result.style_title} ===",
            f"Total Pieces: {len(result.pieces)} | DXF Export Units: Millimeters (mm)",
            "",
            "PIECE ZONES, STRETCH & SEAM LENGTHS:",
        ]
        for p in result.pieces:
            craft_tag = f" [{p.craft_override}]" if p.craft_override else ""
            if p.seam_lengths:
                for k, v in p.seam_lengths.items():
                    lines.append(f"  • {p.name}{craft_tag} — {k}: {v:.2f} cm")
            elif p.notes:
                lines.append(f"  • {p.name}{craft_tag} — {p.cut_qty} ({p.notes})")
        deltas = compute_live_seam_deltas(result)
        if deltas:
            lines.append(""); lines.append("MATING SEAM CHECK:")
            for name, a, b in deltas:
                lines.append(f"  • {name}: {a:.2f} cm vs {b:.2f} cm (Δ {a - b:+.2f} cm)")
        result.seam_map_text = "\n".join(lines) + bom_txt


def generate_woven_knit(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    occ, fab = WOVEN_OCCASIONS[cfg["occasion"]], FABRIC_PROFILES[cfg["fabric"]]
    cat, style, sa_cm, closure, strap, coverage = cfg["category"], cfg["style"], cfg["sa_cm"], cfg["closure"], cfg["strap"], cfg["coverage"]
    princess_mode, skirt_mod = cfg.get("princess_mode", "Standard Darts (No Split)"), cfg.get("skirt_mod", "Standard Hem")
    pieces: List[PatternPiece] = []

    if cat in ("Swimwear & Bikinis", "Underwear & Intimates"):
        neg_pct = fab["neg_pct"] if fab["neg_pct"] < 0 else (-0.16 if cat == "Swimwear & Bikinis" else -0.10)
        swim_sa = min(sa_cm, 0.8)
        is_one_piece = any(k in style for k in ("One-Piece", "Monokini"))
        has_top = (not is_one_piece) and any(k in style for k in ("Bikini Set", "Tankini", "Bralette", "Bra", "Top"))
        has_bottom = (not is_one_piece) and any(k in style for k in ("Set", "Bottoms", "Briefs", "Cheeky", "Thong", "Boyshorts", "Hipster"))
        if is_one_piece:
            pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, strap, closure, True, False, swim_sa))
        else:
            if has_top:
                if "Tankini" in style or "Sporty Crop" in style:
                    len_off = -8.0 if "Crop" in style else 8.0
                    fb = SloperEngine.draft_bodice_front(m, m.full_bust * neg_pct, m.waist * neg_pct, "Scoop", True, 0.0, swim_sa, on_fold=True, length_offset=len_off)
                    bb = SloperEngine.draft_bodice_back(m, m.full_bust * neg_pct, m.waist * neg_pct, "Scoop", True, 0.0, swim_sa, on_fold=True, length_offset=len_off)
                    fb.name, bb.name = f"{style} Front", f"{style} Back"
                    pieces.extend([fb, bb])
                else:
                    pieces.append(SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            if has_bottom:
                pieces.extend(SloperEngine.draft_underwear_bottoms(m, style, coverage, closure, neg_ease_pct=neg_pct, sa_cm=swim_sa))
            pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, strap, closure, has_top, has_bottom, swim_sa))
        res = GenerationResult(discipline="Woven & Knit", style_title=f"{style} ({cat})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": strap, "fastening": closure, "closure": closure, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0, "tie_strands": 1})
        recompute_result_tables_and_manifest(res)
        return res

    neckline, sleeve, grain_angle = cfg["neckline"], cfg["sleeve"], cfg["grain_angle"]
    ease_b, ease_w, ease_h = occ["ease_b"] + fab["ease_mod"] + cfg["custom_ease"], occ["ease_w"] + fab["ease_mod"] + cfg["custom_ease"], occ["ease_h"] + fab["ease_mod"] + cfg["custom_ease"]
    if "Bias-Cut" in style or neckline == "Cowl (Bias Drape)": grain_angle = 45.0
    if "Bodycon" in style: ease_b, ease_w, ease_h = min(ease_b, -6.0), min(ease_w, -5.0), min(ease_h, -6.0)
    if "Corset" in style and princess_mode.startswith("Standard"): princess_mode = "Armhole Princess Seams (Corset / Gown)"

    sleeveless = sleeve == "Sleeveless"
    back_on_fold, front_on_fold = closure in ("Pullover / Pull-On (Elasticated)", "Invisible Side Zip"), closure != "Button Placket"
    has_bodice, has_skirt = cat in ("Dresses", "Tops"), cat in ("Dresses", "Skirts")
    sil_key = next((k for k in ("Pencil", "Straight", "A-Line", "Half-Circle", "Full-Circle", "Pleated", "Gathered / Dirndl", "Tiered", "Mermaid", "Wrap", "Ballgown", "Bodycon", "Sheath", "Fit-and-Flare") if k in style), "A-Line")

    if has_bodice:
        len_off, armscye_circ = (resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0), 42.0
        if "One-Shoulder" in style or "Wrap / Surplice" in style:
            fb = SloperEngine.draft_asymmetric_bodice_front(m, ease_b, ease_w, style, sa_cm, grain_angle, len_off)
            bb = SloperEngine.draft_bodice_back(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=back_on_fold, length_offset=len_off)
            pieces.extend([fb, bb]); armscye_circ = bb.seam_lengths.get("Back Armhole", 21.0) * 2.0
        elif not princess_mode.startswith("Standard"):
            pieces.extend(SloperEngine.convert_bodice_to_princess_seams(m, ease_b, ease_w, princess_mode, neckline, sa_cm, grain_angle, len_off))
        else:
            fb = SloperEngine.draft_bodice_front(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=front_on_fold, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, ease_b, ease_w, neckline, sleeveless, grain_angle, sa_cm, on_fold=back_on_fold, length_offset=len_off)
            pieces.extend([fb, bb]); armscye_circ = fb.seam_lengths.get("Front Armhole", 0.0) + bb.seam_lengths.get("Back Armhole", 0.0)
            if neckline not in ("Strapless / Bandeau", "Cowl (Bias Drape)"):
                pieces.extend([SloperEngine.make_neck_facing(fb, 4.5, sa_cm), SloperEngine.make_neck_facing(bb, 4.5, sa_cm)])
        if sleeveless and armscye_circ > 5.0:
            pieces.append(SloperEngine.make_rect_support_piece("Armhole Bias Binding", armscye_circ + 4.0, 3.8, "Cut 2 on True Bias", 0.0, grain_angle=45.0))
        if not sleeveless and armscye_circ > 5.0:
            pieces.extend(SloperEngine.draft_sleeve(m, armscye_circ, sleeve, max(2.0, ease_b * 0.5), sa_cm))
        if closure == "Button Placket":
            pieces.append(SloperEngine.make_rect_support_piece("Center Front Button Placket", 6.5, m.front_waist_len + len_off, "Cut 2 (+ Interfacing)", sa_cm))

    if has_skirt:
        s_len = resolve_length_cm(m, cfg["length"], is_top=False)
        pieces.append(SloperEngine.draft_skirt_panel(m, "Front", ease_w, ease_h, s_len, sil_key, grain_angle, sa_cm, on_fold=(sil_key != "Wrap"), skirt_mod=skirt_mod))
        pieces.append(SloperEngine.draft_skirt_panel(m, "Back", ease_w, ease_h, s_len, sil_key, grain_angle, sa_cm, on_fold=back_on_fold, skirt_mod=skirt_mod))
        if skirt_mod == "Godet Flare Inserts (4x)": pieces.append(SloperEngine.draft_godet_insert(s_len, sa_cm))
        pieces.append(SloperEngine.make_rect_support_piece("Waistband", m.waist + ease_w + (4.0 if "Pullover" not in closure else 0.0), 8.0, "Cut 1 (+ Interfacing)", sa_cm))
        if cfg["pockets"]: pieces.append(SloperEngine.make_rect_support_piece("In-Seam Pocket Bag", 16.0, 24.0, "Cut 4 (2 Pairs)", sa_cm))
    if occ["lined"]:
        pieces.append(SloperEngine.make_rect_support_piece("Lining Reference Note", 22.0, 10.0, "Cut Main Blocks in Lining", 0.0, notes="Shorten hem by 2.5 cm"))

    res = GenerationResult(discipline="Woven & Knit", style_title=f"{style} ({cfg['occasion']})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "category": cat, "strap": "", "fastening": closure, "closure": closure, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0, "tie_strands": 1})
    recompute_result_tables_and_manifest(res)
    return res


def generate_crochet(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    cat, style, sts_per_cm = cfg["category"], cfg["style"], cfg["sts_per_10"] / 10.0
    ease, strap, fastening, coverage, yarn_strands, tie_strands = cfg["ease_cm"], cfg["strap"], cfg["fastening"], cfg["coverage"], cfg["yarn_strands"], cfg["tie_strands"]
    pieces: List[PatternPiece] = []
    if cat in ("Swimwear & Bikinis", "Underwear & Intimates"):
        is_monokini = "Monokini" in style
        has_bottom = (("Set" in style or "Bikini" in style) and not is_monokini and "Bralette" not in style) or "Tie-Side Set" in style
        if is_monokini: pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=-0.06, sa_cm=0.0))
        else:
            cup = SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=-0.04, sa_cm=0.0)
            cup.name, cup.cut_qty = f"Crochet {style} Cup", f"Crochet 2 Cups ({yarn_strands}-strand)"; pieces.append(cup)
            if has_bottom:
                for b in SloperEngine.draft_underwear_bottoms(m, style, coverage, fastening, neg_ease_pct=-0.06, sa_cm=0.0):
                    b.name, b.cut_qty = f"Crochet {b.name}", f"Crochet 1 Panel ({yarn_strands}-strand)"; pieces.append(b)
        tie_len = 52.0 if "Halter" in strap or "Spaghetti" in strap else 44.0
        pieces.append(SloperEngine.make_rect_support_piece(f"Crochet Straps ({strap})", tie_len, 2.0, f"2 Straps ({tie_strands}-strand, Ch {int(tie_len * sts_per_cm)})", 0.0))
    else:
        if cat in ("Dresses", "Tops"):
            len_off = resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0
            fb = SloperEngine.draft_bodice_front(m, ease, ease + 2.0, "Scoop", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, ease, ease + 2.0, "Scoop", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            fb.name, fb.cut_qty, bb.name, bb.cut_qty = "Crochet Front Panel", f"Crochet 1 Panel ({yarn_strands}-strand)", "Crochet Back Panel", f"Crochet 1 Panel ({yarn_strands}-strand)"
            pieces.extend([fb, bb, SloperEngine.make_rect_support_piece("Crochet Shoulder / Halter Ties", 45.0, 2.5, f"2 Straps ({tie_strands}-strand, Ch {int(45 * sts_per_cm)})", 0.0)])
        if cat in ("Dresses", "Skirts"):
            s_len = resolve_length_cm(m, cfg["length"], is_top=False)
            fs = SloperEngine.draft_skirt_panel(m, "Front", ease + 2.0, ease + 4.0, s_len, "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            bs = SloperEngine.draft_skirt_panel(m, "Back", ease + 2.0, ease + 4.0, s_len, "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            fs.name, fs.cut_qty, bs.name, bs.cut_qty = "Crochet Front Skirt", f"Crochet 1 ({yarn_strands}-strand)", "Crochet Back Skirt", f"Crochet 1 ({yarn_strands}-strand)"
            pieces.extend([fs, bs, SloperEngine.make_rect_support_piece("Crochet Waistband & Drawstring", m.waist + 35.0, 3.0, f"{tie_strands}-Strand Cord", 0.0)])
    res = GenerationResult(discipline="Crochet", style_title=f"Crochet {style}", pieces=pieces, seam_map_text="", viz_params={"discipline": "Crochet", "category": cat, "stitch_pattern": cfg["stitch_pattern"], "sts_per_10": cfg["sts_per_10"], "rows_per_10": cfg["rows_per_10"], "hook_mm": cfg["hook_mm"], "yarn_strands": yarn_strands, "tie_strands": tie_strands, "strap": strap, "fastening": fastening, "apex_to_apex": m.apex_to_apex, "fringe_cm": 0.0})
    recompute_result_tables_and_manifest(res)
    return res


def generate_macrame(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    cat, style, strap, fastening, coverage = cfg["category"], cfg["style"], cfg["strap"], cfg["fastening"], cfg["coverage"]
    takeup = {"Alternating Square Knot Mesh (Open)": 3.8, "Dense Square Knot": 5.0, "Double Half Hitch (Clove Hitch)": 5.5, "Spiral / Half-Knot Sinnet": 4.5}.get(cfg["knot_type"], 4.2)
    pieces: List[PatternPiece] = []
    if cat == "Swimwear & Bikinis":
        if "Monokini" in style: pieces.extend(SloperEngine.draft_one_piece_swimsuit(m, style, coverage, neg_ease_pct=-0.04, sa_cm=0.0))
        else:
            if "Top" in style or "Set" in style:
                cup = SloperEngine.draft_bikini_cup(m, style, neg_ease_pct=-0.02, sa_cm=0.0); cup.name, cup.cut_qty = f"Macramé {style} Cup", "Knot 2 Cups"; pieces.append(cup)
            if "Bottoms" in style or "Set" in style:
                for b in SloperEngine.draft_underwear_bottoms(m, style, coverage, fastening, neg_ease_pct=-0.04, sa_cm=0.0):
                    b.name, b.cut_qty = f"Macramé {b.name}", "Knot Panel (+ Swim Lining)"; pieces.append(b)
        pieces.append(SloperEngine.make_rect_support_piece(f"Macramé Straps & Ties ({strap})", 110.0, 2.0, f"{cfg['tie_cords']} Cords/Tie ({fastening})", 0.0))
    else:
        if cat in ("Dresses", "Tops"):
            len_off = resolve_length_cm(m, cfg["length"], is_top=True) if cat == "Tops" else 0.0
            fb = SloperEngine.draft_bodice_front(m, 4.0, 6.0, "Halter", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            bb = SloperEngine.draft_bodice_back(m, 4.0, 6.0, "Halter", True, 0.0, sa_cm=0.0, on_fold=True, length_offset=len_off)
            fb.name, fb.cut_qty, bb.name, bb.cut_qty = "Macramé Front Zone", "Knot 1 Front", "Macramé Back Zone", "Knot 1 Back"
            pieces.extend([fb, bb])
        if cat in ("Dresses", "Skirts"):
            fs = SloperEngine.draft_skirt_panel(m, "Front", 4.0, 6.0, resolve_length_cm(m, cfg["length"], is_top=False), "A-Line", 0.0, sa_cm=0.0, on_fold=True)
            fs.name, fs.cut_qty = "Macramé Skirt Zone", "Knot in the Round / Wrap"; pieces.append(fs)
        pieces.append(SloperEngine.make_rect_support_piece("Anchor Holding Cord", m.waist + 50.0 if cat == "Skirts" else m.neck_base + 60.0, 2.0, f"{cfg['tie_cords']} Anchor/Tie Cords", 0.0))
    res = GenerationResult(discipline="Macramé", style_title=f"Macramé {style}", pieces=pieces, seam_map_text="", viz_params={"discipline": "Macramé", "category": cat, "cord_mm": cfg["cord_mm"], "knot_type": cfg["knot_type"], "takeup": takeup, "fringe_cm": cfg["fringe_cm"], "auto_cords": cfg["auto_cords"], "manual_cords": cfg["manual_cords"], "knot_spacing": cfg["knot_spacing"], "tie_strands": cfg["tie_cords"], "strap": strap, "fastening": fastening, "apex_to_apex": m.apex_to_apex})
    recompute_result_tables_and_manifest(res)
    return res


def generate_hybrid_garment(m: BodyMeasurements, cfg: dict) -> GenerationResult:
    base, z_top, z_bot, z_slv = cfg["base"], cfg["zone_top"], cfg["zone_bot"], cfg["zone_slv"]
    fab = FABRIC_PROFILES[cfg["fabric"]]

    def make_zone_viz(craft_name: str) -> Dict[str, Any]:
        if craft_name == "Crochet": return {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 14.0, "rows_per_10": 10.0, "hook_mm": 4.0, "yarn_strands": 1}
        if craft_name == "Macramé": return {"discipline": "Macramé", "cord_mm": 3.0, "pair_spacing_cm": 1.6, "knot_spacing": 1.1, "knot_type": "Alternating Square Knot Mesh (Open)", "fringe_cm": 10.0, "working_cords": 22}
        return {"discipline": "Woven & Knit", "weave": fab["weave"]}

    def tag_zone(piece: PatternPiece, craft_name: str):
        piece.craft_override, piece.viz_override = craft_name, make_zone_viz(craft_name)
        if craft_name in ("Crochet", "Macramé"):
            piece.sa_cm, piece.cut_outline, piece.cut_qty = 0.0, list(piece.sew_outline), f"{craft_name} Zone Panel"
        piece.name = f"{piece.name} [{craft_name}]"

    pieces: List[PatternPiece] = []
    if "Bikini" in base:
        cup = SloperEngine.draft_bikini_cup(m, "Triangle Bikini", -0.10, 0.7); tag_zone(cup, z_top); pieces.append(cup)
        for b in SloperEngine.draft_underwear_bottoms(m, "Triangle Bikini Set", "Moderate / Bikini", "String Tie-Back + Tie-Sides", -0.12, 0.7):
            tag_zone(b, z_bot); pieces.append(b)
        pieces.extend(SloperEngine.generate_fastening_and_strap_pieces(m, "Spaghetti String Ties (Halter)", "String Tie-Back + Tie-Sides", True, True, 0.7))
    else:
        sa_top = 0.0 if z_top != "Woven & Knit" else 1.5
        fb = SloperEngine.draft_bodice_front(m, 4.0, 3.0, cfg["neckline"], cfg["sleeve"] == "Sleeveless", 0.0, sa_top, on_fold=True)
        bb = SloperEngine.draft_bodice_back(m, 4.0, 3.0, cfg["neckline"], cfg["sleeve"] == "Sleeveless", 0.0, sa_top, on_fold=False)
        for p in (fb, bb): tag_zone(p, z_top)
        pieces.extend([fb, bb])
        if cfg["sleeve"] != "Sleeveless":
            for s in SloperEngine.draft_sleeve(m, fb.seam_lengths.get("Front Armhole", 21.0) + bb.seam_lengths.get("Back Armhole", 21.0), cfg["sleeve"], 3.0, 0.0 if z_slv != "Woven & Knit" else 1.5):
                tag_zone(s, z_slv); pieces.append(s)
        if "Dress" in base:
            sa_bot = 0.0 if z_bot != "Woven & Knit" else 1.5
            s_len = resolve_length_cm(m, cfg["length"], is_top=False)
            for side, fold in [("Front", True), ("Back", False)]:
                sk = SloperEngine.draft_skirt_panel(m, side, 3.0, 6.0, s_len, cfg["silhouette"], 0.0, sa_bot, on_fold=fold, skirt_mod=cfg["skirt_mod"])
                tag_zone(sk, z_bot); pieces.append(sk)
    res = GenerationResult(discipline="Hybrid Multi-Craft", style_title=f"Hybrid {base} (Top:{z_top} / Bot:{z_bot})", pieces=pieces, seam_map_text="", viz_params={"discipline": "Hybrid Multi-Craft", "weave": fab["weave"], "strap": "Spaghetti String Ties (Halter)", "fastening": "String Tie-Back + Tie-Sides", "apex_to_apex": m.apex_to_apex, "fringe_cm": 10.0, "tie_strands": 2})
    recompute_result_tables_and_manifest(res)
    return res


def generate_accessory_garment(m: BodyMeasurements, a: AccessoryMeasurements, cfg: dict) -> GenerationResult:
    cat, style, craft = cfg["category"], cfg["style"], cfg["craft"]
    fab = FABRIC_PROFILES[cfg["fabric"]]
    sa_cm = 0.0 if craft in ("Crochet", "Macramé") else cfg["sa_cm"]
    neg_e = fab["neg_pct"] if fab["neg_pct"] < 0 else -0.10

    if cat == "Hand & Armwear": pieces = AccessoriesEngine.draft_hand_armwear(m, a, style, neg_ease=neg_e, sa_cm=min(sa_cm, 0.7))
    elif cat == "Legwear & Hosiery": pieces = AccessoriesEngine.draft_legwear(m, a, style, neg_ease=neg_e, sa_cm=min(sa_cm, 0.7))
    elif cat == "Outerwear & Capes": pieces = AccessoriesEngine.draft_outerwear_cape(m, a, style, sa_cm=sa_cm)
    elif cat == "Corsetry & Waist": pieces = AccessoriesEngine.draft_corset_and_harness(m, a, style, sa_cm=min(sa_cm, 1.2))
    elif cat == "Headwear & Bridal": pieces = AccessoriesEngine.draft_headwear_neckwear(m, a, style, sa_cm=min(sa_cm, 1.0))
    else: pieces = AccessoriesEngine.draft_pants_jumpsuit(m, a, style, ease_hip=4.0, sa_cm=sa_cm)

    if craft == "Crochet": vp = {"discipline": "Crochet", "stitch_pattern": cfg["crochet_pattern"], "sts_per_10": 16.0, "rows_per_10": 12.0, "hook_mm": 3.5, "yarn_strands": 1, "tie_strands": 2}
    elif craft == "Macramé": vp = {"discipline": "Macramé", "cord_mm": 2.5, "knot_type": "Alternating Square Knot Mesh (Open)", "takeup": 3.8, "fringe_cm": 6.0, "auto_cords": True, "manual_cords": 16, "knot_spacing": 1.0, "tie_strands": 4}
    else: vp = {"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0.0, "tie_strands": 1}

    res = GenerationResult(discipline=craft, style_title=f"{style} ({cat} — {craft})", pieces=pieces, seam_map_text="", viz_params=vp)
    recompute_result_tables_and_manifest(res)
    return res


def generate_performance_garment(m: BodyMeasurements, a: AccessoryMeasurements, cfg: dict) -> GenerationResult:
    """Phase 5 Router for Pole, Dance, Aerial & Activewear."""
    cat, style = cfg["category"], cfg["style"]
    comp_pct = COMPRESSION_LEVELS[cfg["compression"]]
    fab = FABRIC_PROFILES[cfg["fabric"]]
    pieces = PerformanceEngine.draft_performance_garment(
        m, a, cat, style, comp_pct=comp_pct,
        mesh_yoke=cfg["mesh_yoke"], scrunch_back=cfg["scrunch_back"],
        pockets=cfg["pockets"], sa_cm=cfg["sa_cm"],
    )
    if pieces and not any(p.role for p in pieces):
        pieces[0].category, pieces[0].role = "Main", "accessory_main"

    res = GenerationResult(
        discipline="Performance & Activewear",
        style_title=f"{style} ({cat} | {cfg['compression']})",
        pieces=pieces, seam_map_text="",
        viz_params={"discipline": "Woven & Knit", "weave": fab["weave"], "fringe_cm": 0.0, "tie_strands": 1},
    )
    recompute_result_tables_and_manifest(res)
    return res
