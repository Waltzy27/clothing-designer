import { applyPleatsOrScallopsToPiece, generateFlounceOrRuffleForPiece, rotateBodiceDart } from '../engine/drapexd';
import { createCutoutFeature, createHardwareAnchor } from '../engine/factories';
import { recomputeResultTablesAndManifest } from '../engine/generators';
import { computeLiveSeamDeltas, deformPieceSmooth, polylineLength, pyRound } from '../engine/geometry';
import { recomputePieceGeometry } from '../engine/polygon';
import type { GenerationResult, PatternPiece, Point2D } from '../engine/types';

const clonePts = (pts: readonly Point2D[]): Point2D[] => pts.map((p) => [p[0], p[1]] as Point2D);

/** Rebuild a piece's derived geometry, then the manifest and tables for the whole result. */
export function commitPiece(result: GenerationResult, piece: PatternPiece): void {
  recomputePieceGeometry(piece);
  recomputeResultTablesAndManifest(result);
}

// ------------------------------------------------------------------------------------------------ undo / redo
// A snapshot is a deep copy of every piece, so undo also removes added trim pieces and restores overrides, pleats and catenaries.
function captureSnapshot(result: GenerationResult): PatternPiece[] {
  return structuredClone(result.pieces);
}

function restoreSnapshot(result: GenerationResult, snap: PatternPiece[]): void {
  result.pieces = structuredClone(snap);
  for (const p of result.pieces) recomputePieceGeometry(p);
  recomputeResultTablesAndManifest(result);
}

export class EditHistory {
  private undoStack: PatternPiece[][] = [];
  private redoStack: PatternPiece[][] = [];

  clear(): void {
    this.undoStack = [];
    this.redoStack = [];
  }

  /** Call before changing anything. Keeps the last 35 states, like the desktop app. */
  push(result: GenerationResult): void {
    this.undoStack.push(captureSnapshot(result));
    if (this.undoStack.length > 35) this.undoStack.shift();
    this.redoStack = [];
  }

  undo(result: GenerationResult): boolean {
    const snap = this.undoStack.pop();
    if (!snap) return false;
    this.redoStack.push(captureSnapshot(result));
    restoreSnapshot(result, snap);
    return true;
  }

  redo(result: GenerationResult): boolean {
    const snap = this.redoStack.pop();
    if (!snap) return false;
    this.undoStack.push(captureSnapshot(result));
    restoreSnapshot(result, snap);
    return true;
  }
}

// ------------------------------------------------------------------------------------------------ features
function extents(piece: PatternPiece): { minX: number; maxX: number; minY: number; maxY: number } {
  const xs = piece.sewOutline.map((p) => p[0]);
  const ys = piece.sewOutline.map((p) => p[1]);
  return { minX: Math.min(...xs), maxX: Math.max(...xs), minY: Math.min(...ys), maxY: Math.max(...ys) };
}

export function addCutout(
  result: GenerationResult, history: EditHistory, piece: PatternPiece,
  shape: string, widthCm: number, heightCm: number, angleDeg: number, finish: string,
): void {
  history.push(result);
  const { minX, maxX, minY, maxY } = extents(piece);
  let cx = (minX + maxX) * 0.45;
  let cy = (minY + maxY) * 0.45;
  if (shape === 'Side-Waist / Rib') {
    cx = maxX * 0.92;
    cy = (minY + maxY) * 0.55;
  } else if (shape === 'Keyhole') {
    cx = piece.onFold ? 0 : (minX + maxX) * 0.5;
    cy = minY + (maxY - minY) * 0.28;
  }
  piece.cutouts.push(createCutoutFeature({ shape, cxCm: cx, cyCm: cy, widthCm, heightCm, angleDeg, edgeFinish: finish }));
  commitPiece(result, piece);
}

export function clearCutouts(result: GenerationResult, history: EditHistory, piece: PatternPiece): boolean {
  if (piece.cutouts.length === 0) return false;
  history.push(result);
  piece.cutouts = [];
  commitPiece(result, piece);
  return true;
}

