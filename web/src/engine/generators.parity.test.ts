import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { signedArea } from './clip';
import {
  generateAccessoryGarment,
  generateCrochet,
  generateHybridGarment,
  generateMacrame,
  generatePerformanceGarment,
  generateWovenKnit,
} from './generators';
import { DEFAULT_ACCESSORY_MEASUREMENTS, DEFAULT_MEASUREMENTS } from './types';

/* eslint-disable @typescript-eslint/no-explicit-any */
const M: any = DEFAULT_MEASUREMENTS;
const A: any = DEFAULT_ACCESSORY_MEASUREMENTS;
const RUN: Record<string, (cfg: any) => any> = {
  woven: (c) => generateWovenKnit(M, c),
  crochet: (c) => generateCrochet(M, c),
  macrame: (c) => generateMacrame(M, c),
  hybrid: (c) => generateHybridGarment(M, c),
  accessory: (c) => generateAccessoryGarment(M, A, c),
  performance: (c) => generatePerformanceGarment(M, A, c),
};

const OPAQUE = new Set(['seamLengths', 'vizParams', 'seamIndexRanges', 'vizOverride']);
const snake = (k: string): string => k.replace(/[A-Z]/g, (m) => '_' + m.toLowerCase());
function toSnake(o: any): any {
  if (Array.isArray(o)) return o.map(toSnake);
  if (o && typeof o === 'object') {
    const model = 'sewOutline' in o || 'styleTitle' in o || 'hwType' in o || ('shape' in o && 'cxCm' in o);
    const out: any = {};
    for (const [k, v] of Object.entries(o)) out[model ? snake(k) : k] = model && OPAQUE.has(k) ? v : toSnake(v);
    return out;
  }
  return o;
}

const OUTLINE_KEYS = new Set(['cut_outline', 'computed_cut_holes']);
const EDITED_KEYS = new Set(['effective_sew_outline', 'computed_holes', 'grainline', 'fold_line']);

function compare(actual: any, expected: any, path: string, out: string[], skip: Set<string>, tol = 1e-7): void {
  if (out.length >= 12) return;
  if (typeof expected === 'number') {
    if (typeof actual !== 'number' || Math.abs(actual - expected) > tol) out.push(`${path}: ${actual} != ${expected}`);
  } else if (Array.isArray(expected)) {
    if (!Array.isArray(actual) || actual.length !== expected.length) {
      out.push(`${path}: length ${Array.isArray(actual) ? actual.length : typeof actual} != ${expected.length}`);
      return;
    }
    expected.forEach((e, i) => compare(actual[i], e, `${path}[${i}]`, out, skip, tol));
  } else if (expected && typeof expected === 'object') {
    for (const k of Object.keys(expected)) {
      if (skip.has(k)) continue;
      compare(actual?.[k], expected[k], `${path}.${k}`, out, skip, tol);
    }
  } else if (typeof expected === 'string') {
    const norm = (s: any): string => String(s).replace(/-0\.00/g, '+0.00');
    if (actual === expected || norm(actual) === norm(expected)) return;
    // Crochet table cells are rounded to 0.1; a value sitting on a rounding tie can land either side.
    if (path.includes('craft_table_rows') && Number.isFinite(Number(actual)) && Number.isFinite(Number(expected)) && /\./.test(expected)) {
      if (Math.abs(Number(actual) - Number(expected)) <= 0.11) return;
    }
    out.push(`${path}: ${JSON.stringify(actual)} != ${JSON.stringify(expected)}`);
  } else if (actual !== expected) {
    out.push(`${path}: ${actual} != ${expected}`);
  }
}

const bbox = (r: any[]): number[] => [
  Math.min(...r.map((p) => p[0])),
  Math.min(...r.map((p) => p[1])),
  Math.max(...r.map((p) => p[0])),
  Math.max(...r.map((p) => p[1])),
];

/** Seam-allowance outlines come from a different polygon library, so compare area and bounds instead of vertices. */
function compareOutline(actual: any[], expected: any[], path: string, out: string[]): void {
  if (!expected || expected.length < 3) return;
  if (!actual || actual.length < 3) {
    out.push(`${path}: missing outline`);
    return;
  }
  const a = Math.abs(signedArea(actual));
  const e = Math.abs(signedArea(expected));
  if (e > 0 && Math.abs(a - e) / e > 0.01) out.push(`${path}: area ${a.toFixed(3)} vs ${e.toFixed(3)}`);
  const ba = bbox(actual);
  const be = bbox(expected);
  ba.forEach((v, i) => {
    if (Math.abs(v - be[i]!) > 0.05) out.push(`${path}: bbox[${i}] ${v.toFixed(3)} vs ${be[i]!.toFixed(3)}`);
  });
}

function checkCase(c: any): string[] {
  const out: string[] = [];
  const got = toSnake(RUN[c.kind]!(c.cfg));
  const exp = c.result;
  const base = new Set<string>([...OUTLINE_KEYS]);
  const { pieces: expPieces, ...expRest } = exp;
  compare(got, expRest, c.key, out, new Set(['pieces', ...OUTLINE_KEYS]));
  if (got.pieces.length !== expPieces.length) {
    out.push(`${c.key}: piece count ${got.pieces.length} != ${expPieces.length}`);
    return out;
  }
  expPieces.forEach((ep: any, i: number) => {
    const gp = got.pieces[i];
    const skip = ep.cutouts && ep.cutouts.length > 0 ? new Set([...base, ...EDITED_KEYS]) : base;
    compare(gp, ep, `${c.key} piece ${i} (${ep.name})`, out, skip);
    if (!(ep.cutouts && ep.cutouts.length > 0)) compareOutline(gp.cut_outline, ep.cut_outline, `${c.key} piece ${i} cut_outline`, out);
  });
  return out;
}

describe('generators smoke', () => {
  it('drafts a dress without throwing', () => {
    const r = generateWovenKnit(M, {
      occasion: 'Casual / Everyday',
      fabric: 'Cotton Poplin (Crisp Woven)',
      category: 'Dresses',
      style: 'A-Line Dress',
      neckline: 'Scoop',
      sleeve: 'Short',
      length: 'Midi',
      closure: 'Invisible Side Zip',
      strap: 'Fixed Wide Straps',
      coverage: 'Full Coverage',
      grain_angle: 0,
      sa_cm: 1.5,
      custom_ease: 0,
      pockets: false,
      princess_mode: 'Standard Darts (No Split)',
      skirt_mod: 'Standard Hem',
    });
    expect(r.pieces.length).toBeGreaterThan(3);
    expect(r.pieces[0].cutOutline.length).toBeGreaterThan(3);
  });
});

const fixturePath = fileURLToPath(new URL('../../fixtures/generators.json', import.meta.url));
const hasFixtures = existsSync(fixturePath);
const fx: any = hasFixtures ? JSON.parse(readFileSync(fixturePath, 'utf8')) : { cases: [] };

describe.skipIf(!hasFixtures)('generator parity with the Python engine', () => {
  for (const kind of Object.keys(RUN)) {
    it(`${kind}: every case matches`, () => {
      const cases = fx.cases.filter((c: any) => c.kind === kind);
      expect(cases.length).toBeGreaterThan(0);
      const failures: string[] = [];
      for (const c of cases) {
        try {
          failures.push(...checkCase(c));
        } catch (e) {
          failures.push(`${c.key}: threw ${(e as Error).message}`);
        }
        if (failures.length >= 12) break;
      }
      expect(failures).toEqual([]);
    });
  }
});
