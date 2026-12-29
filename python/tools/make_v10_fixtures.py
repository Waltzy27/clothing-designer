"""Generate fixtures for the v10 additions (DrapeXD tools, project files, new DXF options).

Run from the repo root after make_fixtures.py:  python python/tools/make_v10_fixtures.py
Writes web/fixtures/v10.json (git-ignored).
"""
import copy
import dataclasses
import json
import os
import random
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_fixtures import OUT, sweep  # noqa: E402
from make_export_fixtures import _install_export_fakes  # noqa: E402


def piece_dict(p):
    return dataclasses.asdict(p)


def main():
    FakeCanvas, FakeDoc = _install_export_fakes()
    from clothing_designer import catalogs as C
    from clothing_designer import drapexd as D
    from clothing_designer import export as EX
    from clothing_designer import geometry as GEO
    from clothing_designer import project as PR
    from clothing_designer.generators import recompute_result_tables_and_manifest
    from clothing_designer.models import AccessoryMeasurements, BodyMeasurements, CatenaryDrape

    rng = random.Random(10)
    picks = {}
    for kind, cat, st, r in sweep():
        key = (kind, cat)
        if key not in picks and r.pieces:
            picks[key] = (f"{kind}|{cat}|{st}", r)
    cases = []
    tmp = tempfile.mkdtemp()
    for name, r in list(picks.values())[:14]:
        entry = dict(name=name, result=dataclasses.asdict(r))
        entry["cheat_sheet"] = D.drapexd_physics_cheat_sheet(r)
        entry["nesting"] = {k: D.calculate_bolt_nesting(r, w) for k, w in C.BOLT_WIDTHS_CM.items()}
        entry["layout_anatomical"] = [[p.name, ox, oy] for p, ox, oy in EX.layout_pieces_drapexd_anatomical(r.pieces, gap_cm=8.0)]
        pieces = []
        for p in r.pieces[:6]:
            pe = dict(index=r.pieces.index(p))
            pe["corners"] = [list(c) for c in D.extract_corner_points(p.effective_sew_outline or p.sew_outline)]
            pe["auto_notches"] = [list(n) for n in D.auto_matched_arc_notches(p)]
            pe["rotate"] = {}
            for t in C.DART_ROTATION_TARGETS:
                q = copy.deepcopy(p)
                D.rotate_bodice_dart(q, t)
                pe["rotate"][t] = dict(darts=q.darts, drill_holes=q.drill_holes, notes=q.notes, internal_lines=q.internal_lines)
            pe["trim"] = {}
            for m in C.TRIM_MODIFIERS:
                if "Flounce" in m or "Ruffle" in m:
                    out = D.generate_flounce_or_ruffle_for_piece(copy.deepcopy(p), m)
                    pe["trim"][m] = None if out is None else dataclasses.asdict(out)
                else:
                    q = copy.deepcopy(p)
                    D.apply_pleats_or_scallops_to_piece(q, m)
                    pe["trim"][m] = dict(sew_outline=q.sew_outline, pleat_lines=q.pleat_lines, notes=q.notes)
            pe["unfold"] = {}
            for v_cut in (False, True):
                q = D.unfold_piece_for_3d(p, v_cut_darts=v_cut)
                pe["unfold"]["vcut" if v_cut else "plain"] = dataclasses.asdict(q)
            if p.darts:
                ext = list(p.effective_sew_outline or p.sew_outline)
                pe["notched"] = [list(x) for x in D.notch_darts_into_perimeter(ext, p.darts)]
            pieces.append(pe)
        entry["pieces"] = pieces

        entry["dxf"] = {}
        combos = dict(
            anatomical=dict(net_for_drapexd=True, anatomical_layout=True),
            shell=dict(net_for_drapexd=False, shell_only=True),
            unfold=dict(net_for_drapexd=True, unfold_for_3d=True),
            unfold_vcut=dict(net_for_drapexd=True, unfold_for_3d=True, v_cut_darts=True),
            plain_net=dict(net_for_drapexd=True),
        )
        for label, kw in combos.items():
            FakeDoc.instances.clear()
            EX.export_dxf_aama(r, os.path.join(tmp, "x.dxf"), **kw)
            d = FakeDoc.instances[0]
            entry["dxf"][label] = dict(
                kwargs=kw, layers=d.layer_list,
                blocks=[dict(name=b.name, entities=b.entities) for b in d.blocks_list],
                inserts=[[n, a] for n, a in d.inserts])
        FakeCanvas.instances.clear()
        EX.export_pdf_a0(r, os.path.join(tmp, "a0.pdf"))
        entry["pdf_a0"] = FakeCanvas.instances[0].ops
        obj_path = os.path.join(tmp, "m.obj")
        EX.export_companion_obj_wrapped(r, BodyMeasurements(), obj_path)
        entry["obj"] = Path(obj_path).read_text(encoding="utf-8")
        shells = [D.unfold_piece_for_3d(p, v_cut_darts=True) for p in r.pieces if p.category == "Main"] or [D.unfold_piece_for_3d(p, v_cut_darts=True) for p in r.pieces]
        entry["obj_shells"] = [dataclasses.asdict(q) for q in shells]
        cases.append(entry)

    # A project with a catenary, pleats and a cutout, saved and reloaded by the Python code.
    _, base = list(picks.values())[0]
    proj = copy.deepcopy(base)
    p0 = proj.pieces[0]
    p0.catenaries.append(CatenaryDrape(2.0, 6.0, 12.0, 6.5, 5.0, "Pearl Swag"))
    D.apply_pleats_or_scallops_to_piece(proj.pieces[-1], "Expand Into Knife Pleats (2.2x)")
    GEO.recompute_piece_geometry(p0)
    recompute_result_tables_and_manifest(proj)
    path = os.path.join(tmp, "p.json")
    PR.save_project_json(path, BodyMeasurements(), AccessoryMeasurements(), {"tab": 2}, proj)
    text = Path(path).read_text(encoding="utf-8")
    loaded = PR.load_project_json(path)
    project = dict(text=text, manifest=loaded["deserialized_result"].seam_map_text, piece_names=[p.name for p in loaded["deserialized_result"].pieces],
                   catenary_bom=GEO.format_hardware_and_cutout_bom(proj))

    cat = []
    for _ in range(40):
        p1 = (rng.uniform(-10, 10), rng.uniform(0, 20)); p2 = (p1[0] + rng.uniform(-30, 30), p1[1] + rng.uniform(-5, 5))
        sag = rng.uniform(0.1, 14.0); n = rng.choice([8, 24, 40])
        pts, ln = GEO.solve_catenary_curve(p1, p2, sag, n)
        cat.append(dict(p1=p1, p2=p2, sag=sag, n=n, pts=pts, length=ln))

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "v10.json").write_text(json.dumps(dict(cases=cases, project=project, catenary=cat, constants=dict(
        dart=C.DART_ROTATION_TARGETS, trim=C.TRIM_MODIFIERS, mats=C.CATENARY_MATERIALS, weave=C.PIECE_WEAVE_OVERRIDES, bolts=C.BOLT_WIDTHS_CM,
        badge=C.SEAM_BADGE_MAP)), separators=(",", ":")), encoding="utf-8")
    print("v10 cases:", len(cases))


if __name__ == "__main__":
    main()
