import { BOLT_WIDTHS_CM, CATENARY_MATERIALS, DART_ROTATION_TARGETS, PIECE_WEAVE_OVERRIDES, TRIM_MODIFIERS } from '../engine/catalogs';
import { calculateBoltNesting } from '../engine/drapexdHand';
import { writeDxf } from '../engine/dxfWriter';
import { exportDxfAama, exportPdfA0, exportPdfTiled } from '../engine/exporters';
import { exportCompanionObjWrapped } from '../engine/objExport';
import { renderPdf } from '../engine/pdfRender';
import { loadProjectJson, saveProjectJson } from '../engine/project';
import { cupDiffCm, estimatedCupLabel } from '../engine/types';
import type { GenerationResult, PatternPiece } from '../engine/types';
import { AssembledView, BACKDROPS } from './assembledView';
import { download, el } from './dom';
import type { Child } from './dom';
import {
  DEFAULT_OVERRIDE, EditHistory, addCatenary, addCutout, addHardware, applyTrim, buildHud, clearCatenaries, clearCutouts, clearHardware, resetPiece,
  rotateDart, setColorOverride, setWeaveOverride,
} from './editing';
import { FIBER_COLORS } from './fabricTile';
import { TABS, normalize } from './formLogic';
import type { FieldDef, FormState, FormValue, TabDef } from './formLogic';
import {
  applyMeasurementsCm, applyProfileJson, applySizePreset, defaultMeasurementState, generateForTab, profileToJson, readAccessory, readBody, setUnits,
} from './generation';
import type { MeasurementState, Units } from './generation';
import { ACCESSORY_FIELDS, ATTACHMENT_MODES, BODY_FIELDS, BUST_MODES, CUTOUT_SHAPES, HARDWARE_TYPES, SIZE_PRESETS_CM } from './options';
import { PatternView } from './patternView';

type Panel = 'body' | 'garment' | 'pattern';

