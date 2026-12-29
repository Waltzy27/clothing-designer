import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { signedArea } from './clip';
import { BOLT_WIDTHS_CM, CATENARY_MATERIALS, DART_ROTATION_TARGETS, PIECE_WEAVE_OVERRIDES, SEAM_BADGE_MAP, TRIM_MODIFIERS } from './catalogs';
import {
  applyPleatsOrScallopsToPiece, drapexdPhysicsCheatSheet, extractCornerPoints, generateFlounceOrRuffleForPiece, rotateBodiceDart, solveCatenaryCurve,
} from './drapexd';
import { autoMatchedArcNotches, calculateBoltNesting, notchDartsIntoPerimeter, unfoldPieceFor3d } from './drapexdHand';
import { exportDxfAama, exportPdfA0, layoutPiecesDrapexdAnatomical } from './exporters';
import { exportCompanionObjWrapped, objFromShells } from './objExport';
import { loadProjectJson, saveProjectJson } from './project';
import { DEFAULT_ACCESSORY_MEASUREMENTS, DEFAULT_MEASUREMENTS } from './types';

/* eslint-disable @typescript-eslint/no-explicit-any */
const camel = (s: string): string => s.replace(/_([a-z0-9])/g, (_m, c: string) => c.toUpperCase());
const OPAQUE = new Set(['seam_lengths', 'viz_params', 'seam_index_ranges', 'viz_override']);
function toCamel(o: any): any {
  if (Array.isArray(o)) return o.map(toCamel);
  if (o && typeof o === 'object') {
    const model = 'sew_outline' in o || 'style_title' in o || 'hw_type' in o || ('shape' in o && 'cx_cm' in o);
    const out: any = {};
    for (const [k, v] of Object.entries(o)) out[model ? camel(k) : k] = model && OPAQUE.has(k) ? v : toCamel(v);
    return out;
  }
  return o;
}

function diff(actual: any, expected: any, path: string, out: string[], tol = 1e-6): void {
  if (out.length >= 10) return;
  if (typeof expected === 'number') {
    if (typeof actual !== 'number' || Math.abs(actual - expected) > tol * Math.max(1, Math.abs(expected))) out.push(`${path}: ${actual} != ${expected}`);
  } else if (Array.isArray(expected)) {
    if (!Array.isArray(actual) || actual.length !== expected.length) {
      out.push(`${path}: length ${Array.isArray(actual) ? actual.length : typeof actual} != ${expected.length}`);
      return;
    }
    expected.forEach((e, i) => diff(actual[i], e, `${path}[${i}]`, out, tol));
  } else if (expected && typeof expected === 'object') {
    for (const k of Object.keys(expected)) diff(actual?.[k], expected[k], `${path}.${k}`, out, tol);
  } else if (actual !== expected) {
    out.push(`${path}: ${JSON.stringify(actual)} != ${JSON.stringify(expected)}`);
  }
}

const bbox = (r: any[]): number[] => [Math.min(...r.map((p) => p[0])), Math.min(...r.map((p) => p[1])), Math.max(...r.map((p) => p[0])), Math.max(...r.map((p) => p[1]))];

/** Outlines that come out of a polygon library: compare area and bounds, not vertices. */
function shapeLike(actual: any[], expected: any[], path: string, out: string[]): void {
  if (!expected || expected.length < 3) return;
  if (!actual || actual.length < 3) {
    out.push(`${path}: missing outline`);
    return;
  }
  const a = Math.abs(signedArea(actual as any));
  const e = Math.abs(signedArea(expected as any));
  if (e > 0 && Math.abs(a - e) / e > 0.01) out.push(`${path}: area ${a.toFixed(3)} vs ${e.toFixed(3)}`);
  const ba = bbox(actual);
  const be = bbox(expected);
  ba.forEach((v, i) => {
    if (Math.abs(v - be[i]!) > 0.06) out.push(`${path}: bbox[${i}] ${v.toFixed(3)} vs ${be[i]!.toFixed(3)}`);
  });
}

