# Clothing Designer

Parametric clothing and pattern-drafting studio. Enter body measurements, pick a garment, and get true-scale pattern pieces you can edit, drape, preview on a body croquis, and export to DXF, PDF or a 3D mesh. It covers woven and knit garments, swimwear and intimates, crochet, macramé, hybrid multi-craft pieces, accessories, corsetry, and pole, dance and aerial wear.

**[Launch in your browser](https://waltzy27.github.io/clothing-designer/)** (nothing to install, everything runs locally in the page, and it works on iPad).

There are two front ends over the same drafting engine:

| | Browser app (`web/`) | Desktop app (`python/`) |
|---|---|---|
| Language | TypeScript (strict), Vite | Python, PyQt6, shapely |
| Run it | the link above, or `npm run dev` | `python -m clothing_designer` |
| Exports | DXF (R12 ASCII, mm), A0 PDF, tiled Letter/A4 PDF, 3D OBJ, seam and BOM text | DXF (R2000), A0 PDF, tiled PDF, 3D OBJ |
| Projects | JSON, shared with the desktop app | JSON |

## Features

- 23 body measurements, cm/in switching, five size presets, high-bust plus full-bust fitting with a live cup readout, and saved measurement profiles.
- Six craft studios: Woven, Crochet, Macramé, Hybrid, Accessories, and Pole/Active, each with the same dependent options as the desktop app.
- Editable pattern sheet: drag outline nodes (with fold-line locking and 0.5 cm snapping), add and move cutouts and hardware, undo and redo, reset a piece. Seam-length checks update as you drag.
- DrapeXD tools: rotate a dart to a new position, add flounces, ruffles, knife or box pleats and scalloped hems, drape catenary chains, pearls or cords between points, and override the colour or weave of any single piece.
- Assembled visualizer with a body croquis scaled to your measurements, procedural macramé, crochet and woven textures, fibre colours, backdrops and a coverage estimate.
- Seam, elastic, hardware and catenary manifest with fabric-physics presets for DrapeXD and CLO3D, a pieces or stitch table, and a fabric bolt nesting report that gives yardage and waste.
- Save and load whole projects. A file saved in the browser opens in the desktop app and the other way round.
- Exports at 1:1 scale: DrapeXD 3D-ready DXF (unfolded shell pieces, V-cut darts, seam-match labels, turn points), net and cut DXF, an A0 plotter sheet, tiled Letter or A4 sheets with a calibration square, and an experimental pre-wrapped 3D OBJ.

## Using it on an iPad

Open the link in Safari. For a full-screen app, tap Share, then Add to Home Screen.

- Pinch to zoom the pattern sheet or the visualizer, and drag with one finger to pan. Tap a piece to select it, then drag its blue handles to reshape it.
- Narrow screens show one panel at a time. Use the Body, Garment and Pattern buttons under the title to switch.
- Downloads (DXF, PDF, OBJ, project files) go through Safari's normal download prompt, then into the Files app.

## How the browser version stays faithful

The TypeScript engine is not a rewrite by hand. Most of it is generated from the Python source (`python/source/Clothes_Designer_v10.py`) by `python/tools/py2ts.py`, and the generated files are marked as such. The hand-written parts are geometry, polygon operations (Clipper2 in place of shapely), the DrapeXD tools that need polygon maths, the DXF writer, the PDF renderer, the OBJ mesher, project files and the interface.

Parity is checked in CI. The fixture scripts in `python/tools/` run the real Python engine and exporters and save the results. The Vitest suite then runs the TypeScript engine on the same inputs and compares, covering geometry, every generator, the DrapeXD tools, project files, and the exact sequence of drawing and DXF calls.

Known, accepted differences:

- Polygon offsets, unions and cutouts come from Clipper2 rather than shapely, so vertices can differ in tiny ways. Those outputs are compared by area and bounds.
- Crochet table dimensions can differ from Python by up to 0.11 at rounding ties. Stitch counts are exact.
- `-0.00` and `0.00` are treated as equal.
- The browser DXF is R12 ASCII (units in mm) for broad CAD compatibility. The desktop app writes R2000.
- The OBJ mesher uses its own Delaunay triangulation. Where several points lie on one circle it can choose a different diagonal than shapely, so triangles can differ while covering the same area.
- The assembled visualizer and the editing interface are tested for structure and behaviour, not pixel-compared with the Qt version.

## Repository layout

```
web/                     browser app (Vite + strict TypeScript)
  src/engine/            drafting engine, exporters, parity tests
  src/ui/                forms, pattern editor, visualizer, touch handling
python/
  clothing_designer/     desktop app and reference engine
  source/                the original single-file script the package is split from
  tools/                 splitter, TypeScript translator, fixture generators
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
python python/tools/make_v10_fixtures.py
```

Desktop version:

```
pip install -r python/requirements.txt
cd python
python -m clothing_designer
```

To regenerate the engine after changing the Python source, run `python python/tools/split_v8.py python/source/Clothes_Designer_v10.py python/clothing_designer` and then `python python/tools/py2ts.py python/source/Clothes_Designer_v10.py web/src/engine`.

## License

MIT, see [LICENSE](LICENSE).
