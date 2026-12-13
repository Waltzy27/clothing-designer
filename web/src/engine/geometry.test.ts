import { describe, expect, it } from 'vitest';
import { cubicBezier, polylineLength } from './geometry';

describe('geometry', () => {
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
