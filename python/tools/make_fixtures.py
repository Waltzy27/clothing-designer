"""Generate golden fixtures for the TypeScript parity tests.

Run from the repo root:  python python/tools/make_fixtures.py
Writes web/fixtures/geometry.json (git-ignored).
"""
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from clothing_designer import catalogs as C  # noqa: E402
from clothing_designer import generators as G  # noqa: E402
from clothing_designer import geometry as GEO  # noqa: E402
from clothing_designer.models import AccessoryMeasurements, BodyMeasurements, HardwareAnchor  # noqa: E402

OUT = ROOT.parent / "web" / "fixtures"


def sweep():
    m, a = BodyMeasurements(), AccessoryMeasurements()
    results = []
    variants = [
        ("Scoop", "Short", "Standard Darts (No Split)", "Standard Hem", "Invisible Side Zip", 0.0),
        ("V-Neck", "Sleeveless", "Armhole Princess Seams (Corset / Gown)", "High-Low Hem", "Button Placket", 45.0),
        ("Strapless / Bandeau", "Puff", "Shoulder Princess Seams (Tailored)", "Asymmetrical Side Slit", "Pullover / Pull-On (Elasticated)", 90.0),
    ]
    fabrics = list(C.FABRIC_PROFILES)
    for cat, styles in C.WOVEN_STYLES.items():
        for st in styles:
            for vi, (neck, slv, pm, sm, cl, grain) in enumerate(variants):
                cfg = dict(occasion="Casual / Everyday", fabric=fabrics[vi], category=cat, style=st, neckline=neck,
                           sleeve=slv, length="Midi", closure=cl, strap=C.STRAP_OPTIONS[vi],
                           coverage=C.BOTTOM_COVERAGES[vi], grain_angle=grain, sa_cm=1.5, custom_ease=0.0,
                           pockets=bool(vi % 2), princess_mode=pm, skirt_mod=sm)
                results.append(("woven", cat, st, G.generate_woven_knit(m, cfg)))
    for cat, styles in C.ACCESSORY_STYLES.items():
        for st in styles:
            cfg = dict(category=cat, style=st, craft="Woven / Knit", fabric=fabrics[3],
                       crochet_pattern=C.CROCHET_STITCH_PATTERNS[0], sa_cm=1.5)
            results.append(("accessory", cat, st, G.generate_accessory_garment(m, a, cfg)))
    for cat, styles in C.PERFORMANCE_STYLES.items():
        for st in styles:
            cfg = dict(category=cat, style=st, compression=list(C.COMPRESSION_LEVELS)[1], fabric=fabrics[0],
                       sa_cm=0.8, mesh_yoke=True, scrunch_back=True, pockets=False)
            results.append(("performance", cat, st, G.generate_performance_garment(m, a, cfg)))
    return results


