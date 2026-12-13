# Clothing Designer

Parametric clothing and pattern-drafting studio. Enter body measurements, pick a garment, and get true-scale pattern pieces you can edit, preview as an assembled flat-lay, and export to DXF or PDF. It covers woven and knit garments, swimwear and intimates, crochet, macramé, hybrid multi-craft pieces, accessories, corsetry, and pole, dance and aerial wear.

**[Launch in your browser](https://waltzy27.github.io/clothing-designer/)** (nothing to install, everything runs locally in the page).

There are two front ends over the same drafting engine:

| | Browser app (`web/`) | Desktop app (`python/`) |
|---|---|---|
| Language | TypeScript (strict), Vite | Python, PyQt6, shapely |
| Run it | the link above, or `npm run dev` | `python -m clothing_designer` |
| Exports | DXF (R12 ASCII, mm), A0 PDF, tiled Letter/A4 PDF, seam and BOM text | DXF (R2000), A0 PDF, tiled PDF |

## Features

- 23 body measurements, cm/in switching, five size presets, high-bust plus full-bust fitting with a live cup readout.
- Six craft studios: Woven, Crochet, Macramé, Hybrid, Accessories, and Pole/Active, each with the same dependent options as the desktop app.
- Editable pattern sheet: drag outline nodes (with fold-line locking and 0.5 cm snapping), add and move cutouts and hardware, undo and redo, reset a piece. Seam-length checks update as you drag.
- Assembled visualizer with procedural macramé, crochet and woven textures, fibre colours, backdrops and a coverage estimate.
- Seam, elastic and hardware manifest, plus a pieces or stitch table.
- Exports at 1:1 scale: two DXF variants (net with no seam allowance for DrapeXD, or cut with seam allowance), an A0 plotter sheet, and tiled Letter or A4 sheets with a calibration square.

## How the browser version stays faithful

The TypeScript engine is not a rewrite by hand. Most of it is generated from the Python source by `python/tools/py2ts.py`, and the generated files are marked as such. The hand-written parts are geometry, polygon operations (Clipper2 in place of shapely), the DXF writer, the PDF renderer and the interface.

Parity is checked in CI. `python/tools/make_fixtures.py` and `make_export_fixtures.py` run the real Python engine and exporters and save the results. The Vitest suite then runs the TypeScript engine on the same inputs and compares, covering geometry, every generator, and the exact sequence of drawing and DXF calls.

Known, accepted differences:

- Polygon offsets and cutout booleans come from Clipper2 rather than shapely, so vertices can differ in tiny ways.
- Crochet table dimensions can differ from Python by up to 0.11 at rounding ties. Stitch counts are exact.
- `-0.00` and `0.00` are treated as equal.
- The browser DXF is R12 ASCII (units in mm) for broad CAD compatibility. The desktop app writes R2000.
- The assembled visualizer and the editing interface are tested for structure and behaviour, not pixel-compared with the Qt version.

## Repository layout

```
web/                     browser app (Vite + strict TypeScript)
  src/engine/            drafting engine, exporters, parity tests
  src/ui/                forms, pattern editor, visualizer
python/
  clothing_designer/     desktop app and reference engine
  tools/                 TS translator and fixture generators
.github/workflows/       CI: generate fixtures, test, build, deploy to Pages
```

## Run locally

Browser version:

```
cd web
npm install
npm test        # parity tests need the fixtures; see below
npm run dev
```

Parity fixtures (needs Python 3.12, numpy and shapely):

```
pip install numpy shapely
python python/tools/make_fixtures.py
python python/tools/make_export_fixtures.py
```

Desktop version:

```
pip install -r python/requirements.txt
cd python
python -m clothing_designer
```

The translator reads the original single-file script `Clothes_Designer_v8.py`, which is no longer in the tree. To regenerate the engine, put a copy of it back and run `python python/tools/py2ts.py Clothes_Designer_v8.py web/src/engine`.

## License

MIT, see [LICENSE](LICENSE).