export function addHardware(
  result: GenerationResult, history: EditHistory, piece: PatternPiece,
  hwType: string, widthCm: number, heightCm: number, angleDeg: number, count: number, attachmentMode: string,
): void {
  history.push(result);
  const { minX, maxX, minY, maxY } = extents(piece);
  let cx = (minX + maxX) * 0.5;
  let cy = (minY + maxY) * 0.5;
  if (hwType.includes('Metal Neckpiece')) {
    cx = piece.onFold ? 0 : cx;
    cy = minY + 3;
  } else if (hwType.includes('U-Bar')) {
    cx = piece.onFold ? 0 : minX + 1.5;
    cy = minY + (maxY - minY) * 0.35;
  } else if (hwType.includes('Underwire')) {
    cy = maxY - 2.5;
  } else if (hwType.includes('Grommet')) {
    cx = minX + 1.5;
  }
  piece.hardware.push(createHardwareAnchor({ hwType, cxCm: cx, cyCm: cy, widthCm, heightCm, angleDeg, count, attachmentMode }));
  commitPiece(result, piece);
}

export function clearHardware(result: GenerationResult, history: EditHistory, piece: PatternPiece): boolean {
  if (piece.hardware.length === 0) return false;
  history.push(result);
  piece.hardware = [];
  commitPiece(result, piece);
  return true;
}

export function resetPiece(result: GenerationResult, history: EditHistory, piece: PatternPiece): boolean {
  if (piece.originalSewOutline.length === 0) return false;
  history.push(result);
  piece.sewOutline = clonePts(piece.originalSewOutline);
  piece.cutouts = [];
  piece.hardware = [];
  piece.catenaries = [];
  piece.pleatLines = [];
  piece.colorOverride = null;
  piece.weaveOverride = null;
  commitPiece(result, piece);
  return true;
}

// ------------------------------------------------------------------------------------------------ v10 customiser
export const DEFAULT_OVERRIDE = 'Default (Global)';

export function setColorOverride(result: GenerationResult, history: EditHistory, piece: PatternPiece, label: string): boolean {
  const val = label === DEFAULT_OVERRIDE ? null : label;
  if (piece.colorOverride === val) return false;
  history.push(result);
  piece.colorOverride = val;
  recomputeResultTablesAndManifest(result);
  return true;
}

export function setWeaveOverride(result: GenerationResult, history: EditHistory, piece: PatternPiece, label: string): boolean {
  const val = label === DEFAULT_OVERRIDE ? null : label;
  if (piece.weaveOverride === val) return false;
  history.push(result);
  piece.weaveOverride = val;
  recomputeResultTablesAndManifest(result);
  return true;
}

/** Drapes between the last two hardware anchors if there are at least two, otherwise across the upper part of the piece. */
export function addCatenary(result: GenerationResult, history: EditHistory, piece: PatternPiece, sagCm: number, material: string): void {
  history.push(result);
  let p1: Point2D;
  let p2: Point2D;
  if (piece.hardware.length >= 2) {
    const h1 = piece.hardware[piece.hardware.length - 2]!;
    const h2 = piece.hardware[piece.hardware.length - 1]!;
    p1 = [h1.cxCm, h1.cyCm];
    p2 = [h2.cxCm, h2.cyCm];
  } else {
    const { minX, maxX, minY, maxY } = extents(piece);
    const yAnc = minY + (maxY - minY) * 0.25;
    p1 = [minX + (maxX - minX) * 0.15, yAnc];
    p2 = [maxX - (maxX - minX) * 0.15, yAnc];
  }
  piece.catenaries.push({ x1Cm: p1[0], y1Cm: p1[1], x2Cm: p2[0], y2Cm: p2[1], sagCm, material });
  recomputeResultTablesAndManifest(result);
}

export function clearCatenaries(result: GenerationResult, history: EditHistory, piece: PatternPiece): boolean {
  if (piece.catenaries.length === 0) return false;
  history.push(result);
  piece.catenaries = [];
  recomputeResultTablesAndManifest(result);
  return true;
}