/** Text with numbers: same words, numbers within a small tolerance (areas come from a different polygon library). */
function looseText(actual: string, expected: string, path: string, out: string[]): void {
  const num = /-?\d+(?:\.\d+)?/g;
  const skel = (s: string): string => s.replace(num, '#');
  if (skel(actual) !== skel(expected)) {
    out.push(`${path}: text differs`);
    return;
  }
  const a = actual.match(num) ?? [];
  const e = expected.match(num) ?? [];
  e.forEach((x, i) => {
    const d = Math.abs(Number(a[i]) - Number(x));
    if (d > 0.06 + 0.005 * Math.abs(Number(x))) out.push(`${path}: ${a[i]} vs ${x}`);
  });
}

const fixturePath = fileURLToPath(new URL('../../fixtures/v10.json', import.meta.url));
const has = existsSync(fixturePath);
const fx: any = has ? JSON.parse(readFileSync(fixturePath, 'utf8')) : { cases: [], constants: {}, catenary: [], project: {} };

describe.skipIf(!has)('v10 catalogs and catenary', () => {
  it('constants match the Python catalogs', () => {
    expect(DART_ROTATION_TARGETS).toEqual(fx.constants.dart);
    expect(TRIM_MODIFIERS).toEqual(fx.constants.trim);
    expect(CATENARY_MATERIALS).toEqual(fx.constants.mats);
    expect(PIECE_WEAVE_OVERRIDES).toEqual(fx.constants.weave);
    expect(BOLT_WIDTHS_CM).toEqual(fx.constants.bolts);
    expect(SEAM_BADGE_MAP).toEqual(fx.constants.badge);
  });

  it('catenary curves match', () => {
    const failures: string[] = [];
    fx.catenary.forEach((c: any, i: number) => {
      const [pts, len] = solveCatenaryCurve(c.p1, c.p2, c.sag, c.n);
      diff(pts, c.pts, `catenary ${i}`, failures);
      diff(len, c.length, `catenary ${i} length`, failures);
    });
    expect(failures).toEqual([]);
  });
});

describe.skipIf(!has)('v10 DrapeXD tools match Python', () => {
  it('text reports, layout and per-piece tools', () => {
    expect(fx.cases.length).toBeGreaterThan(5);
    const failures: string[] = [];
    for (const c of fx.cases) {
      const r = toCamel(c.result);
      expect(drapexdPhysicsCheatSheet(r)).toBe(c.cheat_sheet);
      for (const [label, width] of Object.entries<number>(fx.constants.bolts)) looseText(calculateBoltNesting(r, width), c.nesting[label], `${c.name} nesting ${label}`, failures);
      diff(layoutPiecesDrapexdAnatomical(r.pieces, 8).map(([p, ox, oy]: any) => [p.name, ox, oy]), c.layout_anatomical, `${c.name} anatomical`, failures);

      for (const pe of c.pieces) {
        const p = r.pieces[pe.index];
        const tag = `${c.name} piece ${pe.index}`;
        diff(extractCornerPoints(p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline), pe.corners, `${tag} corners`, failures);
        diff(autoMatchedArcNotches(p), pe.auto_notches, `${tag} notches`, failures);
        for (const t of DART_ROTATION_TARGETS) {
          const q = structuredClone(p);
          rotateBodiceDart(q, t);
          const e = pe.rotate[t];
          diff({ darts: q.darts, drill_holes: q.drillHoles, notes: q.notes, internal_lines: q.internalLines }, e, `${tag} rotate ${t}`, failures);
        }
        for (const m of TRIM_MODIFIERS) {
          const e = pe.trim[m];
          if (m.includes('Flounce') || m.includes('Ruffle')) {
            const out = generateFlounceOrRuffleForPiece(structuredClone(p), m);
            if (e === null) {
              expect(out).toBeNull();
              continue;
            }
            const ec = toCamel(e);
            diff({ name: out.name, cutQty: out.cutQty, notes: out.notes, sewOutline: out.sewOutline, internalLines: out.internalLines, saCm: out.saCm }, { name: ec.name, cutQty: ec.cutQty, notes: ec.notes, sewOutline: ec.sewOutline, internalLines: ec.internalLines, saCm: ec.saCm }, `${tag} ${m}`, failures);
            shapeLike(out.cutOutline, ec.cutOutline, `${tag} ${m} cut`, failures);
          } else {
            const q = structuredClone(p);
            applyPleatsOrScallopsToPiece(q, m);
            diff({ sew_outline: q.sewOutline, pleat_lines: q.pleatLines, notes: q.notes }, e, `${tag} ${m}`, failures);
          }
        }
        for (const [label, vCut] of [['plain', false], ['vcut', true]] as const) {
          const q = unfoldPieceFor3d(structuredClone(p), vCut);
          const e = toCamel(pe.unfold[label]);
          shapeLike(q.sewOutline, e.sewOutline, `${tag} unfold ${label} outline`, failures);
          if (!vCut) {
            diff(
              { darts: q.darts, internalLines: q.internalLines, pleatLines: q.pleatLines, notches: q.notches, drillHoles: q.drillHoles, hwInternalLines: q.hwInternalLines, hwDrillHoles: q.hwDrillHoles, cutQty: q.cutQty, onFold: q.onFold, isFullWidth: q.isFullWidth },
              { darts: e.darts, internalLines: e.internalLines, pleatLines: e.pleatLines, notches: e.notches, drillHoles: e.drillHoles, hwInternalLines: e.hwInternalLines, hwDrillHoles: e.hwDrillHoles, cutQty: e.cutQty, onFold: e.onFold, isFullWidth: e.isFullWidth },
              `${tag} unfold ${label}`, failures,
            );
          }
        }
        if (pe.notched) shapeLike(notchDartsIntoPerimeter(p.effectiveSewOutline.length > 0 ? p.effectiveSewOutline : p.sewOutline, p.darts), pe.notched, `${tag} notched`, failures);
      }
    }
    expect(failures).toEqual([]);
  });
});