export function startApp(root: HTMLElement): void {
  const ms: MeasurementState = defaultMeasurementState();
  const forms: FormState[] = TABS.map((t) => t.defaults());
  let tabIndex = 0;
  let sizePreset = 'US 6 (S/M)';
  let result: GenerationResult | null = null;
  let showSa = true;
  let showSupport = true;
  let showCroquis = true;
  let vCutDarts = true;
  let timer: number | undefined;
  const history = new EditHistory();

  const view = new PatternView();
  const viz = new AssembledView();
  let viewTab = 0;
  let backdrop = BACKDROPS[0]!;
  let fiberName = Object.keys(FIBER_COLORS)[0]!;
  const coarse = typeof matchMedia === 'function' && matchMedia('(pointer: coarse)').matches;
  let syncing = false;
  const coverage = el('span', { class: 'coverage', text: 'Fiber Coverage: --%' });
  const hud = el('div', { class: 'hud', text: 'Tap or click a piece to select it. Drag to pan, pinch or scroll to zoom.' });
  const manifest = el('pre', { class: 'manifest' });
  const nesting = el('pre', { class: 'manifest' });
  const tableBox = el('div', { class: 'table-box' });
  const measurementsBox = el('div', { class: 'panel measurements' });
  const tabsBox = el('div', { class: 'tab-buttons' });
  const formBox = el('div', { class: 'panel form' });
  const layout = el('div', { class: 'layout' });

  // ---------------------------------------------------------------------------------------- generation
  function schedule(): void {
    window.clearTimeout(timer);
    timer = window.setTimeout(regenerate, 120);
  }

  function regenerate(): void {
    try {
      result = generateForTab(TABS[tabIndex]!, ms, forms[tabIndex]!);
      history.clear();
      view.selected = 0;
      drawResult(true);
      drawOutputs();
      refreshNesting();
    } catch (e) {
      setHud(`Could not generate this pattern: ${(e as Error).message}`, true);
    }
  }

  function refreshViz(): void {
    if (!result || viewTab !== 1) return;
    try {
      const cov = viz.render(result, FIBER_COLORS[fiberName]!, backdrop, readBody(ms), showCroquis);
      if (result.discipline === 'Hybrid Multi-Craft' || result.discipline === 'Performance & Activewear') {
        coverage.textContent = 'Multi-Zone / Sheer-Opaque Density Active';
      } else {
        const desc = cov < 45 ? 'Very Open / Sheer' : cov < 72 ? 'Semi-Sheer / Openwork' : cov < 90 ? 'Dense / Slight Light' : 'Opaque';
        coverage.textContent = `Fiber Coverage: ${cov.toFixed(0)}% (${desc})`;
      }
    } catch (e) {
      coverage.textContent = `Visualizer error: ${(e as Error).message}`;
    }
  }

  function drawResult(fit: boolean): void {
    if (!result) return;
    view.render(result, { showSa, showSupport }, fit);
    updateHud();
    syncOverrides();
    refreshViz();
  }

  function setHud(text: string, warn: boolean): void {
    hud.textContent = text;
    hud.classList.toggle('warn', warn);
  }

  function updateHud(active = ''): void {
    if (!result) return;
    const h = buildHud(result, view.selectedPiece(), active, view.editMode);
    setHud(h.text, h.warn);
  }

  function afterEdit(): void {
    view.refresh();
    drawOutputs();
    updateHud();
    syncOverrides();
    refreshViz();
    refreshNesting();
  }

  view.onSelect = () => {
    updateHud();
    syncOverrides();
  };
  view.onBeforeEdit = () => {
    if (result) history.push(result);
  };
  view.onEdited = () => {
    drawOutputs();
    updateHud();
    refreshViz();
    refreshNesting();
  };
  view.onInfo = (text) => updateHud(text);

  // ---------------------------------------------------------------------------------------- outputs
  function refreshNesting(): void {
    if (!result) return;
    try {
      nesting.textContent = calculateBoltNesting(result, BOLT_WIDTHS_CM[boltSel.value] ?? 152);
    } catch (e) {
      nesting.textContent = `Could not calculate yardage: ${(e as Error).message}`;
    }
  }

  function drawOutputs(): void {
    if (!result) return;
    manifest.textContent = result.seamMapText;
    tableBox.replaceChildren();
    const table = el('table', { class: 'craft-table' });
    const headers: string[] = result.craftTableHeaders.length > 0 ? result.craftTableHeaders : ['Piece Name', 'Type', 'Cut Qty / Overrides', 'Construction Notes'];
    const rows: string[][] =
      result.craftTableHeaders.length > 0
        ? result.craftTableRows
        : result.pieces.map((p: PatternPiece) => [p.name, p.craftOverride ?? p.category, p.cutQty, p.notes]);
    table.append(el('thead', {}, el('tr', {}, ...headers.map((h) => el('th', { text: h })))));
    table.append(el('tbody', {}, ...rows.map((r) => el('tr', {}, ...r.map((c) => el('td', { text: c }))))));
    tableBox.append(table);
  }

  // ---------------------------------------------------------------------------------------- forms
  function control(f: FieldDef, tab: TabDef, s: FormState): HTMLElement {
    const enabled = f.enabled ? f.enabled(s) : true;
    const commit = (v: FormValue): void => {
      s[f.key] = v;
      tab.onChange?.(f.key, s);
      normalize(tab, s);
      drawForm();
      schedule();
    };
    if (f.type === 'select') {
      const sel = el('select', {});
      for (const o of f.options!(s)) {
        const opt = el('option', { value: o, text: o });
        if (o === String(s[f.key])) opt.selected = true;
        sel.append(opt);
      }
      sel.disabled = !enabled;
      sel.addEventListener('change', () => commit(sel.value));
      return sel;
    }
    if (f.type === 'checkbox') {
      const box = el('input', { type: 'checkbox' });
      box.checked = Boolean(s[f.key]);
      box.disabled = !enabled;
      box.addEventListener('change', () => commit(box.checked));
      return el('label', { class: 'check' }, box, ' ' + f.label);
    }
    const input = el('input', { type: 'number', inputmode: 'decimal', min: String(f.min ?? ''), max: String(f.max ?? ''), step: String(f.step ?? 'any') });
    input.value = String(s[f.key]);
    input.disabled = !enabled;
    input.addEventListener('change', () => {
      const v = Number(input.value);
      if (Number.isFinite(v)) commit(Math.min(f.max ?? v, Math.max(f.min ?? v, v)));
    });
    return f.suffix ? el('span', { class: 'with-suffix' }, input, el('span', { class: 'suffix', text: f.suffix })) : input;
  }

  function numberRow(label: string, value: number, min: number, max: number, step: number, onChange: (v: number) => void): HTMLElement {
    const input = el('input', { type: 'number', inputmode: 'decimal', min: String(min), max: String(max), step: String(step) });
    input.value = String(Math.round(value * 100) / 100);
    input.addEventListener('change', () => {
      const v = Number(input.value);
      if (Number.isFinite(v)) onChange(Math.min(max, Math.max(min, v)));
    });
    return el('label', { class: 'row' }, el('span', { class: 'lbl', text: label + ':' }), input);
  }

  function drawForm(): void {
    const tab = TABS[tabIndex]!;
    const s = forms[tabIndex]!;
    formBox.replaceChildren(el('h3', { text: tab.heading }));
    for (const f of tab.fields) {
      if (f.type === 'checkbox') formBox.append(el('div', { class: 'row' }, control(f, tab, s)));
      else formBox.append(el('label', { class: 'row' }, el('span', { class: 'lbl', text: f.label + ':' }), control(f, tab, s)));
    }
    if (tab.id === 'accessory' || tab.id === 'performance') {
      formBox.append(el('h3', { text: 'Accessory, Leg & Corset Measurements (cm)' }));
      for (const [key, label, min, max, step] of ACCESSORY_FIELDS) {
        formBox.append(numberRow(label, ms.accessory[key]!, min, max, step, (v) => {
          ms.accessory[key] = v;
          schedule();
        }));
      }
      if (tab.id === 'performance') {
        formBox.append(el('p', { class: 'note', text: 'Leg inseams and thigh, knee, ankle and crotch measurements are shared with the accessory panel.' }));
      }
    }
  }

  function drawTabs(): void {
    tabsBox.replaceChildren();
    TABS.forEach((t, i) => {
      const b = el('button', { class: i === tabIndex ? 'tab active' : 'tab', text: t.title });
      b.addEventListener('click', () => {
        tabIndex = i;
        drawTabs();
        drawForm();
        regenerate();
      });
      tabsBox.append(b);
    });
  }

  // ---------------------------------------------------------------------------------------- measurements
  function cupText(): string {
    const m = readBody(ms);
    return `Cup Diff: ${cupDiffCm(m).toFixed(1)} cm (${estimatedCupLabel(m)})`;
  }

  function drawMeasurements(): void {
    measurementsBox.replaceChildren(el('h3', { text: 'Body Size & Saved Profiles' }));
    const units = el('select', {});
    for (const [v, label] of [['cm', 'Centimeters (cm)'], ['in', 'Inches (in)']] as const) {
      const o = el('option', { value: v, text: label });
      o.selected = ms.units === v;
      units.append(o);
    }
    units.addEventListener('change', () => {
      setUnits(ms, units.value as Units);
      drawMeasurements();
      schedule();
    });
    const preset = el('select', {});
    for (const k of Object.keys(SIZE_PRESETS_CM)) {
      const o = el('option', { value: k, text: k });
      o.selected = k === sizePreset;
      preset.append(o);
    }
    preset.addEventListener('change', () => {
      sizePreset = preset.value;
      applySizePreset(ms, sizePreset);
      drawMeasurements();
      schedule();
    });
    const bust = el('select', {});
    for (const b of BUST_MODES) {
      const o = el('option', { value: b, text: b });
      o.selected = b === ms.bustMode;
      bust.append(o);
    }
    const cup = el('div', { class: 'cup', text: cupText() });
    bust.addEventListener('change', () => {
      ms.bustMode = bust.value;
      cup.textContent = cupText();
      schedule();
    });
    measurementsBox.append(
      el('label', { class: 'row' }, el('span', { class: 'lbl', text: 'Units:' }), units),
      el('label', { class: 'row' }, el('span', { class: 'lbl', text: 'Preset:' }), preset),
      el('label', { class: 'row' }, el('span', { class: 'lbl', text: 'Bust Fit:' }), bust),
      cup,
      el('div', { class: 'bar flush' },
        button('Save Profile', 'secondary', () => download('measurement_profile.json', profileToJson(ms), 'application/json')),
        button('Load Profile', 'secondary', () => profileInput.click()),
      ),
      el('h3', { text: "Women's Tailoring Measurements" }),
    );
    for (const [key, label] of BODY_FIELDS) {
      measurementsBox.append(numberRow(label, ms.body[key], 3, 240, 0.1, (v) => {
        ms.body[key] = v;
        cup.textContent = cupText();
        schedule();
      }));
    }
  }

  // ---------------------------------------------------------------------------------------- editing
  function selectOf(options: string[], value: string): HTMLSelectElement {
    const sel = el('select', {});
    for (const o of options) {
      const opt = el('option', { value: o, text: o });
      opt.selected = o === value;
      sel.append(opt);
    }
    return sel;
  }

  function numberOf(value: number, min: number, max: number, step: number, prefix: string): { wrap: HTMLElement; get: () => number } {
    const input = el('input', { type: 'number', inputmode: 'decimal', min: String(min), max: String(max), step: String(step), class: 'narrow' });
    input.value = String(value);
    const get = (): number => {
      const v = Number(input.value);
      return Number.isFinite(v) ? Math.min(max, Math.max(min, v)) : value;
    };
    return { wrap: el('label', { class: 'mini' }, prefix, input), get };
  }

  function withPiece(fn: (r: GenerationResult, p: PatternPiece) => void): () => void {
    return () => {
      const p = view.selectedPiece();
      if (!result || !p) return;
      fn(result, p);
      afterEdit();
    };
  }

  const editToggle = button('Edit Mode: ON', 'toggle on', () => {
    const on = !view.editMode;
    editToggle.textContent = on ? 'Edit Mode: ON' : 'Pan Mode';
    editToggle.classList.toggle('on', on);
    view.setEditMode(on);
    updateHud();
  });
  const doUndo = (): void => {
    if (result && history.undo(result)) afterEdit();
  };
  const doRedo = (): void => {
    if (result && history.redo(result)) afterEdit();
  };

  const pieceColor = selectOf([DEFAULT_OVERRIDE, ...Object.keys(FIBER_COLORS)], DEFAULT_OVERRIDE);
  const pieceWeave = selectOf(PIECE_WEAVE_OVERRIDES as string[], DEFAULT_OVERRIDE);
  pieceColor.addEventListener('change', () => {
    if (!syncing) withPiece((r, p) => { setColorOverride(r, history, p, pieceColor.value); })();
  });
  pieceWeave.addEventListener('change', () => {
    if (!syncing) withPiece((r, p) => { setWeaveOverride(r, history, p, pieceWeave.value); })();
  });

  function syncOverrides(): void {
    const p = view.selectedPiece();
    if (!p) return;
    syncing = true;
    pieceColor.value = p.colorOverride ?? DEFAULT_OVERRIDE;
    pieceWeave.value = p.weaveOverride ?? DEFAULT_OVERRIDE;
    syncing = false;
  }

  const cutShape = selectOf(CUTOUT_SHAPES, CUTOUT_SHAPES[0]!);
  const cutW = numberOf(6, 1.5, 30, 0.5, 'W:');
  const cutH = numberOf(9, 1.5, 40, 0.5, 'H:');
  const cutAng = numberOf(0, -180, 180, 5, '∠');
  const catMat = selectOf(CATENARY_MATERIALS as string[], (CATENARY_MATERIALS as string[])[0]!);
  const catSag = numberOf(7, 1, 35, 0.5, 'Sag:');
  const hwType = selectOf(HARDWARE_TYPES, HARDWARE_TYPES[0]!);
  const hwW = numberOf(12, 1, 50, 0.5, 'W:');
  const hwH = numberOf(14, 1, 45, 0.5, 'H:');
  const hwQty = numberOf(6, 2, 24, 1, 'Qty:');
  const hwAtt = selectOf(ATTACHMENT_MODES, ATTACHMENT_MODES[0]!);
  const dartSel = selectOf(DART_ROTATION_TARGETS as string[], (DART_ROTATION_TARGETS as string[])[0]!);
  const trimSel = selectOf(TRIM_MODIFIERS as string[], (TRIM_MODIFIERS as string[])[0]!);
  const boltSel = selectOf(Object.keys(BOLT_WIDTHS_CM), Object.keys(BOLT_WIDTHS_CM)[2]!);
  boltSel.addEventListener('change', refreshNesting);

  const editBar = el('div', { class: 'bar' },
    editToggle,
    checkbox('Snap 0.5cm', true, (v) => { view.snap = v; }),
    button('Undo', 'secondary', doUndo),
    button('Redo', 'secondary', doRedo),
    button('Reset Piece', 'secondary', withPiece((r, p) => { resetPiece(r, history, p); })),
    button('Fit View', 'secondary', () => view.fit()),
  );
  const pieceBar = el('div', { class: 'bar' }, 'Piece Color:', pieceColor, 'Weave:', pieceWeave);
  const cutBar = el('div', { class: 'bar' },
    'Cutout:', cutShape, cutW.wrap, cutH.wrap, cutAng.wrap,
    button('+ Cutout', 'cutout', withPiece((r, p) => { addCutout(r, history, p, cutShape.value, cutW.get(), cutH.get(), cutAng.get(), 'Bias Binding'); })),
    button('Clr', 'secondary', withPiece((r, p) => { clearCutouts(r, history, p); })),
    '| Drape:', catMat, catSag.wrap,
    button('+ Catenary', 'accent', withPiece((r, p) => { addCatenary(r, history, p, catSag.get(), catMat.value); })),
    button('Clr', 'secondary', withPiece((r, p) => { clearCatenaries(r, history, p); })),
  );
  const hwBar = el('div', { class: 'bar' },
    'Hardware:', hwType, hwW.wrap, hwH.wrap, hwQty.wrap, hwAtt,
    button('+ Hardware', 'hardware', withPiece((r, p) => { addHardware(r, history, p, hwType.value, hwW.get(), hwH.get(), 0, Math.round(hwQty.get()), hwAtt.value); })),
    button('Clr', 'secondary', withPiece((r, p) => { clearHardware(r, history, p); })),
  );
  const modBar = el('div', { class: 'bar' },
    'Dart:', dartSel,
    button('Rotate Dart', 'secondary', withPiece((r, p) => { rotateDart(r, history, p, dartSel.value); })),
    '| Trim:', trimSel,
    button('Apply Trim / Pleats', 'accent', withPiece((r, p) => { applyTrim(r, history, p, trimSel.value); })),
    button('Yardage Report', 'secondary', () => {
      selectViewTab(4);
      refreshNesting();
    }),
  );

  document.addEventListener('keydown', (e) => {
    const t = e.target as HTMLElement | null;
    if (t && ['INPUT', 'SELECT', 'TEXTAREA'].includes(t.tagName)) return;
    if (!(e.ctrlKey || e.metaKey)) return;
    const k = e.key.toLowerCase();
    if (k === 'z' && !e.shiftKey) { e.preventDefault(); doUndo(); }
    else if (k === 'y' || (k === 'z' && e.shiftKey)) { e.preventDefault(); doRedo(); }
    else if (k === 's') { e.preventDefault(); saveProject(); }
  });

  // ---------------------------------------------------------------------------------------- view tabs
  const backdropSel = selectOf(BACKDROPS, backdrop);
  backdropSel.addEventListener('change', () => {
    backdrop = backdropSel.value;
    refreshViz();
  });
  const colorSel = selectOf(Object.keys(FIBER_COLORS), fiberName);
  colorSel.addEventListener('change', () => {
    fiberName = colorSel.value;
    refreshViz();
  });
  const moreTools = el('details', { class: 'tools' }, el('summary', { text: 'Piece tools: colour, weave, cutouts, catenary, hardware, darts, trims' }), pieceBar, cutBar, hwBar, modBar) as HTMLDetailsElement;
  moreTools.open = !coarse;
  const editorPane = el('div', { class: 'view-wrap' }, editBar, moreTools, hud, view.root as unknown as Node);
  const vizPane = el('div', { class: 'view-wrap' },
    el('div', { class: 'bar' }, 'Backdrop:', backdropSel, 'Fiber / Fabric Color:', colorSel,
      checkbox('Body Croquis', true, (v) => { showCroquis = v; refreshViz(); }), coverage),
    viz.root as unknown as Node,
  );
  const manifestPane = el('div', { class: 'view-wrap scroll' }, manifest);
  const tablePane = el('div', { class: 'view-wrap scroll' }, tableBox);
  const nestingPane = el('div', { class: 'view-wrap scroll' }, el('div', { class: 'bar' }, 'Bolt width:', boltSel), nesting);
  const panes = [editorPane, vizPane, manifestPane, tablePane, nestingPane];
  const viewTabs = el('div', { class: 'tab-buttons' });
  const viewTitles = ['Pattern Pieces (CAD)', 'Assembled Visualizer', 'Seam & BOM Manifest', 'Pieces Table', 'Bolt Nesting & Yardage'];
  function selectViewTab(i: number): void {
    viewTab = i;
    panes.forEach((p, j) => {
      p.style.display = j === i ? 'flex' : 'none';
    });
    drawViewTabs();
    if (i === 0 && result) view.refresh();
    refreshViz();
  }
  function drawViewTabs(): void {
    viewTabs.replaceChildren();
    viewTitles.forEach((title, i) => {
      const b = el('button', { class: i === viewTab ? 'tab active' : 'tab', text: title });
      b.addEventListener('click', () => selectViewTab(i));
      viewTabs.append(b);
    });
  }

  // ---------------------------------------------------------------------------------------- projects
  const projectInput = el('input', { type: 'file', accept: '.json,application/json', class: 'hidden' });
  const profileInput = el('input', { type: 'file', accept: '.json,application/json', class: 'hidden' });

  function saveProject(): void {
    if (!result) return;
    const ui = {
      web: { tab_index: tabIndex, forms, units: ms.units, size_preset: sizePreset, show_sa: showSa, show_support: showSupport, show_croquis: showCroquis, color: fiberName, backdrop },
    };
    download('clothing_project.json', saveProjectJson(readBody(ms), readAccessory(ms), ui, result), 'application/json');
  }

  async function openProject(file: File): Promise<void> {
    try {
      const loaded = loadProjectJson(await file.text());
      applyMeasurementsCm(ms, loaded.body, loaded.accessory);
      const web = (loaded.uiState as Record<string, any>)['web'] as Record<string, any> | undefined; // eslint-disable-line @typescript-eslint/no-explicit-any
      if (web) {
        if (typeof web['tab_index'] === 'number' && TABS[web['tab_index']]) tabIndex = web['tab_index'];
        if (Array.isArray(web['forms'])) {
          TABS.forEach((t, i) => {
            const saved = web['forms'][i];
            if (saved && typeof saved === 'object') {
              Object.assign(forms[i]!, saved);
              normalize(t, forms[i]!);
            }
          });
        }
        if (typeof web['size_preset'] === 'string') sizePreset = web['size_preset'];
        if (typeof web['show_sa'] === 'boolean') showSa = web['show_sa'];
        if (typeof web['show_support'] === 'boolean') showSupport = web['show_support'];
        if (typeof web['show_croquis'] === 'boolean') showCroquis = web['show_croquis'];
        if (typeof web['color'] === 'string' && web['color'] in FIBER_COLORS) fiberName = web['color'];
        if (typeof web['backdrop'] === 'string' && BACKDROPS.includes(web['backdrop'])) backdrop = web['backdrop'];
        if (web['units'] === 'in') setUnits(ms, 'in');
      }
      result = loaded.result;
      history.clear();
      view.selected = 0;
      drawMeasurements();
      drawTabs();
      drawForm();
      drawResult(true);
      drawOutputs();
      refreshNesting();
      setHud(`Opened project: ${result.styleTitle}`, false);
    } catch (e) {
      setHud(`Could not open that file: ${(e as Error).message}`, true);
    }
  }

  projectInput.addEventListener('change', () => {
    const f = projectInput.files?.[0];
    if (f) void openProject(f);
    projectInput.value = '';
  });
  profileInput.addEventListener('change', async () => {
    const f = profileInput.files?.[0];
    profileInput.value = '';
    if (!f) return;
    try {
      applyProfileJson(ms, await f.text());
      drawMeasurements();
      schedule();
    } catch (e) {
      setHud(`Could not open that profile: ${(e as Error).message}`, true);
    }
  });

  // ---------------------------------------------------------------------------------------- header
  function button(label: string, cls: string, onClick: () => void): HTMLElement {
    const b = el('button', { class: cls, text: label });
    b.addEventListener('click', onClick);
    return b;
  }

  function guarded(fn: (r: GenerationResult) => void): () => void {
    return () => {
      if (!result) return;
      try {
        fn(result);
      } catch (e) {
        setHud(`Export failed: ${(e as Error).message}`, true);
      }
    };
  }

  function checkbox(label: string, checked: boolean, onChange: (v: boolean) => void): HTMLElement {
    const box = el('input', { type: 'checkbox' });
    box.checked = checked;
    box.addEventListener('change', () => onChange(box.checked));
    return el('label', { class: 'check' }, box, ' ' + label);
  }

  const headerBar = el('div', { class: 'toolbar' }, ...([
    button('Generate / Reset', 'primary', regenerate),
    button('Save Project', 'secondary', saveProject),
    button('Load Project', 'secondary', () => projectInput.click()),
    button('Export DXF (DrapeXD 3D-Ready)', 'primary3d', guarded((r) => download('pattern_drapexd_3d_ready.dxf', writeDxf(exportDxfAama(r, '', true, true, true, true, vCutDarts).toModel()), 'application/dxf'))),
    checkbox('V-Cut Darts', true, (v) => { vCutDarts = v; }),
    button('3D OBJ (Exp.)', 'accent', guarded((r) => download('pattern_prewrapped_3d.obj', exportCompanionObjWrapped(r, readBody(ms)), 'text/plain'))),
    button('DXF (Net / 0 SA)', 'secondary', guarded((r) => download('pattern_drapexd_net.dxf', writeDxf(exportDxfAama(r, '', true).toModel()), 'application/dxf'))),
    button('DXF (Cut/SA)', 'secondary', guarded((r) => download('pattern_production_cut.dxf', writeDxf(exportDxfAama(r, '', false, false, false, false, false).toModel()), 'application/dxf'))),
    button('A0 PDF', 'secondary', guarded((r) => renderPdf(exportPdfA0(r, '').ops).save('pattern_A0_1to1.pdf'))),
    button('Tiled Letter PDF', 'secondary', guarded((r) => renderPdf(exportPdfTiled(r, '', 'US Letter').ops).save('pattern_tiled_letter.pdf'))),
    button('Tiled A4 PDF', 'secondary', guarded((r) => renderPdf(exportPdfTiled(r, '', 'A4').ops).save('pattern_tiled_a4.pdf'))),
    button('Seam & BOM Text', 'secondary', guarded((r) => download('pattern_seam_map.txt', r.seamMapText, 'text/plain'))),
    checkbox('SA', true, (v) => { showSa = v; drawResult(false); }),
    checkbox('Support', true, (v) => { showSupport = v; drawResult(false); }),
  ] as Child[]));
  const header = el('details', { class: 'file-menu' }, el('summary', { text: 'File, export & view options' }), headerBar) as HTMLDetailsElement;
  header.open = !coarse;

  // ---------------------------------------------------------------------------------------- panels (phones and tablets show one at a time)
  const panelSwitch = el('div', { class: 'panel-switch' });
  function showPanel(p: Panel): void {
    layout.dataset['panel'] = p;
    panelSwitch.replaceChildren();
    ([['body', 'Body'], ['garment', 'Garment'], ['pattern', 'Pattern']] as const).forEach(([id, label]) => {
      const b = el('button', { class: id === p ? 'tab active' : 'tab', text: label });
      b.addEventListener('click', () => showPanel(id));
      panelSwitch.append(b);
    });
  }

  layout.append(
    el('div', { class: 'pane pane-body' }, measurementsBox),
    el('div', { class: 'pane pane-garment col middle' }, tabsBox, formBox),
    el('div', { class: 'pane pane-pattern col right' },
      viewTabs, ...panes,
    ),
  );
  root.replaceChildren(
    el('h1', { class: 'title', text: 'Clothing Designer — Parametric Pattern Studio' }),
    header,
    panelSwitch,
    layout,
    projectInput,
    profileInput,
  );
  showPanel('pattern');
  drawMeasurements();
  drawTabs();
  drawForm();
  selectViewTab(0);
  regenerate();
}
