"""project (split from the single-file script)."""
from typing import Any, Dict
from dataclasses import asdict

import json

from .generators import recompute_result_tables_and_manifest
from .geometry import recompute_piece_geometry
from .models import AccessoryMeasurements, BodyMeasurements, CatenaryDrape, CutoutFeature, GenerationResult, HardwareAnchor, PatternPiece


def serialize_piece(p: PatternPiece) -> Dict[str, Any]:
    return {
        "name": p.name, "category": p.category, "cut_qty": p.cut_qty, "on_fold": p.on_fold,
        "sew_outline": [[x, y] for x, y in p.sew_outline],
        "original_sew_outline": [[x, y] for x, y in p.original_sew_outline],
        "darts": [[[x, y] for x, y in d] for d in p.darts],
        "internal_lines": [[[x, y] for x, y in il] for il in p.internal_lines],
        "notches": [list(n) for n in p.notches],
        "drill_holes": [[x, y] for x, y in p.drill_holes],
        "notes": p.notes, "seam_lengths": p.seam_lengths,
        "seam_index_ranges": {k: list(v) for k, v in p.seam_index_ranges.items()},
        "role": p.role, "sa_cm": p.sa_cm, "grain_angle": p.grain_angle,
        "is_full_width": p.is_full_width, "craft_override": p.craft_override, "viz_override": p.viz_override,
        "color_override": p.color_override, "weave_override": p.weave_override,
        "cutouts": [asdict(c) for c in p.cutouts],
        "hardware": [asdict(h) for h in p.hardware],
        "catenaries": [asdict(ct) for ct in p.catenaries],
        "pleat_lines": [[list(p0), list(p1), mv] for p0, p1, mv in p.pleat_lines],
    }


def deserialize_piece(d: Dict[str, Any]) -> PatternPiece:
    p = PatternPiece(
        name=d["name"], category=d["category"], cut_qty=d["cut_qty"], on_fold=d["on_fold"],
        sew_outline=[(float(pt[0]), float(pt[1])) for pt in d["sew_outline"]],
        original_sew_outline=[(float(pt[0]), float(pt[1])) for pt in d.get("original_sew_outline", d["sew_outline"])],
        darts=[[(float(pt[0]), float(pt[1])) for pt in dt] for dt in d.get("darts", [])],
        internal_lines=[[(float(pt[0]), float(pt[1])) for pt in il] for il in d.get("internal_lines", [])],
        notches=[(float(n[0]), float(n[1]), float(n[2]), float(n[3])) for n in d.get("notches", [])],
        drill_holes=[(float(pt[0]), float(pt[1])) for pt in d.get("drill_holes", [])],
        notes=d.get("notes", ""), seam_lengths=d.get("seam_lengths", {}),
        seam_index_ranges={k: (int(v[0]), int(v[1])) for k, v in d.get("seam_index_ranges", {}).items()},
        role=d.get("role", ""), sa_cm=float(d.get("sa_cm", 1.5)), grain_angle=float(d.get("grain_angle", 0.0)),
        is_full_width=bool(d.get("is_full_width", False)), craft_override=d.get("craft_override"),
        viz_override=d.get("viz_override"),
        color_override=d.get("color_override"), weave_override=d.get("weave_override"),
        cutouts=[CutoutFeature(**c) for c in d.get("cutouts", [])],
        hardware=[HardwareAnchor(**h) for h in d.get("hardware", [])],
        catenaries=[CatenaryDrape(**ct) for ct in d.get("catenaries", [])],
        pleat_lines=[((float(pl[0][0]), float(pl[0][1])), (float(pl[1][0]), float(pl[1][1])), str(pl[2])) for pl in d.get("pleat_lines", [])],
    )
    recompute_piece_geometry(p)
    return p


def save_project_json(filepath: str, body: BodyMeasurements, acc: AccessoryMeasurements, ui_state: Dict[str, Any], result: GenerationResult):
    payload = {
        "schema_version": 3,
        "body_measurements_cm": asdict(body),
        "accessory_measurements_cm": asdict(acc),
        "ui_state": ui_state,
        "result": {
            "discipline": result.discipline,
            "style_title": result.style_title,
            "viz_params": result.viz_params,
            "pieces": [serialize_piece(p) for p in result.pieces],
        },
    }
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)


def load_project_json(filepath: str) -> Dict[str, Any]:
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    res_d = data["result"]
    pieces = [deserialize_piece(pd) for pd in res_d["pieces"]]
    res = GenerationResult(
        discipline=res_d["discipline"],
        style_title=res_d["style_title"],
        pieces=pieces,
        seam_map_text="",
        viz_params=res_d.get("viz_params", {}),
    )
    recompute_result_tables_and_manifest(res)
    data["deserialized_result"] = res
    return data
