import { describe, expect, it } from 'vitest';
import { extractControlIndices } from '../engine/geometry';
import { generateWovenKnit } from '../engine/generators';
import { DEFAULT_MEASUREMENTS } from '../engine/types';
import type { GenerationResult, PatternPiece } from '../engine/types';
import {
  EditHistory, addCatenary, addCutout, addHardware, applyTrim, beginNodeDrag, buildHud, clearCatenaries, clearCutouts, clearHardware, commitPiece,
  moveFeature, moveNode, resetPiece, rotateDart, setColorOverride, setWeaveOverride,
} from './editing';

/* eslint-disable @typescript-eslint/no-explicit-any */
const dress: any = {
  occasion: 'Casual / Everyday', fabric: 'Cotton Poplin (Crisp Woven)', category: 'Dresses', style: 'A-Line Dress',
  neckline: 'Scoop', sleeve: 'Short', length: 'Midi', closure: 'Invisible Side Zip', strap: 'Fixed Wide Straps',
  coverage: 'Full Coverage', grain_angle: 0, sa_cm: 1.5, custom_ease: 0, pockets: false,
  princess_mode: 'Standard Darts (No Split)', skirt_mod: 'Standard Hem',
};

function fresh(): { result: GenerationResult; piece: PatternPiece; history: EditHistory } {
  const result = generateWovenKnit(DEFAULT_MEASUREMENTS, dress);
  return { result, piece: result.pieces[0]!, history: new EditHistory() };
}

describe('cutouts and hardware', () => {
  it('adds, clears and undoes a cutout, updating the manifest', () => {
    const { result, piece, history } = fresh();
    expect(result.seamMapText).not.toContain('Keyhole');
    addCutout(result, history, piece, 'Keyhole', 6, 9, 0, 'Bias Binding');
    expect(piece.cutouts).toHaveLength(1);
    expect(result.seamMapText).toContain('Keyhole');
    expect(history.undo(result)).toBe(true);
    expect(result.pieces[0]!.cutouts).toHaveLength(0);
    expect(result.seamMapText).not.toContain('Keyhole');
    expect(history.redo(result)).toBe(true);
    expect(result.pieces[0]!.cutouts).toHaveLength(1);
    expect(clearCutouts(result, history, result.pieces[0]!)).toBe(true);
    expect(clearCutouts(result, history, result.pieces[0]!)).toBe(false);
  });

  it('places a collar bar on the fold and builds its geometry', () => {
    const { result, piece, history } = fresh();
    addHardware(result, history, piece, 'Metal Neckpiece / Collar Bar', 12, 3, 0, 6, 'Loop / Casing Tab (+2.5 cm)');
    expect(piece.hardware[0]!.cxCm).toBe(0);
    expect(piece.hwInternalLines).toHaveLength(2);
    expect(piece.hwDrillHoles).toHaveLength(2);
    expect(result.seamMapText).toContain('Neckpiece');
    expect(clearHardware(result, history, piece)).toBe(true);
    expect(piece.hwInternalLines).toHaveLength(0);
  });
});

