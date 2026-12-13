import {
  ACCESSORY_STYLES, BOTTOM_COVERAGES, COMPRESSION_LEVELS, CROCHET_STITCH_PATTERNS, CROCHET_STYLES, FABRIC_PROFILES,
  GARMENT_CLOSURES, HYBRID_GARMENT_BASES, MACRAME_STYLES, PERFORMANCE_STYLES, STRAP_OPTIONS, SWIM_INTIMATE_FASTENINGS,
  WOVEN_OCCASIONS, WOVEN_STYLES,
} from '../engine/catalogs';
import {
  ADVANCED_SLEEVES, CRAFTS, GRAIN_OPTIONS, HYBRID_NECKLINES, KNOT_TYPES, PRINCESS_MODES, SKIRT_MODIFIERS, WOVEN_NECKLINES,
} from './options';

export type FormValue = string | number | boolean;
export type FormState = Record<string, FormValue>;

export interface FieldDef {
  key: string;
  label: string;
  type: 'select' | 'number' | 'checkbox';
  options?: (s: FormState) => string[];
  min?: number;
  max?: number;
  step?: number;
  suffix?: string;
  enabled?: (s: FormState) => boolean;
}

export interface TabDef {
  id: 'woven' | 'crochet' | 'macrame' | 'hybrid' | 'accessory' | 'performance';
  title: string;
  heading: string;
  fields: FieldDef[];
  defaults: () => FormState;
  /** Called after a field changes; may rewrite other fields (like the Python GUI's dependent dropdowns). */
  onChange?: (key: string, s: FormState) => void;
}

const keys = (o: unknown): string[] => Object.keys(o as Record<string, unknown>);
const list = (o: unknown): string[] => o as string[];
const SWIM_INT = ['Swimwear & Bikinis', 'Underwear & Intimates'];

/** Make sure every select holds a value that exists in its option list. */
export function normalize(tab: TabDef, s: FormState): void {
  for (const f of tab.fields) {
    if (f.type !== 'select' || !f.options) continue;
    const opts = f.options(s);
    if (!opts.includes(String(s[f.key]))) s[f.key] = opts[0] ?? '';
  }
}

// ------------------------------------------------------------------------------------------------ woven
const wovenLengths = (s: FormState): string[] =>
  s['category'] === 'Tops'
    ? ['Bralette / Crop', 'Natural Waist', 'High-Hip', 'Low-Hip', 'Tunic']
    : ['Micro-Mini', 'Mini', 'Knee', 'Midi', 'Maxi', 'Floor / Gala'];
const isSwimInt = (s: FormState): boolean => SWIM_INT.includes(String(s['category']));

function applyWovenCategory(s: FormState): void {
  const cat = String(s['category']);
  s['style'] = list((WOVEN_STYLES as Record<string, unknown>)[cat])[0]!;
  s['closure'] = (isSwimInt(s) ? list(SWIM_INTIMATE_FASTENINGS) : list(GARMENT_CLOSURES))[0]!;
  if (cat === 'Swimwear & Bikinis') {
    s['fabric'] = 'Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)';
    s['occasion'] = 'Beach / Resort / Swim';
    s['sa_cm'] = 0.8;
  } else if (cat === 'Underwear & Intimates') {
    s['fabric'] = 'Cotton Jersey (2-Way Knit, -8% Ease)';
    s['occasion'] = 'Loungewear / Intimates';
    s['sa_cm'] = 0.7;
  } else {
    s['sa_cm'] = 1.5;
    s['length'] = cat === 'Tops' ? 'High-Hip' : 'Knee';
  }
}

