import { describe, expect, it } from 'vitest';
import { boundsOf, offsetRing, shapeArea, signedArea } from './clip';
import { cutoutPerimeter, offsetPolygon, recomputePieceGeometry } from './polygon';
import { createPatternPiece } from './types';
import type { Point2D } from './types';

const square = (w: number, h: number): Point2D[] => [[0, 0], [w, 0], [w, h], [0, h], [0, 0]];
const area = (r: readonly Point2D[]): number => Math.abs(signedArea(r));

describe('polygon layer', () => {
  it('offsets a square outward with mitre corners', () => {
    const out = offsetPolygon(square(10, 10), 1);
    expect(area(out)).toBeCloseTo(144, 1);
  });

  it('returns the input when the allowance is ~0', () => {
    expect(offsetPolygon(square(10, 10), 0)).toHaveLength(5);
  });

  it('clips the offset to the fold line', () => {
    const out = offsetPolygon([[0, 0], [5, 0], [5, 10], [0, 10], [0, 0]], 1, true);
    expect(Math.min(...out.map((p) => p[0]))).toBeGreaterThanOrEqual(-1e-6);
    expect(area(out)).toBeCloseTo(72, 1);
  });

  it('limits the mitre at a sharp corner like shapely does', () => {
    // Expected values come from shapely: Polygon(...).buffer(1, join_style=2, mitre_limit=2.5)
    const out = offsetPolygon([[0, 0], [20, 0], [20, 5.36], [0, 0]], 1);
    const b = boundsOf(out);
    expect(Math.abs(area(out) - 106.058) / 106.058).toBeLessThan(0.005);
    expect(b.minX).toBeCloseTo(-2.567, 1);
    expect(b.maxX).toBeCloseTo(21, 1);
    expect(b.maxY).toBeCloseTo(6.663, 1);
  });

  it('offsets a concave L-shape', () => {
    const out = offsetPolygon([[0, 0], [10, 0], [10, 4], [4, 4], [4, 10], [0, 10], [0, 0]], 1);
    expect(Math.abs(area(out) - 108) / 108).toBeLessThan(0.005);
  });

  it('shrinks a ring inward', () => {
    const shapes = offsetRing([[0, 0], [10, 0], [10, 10], [0, 10]], -1.5, 5);
    expect(shapes).toHaveLength(1);
    expect(shapeArea(shapes[0]!)).toBeCloseTo(49, 1);
  });

  it('cuts a hole for an oval cutout and rebuilds the allowance outline', () => {
    const p = createPatternPiece({
      name: 'Test',
      category: 'Main',
      cutQty: 'Cut 1',
      onFold: false,
      sewOutline: [[0, 0], [30, 0], [30, 40], [0, 40], [0, 0]],
      cutouts: [{ shape: 'Oval', cxCm: 15, cyCm: 20, widthCm: 6, heightCm: 8, angleDeg: 0, edgeFinish: 'Bias Binding' }],
    });
    recomputePieceGeometry(p);
    expect(p.computedHoles).toHaveLength(1);
    expect(p.computedCutHoles).toHaveLength(1);
    expect(p.cutOutline.length).toBeGreaterThan(3);
  });

  it('measures a cutout perimeter', () => {
    const per = cutoutPerimeter({ shape: 'Oval', cxCm: 0, cyCm: 0, widthCm: 6, heightCm: 6, angleDeg: 0, edgeFinish: '' });
    expect(per).toBeCloseTo(2 * Math.PI * 3, 0);
  });
});
