import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';
import {
  computeLiveSeamDeltas,
  cubicBezier,
  dedupeClosedRing,
  deformPieceSmooth,
  extractControlIndices,
  generateHardwareGeometry,
  makeGrainline,
  polylineLength,
} from './geometry';
import type { HardwareAnchor, Point2D } from './types';

function expectClose(actual: unknown, expected: unknown, path = '', tol = 1e-9): void {
  if (typeof expected === 'number') {
    expect(typeof actual, path).toBe('number');
    expect(Math.abs((actual as number) - expected), path).toBeLessThanOrEqual(tol);
  } else if (Array.isArray(expected)) {
    expect(Array.isArray(actual), path).toBe(true);
    const a = actual as unknown[];
    expect(a.length, path).toBe(expected.length);
    expected.forEach((e, i) => expectClose(a[i], e, `${path}[${i}]`, tol));
  } else {
    expect(actual, path).toEqual(expected);
  }
}

describe('geometry basics', () => {
  it('cubicBezier hits its endpoints and returns n points', () => {
    const pts = cubicBezier([0, 0], [1, 2], [3, 2], [4, 0], 10);
    expect(pts).toHaveLength(10);
    expect(pts[0]).toEqual([0, 0]);
    expect(pts[9]![0]).toBeCloseTo(4);
    expect(pts[9]![1]).toBeCloseTo(0);
  });

  it('polylineLength sums segment lengths', () => {
    expect(polylineLength([[0, 0], [3, 4], [3, 10]])).toBeCloseTo(11);
  });
});

const fixturePath = fileURLToPath(new URL('../../fixtures/geometry.json', import.meta.url));
const hasFixtures = existsSync(fixturePath);
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const fx: any = hasFixtures ? JSON.parse(readFileSync(fixturePath, 'utf8')) : {};

describe.skipIf(!hasFixtures)('parity with the Python engine', () => {
  it('cubicBezier', () => {
    for (const c of fx.bezier) expectClose(cubicBezier(c.p0, c.p1, c.p2, c.p3, c.n), c.out, 'bezier');
  });

  it('makeGrainline', () => {
    for (const c of fx.grainline) expectClose(makeGrainline(c.pts as Point2D[], c.angle), c.out, 'grainline');
  });

  it('dedupeClosedRing', () => {
    for (const c of fx.dedupe) expectClose(dedupeClosedRing(c.pts as Point2D[]), c.out, 'dedupe');
  });

  it('extractControlIndices and deformPieceSmooth', () => {
    expect(fx.deform.length).toBeGreaterThan(5);
    for (const c of fx.deform) {
      expect(extractControlIndices(c.sewOutline), c.name).toEqual(c.controlIndices);
      for (const d of c.deforms) {
        const out = deformPieceSmooth(c.sewOutline, c.controlIndices, d.ctrlPos, 1.3, -0.7, c.onFold);
        expectClose(out, d.out, `${c.name} pos ${d.ctrlPos}`);
      }
    }
  });

  it('generateHardwareGeometry', () => {
    expect(fx.hardware.length).toBe(24);
    for (const c of fx.hardware) {
      const r = generateHardwareGeometry(c.hw as HardwareAnchor);
      expectClose(r.lines, c.lines, `${c.hw.hwType} lines`);
      expectClose(r.drills, c.drills, `${c.hw.hwType} drills`);
    }
  });

  it('computeLiveSeamDeltas', () => {
    expect(fx.seamDeltas.length).toBeGreaterThan(5);
    for (const c of fx.seamDeltas) expectClose(computeLiveSeamDeltas(c.pieces), c.out, c.case);
  });
});
