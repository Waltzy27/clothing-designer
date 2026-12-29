import { describe, expect, it } from 'vitest';
import { TABS, normalize } from './formLogic';
import type { FormState } from './formLogic';
import { applyMeasurementsCm, applyProfileJson, applySizePreset, buildConfig, defaultMeasurementState, generateForTab, profileToJson, readBody, setUnits } from './generation';
import { ACCESSORY_STYLES, CROCHET_STYLES, MACRAME_STYLES, PERFORMANCE_STYLES, WOVEN_STYLES } from '../engine/catalogs';

const tab = (id: string) => TABS.find((t) => t.id === id)!;
const categories = (o: unknown): string[] => Object.keys(o as Record<string, unknown>);

describe('form defaults', () => {
  it('every tab starts with valid select values', () => {
    for (const t of TABS) {
      const s = t.defaults();
      for (const f of t.fields) {
        if (f.type === 'select') expect(f.options!(s), `${t.id}.${f.key}`).toContain(String(s[f.key]));
      }
    }
  });

  it('generates a pattern for each tab with default settings', () => {
    const ms = defaultMeasurementState();
    for (const t of TABS) {
      const r = generateForTab(t, ms, t.defaults());
      expect(r.pieces.length, t.id).toBeGreaterThan(0);
      expect(r.seamMapText.length, t.id).toBeGreaterThan(10);
    }
  });
});

describe('dependent dropdowns', () => {
  it('woven swimwear switches fabric, occasion and seam allowance like the desktop app', () => {
    const t = tab('woven');
    const s = t.defaults();
    s['category'] = 'Swimwear & Bikinis';
    t.onChange!('category', s);
    expect(s['fabric']).toBe('Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)');
    expect(s['occasion']).toBe('Beach / Resort / Swim');
    expect(s['sa_cm']).toBe(0.8);
    expect(t.fields.find((f) => f.key === 'closure')!.options!(s)).toContain('Swim G-Hook / Clasp');
  });

  it('woven tops use the top length list', () => {
    const t = tab('woven');
    const s = t.defaults();
    s['category'] = 'Tops';
    t.onChange!('category', s);
    expect(s['length']).toBe('High-Hip');
  });

  it('performance categories pick their compression level', () => {
    const t = tab('performance');
    const s = t.defaults();
    s['category'] = 'Dance & Lyrical';
    t.onChange!('category', s);
    expect(String(s['compression'])).toContain('Light');
  });

  it('normalize replaces a value that is no longer offered', () => {
    const t = tab('crochet');
    const s: FormState = { ...t.defaults(), length: 'Not a length' };
    normalize(t, s);
    expect(t.fields.find((f) => f.key === 'length')!.options!(s)).toContain(String(s['length']));
  });
});

describe('every category generates a pattern', () => {
  const ms = defaultMeasurementState();
  const cases: Array<[string, string[]]> = [
    ['woven', categories(WOVEN_STYLES)],
    ['crochet', categories(CROCHET_STYLES)],
    ['macrame', categories(MACRAME_STYLES)],
    ['accessory', categories(ACCESSORY_STYLES)],
    ['performance', categories(PERFORMANCE_STYLES)],
  ];
  for (const [id, cats] of cases) {
    it(`${id}: ${cats.length} categories`, () => {
      const t = tab(id);
      for (const cat of cats) {
        const s = t.defaults();
        s['category'] = cat;
        t.onChange!('category', s);
        const r = generateForTab(t, ms, s);
        expect(r.pieces.length, `${id} / ${cat}`).toBeGreaterThan(0);
      }
    });
  }
});

describe('measurements', () => {
  it('converts units both ways without drifting', () => {
    const ms = defaultMeasurementState();
    const before = readBody(ms);
    setUnits(ms, 'in');
    expect(ms.body.waist).toBeCloseTo(before.waist / 2.54, 1);
    setUnits(ms, 'cm');
    expect(readBody(ms).waist).toBeCloseTo(before.waist, 0);
  });

  it('applies a size preset', () => {
    const ms = defaultMeasurementState();
    applySizePreset(ms, 'US 10 (M/L)');
    const m = readBody(ms);
    expect(m.waist).toBe(76);
    expect(m.fullHip).toBe(104);
    expect(m.shoulderWidth).toBe(40.5);
  });

  it('maps the woven grain label to an angle', () => {
    const t = tab('woven');
    const s = t.defaults();
    s['grain'] = 'Cross-Grain (90°)';
    const cfg = buildConfig(t, s);
    expect(cfg['grain_angle']).toBe(90);
    expect('grain' in cfg).toBe(false);
  });
});

describe('measurement profiles', () => {
  it('saves in the desktop app format and loads back', () => {
    const ms = defaultMeasurementState();
    applySizePreset(ms, 'US 14 (XL)');
    const text = profileToJson(ms);
    const data = JSON.parse(text);
    expect(data.body_measurements_cm.full_bust).toBe(107);
    expect(data.accessory_measurements_cm.thigh_girth).toBeGreaterThan(0);
    const other = defaultMeasurementState();
    applyProfileJson(other, text);
    expect(readBody(other).fullBust).toBe(107);
    expect(readBody(other).waist).toBe(85);
  });

  it('rejects a file that is not a profile', () => {
    expect(() => applyProfileJson(defaultMeasurementState(), '{"x":1}')).toThrow(/profile/);
  });

  it('applies measurements given in centimetres even when the screen is in inches', () => {
    const ms = defaultMeasurementState();
    setUnits(ms, 'in');
    applyMeasurementsCm(ms, { waist: 80 });
    expect(ms.units).toBe('cm');
    expect(readBody(ms).waist).toBe(80);
  });
});