export const WOVEN_TAB: TabDef = {
  id: 'woven',
  title: '1. Woven',
  heading: 'Woven, Knit, Swimwear & Tailoring Studio',
  fields: [
    { key: 'category', label: 'Category', type: 'select', options: () => keys(WOVEN_STYLES) },
    { key: 'style', label: 'Style', type: 'select', options: (s) => list((WOVEN_STYLES as Record<string, unknown>)[String(s['category'])]) },
    { key: 'occasion', label: 'Occasion', type: 'select', options: () => keys(WOVEN_OCCASIONS) },
    { key: 'fabric', label: 'Fabric', type: 'select', options: () => keys(FABRIC_PROFILES) },
    { key: 'princess_mode', label: 'Seam Structure', type: 'select', options: () => PRINCESS_MODES, enabled: (s) => ['Dresses', 'Tops'].includes(String(s['category'])) },
    { key: 'neckline', label: 'Neckline', type: 'select', options: () => WOVEN_NECKLINES, enabled: (s) => !isSwimInt(s) },
    { key: 'sleeve', label: 'Sleeve', type: 'select', options: () => ADVANCED_SLEEVES, enabled: (s) => !isSwimInt(s) },
    { key: 'length', label: 'Length', type: 'select', options: wovenLengths, enabled: (s) => !isSwimInt(s) },
    { key: 'skirt_mod', label: 'Skirt / Hem Mod', type: 'select', options: () => SKIRT_MODIFIERS, enabled: (s) => ['Dresses', 'Skirts'].includes(String(s['category'])) },
    { key: 'strap', label: 'Strap / Tie', type: 'select', options: () => list(STRAP_OPTIONS), enabled: isSwimInt },
    { key: 'closure', label: 'Closure', type: 'select', options: (s) => (isSwimInt(s) ? list(SWIM_INTIMATE_FASTENINGS) : list(GARMENT_CLOSURES)) },
    { key: 'coverage', label: 'Coverage', type: 'select', options: () => list(BOTTOM_COVERAGES), enabled: isSwimInt },
    { key: 'grain', label: 'Grain Angle', type: 'select', options: () => Object.keys(GRAIN_OPTIONS) },
    { key: 'sa_cm', label: 'Seam Allow', type: 'number', min: 0, max: 4, step: 0.1, suffix: 'cm' },
    { key: 'custom_ease', label: 'Ease Adj', type: 'number', min: -15, max: 30, step: 0.5, suffix: 'cm' },
    { key: 'pockets', label: 'Generate In-Seam Pocket Bags', type: 'checkbox', enabled: (s) => !isSwimInt(s) },
  ],
  defaults: () => {
    const s: FormState = {
      category: 'Dresses', style: '', occasion: 'Casual / Everyday', fabric: 'Cotton Poplin (Crisp Woven)',
      princess_mode: PRINCESS_MODES[0]!, neckline: 'Scoop', sleeve: ADVANCED_SLEEVES[0]!, length: 'Knee',
      skirt_mod: SKIRT_MODIFIERS[0]!, strap: '', closure: '', coverage: '', grain: 'Straight Grain (0°)',
      sa_cm: 1.5, custom_ease: 0, pockets: true,
    };
    applyWovenCategory(s);
    s['sleeve'] = ADVANCED_SLEEVES[0]!;
    normalize(WOVEN_TAB, s);
    return s;
  },
  onChange: (key, s) => {
    if (key === 'category') applyWovenCategory(s);
    normalize(WOVEN_TAB, s);
  },
};

// ------------------------------------------------------------------------------------------------ crochet
const crochetLengths = (s: FormState): string[] => (s['category'] === 'Tops' ? ['Bralette / Crop', 'Natural Waist', 'High-Hip', 'Tunic'] : ['Mini', 'Knee', 'Midi', 'Maxi']);

