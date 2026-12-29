export type Point2D = readonly [number, number];
export type Notch = readonly [number, number, number, number];
/** A pleat fold line: start, end, and "M" (mountain) or "V" (valley). */
export type PleatLine = readonly [Point2D, Point2D, string];

export interface CutoutFeature {
  shape: string;
  cxCm: number;
  cyCm: number;
  widthCm: number;
  heightCm: number;
  angleDeg: number;
  edgeFinish: string;
}

export interface HardwareAnchor {
  hwType: string;
  cxCm: number;
  cyCm: number;
  widthCm: number;
  heightCm: number;
  angleDeg: number;
  count: number;
  attachmentMode: string;
}

/** A chain, pearl swag or cord hung between two points; the sag follows a catenary curve. */
export interface CatenaryDrape {
  x1Cm: number;
  y1Cm: number;
  x2Cm: number;
  y2Cm: number;
  sagCm: number;
  material: string;
}

export interface BodyMeasurements {
  bustMode: string;
  highBust: number;
  fullBust: number;
  underbust: number;
  waist: number;
  highHip: number;
  fullHip: number;
  shoulderWidth: number;
  acrossFront: number;
  acrossBack: number;
  apexToApex: number;
  bustDepth: number;
  frontWaistLen: number;
  backWaistLen: number;
  waistToHip: number;
  waistToKnee: number;
  waistToFloor: number;
  armLen: number;
  bicep: number;
  wrist: number;
  neckBase: number;
  torsoGirth: number;
  crotchLength: number;
  gussetWidth: number;
}

export const DEFAULT_MEASUREMENTS: BodyMeasurements = {
  bustMode: 'High + Full Bust (Recommended)',
  highBust: 86,
  fullBust: 92,
  underbust: 76,
  waist: 70,
  highHip: 88,
  fullHip: 98,
  shoulderWidth: 39,
  acrossFront: 34,
  acrossBack: 35.5,
  apexToApex: 19,
  bustDepth: 26.5,
  frontWaistLen: 43,
  backWaistLen: 41,
  waistToHip: 21,
  waistToKnee: 58,
  waistToFloor: 104,
  armLen: 59,
  bicep: 29,
  wrist: 16,
  neckBase: 37,
  torsoGirth: 152,
  crotchLength: 64,
  gussetWidth: 6.5,
};

export function frameBust(m: BodyMeasurements): number {
  return m.bustMode.startsWith('High') ? m.highBust : m.fullBust;
}

export function cupDiffCm(m: BodyMeasurements): number {
  return m.bustMode.startsWith('High') ? Math.max(0, m.fullBust - m.highBust) : 5;
}

export function estimatedCupLabel(m: BodyMeasurements): string {
  const diffIn = cupDiffCm(m) / 2.54;
  if (diffIn < 1) return 'AA/A';
  if (diffIn < 2) return 'A/B';
  if (diffIn < 3) return 'B/C';
  if (diffIn < 4) return 'C/D';
  if (diffIn < 5) return 'DD/E';
  if (diffIn < 6) return 'F/G';
  return 'G+';
}

export interface AccessoryMeasurements {
  palmGirth: number;
  middleFingerLen: number;
  forearmGirth: number;
  gloveLenFromWrist: number;
  thighGirth: number;
  kneeGirth: number;
  calfGirth: number;
  ankleGirth: number;
  inseamLen: number;
  crotchDepth: number;
  headCirc: number;
  crownDepth: number;
  brimWidth: number;
  capeLen: number;
  veilLen: number;
  waistReduction: number;
  corsetPanels: number;
}

export const DEFAULT_ACCESSORY_MEASUREMENTS: AccessoryMeasurements = {
  palmGirth: 18.5,
  middleFingerLen: 7.8,
  forearmGirth: 24,
  gloveLenFromWrist: 42,
  thighGirth: 56,
  kneeGirth: 36,
  calfGirth: 35,
  ankleGirth: 22,
  inseamLen: 78,
  crotchDepth: 27,
  headCirc: 56,
  crownDepth: 18.5,
  brimWidth: 10,
  capeLen: 110,
  veilLen: 180,
  waistReduction: 8,
  corsetPanels: 10,
};

export interface PatternPiece {
  name: string;
  category: string;
  cutQty: string;
  onFold: boolean;
  sewOutline: Point2D[];
  cutOutline: Point2D[];
  darts: Point2D[][];
  internalLines: Point2D[][];
  notches: Notch[];
  drillHoles: Point2D[];
  grainline: readonly [Point2D, Point2D] | null;
  foldLine: readonly [Point2D, Point2D] | null;
  notes: string;
  seamLengths: Record<string, number>;
  seamIndexRanges: Record<string, readonly [number, number]>;
  role: string;
  saCm: number;
  grainAngle: number;
  originalSewOutline: Point2D[];
  cutouts: CutoutFeature[];
  hardware: HardwareAnchor[];
  effectiveSewOutline: Point2D[];
  computedHoles: Point2D[][];
  computedCutHoles: Point2D[][];
  hwInternalLines: Point2D[][];
  hwDrillHoles: Point2D[];
  isFullWidth: boolean;
  craftOverride: string | null;
  vizOverride: Record<string, unknown> | null;
  colorOverride: string | null;
  weaveOverride: string | null;
  catenaries: CatenaryDrape[];
  pleatLines: PleatLine[];
}

export type PieceInit = Pick<PatternPiece, 'name' | 'category' | 'cutQty' | 'onFold' | 'sewOutline'> &
  Partial<PatternPiece>;

export function createPatternPiece(init: PieceInit): PatternPiece {
  const piece: PatternPiece = {
    cutOutline: [],
    darts: [],
    internalLines: [],
    notches: [],
    drillHoles: [],
    grainline: null,
    foldLine: null,
    notes: '',
    seamLengths: {},
    seamIndexRanges: {},
    role: '',
    saCm: 1.5,
    grainAngle: 0,
    originalSewOutline: [],
    cutouts: [],
    hardware: [],
    effectiveSewOutline: [],
    computedHoles: [],
    computedCutHoles: [],
    hwInternalLines: [],
    hwDrillHoles: [],
    isFullWidth: false,
    craftOverride: null,
    vizOverride: null,
    colorOverride: null,
    weaveOverride: null,
    catenaries: [],
    pleatLines: [],
    ...init,
  };
  if (piece.originalSewOutline.length === 0 && piece.sewOutline.length > 0) {
    piece.originalSewOutline = [...piece.sewOutline];
  }
  if (piece.effectiveSewOutline.length === 0 && piece.sewOutline.length > 0) {
    piece.effectiveSewOutline = [...piece.sewOutline];
  }
  return piece;
}

export interface GenerationResult {
  discipline: string;
  styleTitle: string;
  pieces: PatternPiece[];
  seamMapText: string;
  craftTableHeaders: string[];
  craftTableRows: string[][];
  craftSummary: string;
  vizParams: Record<string, unknown>;
}
