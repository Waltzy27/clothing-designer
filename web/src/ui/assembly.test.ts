import { describe, expect, it } from 'vitest';
import { ACCESSORY_STYLES, CROCHET_STYLES, MACRAME_STYLES, PERFORMANCE_STYLES, WOVEN_STYLES } from '../engine/catalogs';
import { buildAssembly } from './assembly';
import type { AssemblyItem } from './assembly';
import { TABS } from './formLogic';
import { defaultMeasurementState, generateForTab } from './generation';

const tab = (id: string) => TABS.find((t) => t.id === id)!;
const categories = (o: unknown): string[] => Object.keys(o as Record<string, unknown>);

function coordinates(item: AssemblyItem): number[] {
  switch (item.kind) {
    case 'title': return [item.x, item.y];
    case 'shape': return item.shapes.flatMap((s) => [...s.outer, ...s.holes.flat()].flatMap((p) => [p[0], p[1]]));
    case 'hardware': return [...item.lines.flat(), ...item.drills].flatMap((p) => [p[0], p[1]]);
    case 'tie': return [...item.a, ...item.b];
    default: return [item.x, item.y1, item.y2];
  }
}

describe('assembled garment scene', () => {
  const ms = defaultMeasurementState();
  const cases: Array<[string, string[]]> = [
    ['woven', categories(WOVEN_STYLES)],
    ['crochet', categories(CROCHET_STYLES)],
    ['macrame', categories(MACRAME_STYLES)],
    ['accessory', categories(ACCESSORY_STYLES)],
    ['performance', categories(PERFORMANCE_STYLES)],
    ['hybrid', ['']],
  ];
  for (const [id, cats] of cases) {
    it(`${id}: every category builds a finite, non-empty scene`, () => {
      const t = tab(id);
      for (const cat of cats) {
        const s = t.defaults();
        if (cat) {
          s['category'] = cat;
          t.onChange!('category', s);
        }
        const scene = buildAssembly(generateForTab(t, ms, s));
        expect(scene.items.filter((i) => i.kind === 'shape').length, `${id} / ${cat}`).toBeGreaterThan(0);
        for (const item of scene.items) for (const v of coordinates(item)) expect(Number.isFinite(v), `${id} / ${cat}`).toBe(true);
      }
    });
  }

  it('titles the front and back of a dress and places the back view to the right', () => {
    const t = tab('woven');
    const scene = buildAssembly(generateForTab(t, ms, t.defaults()));
    const titles = scene.items.filter((i): i is Extract<AssemblyItem, { kind: 'title' }> => i.kind === 'title');
    expect(titles.map((x) => x.text)).toEqual(['FRONT ASSEMBLY', 'BACK ASSEMBLY']);
    expect(titles[1]!.x).toBeGreaterThanOrEqual(110);
  });

  it('lays corset panels out as a flat-lay', () => {
    const t = tab('accessory');
    const s = t.defaults();
    s['category'] = 'Corsetry & Waist';
    t.onChange!('category', s);
    const scene = buildAssembly(generateForTab(t, ms, s));
    const first = scene.items[0]!;
    expect(first.kind === 'title' && first.text.startsWith('CORSET FLAT-LAY')).toBe(true);
  });
});
