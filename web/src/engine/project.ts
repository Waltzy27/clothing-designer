import { createGenerationResult } from './factories';
import { recomputeResultTablesAndManifest } from './generators';
import { recomputePieceGeometry } from './polygon';
import { createPatternPiece } from './types';
import type {
  AccessoryMeasurements, BodyMeasurements, CatenaryDrape, CutoutFeature, GenerationResult, HardwareAnchor, PatternPiece, Point2D,
} from './types';

/* Project files use the same JSON layout (schema_version 3, snake_case keys) as the Python desktop app, so a project saved in
   either version opens in the other. */

type Json = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

export const PROJECT_SCHEMA_VERSION = 3;

const snake = (k: string): string => k.replace(/[A-Z]/g, (m) => '_' + m.toLowerCase());
const camel = (k: string): string => k.replace(/_([a-z0-9])/g, (_m, c: string) => c.toUpperCase());

function mapKeys(o: Record<string, unknown>, f: (k: string) => string): Json {
  const out: Json = {};
  for (const [k, v] of Object.entries(o)) out[f(k)] = v;
  return out;
}

const pt2 = (p: readonly number[]): Point2D => [Number(p[0]), Number(p[1])];
const ring = (r: readonly (readonly number[])[]): Point2D[] => r.map(pt2);

export function serializePiece(p: PatternPiece): Json {
  return {
    name: p.name, category: p.category, cut_qty: p.cutQty, on_fold: p.onFold,
    sew_outline: p.sewOutline.map(([x, y]) => [x, y]),
    original_sew_outline: p.originalSewOutline.map(([x, y]) => [x, y]),
    darts: p.darts.map((d) => d.map(([x, y]) => [x, y])),
    internal_lines: p.internalLines.map((l) => l.map(([x, y]) => [x, y])),
    notches: p.notches.map((n) => [...n]),
    drill_holes: p.drillHoles.map(([x, y]) => [x, y]),
    notes: p.notes, seam_lengths: p.seamLengths,
    seam_index_ranges: Object.fromEntries(Object.entries(p.seamIndexRanges).map(([k, v]) => [k, [...v]])),
    role: p.role, sa_cm: p.saCm, grain_angle: p.grainAngle,
    is_full_width: p.isFullWidth, craft_override: p.craftOverride, viz_override: p.vizOverride,
    color_override: p.colorOverride, weave_override: p.weaveOverride,
    cutouts: p.cutouts.map((c) => mapKeys({ ...c }, snake)),
    hardware: p.hardware.map((h) => mapKeys({ ...h }, snake)),
    catenaries: p.catenaries.map((c) => mapKeys({ ...c }, snake)),
    pleat_lines: p.pleatLines.map(([a, b, mv]) => [[...a], [...b], mv]),
  };
}

export function deserializePiece(d: Json): PatternPiece {
  const sew = ring(d['sew_outline']);
  const p = createPatternPiece({
    name: d['name'], category: d['category'], cutQty: d['cut_qty'], onFold: Boolean(d['on_fold']),
    sewOutline: sew,
    originalSewOutline: ring(d['original_sew_outline'] ?? d['sew_outline']),
    darts: (d['darts'] ?? []).map(ring),
    internalLines: (d['internal_lines'] ?? []).map(ring),
    notches: (d['notches'] ?? []).map((n: number[]) => [Number(n[0]), Number(n[1]), Number(n[2]), Number(n[3])] as const),
    drillHoles: ring(d['drill_holes'] ?? []),
    notes: d['notes'] ?? '',
    seamLengths: d['seam_lengths'] ?? {},
    seamIndexRanges: Object.fromEntries(Object.entries<number[]>(d['seam_index_ranges'] ?? {}).map(([k, v]) => [k, [Math.trunc(v[0]!), Math.trunc(v[1]!)] as const])),
    role: d['role'] ?? '',
    saCm: Number(d['sa_cm'] ?? 1.5),
    grainAngle: Number(d['grain_angle'] ?? 0),
    isFullWidth: Boolean(d['is_full_width'] ?? false),
    craftOverride: d['craft_override'] ?? null,
    vizOverride: d['viz_override'] ?? null,
    colorOverride: d['color_override'] ?? null,
    weaveOverride: d['weave_override'] ?? null,
    cutouts: (d['cutouts'] ?? []).map((c: Json) => mapKeys(c, camel) as CutoutFeature),
    hardware: (d['hardware'] ?? []).map((h: Json) => mapKeys(h, camel) as HardwareAnchor),
    catenaries: (d['catenaries'] ?? []).map((c: Json) => mapKeys(c, camel) as CatenaryDrape),
    pleatLines: (d['pleat_lines'] ?? []).map((pl: [number[], number[], string]) => [pt2(pl[0]), pt2(pl[1]), String(pl[2])] as const),
  });
  recomputePieceGeometry(p);
  return p;
}

/** Python: save_project_json, returning the file text instead of writing it. */
export function saveProjectJson(body: BodyMeasurements, acc: AccessoryMeasurements, uiState: Json, result: GenerationResult): string {
  const payload = {
    schema_version: PROJECT_SCHEMA_VERSION,
    body_measurements_cm: mapKeys({ ...body }, snake),
    accessory_measurements_cm: mapKeys({ ...acc }, snake),
    ui_state: uiState,
    result: {
      discipline: result.discipline,
      style_title: result.styleTitle,
      viz_params: result.vizParams,
      pieces: result.pieces.map(serializePiece),
    },
  };
  return JSON.stringify(payload, null, 2);
}

export interface LoadedProject {
  schemaVersion: number;
  body: BodyMeasurements;
  accessory: AccessoryMeasurements;
  uiState: Json;
  result: GenerationResult;
}

/** Python: load_project_json, taking the file text. Throws a readable error if the file is not a project. */
export function loadProjectJson(text: string): LoadedProject {
  let data: Json;
  try {
    data = JSON.parse(text) as Json;
  } catch {
    throw new Error('This file is not valid JSON.');
  }
  const res = data['result'];
  if (!res || !Array.isArray(res['pieces']) || typeof data['body_measurements_cm'] !== 'object') {
    throw new Error('This does not look like a Clothing Designer project file.');
  }
  const pieces = (res['pieces'] as Json[]).map(deserializePiece);
  const result = createGenerationResult({
    discipline: res['discipline'], styleTitle: res['style_title'], pieces, seamMapText: '', vizParams: res['viz_params'] ?? {},
  });
  recomputeResultTablesAndManifest(result);
  return {
    schemaVersion: Number(data['schema_version'] ?? 0),
    body: mapKeys(data['body_measurements_cm'], camel) as BodyMeasurements,
    accessory: mapKeys(data['accessory_measurements_cm'] ?? {}, camel) as AccessoryMeasurements,
    uiState: data['ui_state'] ?? {},
    result,
  };
}
