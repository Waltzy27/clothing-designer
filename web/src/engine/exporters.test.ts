import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import { writeDxf } from './dxfWriter';
import { exportDxfAama, exportPdfA0, exportPdfTiled, layoutPieces } from './exporters';
import { generateWovenKnit } from './generators';
import { renderPdf } from './pdfRender';
import { DEFAULT_MEASUREMENTS } from './types';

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
  if (out.length >= 8) return;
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

const fixturePath = fileURLToPath(new URL('../../fixtures/exports.json', import.meta.url));
const hasFixtures = existsSync(fixturePath);
const fx: any = hasFixtures ? JSON.parse(readFileSync(fixturePath, 'utf8')) : { cases: [] };

describe.skipIf(!hasFixtures)('exporters match the Python exporters call for call', () => {
  it('layout, DXF model and PDF operations', () => {
    expect(fx.cases.length).toBeGreaterThan(5);
    const failures: string[] = [];
    for (const c of fx.cases) {
      const r = toCamel(c.result);
      diff(layoutPieces(r.pieces, 8, 160).map(([p, ox, oy]: any) => [p.name, ox, oy]), c.layout, `${c.name} layout`, failures);
      diff(exportDxfAama(r, '', true).toModel(), c.dxf.net, `${c.name} dxf net`, failures);
      diff(exportDxfAama(r, '', false).toModel(), c.dxf.cut, `${c.name} dxf cut`, failures);
      diff(exportPdfA0(r, '').ops, c.pdf_a0, `${c.name} pdf a0`, failures);
      diff(exportPdfTiled(r, '', 'US Letter').ops, c.pdf_tiled['US Letter'], `${c.name} pdf tiled letter`, failures);
      diff(exportPdfTiled(r, '', 'A4').ops, c.pdf_tiled['A4'], `${c.name} pdf tiled a4`, failures);
    }
    expect(failures).toEqual([]);
  });
});

const dress: any = {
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
};

describe('file writers', () => {
  it('writes a well-formed R12 DXF with one block per piece', () => {
    const result = generateWovenKnit(DEFAULT_MEASUREMENTS, dress);
    const text = writeDxf(exportDxfAama(result, '', true).toModel());
    const lines = text.trimEnd().split('\n');
    expect(lines.length % 2).toBe(0);
    const entityNames: string[] = [];
    for (let i = 0; i < lines.length; i += 2) if (lines[i] === '0') entityNames.push(lines[i + 1]!);
    expect(entityNames.filter((n) => n === 'BLOCK')).toHaveLength(result.pieces.length);
    expect(entityNames.filter((n) => n === 'ENDBLK')).toHaveLength(result.pieces.length);
    expect(entityNames.filter((n) => n === 'INSERT')).toHaveLength(result.pieces.length);
    expect(entityNames.filter((n) => n === 'POLYLINE').length).toBe(entityNames.filter((n) => n === 'SEQEND').length);
    expect(entityNames[entityNames.length - 1]).toBe('EOF');
  });

  it('renders the A0 and tiled PDFs', () => {
    const result = generateWovenKnit(DEFAULT_MEASUREMENTS, dress);
    const a0 = renderPdf(exportPdfA0(result, '').ops);
    expect(a0.getNumberOfPages()).toBe(1);
    const bytes = new Uint8Array(a0.output('arraybuffer') as ArrayBuffer);
    expect(String.fromCharCode(...bytes.slice(0, 5))).toBe('%PDF-');

    const tiledOps = exportPdfTiled(result, '', 'US Letter').ops;
    const pages = tiledOps.filter((o: any) => o[0] === 'page').length;
    expect(renderPdf(tiledOps).getNumberOfPages()).toBe(pages);
  });
});
