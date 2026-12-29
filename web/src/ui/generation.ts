import { generateAccessoryGarment, generateCrochet, generateHybridGarment, generateMacrame, generatePerformanceGarment, generateWovenKnit } from '../engine/generators';
import { DEFAULT_ACCESSORY_MEASUREMENTS, DEFAULT_MEASUREMENTS } from '../engine/types';
import type { AccessoryMeasurements, BodyMeasurements, GenerationResult } from '../engine/types';
import type { FormState, TabDef } from './formLogic';
import { ACCESSORY_FIELDS, BODY_FIELDS, GRAIN_OPTIONS, PRESET_KEYS, SIZE_PRESETS_CM } from './options';
import type { NumericBodyKey } from './options';

export type Units = 'cm' | 'in';
const IN = 2.54;

export interface MeasurementState {
  units: Units;
  bustMode: string;
  /** Values as shown on screen, in `units`. */
  body: Record<NumericBodyKey, number>;
  accessory: Record<string, number>;
}

export function defaultMeasurementState(): MeasurementState {
  const body = {} as Record<NumericBodyKey, number>;
  for (const [k] of BODY_FIELDS) body[k] = DEFAULT_MEASUREMENTS[k];
  const accessory: Record<string, number> = {};
  for (const [k] of ACCESSORY_FIELDS) accessory[k] = (DEFAULT_ACCESSORY_MEASUREMENTS as unknown as Record<string, number>)[k]!;
  return { units: 'cm', bustMode: DEFAULT_MEASUREMENTS.bustMode, body, accessory };
}

export function readBody(ms: MeasurementState): BodyMeasurements {
  const f = ms.units === 'cm' ? 1 : IN;
  const out = { ...DEFAULT_MEASUREMENTS, bustMode: ms.bustMode } as BodyMeasurements;
  for (const [k] of BODY_FIELDS) (out as unknown as Record<string, number>)[k] = ms.body[k] * f;
  return out;
}

export function readAccessory(ms: MeasurementState): AccessoryMeasurements {
  return { ...DEFAULT_ACCESSORY_MEASUREMENTS, ...ms.accessory } as AccessoryMeasurements;
}

/** Apply measurements given in centimetres (from a project or profile file) to the on-screen state. */
export function applyMeasurementsCm(ms: MeasurementState, body: Partial<BodyMeasurements>, acc?: Partial<AccessoryMeasurements>): void {
  ms.units = 'cm';
  for (const [k] of BODY_FIELDS) {
    const v = body[k];
    if (typeof v === 'number') ms.body[k] = v;
  }
  if (typeof body.bustMode === 'string') ms.bustMode = body.bustMode;
  if (acc) {
    for (const [k] of ACCESSORY_FIELDS) {
      const v = (acc as Record<string, unknown>)[k];
      if (typeof v === 'number') ms.accessory[k] = v;
    }
  }
}

const snakeKey = (k: string): string => k.replace(/[A-Z]/g, (m) => '_' + m.toLowerCase());
const camelKey = (k: string): string => k.replace(/_([a-z0-9])/g, (_m, c: string) => c.toUpperCase());
const mapObject = (o: Record<string, unknown>, f: (k: string) => string): Record<string, unknown> => Object.fromEntries(Object.entries(o).map(([k, v]) => [f(k), v]));

/** A saved measurement profile uses the same keys as the desktop app: body_measurements_cm and accessory_measurements_cm. */
export function profileToJson(ms: MeasurementState): string {
  return JSON.stringify({
    body_measurements_cm: mapObject({ ...readBody(ms) }, snakeKey),
    accessory_measurements_cm: mapObject({ ...readAccessory(ms) }, snakeKey),
  }, null, 2);
}

export function applyProfileJson(ms: MeasurementState, text: string): void {
  const data = JSON.parse(text) as Record<string, Record<string, unknown> | undefined>;
  const body = data['body_measurements_cm'];
  if (!body) throw new Error('This does not look like a measurement profile.');
  applyMeasurementsCm(ms, mapObject(body, camelKey) as Partial<BodyMeasurements>, data['accessory_measurements_cm'] ? (mapObject(data['accessory_measurements_cm']!, camelKey) as Partial<AccessoryMeasurements>) : undefined);
}

export function setUnits(ms: MeasurementState, units: Units): void {
  if (units === ms.units) return;
  const factor = units === 'cm' ? IN : 1 / IN;
  for (const [k] of BODY_FIELDS) ms.body[k] = Math.round(ms.body[k] * factor * 10) / 10;
  ms.units = units;
}

export function applySizePreset(ms: MeasurementState, label: string): void {
  const preset = SIZE_PRESETS_CM[label];
  if (!preset) return;
  const factor = ms.units === 'cm' ? 1 : 1 / IN;
  PRESET_KEYS.forEach((k, i) => {
    ms.body[k as NumericBodyKey] = Math.round(preset[i]! * factor * 10) / 10;
  });
}

/** Turn a tab's form state into the config object the Python generators expect. */
export function buildConfig(tab: TabDef, s: FormState): Record<string, unknown> {
  const cfg: Record<string, unknown> = { ...s };
  if (tab.id === 'woven') {
    cfg['grain_angle'] = GRAIN_OPTIONS[String(s['grain'])] ?? 0;
    delete cfg['grain'];
  }
  return cfg;
}

export function generateForTab(tab: TabDef, ms: MeasurementState, s: FormState): GenerationResult {
  const m = readBody(ms);
  const a = readAccessory(ms);
  const cfg = buildConfig(tab, s);
  switch (tab.id) {
    case 'woven': return generateWovenKnit(m, cfg);
    case 'crochet': return generateCrochet(m, cfg);
    case 'macrame': return generateMacrame(m, cfg);
    case 'hybrid': return generateHybridGarment(m, cfg);
    case 'accessory': return generateAccessoryGarment(m, a, cfg);
    default: return generatePerformanceGarment(m, a, cfg);
  }
}