function modelEntities(m: any): string[] {
  return m.blocks.flatMap((b: any) => b.entities.map((e: any) => `${b.name}|${e.layer}|${e.kind}`));
}

describe.skipIf(!has)('v10 DXF options match Python', () => {
  it('layouts, shell-only and plain exports match exactly; unfolded exports match in structure', () => {
    const failures: string[] = [];
    for (const c of fx.cases) {
      const r = toCamel(c.result);
      for (const [label, e] of Object.entries<any>(c.dxf)) {
        const k = e.kwargs;
        const got = exportDxfAama(r, '', k.net_for_drapexd ?? true, k.unfold_for_3d ?? false, k.shell_only ?? false, k.anatomical_layout ?? false, k.v_cut_darts ?? false).toModel();
        if (label.startsWith('unfold')) {
          expect(modelEntities(got).length, `${c.name} ${label}`).toBeGreaterThan(0);
          expect(got.blocks.length, `${c.name} ${label} blocks`).toBe(e.blocks.length);
        } else {
          diff(got, { layers: e.layers, blocks: e.blocks, inserts: e.inserts }, `${c.name} dxf ${label}`, failures);
        }
      }
      diff(exportPdfA0(r, '').ops, c.pdf_a0, `${c.name} pdf a0`, failures);
    }
    expect(failures).toEqual([]);
  });
});

describe.skipIf(!has)('v10 project files', () => {
  it('load a Python-saved project and save it back unchanged', () => {
    const loaded = loadProjectJson(fx.project.text);
    expect(loaded.result.pieces.map((p) => p.name)).toEqual(fx.project.piece_names);
    expect(loaded.result.pieces[0]!.catenaries).toHaveLength(1);
    expect(loaded.result.seamMapText).toContain('CATENARY');
    expect(loaded.result.seamMapText).toContain('Pearl Swag');
    const failures: string[] = [];
    looseText(loaded.result.seamMapText, fx.project.manifest, 'manifest', failures);
    const saved = JSON.parse(saveProjectJson(DEFAULT_MEASUREMENTS, DEFAULT_ACCESSORY_MEASUREMENTS, { tab: 2 }, loaded.result));
    const original = JSON.parse(fx.project.text);
    diff(saved.result.pieces, original.result.pieces, 'pieces', failures);
    diff(saved.body_measurements_cm, original.body_measurements_cm, 'body', failures);
    expect(saved.schema_version).toBe(3);
    expect(failures).toEqual([]);
  });

  it('rejects files that are not projects', () => {
    expect(() => loadProjectJson('not json')).toThrow();
    expect(() => loadProjectJson('{"a":1}')).toThrow(/project/);
  });
});

