#!/usr/bin/env python3
"""Split the single-file Clothes Designer script (v8 or v10) into the clothing_designer package.

Usage:  python split_v8.py Clothes_Designer_v10.py python/clothing_designer
Needs only the Python standard library. Re-runnable; overwrites the target modules.
"""
import ast
import builtins
import sys
from pathlib import Path

MODULE_OF = {}


def _assign(module, names):
    for n in names.split():
        MODULE_OF[n] = module


_assign("models", "Point2D CutoutFeature HardwareAnchor CatenaryDrape BodyMeasurements AccessoryMeasurements PatternPiece GenerationResult")
_assign("geometry", "CUTOUT_SHAPES HARDWARE_TYPES ATTACHMENT_MODES PRINCESS_MODES ADVANCED_SLEEVES SKIRT_MODIFIERS "
        "cubic_bezier polyline_length offset_polygon generate_cutout_polygon generate_hardware_geometry "
        "build_piece_shapely_polygon mirror_piece_to_shapely make_grainline _dedupe_closed_ring "
        "extract_control_indices deform_piece_smooth recompute_piece_geometry compute_live_seam_deltas "
        "format_hardware_and_cutout_bom solve_catenary_curve")
_assign("drapexd", "notch_darts_into_perimeter auto_matched_arc_notches unfold_piece_for_3d rotate_bodice_dart "
        "generate_flounce_or_ruffle_for_piece apply_pleats_or_scallops_to_piece calculate_bolt_nesting "
        "drapexd_physics_cheat_sheet extract_corner_points")
_assign("project", "serialize_piece deserialize_piece save_project_json load_project_json")
_assign("sloper", "SloperEngine")
_assign("accessories", "AccessoriesEngine")
_assign("performance", "PerformanceEngine")
_assign("catalogs", "WOVEN_OCCASIONS FABRIC_PROFILES WOVEN_STYLES CROCHET_STYLES MACRAME_STYLES HYBRID_GARMENT_BASES "
        "ACCESSORY_STYLES PERFORMANCE_STYLES COMPRESSION_LEVELS STRAP_OPTIONS SWIM_INTIMATE_FASTENINGS "
        "GARMENT_CLOSURES BOTTOM_COVERAGES CROCHET_STITCH_PATTERNS DART_ROTATION_TARGETS TRIM_MODIFIERS "
        "CATENARY_MATERIALS PIECE_WEAVE_OVERRIDES BOLT_WIDTHS_CM SEAM_BADGE_MAP")
_assign("generators", "resolve_length_cm recompute_result_tables_and_manifest generate_woven_knit generate_crochet "
        "generate_macrame generate_hybrid_garment generate_accessory_garment generate_performance_garment")
_assign("export", "layout_pieces layout_pieces_drapexd_anatomical export_dxf_aama export_companion_obj_wrapped _draw_piece_on_pdf export_pdf_a0 export_pdf_tiled")
_assign("gui/render", "FIBER_COLORS WEAVE_OVERRIDE_MAP build_density_tile_brush")
_assign("gui/canvas", "SelectablePiecePolygon EditableNodeHandle DraggableFeatureHandle PatternCanvasView AssembledVisualizerView")
_assign("gui/window", "SIZE_PRESETS_CM GarmentCADWindow")

STDLIB_FIRST = ["sys", "os", "math", "copy", "subprocess"]


def top_name(node):
    if isinstance(node, ast.ClassDef) or isinstance(node, ast.FunctionDef):
        return node.name
    if isinstance(node, ast.Assign):
        for t in node.targets:
            if isinstance(t, ast.Name):
                return t.id
    if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
        return node.target.id
    return None


def used_names(nodes):
    used = set()
    for n in nodes:
        for sub in ast.walk(n):
            if isinstance(sub, ast.Name):
                used.add(sub.id)
    return used