export const CROCHET_TAB: TabDef = {
  id: 'crochet',
  title: '2. Crochet',
  heading: 'Crochet Stitch, Density & Thread Engine',
  fields: [
    { key: 'category', label: 'Category', type: 'select', options: () => keys(CROCHET_STYLES) },
    { key: 'style', label: 'Style', type: 'select', options: (s) => list((CROCHET_STYLES as Record<string, unknown>)[String(s['category'])]) },
    { key: 'length', label: 'Length', type: 'select', options: crochetLengths, enabled: (s) => !isSwimInt(s) },
    { key: 'strap', label: 'Strap', type: 'select', options: () => list(STRAP_OPTIONS), enabled: isSwimInt },
    { key: 'fastening', label: 'Fastening', type: 'select', options: () => list(SWIM_INTIMATE_FASTENINGS), enabled: isSwimInt },
    { key: 'coverage', label: 'Coverage', type: 'select', options: () => list(BOTTOM_COVERAGES), enabled: isSwimInt },
    { key: 'stitch_pattern', label: 'Stitch Pattern', type: 'select', options: () => list(CROCHET_STITCH_PATTERNS) },
    { key: 'sts_per_10', label: 'Sts / 10cm', type: 'number', min: 4, max: 50, step: 0.5 },
    { key: 'rows_per_10', label: 'Rows / 10cm', type: 'number', min: 3, max: 50, step: 0.5 },
    { key: 'hook_mm', label: 'Hook (mm)', type: 'number', min: 1.5, max: 15, step: 0.25 },
    { key: 'yarn_strands', label: 'Yarn Strands', type: 'number', min: 1, max: 4, step: 1 },
    { key: 'tie_strands', label: 'Tie Strands', type: 'number', min: 1, max: 6, step: 1 },
    { key: 'ease_cm', label: 'Ease (cm)', type: 'number', min: -8, max: 20, step: 0.5 },
  ],
  defaults: () => {
    const s: FormState = {
      category: 'Dresses', style: '', length: '', strap: '', fastening: '', coverage: '',
      stitch_pattern: list(CROCHET_STITCH_PATTERNS)[2]!, sts_per_10: 14, rows_per_10: 10, hook_mm: 4,
      yarn_strands: 1, tie_strands: 2, ease_cm: 4,
    };
    s['style'] = list((CROCHET_STYLES as Record<string, unknown>)['Dresses'])[0]!;
    normalize(CROCHET_TAB, s);
    return s;
  },
  onChange: (key, s) => {
    if (key === 'category') s['style'] = list((CROCHET_STYLES as Record<string, unknown>)[String(s['category'])])[0]!;
    normalize(CROCHET_TAB, s);
  },
};

// ------------------------------------------------------------------------------------------------ macrame
const macrameLengths = (s: FormState): string[] => (s['category'] === 'Tops' ? ['Bralette / Crop', 'Natural Waist', 'High-Hip'] : ['Micro-Mini', 'Mini', 'Knee']);
const macrameSwim = (s: FormState): boolean => s['category'] === 'Swimwear & Bikinis';

export const MACRAME_TAB: TabDef = {
  id: 'macrame',
  title: '3. Macramé',
  heading: 'Macramé Knot, Cord Count & Density Engine',
  fields: [
    { key: 'category', label: 'Category', type: 'select', options: () => keys(MACRAME_STYLES) },
    { key: 'style', label: 'Style', type: 'select', options: (s) => list((MACRAME_STYLES as Record<string, unknown>)[String(s['category'])]) },
    { key: 'length', label: 'Length', type: 'select', options: macrameLengths, enabled: (s) => !macrameSwim(s) },
    { key: 'strap', label: 'Strap', type: 'select', options: () => list(STRAP_OPTIONS), enabled: macrameSwim },
    { key: 'fastening', label: 'Fastening', type: 'select', options: () => list(SWIM_INTIMATE_FASTENINGS), enabled: macrameSwim },
    { key: 'coverage', label: 'Coverage', type: 'select', options: () => list(BOTTOM_COVERAGES), enabled: macrameSwim },
    { key: 'cord_mm', label: 'Cord Dia', type: 'number', min: 1, max: 12, step: 0.5, suffix: 'mm' },
    { key: 'knot_type', label: 'Knot Type', type: 'select', options: () => KNOT_TYPES },
    { key: 'auto_cords', label: 'Auto Working Cord Count', type: 'checkbox' },
    { key: 'manual_cords', label: 'Manual Cords', type: 'number', min: 4, max: 120, step: 2, enabled: (s) => !s['auto_cords'] },
    { key: 'knot_spacing', label: 'Knot Spacing', type: 'number', min: 0.5, max: 2.5, step: 0.1, suffix: 'x' },
    { key: 'tie_cords', label: 'Tie Cords', type: 'number', min: 2, max: 12, step: 1 },
    { key: 'fringe_cm', label: 'Fringe Len', type: 'number', min: 0, max: 40, step: 1, suffix: 'cm' },
  ],
  defaults: () => {
    const s: FormState = {
      category: 'Dresses', style: '', length: '', strap: '', fastening: '', coverage: '', cord_mm: 3,
      knot_type: KNOT_TYPES[0]!, auto_cords: true, manual_cords: 24, knot_spacing: 1.1, tie_cords: 4, fringe_cm: 10,
    };
    s['style'] = list((MACRAME_STYLES as Record<string, unknown>)['Dresses'])[0]!;
    normalize(MACRAME_TAB, s);
    return s;
  },
  onChange: (key, s) => {
    if (key === 'category') s['style'] = list((MACRAME_STYLES as Record<string, unknown>)[String(s['category'])])[0]!;
    normalize(MACRAME_TAB, s);
  },
};

