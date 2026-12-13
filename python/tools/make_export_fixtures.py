"""Generate export fixtures (DXF model and PDF drawing operations) for the TypeScript exporter tests.

Run from the repo root after make_fixtures.py:  python python/tools/make_export_fixtures.py
Writes web/fixtures/exports.json (git-ignored).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_fixtures import OUT, sweep  # noqa: E402

# ---------------------------------------------------------------------------------------------------------------
# Export fixtures: run the real Python exporters against recording stand-ins for ezdxf and reportlab, so the
# TypeScript exporters can be compared call-for-call without either library installed.
# ---------------------------------------------------------------------------------------------------------------
def _install_export_fakes():
    import types

    class Rec:
        def __init__(self):
            self.ops = []

    class FakePath:
        def __init__(self):
            self.cmds = []

        def moveTo(self, x, y): self.cmds.append(["M", x, y])
        def lineTo(self, x, y): self.cmds.append(["L", x, y])
        def close(self): self.cmds.append(["Z"])
        def rect(self, x, y, w, h): self.cmds.append(["R", x, y, w, h])

    class FakeCanvas:
        instances = []

        def __init__(self, filepath, pagesize=None):
            self.ops = [["page_size", pagesize[0], pagesize[1]]]
            FakeCanvas.instances.append(self)

        def setStrokeColorRGB(self, r, g, b): self.ops.append(["stroke_rgb", r, g, b])
        def setFillColorRGB(self, r, g, b): self.ops.append(["fill_rgb", r, g, b])
        def setLineWidth(self, w): self.ops.append(["line_width", w])
        def setDash(self, *a): self.ops.append(["dash", list(a)])
        def beginPath(self): return FakePath()
        def drawPath(self, path, stroke=1, fill=0): self.ops.append(["path", path.cmds, stroke, fill])
        def clipPath(self, path, stroke=1, fill=0): self.ops.append(["clip", path.cmds])
        def circle(self, x, y, r, stroke=1, fill=0): self.ops.append(["circle", x, y, r, stroke, fill])
        def rect(self, x, y, w, h): self.ops.append(["rect", x, y, w, h])
        def setFont(self, name, size): self.ops.append(["font", name, size])
        def drawString(self, x, y, s): self.ops.append(["text", x, y, s])
        def saveState(self): self.ops.append(["save"])
        def restoreState(self): self.ops.append(["restore"])
        def showPage(self): self.ops.append(["page"])
        def save(self): pass

    class FakeBlock:
        def __init__(self, name):
            self.name, self.entities = name, []

        def add_lwpolyline(self, pts, close=False, dxfattribs=None):
            self.entities.append(dict(kind="lwpolyline", layer=dxfattribs["layer"], closed=bool(close), pts=[list(p) for p in pts]))

        def add_line(self, a, b, dxfattribs=None):
            self.entities.append(dict(kind="line", layer=dxfattribs["layer"], a=list(a), b=list(b)))

        def add_point(self, p, dxfattribs=None):
            self.entities.append(dict(kind="point", layer=dxfattribs["layer"], at=list(p)))

        def add_text(self, text, dxfattribs=None):
            self.entities.append(dict(kind="text", layer=dxfattribs["layer"], height=dxfattribs["height"], text=text,
                                      insert=list(dxfattribs["insert"])))

    class FakeDoc:
        instances = []

        def __init__(self):
            self.header, self.layer_list, self.blocks_list, self.inserts = {}, [], [], []
            FakeDoc.instances.append(self)
            outer = self

            class Layers:
                def add(self, name, color=7): outer.layer_list.append(dict(name=name, color=color))

            class Blocks:
                def new(self, name):
                    b = FakeBlock(name); outer.blocks_list.append(b); return b

            class Msp:
                def add_blockref(self, name, at): outer.inserts.append((name, list(at)))

            self.layers, self.blocks, self._msp = Layers(), Blocks(), Msp()

        def modelspace(self): return self._msp
        def saveas(self, path): pass

    ezdxf = types.ModuleType("ezdxf")
    ezdxf.new = lambda version: FakeDoc()
    reportlab = types.ModuleType("reportlab")
    pdfgen = types.ModuleType("reportlab.pdfgen")
    canvas_mod = types.ModuleType("reportlab.pdfgen.canvas")
    canvas_mod.Canvas = FakeCanvas
    pdfgen.canvas = canvas_mod
    lib = types.ModuleType("reportlab.lib")
    units = types.ModuleType("reportlab.lib.units")
    units.mm = 72.0 / 25.4
    lib.units = units
    reportlab.pdfgen, reportlab.lib = pdfgen, lib
    sys.modules.update({"ezdxf": ezdxf, "reportlab": reportlab, "reportlab.pdfgen": pdfgen,
                        "reportlab.pdfgen.canvas": canvas_mod, "reportlab.lib": lib, "reportlab.lib.units": units})
    return FakeCanvas, FakeDoc


def write_export_fixtures():
    import dataclasses
    import os
    import tempfile
    FakeCanvas, FakeDoc = _install_export_fakes()
    from clothing_designer import export as EX

    picks = {}
    for kind, cat, st, r in sweep():
        key = (kind, cat)
        if key not in picks and r.pieces:
            picks[key] = (f"{kind}|{cat}|{st}", r)
    cases = []
    tmp = tempfile.mkdtemp()
    for name, r in list(picks.values())[:14]:
        entry = dict(name=name, result=dataclasses.asdict(r))
        layout = EX.layout_pieces(r.pieces, gap_cm=8.0, max_row_w=160.0)
        entry["layout"] = [[p.name, ox, oy] for p, ox, oy in layout]
        entry["dxf"] = {}
        for net in (True, False):
            FakeDoc.instances.clear()
            EX.export_dxf_aama(r, os.path.join(tmp, "x.dxf"), net_for_drapexd=net)
            d = FakeDoc.instances[0]
            entry["dxf"]["net" if net else "cut"] = dict(
                header=d.header, layers=d.layer_list,
                blocks=[dict(name=b.name, entities=b.entities) for b in d.blocks_list],
                inserts=[[n, a] for n, a in d.inserts])
        FakeCanvas.instances.clear()
        EX.export_pdf_a0(r, os.path.join(tmp, "a0.pdf"))
        entry["pdf_a0"] = FakeCanvas.instances[0].ops
        entry["pdf_tiled"] = {}
        for paper in ("US Letter", "A4"):
            FakeCanvas.instances.clear()
            EX.export_pdf_tiled(r, os.path.join(tmp, "t.pdf"), paper)
            entry["pdf_tiled"][paper] = FakeCanvas.instances[0].ops
        cases.append(entry)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "exports.json").write_text(json.dumps(dict(cases=cases), separators=(",", ":")), encoding="utf-8")
    print("export cases:", len(cases))



if __name__ == "__main__":
    write_export_fixtures()