def main():
    results = sweep()
    fx = {}
    fx["bezier"] = [
        dict(p0=p0, p1=p1, p2=p2, p3=p3, n=n, out=GEO.cubic_bezier(p0, p1, p2, p3, n))
        for p0, p1, p2, p3, n in [((0, 0), (1, 2), (3, 2), (4, 0), 10), ((2.5, -1), (0.3, 4), (7, 1.1), (9, 9), 18)]
    ]
    gl = [([(0, 0), (10, 0), (10, 30), (0, 30)], 0.0), ([(1, 2), (4, 9), (20, 50)], 45.0),
          ([(0, 0), (100, 0), (100, 100), (0, 100)], 90.0)]
    fx["grainline"] = [dict(pts=p, angle=a, out=GEO.make_grainline(p, a)) for p, a in gl]
    ring = [(0, 0), (0, 0), (1, 0), (1, 1.00001), (1, 1), (0, 1), (0, 0)]
    fx["dedupe"] = [dict(pts=ring, out=GEO._dedupe_closed_ring(ring))]

    seen, pieces = set(), []
    for _, _, _, r in results:
        for p in r.pieces:
            key = (p.name, len(p.sew_outline))
            if key in seen or len(p.sew_outline) < 6:
                continue
            seen.add(key)
            pieces.append(p)
    random.Random(1).shuffle(pieces)
    fx["deform"] = []
    for p in pieces:
        ci = GEO.extract_control_indices(p.sew_outline)
        if len(ci) < 2:
            continue
        poss = sorted({0, len(ci) // 2, len(ci) - 1})
        fx["deform"].append(dict(
            name=p.name, sewOutline=p.sew_outline, onFold=p.on_fold, controlIndices=ci,
            deforms=[dict(ctrlPos=cp, out=GEO.deform_piece_smooth(p.sew_outline, ci, cp, 1.3, -0.7, p.on_fold)) for cp in poss]))
        if len(fx["deform"]) >= 24:
            break

    fx["hardware"] = []
    for t in GEO.HARDWARE_TYPES:
        for cx, cy, w, h, ang, cnt in [(0, 0, 12, 3, 0, 6), (5.5, -2, 8, 5, 33, 4), (1, 2, 20, 9, -90, 9)]:
            hw = HardwareAnchor(hw_type=t, cx_cm=cx, cy_cm=cy, width_cm=w, height_cm=h, angle_deg=ang, count=cnt)
            lines, drills = GEO.generate_hardware_geometry(hw)
            fx["hardware"].append(dict(
                hw=dict(hwType=t, cxCm=cx, cyCm=cy, widthCm=w, heightCm=h, angleDeg=ang, count=cnt,
                        attachmentMode=hw.attachment_mode), lines=lines, drills=drills))

    fx["seamDeltas"] = []
    for kind, cat, st, r in results:
        d = GEO.compute_live_seam_deltas(r)
        if d:
            fx["seamDeltas"].append(dict(
                case=f"{kind}|{cat}|{st}",
                pieces=[dict(role=p.role, seamLengths=p.seam_lengths) for p in r.pieces if p.role],
                out=[list(x) for x in d]))
    fx["seamDeltas"] = fx["seamDeltas"][:60]

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "geometry.json").write_text(json.dumps(fx, separators=(",", ":")), encoding="utf-8")
    print({k: len(v) for k, v in fx.items()})


def build_cases():
    """Every generator call the parity test replays: (key, kind, cfg)."""
    cases = []
    fabrics = list(C.FABRIC_PROFILES)
    variants = [
        ("Scoop", "Short", "Standard Darts (No Split)", "Standard Hem", "Invisible Side Zip", 0.0),
        ("V-Neck", "Sleeveless", "Armhole Princess Seams (Corset / Gown)", "High-Low Hem", "Button Placket", 45.0),
        ("Strapless / Bandeau", "Puff", "Shoulder Princess Seams (Tailored)", "Asymmetrical Side Slit", "Pullover / Pull-On (Elasticated)", 90.0),
        ("Cowl (Bias Drape)", "Bishop (With Cuff)", "Standard Darts (No Split)", "Godet Flare Inserts (4x)", "Center-Back Zip", 0.0),
    ]
    for cat, styles in C.WOVEN_STYLES.items():
        for st in styles:
            for vi, (neck, slv, pm, sm, cl, grain) in enumerate(variants):
                cfg = dict(occasion="Evening / Black Tie Gala" if vi % 2 else "Casual / Everyday",
                           fabric=fabrics[vi * 2 % 10], category=cat, style=st, neckline=neck, sleeve=slv, length="Midi",
                           closure=cl, strap=C.STRAP_OPTIONS[vi], coverage=C.BOTTOM_COVERAGES[vi], grain_angle=grain,
                           sa_cm=1.5, custom_ease=0.0, pockets=bool(vi % 2), princess_mode=pm, skirt_mod=sm)
                cases.append((f"w|{cat}|{st}|{vi}", "woven", cfg))
    for cat, styles in C.CROCHET_STYLES.items():
        for st in styles:
            for vi, pat in enumerate(C.CROCHET_STITCH_PATTERNS):
                cfg = dict(category=cat, style=st, length="Mini", strap=C.STRAP_OPTIONS[vi],
                           fastening=C.SWIM_INTIMATE_FASTENINGS[vi], coverage=C.BOTTOM_COVERAGES[vi],
                           stitch_pattern=pat, sts_per_10=14.0 + vi, rows_per_10=10.0, hook_mm=4.0,
                           yarn_strands=1 + vi % 2, tie_strands=2, ease_cm=6.0)
                cases.append((f"c|{cat}|{st}|{vi}", "crochet", cfg))
    knots = ["Alternating Square Knot (Mesh / Open)", "Dense Square Knot", "Double Half Hitch / Clove Hitch",
             "Spiral Half-Knot Sinnet"]
    for cat, styles in C.MACRAME_STYLES.items():
        for st in styles:
            for vi, kn in enumerate(knots):
                cfg = dict(category=cat, style=st, length="Mini", strap=C.STRAP_OPTIONS[vi],
                           fastening=C.SWIM_INTIMATE_FASTENINGS[vi], coverage=C.BOTTOM_COVERAGES[vi], cord_mm=3.0,
                           knot_type=kn, auto_cords=bool(vi % 2), manual_cords=24, knot_spacing=1.1, tie_cords=4,
                           fringe_cm=10.0)
                cases.append((f"m|{cat}|{st}|{vi}", "macrame", cfg))
    zones = ["Woven / Knit", "Crochet", "Macramé"]
    for base in C.HYBRID_GARMENT_BASES:
        for vi in range(3):
            cfg = dict(base=base, zone_top=zones[vi], zone_bot=zones[(vi + 1) % 3], zone_slv=zones[(vi + 2) % 3],
                       fabric=fabrics[vi], crochet_pattern=C.CROCHET_STITCH_PATTERNS[vi], neckline="Scoop",
                       sleeve="Short", length="Knee", silhouette="A-Line", skirt_mod="Standard Hem")
            cases.append((f"h|{base}|{vi}", "hybrid", cfg))
    for cat, styles in C.ACCESSORY_STYLES.items():
        for st in styles:
            for craft in zones:
                cfg = dict(category=cat, style=st, craft=craft, fabric=fabrics[3],
                           crochet_pattern=C.CROCHET_STITCH_PATTERNS[0], sa_cm=1.5)
                cases.append((f"a|{cat}|{st}|{craft}", "accessory", cfg))
    for cat, styles in C.PERFORMANCE_STYLES.items():
        for st in styles:
            for ci, comp in enumerate(C.COMPRESSION_LEVELS):
                cfg = dict(category=cat, style=st, compression=comp, fabric=fabrics[0], sa_cm=0.8,
                           mesh_yoke=bool(ci % 2), scrunch_back=bool(ci % 2), pockets=bool(ci // 2))
                cases.append((f"p|{cat}|{st}|{ci}", "performance", cfg))
    return cases


def write_generator_fixtures():
    import dataclasses
    m, a = BodyMeasurements(), AccessoryMeasurements()
    run = {
        "woven": lambda cfg: G.generate_woven_knit(m, cfg),
        "crochet": lambda cfg: G.generate_crochet(m, cfg),
        "macrame": lambda cfg: G.generate_macrame(m, cfg),
        "hybrid": lambda cfg: G.generate_hybrid_garment(m, cfg),
        "accessory": lambda cfg: G.generate_accessory_garment(m, a, cfg),
        "performance": lambda cfg: G.generate_performance_garment(m, a, cfg),
    }
    out = [dict(key=k, kind=kind, cfg=cfg, result=dataclasses.asdict(run[kind](cfg))) for k, kind, cfg in build_cases()]
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "generators.json").write_text(json.dumps(dict(cases=out), separators=(",", ":")), encoding="utf-8")
    print("generator cases:", len(out))


if __name__ == "__main__":
    main()
    write_generator_fixtures()
