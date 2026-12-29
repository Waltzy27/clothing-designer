import type { BodyMeasurements } from '../engine/types';

export const CUTOUT_SHAPES = ['Keyhole', 'Teardrop', 'Diamond', 'Oval', 'Arch / Bridge', 'Side-Waist / Rib'];
export const HARDWARE_TYPES = [
  'Metal Neckpiece / Collar Bar', 'O-Ring Connector', 'D-Ring Anchor', 'U-Bar / V-Wire Separator', 'Chain Strap Anchor',
  'Grommet / Eyelet Lacing Row', 'Boning Channel', 'Underwire Channel',
];
export const ATTACHMENT_MODES = [
  'Loop / Casing Tab (+2.5 cm)', 'Gathered Edge (1.6x Width)', "Direct Cord Mount (Lark's Head)", 'Surface Mount / Sew-In',
];
export const PRINCESS_MODES = [
  'Standard Darts (No Split)', 'Armhole Princess Seams (Corset / Gown)', 'Shoulder Princess Seams (Tailored)',
];
export const ADVANCED_SLEEVES = [
  'Sleeveless', 'Cap', 'Short', 'Elbow', '3/4', 'Long', 'Puff', 'Bell', 'Bishop (With Cuff)', 'Flutter', 'Raglan',
  'Dolman / Batwing', 'Cold-Shoulder',
];
export const SKIRT_MODIFIERS = [
  'Standard Hem', 'High-Low Hem', 'Handkerchief Hem', 'Asymmetrical Side Slit', 'Godet Flare Inserts (4x)',
];
export const WOVEN_NECKLINES = [
  'Scoop', 'Crew', 'V-Neck', 'Sweetheart', 'Square', 'Boat', 'Halter', 'Cowl (Bias Drape)', 'Strapless / Bandeau',
];
export const HYBRID_NECKLINES = ['Scoop', 'V-Neck', 'Sweetheart', 'Halter', 'Cowl (Bias Drape)'];
export const GRAIN_OPTIONS: Record<string, number> = { 'Straight Grain (0°)': 0, 'Cross-Grain (90°)': 90, 'True Bias (45°)': 45 };
export const KNOT_TYPES = [
  'Alternating Square Knot Mesh (Open)', 'Dense Square Knot', 'Double Half Hitch (Clove Hitch)', 'Spiral / Half-Knot Sinnet',
];
export const CRAFTS = ['Woven & Knit', 'Crochet', 'Macramé'];
export const BUST_MODES = ['High + Full Bust (Recommended)', 'Full Bust Only (Standard Block)'];

/** high bust, full bust, underbust, waist, full hip, shoulder width, torso girth, crotch length (cm) */
export const SIZE_PRESETS_CM: Record<string, number[]> = {
  'US 2 (XS)': [80, 84, 70, 64, 90, 37, 146, 61],
  'US 6 (S/M)': [86, 92, 76, 70, 98, 39, 152, 64],
  'US 10 (M/L)': [91, 98, 82, 76, 104, 40.5, 158, 67],
  'US 14 (XL)': [98, 107, 89, 85, 113, 42.5, 165, 71],
  'US 18 (XXL)': [106, 117, 98, 96, 123, 44.5, 173, 75],
};
export const PRESET_KEYS: Array<keyof BodyMeasurements> = [
  'highBust', 'fullBust', 'underbust', 'waist', 'fullHip', 'shoulderWidth', 'torsoGirth', 'crotchLength',
];

export type NumericBodyKey = Exclude<keyof BodyMeasurements, 'bustMode'>;
export const BODY_FIELDS: Array<[NumericBodyKey, string]> = [
  ['highBust', 'High Bust'], ['fullBust', 'Full Bust'], ['underbust', 'Underbust'], ['waist', 'Natural Waist'],
  ['highHip', 'High Hip'], ['fullHip', 'Full Hip'], ['torsoGirth', 'Full Torso Girth'], ['crotchLength', 'Crotch Length'],
  ['gussetWidth', 'Gusset Width'], ['shoulderWidth', 'Shoulder Width'], ['acrossFront', 'Across Front'],
  ['acrossBack', 'Across Back'], ['apexToApex', 'Apex-to-Apex'], ['bustDepth', 'Bust Point Depth'],
  ['frontWaistLen', 'Front Waist Len'], ['backWaistLen', 'Back Waist Len'], ['waistToHip', 'Waist to Hip'],
  ['waistToKnee', 'Waist to Knee'], ['waistToFloor', 'Waist to Floor'], ['armLen', 'Arm Length'], ['bicep', 'Bicep'],
  ['wrist', 'Wrist'], ['neckBase', 'Neck Base'],
];

/** key, label, min, max, step */
export const ACCESSORY_FIELDS: Array<[string, string, number, number, number]> = [
  ['palmGirth', 'Palm Girth (Gloves)', 12, 30, 0.1], ['middleFingerLen', 'Middle Finger Len', 5, 12, 0.1],
  ['forearmGirth', 'Forearm Girth', 16, 42, 0.1], ['gloveLenFromWrist', 'Glove Len Above Wrist', 10, 56, 0.1],
  ['thighGirth', 'Thigh Girth', 36, 90, 0.1], ['kneeGirth', 'Knee Girth', 26, 60, 0.1],
  ['calfGirth', 'Calf Girth', 24, 60, 0.1], ['ankleGirth', 'Ankle Girth', 16, 36, 0.1],
  ['inseamLen', 'Inseam Length', 50, 100, 0.1], ['crotchDepth', 'Crotch Depth', 20, 40, 0.1],
  ['headCirc', 'Head Circumference', 48, 66, 0.1], ['crownDepth', 'Head Crown Depth', 14, 26, 0.1],
  ['brimWidth', 'Hat Brim Width', 4, 22, 0.1], ['capeLen', 'Cape / Train Len', 30, 220, 0.1],
  ['veilLen', 'Bridal Veil Length', 40, 320, 0.1], ['waistReduction', 'Corset Reduction', 0, 18, 0.1],
  ['corsetPanels', 'Corset Panel Count', 6, 12, 2],
];

/** Per-piece weave override label to the fibre texture it uses in the assembled view. */
export const WEAVE_OVERRIDE_MAP: Record<string, string> = {
  'Sheer Power Mesh': 'sheer_mesh',
  'Opaque Knit / Spandex': 'knit',
  'Crisp Woven': 'woven',
  'Rib Knit': 'rib',
  'Open Linen': 'open_woven',
  'Twill / Denim': 'twill',
};
