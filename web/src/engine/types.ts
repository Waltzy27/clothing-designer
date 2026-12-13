export type Point2D = readonly [number, number];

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
