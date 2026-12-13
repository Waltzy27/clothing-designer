import type { CutoutFeature, GenerationResult, HardwareAnchor } from './types';

export function createGenerationResult(
  init: Pick<GenerationResult, 'discipline' | 'styleTitle' | 'pieces' | 'seamMapText'> & Partial<GenerationResult>,
): GenerationResult {
  return { craftTableHeaders: [], craftTableRows: [], craftSummary: '', vizParams: {}, ...init };
}

export function createCutoutFeature(
  init: Pick<CutoutFeature, 'shape' | 'cxCm' | 'cyCm'> & Partial<CutoutFeature>,
): CutoutFeature {
  return { widthCm: 6.0, heightCm: 9.0, angleDeg: 0.0, edgeFinish: 'Bias Binding', ...init };
}

export function createHardwareAnchor(
  init: Pick<HardwareAnchor, 'hwType' | 'cxCm' | 'cyCm'> & Partial<HardwareAnchor>,
): HardwareAnchor {
  return {
    widthCm: 12.0,
    heightCm: 3.0,
    angleDeg: 0.0,
    count: 6,
    attachmentMode: 'Loop / Casing Tab (+2.5 cm)',
    ...init,
  };
}