interface ObjGroup { v: number[][]; vt: number[][]; f: number[][] }
function parseObj(text: string): Map<string, ObjGroup> {
  const groups = new Map<string, ObjGroup>();
  let cur: ObjGroup | null = null;
  for (const line of text.split('\n')) {
    if (line.startsWith('g ')) {
      cur = { v: [], vt: [], f: [] };
      groups.set(line.slice(2), cur);
    } else if (cur && line.startsWith('vt ')) cur.vt.push(line.split(' ').slice(1).map(Number));
    else if (cur && line.startsWith('v ')) cur.v.push(line.split(' ').slice(1).map(Number));
    else if (cur && line.startsWith('f ')) cur.f.push(line.split(' ').slice(1).map((x) => Number(x.split('/')[0])));
  }
  return groups;
}

function groupArea(g: ObjGroup, offset: number): number {
  let area = 0;
  for (const [i, j, k] of g.f) {
    const p = g.vt[i! - offset]!;
    const q = g.vt[j! - offset]!;
    const r = g.vt[k! - offset]!;
    area += Math.abs((q[0]! - p[0]!) * (r[1]! - p[1]!) - (r[0]! - p[0]!) * (q[1]! - p[1]!)) / 2;
  }
  return area;
}

const triKeys = (g: ObjGroup, offset: number): Set<string> =>
  new Set(g.f.map((f) => f.map((i) => g.vt[i - offset]!.map((x) => x.toFixed(4)).join(',')).sort().join('|')));

describe.skipIf(!has)('v10 3D OBJ export', () => {
  it('meshes each shell piece like Python (same pieces, same area, mostly the same triangles)', () => {
    const failures: string[] = [];
    let overlapSum = 0;
    let groupsSeen = 0;
    for (const c of fx.cases) {
      const r = toCamel(c.result);
      const ours = parseObj(objFromShells(r.styleTitle, c.obj_shells.map(toCamel), DEFAULT_MEASUREMENTS));
      const theirs = parseObj(c.obj);
      if (JSON.stringify([...ours.keys()]) !== JSON.stringify([...theirs.keys()])) {
        failures.push(`${c.name}: pieces ${[...ours.keys()].join(',')} != ${[...theirs.keys()].join(',')}`);
        continue;
      }
      let offA = 1;
      let offB = 1;
      for (const [name, b] of theirs) {
        const a = ours.get(name)!;
        const areaA = groupArea(a, offA);
        const areaB = groupArea(b, offB);
        if (Math.abs(areaA - areaB) > 0.02 * Math.max(1, areaB)) failures.push(`${c.name} ${name}: area ${areaA.toFixed(1)} vs ${areaB.toFixed(1)}`);
        if (Math.abs(a.f.length - b.f.length) > Math.max(2, 0.1 * b.f.length)) failures.push(`${c.name} ${name}: ${a.f.length} faces vs ${b.f.length}`);
        const ka = triKeys(a, offA);
        const kb = triKeys(b, offB);
        overlapSum += [...kb].filter((k) => ka.has(k)).length / Math.max(1, kb.size);
        groupsSeen++;
        offA += a.v.length;
        offB += b.v.length;
      }
    }
    expect(failures).toEqual([]);
    expect(overlapSum / groupsSeen).toBeGreaterThan(0.85);
  });

  it('builds a valid mesh end to end', () => {
    for (const c of fx.cases.slice(0, 4)) {
      const text = exportCompanionObjWrapped(toCamel(c.result), DEFAULT_MEASUREMENTS);
      const groups = parseObj(text);
      expect(groups.size, c.name).toBeGreaterThan(0);
      let offset = 1;
      for (const [name, g] of groups) {
        expect(g.v.length, `${c.name} ${name}`).toBe(g.vt.length);
        for (const f of g.f) for (const i of f) expect(i - offset).toBeGreaterThanOrEqual(0), expect(i - offset).toBeLessThan(g.v.length);
        for (const v of g.v) for (const x of v) expect(Number.isFinite(x)).toBe(true);
        offset += g.v.length;
      }
    }
  });
});