export function rotateDart(result: GenerationResult, history: EditHistory, piece: PatternPiece, target: string): void {
  history.push(result);
  rotateBodiceDart(piece, target);
  commitPiece(result, piece);
}

/** Flounces and ruffles add a new support piece; pleats and scallops reshape the selected piece. */
export function applyTrim(result: GenerationResult, history: EditHistory, piece: PatternPiece, mode: string): void {
  history.push(result);
  if (mode.includes('Flounce') || mode.includes('Ruffle')) {
    const added = generateFlounceOrRuffleForPiece(piece, mode);
    if (added) result.pieces.push(added);
  } else {
    applyPleatsOrScallopsToPiece(piece, mode);
    recomputePieceGeometry(piece);
  }
  recomputeResultTablesAndManifest(result);
}

// ------------------------------------------------------------------------------------------------ dragging
export interface NodeDrag {
  piece: PatternPiece;
  base: Point2D[];
  controlIndices: number[];
  ctrlPos: number;
  start: Point2D;
  foldLocked: boolean;
}

export function beginNodeDrag(piece: PatternPiece, controlIndices: number[], ctrlPos: number): NodeDrag {
  const v = piece.sewOutline[controlIndices[ctrlPos]!]!;
  return {
    piece,
    base: clonePts(piece.sewOutline),
    controlIndices,
    ctrlPos,
    start: v,
    foldLocked: piece.onFold && Math.abs(v[0]) < 0.05,
  };
}

const snapHalf = (v: number): number => pyRound(v * 2) / 2;

export function updateSeamLengths(piece: PatternPiece): void {
  for (const [label, range] of Object.entries(piece.seamIndexRanges)) {
    const [i0, i1] = range;
    if (i0 >= 0 && i0 < i1 && i1 < piece.sewOutline.length) piece.seamLengths[label] = polylineLength(piece.sewOutline.slice(i0, i1 + 1));
  }
}

/** Move a node to (x, y) in piece coordinates; the neighbouring outline follows with a cosine falloff. */
export function moveNode(drag: NodeDrag, x: number, y: number, snap: boolean): { pt: Point2D; delta: Point2D } {
  let nx = snap ? snapHalf(x) : x;
  const ny = snap ? snapHalf(y) : y;
  if (drag.foldLocked) nx = 0;
  else if (drag.piece.onFold) nx = Math.max(0, nx);
  const dx = nx - drag.start[0];
  const dy = ny - drag.start[1];
  drag.piece.sewOutline = deformPieceSmooth(drag.base, drag.controlIndices, drag.ctrlPos, dx, dy, drag.piece.onFold);
  updateSeamLengths(drag.piece);
  return { pt: [nx, ny], delta: [dx, dy] };
}

export function moveFeature(feature: { cxCm: number; cyCm: number }, x: number, y: number, snap: boolean): Point2D {
  const nx = snap ? snapHalf(x) : x;
  const ny = snap ? snapHalf(y) : y;
  feature.cxCm = nx;
  feature.cyCm = ny;
  return [nx, ny];
}

// ------------------------------------------------------------------------------------------------ status line
export function buildHud(result: GenerationResult, selected: PatternPiece | null, activeInfo: string, editMode: boolean): { text: string; warn: boolean } {
  const parts: string[] = [];
  let warn = false;
  if (activeInfo) parts.push(activeInfo);
  else if (editMode && selected) parts.push(`Selected: ${selected.name} (Blue=Node • Gold=Fold/Hardware • Red=Cutout)`);
  for (const [name, a, b] of computeLiveSeamDeltas(result.pieces).slice(0, 3)) {
    const diff = a - b;
    if (Math.abs(diff) > 0.6 && !name.includes('Sleeve')) warn = true;
    parts.push(`${name}: ${a.toFixed(1)}/${b.toFixed(1)} cm (Δ${diff >= 0 ? '+' : ''}${diff.toFixed(1)})`);
  }
  return { text: parts.join('   |   '), warn };
}