def main(src_path, out_dir):
    src = Path(src_path).read_text(encoding="utf-8")
    lines = src.splitlines()
    tree = ast.parse(src)

    ext_import = {}
    for n in tree.body:
        if isinstance(n, ast.Import):
            for a in n.names:
                ext_import[(a.asname or a.name).split(".")[0]] = ("import", a.name, a.asname)
        elif isinstance(n, ast.ImportFrom) and n.module != "__future__":
            for a in n.names:
                ext_import[a.asname or a.name] = ("from", n.module, a.name, a.asname)

    groups, main_block = {}, None
    for n in tree.body:
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            continue
        name = top_name(n)
        if name in ("REQUIRED_PACKAGES", "ensure_dependencies"):
            continue
        if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call) and getattr(n.value.func, "id", "") == "ensure_dependencies":
            continue
        if isinstance(n, ast.If):
            main_block = n
            continue
        if name is None:
            raise SystemExit(f"Unmapped top-level statement at line {n.lineno}")
        if name not in MODULE_OF:
            raise SystemExit(f"No module assigned for '{name}' (line {n.lineno}). Add it to MODULE_OF.")
        groups.setdefault(MODULE_OF[name], []).append(n)

    defined_in = {}
    for mod, nodes in groups.items():
        for n in nodes:
            defined_in[top_name(n)] = mod

    builtin_names = set(dir(builtins))
    out = Path(out_dir)
    report = []

    def seg(n):
        start = min([n.lineno] + [d.lineno for d in getattr(n, "decorator_list", [])])
        return "\n".join(lines[start - 1:n.end_lineno])

    def rel_import(from_mod, to_mod):
        depth = from_mod.count("/")
        dots = "." * (depth + 1)
        return dots + to_mod.replace("/", ".")

    def emit(mod, nodes, extra_body=None, extra_names=()):
        used = used_names(nodes) | set(extra_names)
        own = {top_name(n) for n in nodes}
        std_lines, ext_lines, pkg_lines = [], [], []
        pkg_by_mod = {}
        for name in sorted(used):
            if name in own or name in builtin_names:
                continue
            if name in defined_in:
                pkg_by_mod.setdefault(defined_in[name], []).append(name)
            elif name in ext_import:
                info = ext_import[name]
                if info[0] == "import":
                    stmt = f"import {info[1]}" + (f" as {info[2]}" if info[2] else "")
                else:
                    stmt = f"from {info[1]} import {info[2]}" + (f" as {info[3]}" if info[3] else "")
                (std_lines if info[1].split(".")[0] in ("sys", "os", "math", "copy", "subprocess", "dataclasses", "typing") else ext_lines).append(stmt)
        merged = {}
        for stmt in ext_lines:
            if stmt.startswith("from "):
                m, rest = stmt[5:].split(" import ")
                merged.setdefault(m, []).append(rest)
            else:
                merged.setdefault(None, []).append(stmt)
        ext_final = [s for s in merged.get(None, [])]
        for m, items in merged.items():
            if m is not None:
                ext_final.append(f"from {m} import {', '.join(sorted(set(items)))}")
        merged_std = {}
        for stmt in std_lines:
            if stmt.startswith("from "):
                m, rest = stmt[5:].split(" import ")
                merged_std.setdefault(m, []).append(rest)
            else:
                merged_std.setdefault(None, []).append(stmt)
        std_final = sorted(set(merged_std.get(None, [])))
        for m, items in merged_std.items():
            if m is not None:
                std_final.append(f"from {m} import {', '.join(sorted(set(items)))}")
        for m, names in sorted(pkg_by_mod.items()):
            pkg_lines.append(f"from {rel_import(mod, m)} import {', '.join(sorted(names))}")
        header = "\n".join(std_final) + ("\n\n" if std_final else "") + "\n".join(sorted(ext_final)) + ("\n\n" if ext_final else "") + "\n".join(pkg_lines)
        body = "\n\n\n".join(seg(n) for n in nodes)
        if extra_body:
            body += "\n\n\n" + extra_body
        path = out / (mod + ".py")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'"""{mod.replace("/", ".")} (split from the single-file script)."""\n' + header.rstrip() + "\n\n\n" + body + "\n", encoding="utf-8")
        report.append((mod, len(nodes), path.read_text(encoding="utf-8").count("\n")))

    for mod, nodes in groups.items():
        emit(mod, nodes)

    (out / "__init__.py").write_text('"""Clothing Designer: parametric pattern drafting."""\n', encoding="utf-8")
    (out / "gui").mkdir(exist_ok=True)
    (out / "gui" / "__init__.py").write_text("", encoding="utf-8")

    main_src = "\n".join("    " + l if l.strip() else l for l in
                         lines[main_block.body[0].lineno - 1:main_block.end_lineno])
    names_main = used_names([main_block]) - {"__name__"}
    imports = ["import sys", "from PyQt6.QtWidgets import QApplication", "from .gui.window import GarmentCADWindow"]
    (out / "__main__.py").write_text(
        '"""Run with: python -m clothing_designer"""\n' + "\n".join(imports) +
        "\n\n\ndef main():\n" + main_src + "\n\n\nif __name__ == \"__main__\":\n    main()\n", encoding="utf-8")

    for r in sorted(report):
        print(f"{r[0]:<16} {r[1]:>3} top-level items  {r[2]:>5} lines")
    print("Done. Run:  python -m clothing_designer   (from the python/ folder)")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