// ------------------------------------------------------------------------------------------------ hybrid
export const HYBRID_TAB: TabDef = {
  id: 'hybrid',
  title: '4. Hybrid',
  heading: 'Hybrid Multi-Craft Studio (Mix Crafts by Zone)',
  fields: [
    { key: 'base', label: 'Base', type: 'select', options: () => list(HYBRID_GARMENT_BASES) },
    { key: 'zone_top', label: 'Top Craft', type: 'select', options: () => CRAFTS },
    { key: 'zone_bot', label: 'Bottom Craft', type: 'select', options: () => CRAFTS },
    { key: 'zone_slv', label: 'Sleeve Craft', type: 'select', options: () => CRAFTS },
    { key: 'fabric', label: 'Fabric', type: 'select', options: () => keys(FABRIC_PROFILES) },
    { key: 'crochet_pattern', label: 'Crochet Stitch', type: 'select', options: () => list(CROCHET_STITCH_PATTERNS) },
    { key: 'neckline', label: 'Neckline', type: 'select', options: () => HYBRID_NECKLINES },
    { key: 'sleeve', label: 'Sleeve', type: 'select', options: () => ADVANCED_SLEEVES },
    { key: 'length', label: 'Length', type: 'select', options: () => ['Mini', 'Knee', 'Midi', 'Maxi'] },
    { key: 'silhouette', label: 'Silhouette', type: 'select', options: () => ['A-Line', 'Straight', 'Half-Circle', 'Mermaid', 'Gathered / Dirndl'] },
    { key: 'skirt_mod', label: 'Hem Mod', type: 'select', options: () => SKIRT_MODIFIERS },
  ],
  defaults: () => ({
    base: list(HYBRID_GARMENT_BASES)[0]!, zone_top: 'Crochet', zone_bot: 'Woven & Knit', zone_slv: 'Macramé',
    fabric: 'Silk Charmeuse / Satin (Drapey)', crochet_pattern: list(CROCHET_STITCH_PATTERNS)[2]!, neckline: 'Scoop',
    sleeve: 'Bell', length: 'Midi', silhouette: 'A-Line', skirt_mod: SKIRT_MODIFIERS[0]!,
  }),
};

// ------------------------------------------------------------------------------------------------ accessories
function applyAccessoryCategory(s: FormState): void {
  const cat = String(s['category']);
  s['style'] = list((ACCESSORY_STYLES as Record<string, unknown>)[cat])[0]!;
  if (cat === 'Hand & Armwear') { s['fabric'] = 'Spandex / Lycra (4-Way, -16% Ease)'; s['sa_cm'] = 0.6; }
  else if (cat === 'Legwear & Hosiery') { s['fabric'] = 'Stretch Lace / Power Mesh (-12% Ease)'; s['sa_cm'] = 0.7; }
  else if (cat === 'Corsetry & Waist') { s['fabric'] = 'Denim / Canvas / Coutil (Heavy Woven)'; s['sa_cm'] = 1.2; }
  else if (cat === 'Outerwear & Capes' || cat === 'Pants & Full-Body') { s['fabric'] = 'Wool Suiting / Crepe (Structured)'; s['sa_cm'] = 1.5; }
  else { s['fabric'] = 'Silk Charmeuse / Satin (Drapey)'; s['sa_cm'] = 1.0; }
}