describe('node dragging', () => {
  it('moves a node by the requested amount and undo restores the outline', () => {
    const { result, piece, history } = fresh();
    const before = piece.sewOutline.map((p) => [p[0], p[1]]);
    const idx = extractControlIndices(piece.sewOutline);
    const pos = 1;
    const v = piece.sewOutline[idx[pos]!]!;
    history.push(result);
    const drag = beginNodeDrag(piece, idx, pos);
    const moved = moveNode(drag, v[0] + 1, v[1] + 1, false);
    commitPiece(result, piece);
    expect(moved.delta[0]).toBeCloseTo(1, 9);
    expect(piece.sewOutline[idx[pos]!]![0]).toBeCloseTo(v[0] + 1, 9);
    expect(piece.sewOutline[idx[pos]!]![1]).toBeCloseTo(v[1] + 1, 9);
    expect(history.undo(result)).toBe(true);
    expect(result.pieces[0]!.sewOutline.map((p) => [p[0], p[1]])).toEqual(before);
  });

  it('keeps nodes on the fold line locked to x = 0 and snaps to half a centimetre', () => {
    const { piece } = fresh();
    const idx = extractControlIndices(piece.sewOutline);
    const locked = idx.findIndex((i) => Math.abs(piece.sewOutline[i]![0]) < 0.05);
    expect(locked).toBeGreaterThanOrEqual(0);
    const drag = beginNodeDrag(piece, idx, locked);
    expect(drag.foldLocked).toBe(true);
    const r = moveNode(drag, 5, 3.3, true);
    expect(r.pt[0]).toBe(0);
    expect(r.pt[1]).toBe(3.5);
  });

  it('moves a feature with snapping', () => {
    const f = { cxCm: 0, cyCm: 0 };
    expect(moveFeature(f, 2.3, 4.8, true)).toEqual([2.5, 5]);
    expect(f.cxCm).toBe(2.5);
  });

  it('resets a piece to its generated outline and clears the v10 extras', () => {
    const { result, piece, history } = fresh();
    const original = piece.originalSewOutline.map((p) => [p[0], p[1]]);
    const idx = extractControlIndices(piece.sewOutline);
    const drag = beginNodeDrag(piece, idx, 2);
    moveNode(drag, piece.sewOutline[idx[2]!]![0] + 2, piece.sewOutline[idx[2]!]![1], false);
    addCutout(result, history, piece, 'Oval', 5, 7, 0, 'Bias Binding');
    addCatenary(result, history, piece, 6, 'Metal Chain');
    setColorOverride(result, history, piece, 'Ocean Teal');
    expect(resetPiece(result, history, piece)).toBe(true);
    expect(piece.sewOutline.map((p) => [p[0], p[1]])).toEqual(original);
    expect(piece.cutouts).toHaveLength(0);
    expect(piece.catenaries).toHaveLength(0);
    expect(piece.colorOverride).toBeNull();
  });
});

describe('v10 customiser', () => {
  it('drapes a catenary, lists it in the BOM, and clears it', () => {
    const { result, piece, history } = fresh();
    addCatenary(result, history, piece, 7, 'Pearl Swag');
    expect(piece.catenaries).toHaveLength(1);
    expect(result.seamMapText).toContain('Catenary Pearl Swag');
    expect(clearCatenaries(result, history, piece)).toBe(true);
    expect(result.seamMapText).not.toContain('Catenary');
    expect(history.undo(result)).toBe(true);
    expect(result.pieces[0]!.catenaries).toHaveLength(1);
  });

  it('sets and clears per-piece colour and weave overrides', () => {
    const { result, piece, history } = fresh();
    expect(setColorOverride(result, history, piece, 'Default (Global)')).toBe(false);
    expect(setColorOverride(result, history, piece, 'Crimson Red')).toBe(true);
    expect(setWeaveOverride(result, history, piece, 'Sheer Power Mesh')).toBe(true);
    expect(result.seamMapText).toContain('Crimson Red');
    expect(result.seamMapText).toContain('Sheer Power Mesh');
    expect(setColorOverride(result, history, piece, 'Default (Global)')).toBe(true);
    expect(piece.colorOverride).toBeNull();
  });

  it('rotates a dart and records the note', () => {
    const { result, piece, history } = fresh();
    rotateDart(result, history, piece, 'Shoulder Dart');
    expect(piece.notes).toBe('Rotated to Shoulder Dart');
    expect(piece.darts).toHaveLength(1);
  });

  it('adds a flounce as a new support piece, and undo removes it', () => {
    const { result, piece, history } = fresh();
    const count = result.pieces.length;
    applyTrim(result, history, piece, 'Add Circular Spiral Flounce');
    expect(result.pieces).toHaveLength(count + 1);
    expect(result.pieces[count]!.name).toContain('Circular Flounce');
    expect(history.undo(result)).toBe(true);
    expect(result.pieces).toHaveLength(count);
  });

  it('expands a piece into pleats with mountain and valley lines', () => {
    const { result, piece, history } = fresh();
    applyTrim(result, history, piece, 'Expand Into Knife Pleats (2.2x)');
    expect(piece.pleatLines.length).toBeGreaterThan(4);
    expect(piece.pleatLines.some((l) => l[2] === 'M')).toBe(true);
    expect(piece.pleatLines.some((l) => l[2] === 'V')).toBe(true);
  });
});

describe('status line', () => {
  it('shows the selected piece and mating-seam checks', () => {
    const { result, piece } = fresh();
    const hud = buildHud(result, piece, '', true);
    expect(hud.text).toContain('Selected: Front Bodice');
    expect(hud.text).toContain('Bodice Side (F vs B)');
    expect(buildHud(result, piece, 'Dragging', true).text.startsWith('Dragging')).toBe(true);
  });
});