export const ACCESSORY_TAB: TabDef = {
  id: 'accessory',
  title: '5. Access.',
  heading: 'Accessories & Full-Body Apparel Studio',
  fields: [
    { key: 'category', label: 'Category', type: 'select', options: () => keys(ACCESSORY_STYLES) },
    { key: 'style', label: 'Style', type: 'select', options: (s) => list((ACCESSORY_STYLES as Record<string, unknown>)[String(s['category'])]) },
    { key: 'craft', label: 'Craft Engine', type: 'select', options: () => CRAFTS },
    { key: 'fabric', label: 'Fabric / Stretch', type: 'select', options: () => keys(FABRIC_PROFILES) },
    { key: 'crochet_pattern', label: 'Crochet Stitch', type: 'select', options: () => list(CROCHET_STITCH_PATTERNS) },
    { key: 'sa_cm', label: 'Seam Allow', type: 'number', min: 0, max: 3, step: 0.1, suffix: 'cm' },
  ],
  defaults: () => {
    const s: FormState = {
      category: 'Hand & Armwear', style: '', craft: 'Woven & Knit', fabric: '', crochet_pattern: list(CROCHET_STITCH_PATTERNS)[1]!, sa_cm: 1.0,
    };
    applyAccessoryCategory(s);
    return s;
  },
  onChange: (key, s) => {
    if (key === 'category') applyAccessoryCategory(s);
    normalize(ACCESSORY_TAB, s);
  },
};

// ------------------------------------------------------------------------------------------------ performance
function applyPerformanceCategory(s: FormState): void {
  const cat = String(s['category']);
  s['style'] = list((PERFORMANCE_STYLES as Record<string, unknown>)[cat])[0]!;
  const levels = keys(COMPRESSION_LEVELS);
  const idx = cat === 'Pole Wear' || cat === 'Aerial & Acro' ? 2 : cat === 'Dance & Lyrical' ? 0 : 1;
  s['compression'] = levels[idx]!;
}

export const PERFORMANCE_TAB: TabDef = {
  id: 'performance',
  title: '6. Pole/Active',
  heading: 'Pole, Dance, Aerial & Activewear Studio',
  fields: [
    { key: 'category', label: 'Discipline', type: 'select', options: () => keys(PERFORMANCE_STYLES) },
    { key: 'style', label: 'Garment Style', type: 'select', options: (s) => list((PERFORMANCE_STYLES as Record<string, unknown>)[String(s['category'])]) },
    { key: 'compression', label: 'Compression / Ease', type: 'select', options: () => keys(COMPRESSION_LEVELS) },
    { key: 'fabric', label: 'Base Performance Fabric', type: 'select', options: () => keys(FABRIC_PROFILES) },
    { key: 'sa_cm', label: 'Seam Allowance', type: 'number', min: 0, max: 1.5, step: 0.1, suffix: 'cm (Flatlock/Serger)' },
    { key: 'mesh_yoke', label: 'Split Upper Chest Into Illusion Power-Mesh Yoke', type: 'checkbox' },
    { key: 'scrunch_back', label: 'Center-Back Scrunch / Ruched Elastic Seam (Pole Shorts)', type: 'checkbox' },
    { key: 'pockets', label: 'Add Side-Thigh Compression Phone Pockets (Leggings/Shorts)', type: 'checkbox' },
  ],
  defaults: () => {
    const s: FormState = {
      category: 'Pole Wear', style: '', compression: '', fabric: 'Swimwear Tricot / Nylon-Spandex (4-Way, -18% Ease)',
      sa_cm: 0.6, mesh_yoke: true, scrunch_back: true, pockets: true,
    };
    applyPerformanceCategory(s);
    return s;
  },
  onChange: (key, s) => {
    if (key === 'category') applyPerformanceCategory(s);
    normalize(PERFORMANCE_TAB, s);
  },
};

export const TABS: TabDef[] = [WOVEN_TAB, CROCHET_TAB, MACRAME_TAB, HYBRID_TAB, ACCESSORY_TAB, PERFORMANCE_TAB];
