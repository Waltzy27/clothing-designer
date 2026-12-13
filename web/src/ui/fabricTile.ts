/** Procedural fibre tiles for the assembled view: macramé knots, crochet stitches and woven/knit textures. */

export const FIBER_COLORS: Record<string, string> = {
  'Natural Cream / Ecru': '#ede0cc',
  'Ocean Teal': '#2a9d8f',
  'Crimson Red': '#d62828',
  'Jet Black': '#22262c',
  'Sage Green': '#84a98c',
  Terracotta: '#e07a5f',
  'Navy Blue': '#2b4570',
  'Blush Pink': '#f2b5c4',
};

type Rgb = [number, number, number];

export function hexToRgb(hex: string): Rgb {
  const h = hex.replace('#', '');
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

const rgbToHex = ([r, g, b]: Rgb): string => '#' + [r, g, b].map((v) => Math.round(Math.max(0, Math.min(255, v))).toString(16).padStart(2, '0')).join('');

function toHsv([r, g, b]: Rgb): [number, number, number] {
  const mx = Math.max(r, g, b);
  const mn = Math.min(r, g, b);
  const d = mx - mn;
  let h = 0;
  if (d > 0) {
    if (mx === r) h = ((g - b) / d) % 6;
    else if (mx === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, mx === 0 ? 0 : (d / mx) * 255, mx];
}

function fromHsv(h: number, s: number, v: number): Rgb {
  const sat = s / 255;
  const c = (v * sat);
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = v - c;
  const sector = Math.floor(h / 60) % 6;
  const table: Rgb[] = [[c, x, 0], [x, c, 0], [0, c, x], [0, x, c], [x, 0, c], [c, 0, x]];
  const [r, g, b] = table[sector]!;
  return [r + m, g + m, b + m];
}

/** QColor.darker(factor): value is divided by factor/100. */
export function darker(hex: string, factor = 200): string {
  const [h, s, v] = toHsv(hexToRgb(hex));
  return rgbToHex(fromHsv(h, s, (v * 100) / factor));
}

/** QColor.lighter(factor): value is multiplied by factor/100; any overflow desaturates. */
export function lighter(hex: string, factor = 150): string {
  const [h, s, v] = toHsv(hexToRgb(hex));
  let nv = (v * factor) / 100;
  let ns = s;
  if (nv > 255) {
    ns = Math.max(0, s - (nv - 255));
    nv = 255;
  }
  return rgbToHex(fromHsv(h, ns, nv));
}

export function lightness(hex: string): number {
  const [r, g, b] = hexToRgb(hex);
  return (Math.max(r, g, b) + Math.min(r, g, b)) / 2;
}

export function rgba(hex: string, alpha: number): string {
  const [r, g, b] = hexToRgb(hex);
  return `rgba(${r},${g},${b},${alpha / 255})`;
}

const num = (v: unknown, d: number): number => (typeof v === 'number' ? v : d);
const str = (v: unknown, d: string): string => (typeof v === 'string' ? v : d);

export interface Tile {
  canvas: HTMLCanvasElement;
  /** Tile size in centimetres at the given pixel scale. */
  widthCm: number;
  heightCm: number;
  coveragePct: number;
}

type Cap = 'butt' | 'round' | 'square';

export function buildDensityTile(vp: Record<string, unknown>, fiberHex: string, scale = 6.0): Tile {
  const disc = str(vp['discipline'], 'Woven & Knit');
  const dark = darker(fiberHex, 130);
  const light = lighter(fiberHex, 118);
  let cw: number;
  let ch: number;

  if (disc === 'Macramé') {
    const pairSpacing = Math.max(0.5, num(vp['pair_spacing_cm'], 1.5));
    const knotType = str(vp['knot_type'], 'Alternating Square Knot Mesh (Open)');
    cw = Math.max(8, Math.min(96, Math.round(pairSpacing * scale * 2)));
    ch = Math.max(8, Math.min(96, Math.round(cw * (knotType.includes('Dense') ? 0.68 : 1.15) * num(vp['knot_spacing'], 1))));
  } else if (disc === 'Crochet') {
    const sts = Math.max(4, num(vp['sts_per_10'], 16));
    const rows = Math.max(3, num(vp['rows_per_10'], 12));
    cw = Math.max(7, Math.min(64, Math.round((10 / sts) * scale * 1.8)));
    ch = Math.max(7, Math.min(64, Math.round((10 / rows) * scale * 1.8)));
  } else {
    cw = 16;
    ch = 16;
  }

  const canvas = document.createElement('canvas');
  canvas.width = cw;
  canvas.height = ch;
  const g = canvas.getContext('2d')!;
  const line = (x1: number, y1: number, x2: number, y2: number, color: string, width: number, cap: Cap = 'square'): void => {
    g.strokeStyle = color;
    g.lineWidth = width;
    g.lineCap = cap;
    g.beginPath();
    g.moveTo(x1, y1);
    g.lineTo(x2, y2);
    g.stroke();
  };
  const fill = (color: string): void => {
    g.fillStyle = color;
    g.fillRect(0, 0, cw, ch);
  };
  const t = Math.trunc;

  if (disc === 'Macramé') {
    const cordMm = num(vp['cord_mm'], 3);
    const knotType = str(vp['knot_type'], 'Alternating Square Knot Mesh (Open)');
    const stroke = Math.max(1.1, (cordMm / 10) * scale * 1.15);
    const knotW = stroke * 1.45;
    const hiW = Math.max(0.6, stroke * 0.45);
    if (knotType.includes('Double Half Hitch')) {
      line(0, t(ch * 0.25), cw, t(ch * 0.25), fiberHex, stroke, 'round');
      line(0, t(ch * 0.75), cw, t(ch * 0.75), fiberHex, stroke, 'round');
      for (let x = 0; x < cw; x += Math.max(4, t(stroke * 2.2))) line(x, 0, x, ch, dark, knotW, 'round');
    } else if (knotType.includes('Spiral')) {
      const cx = cw * 0.5;
      line(cx - stroke * 0.6, 0, cx + stroke * 0.6, ch * 0.5, fiberHex, stroke, 'round');
      line(cx + stroke * 0.6, ch * 0.5, cx - stroke * 0.6, ch, fiberHex, stroke, 'round');
      line(cx + stroke * 0.6, 0, cx - stroke * 0.6, ch * 0.5, dark, knotW, 'round');
      line(cx - stroke * 0.6, ch * 0.5, cx + stroke * 0.6, ch, dark, knotW, 'round');
    } else {
      line(0, 0, cw, ch, fiberHex, stroke, 'round');
      line(cw, 0, 0, ch, fiberHex, stroke, 'round');
      line(0, 0, cw, ch, light, hiW, 'round');
      const bar = Math.max(2, stroke * 1.4);
      line(cw * 0.5 - bar, ch * 0.5, cw * 0.5 + bar, ch * 0.5, dark, knotW, 'round');
      line(0, 0, bar, 0, dark, knotW, 'round');
      line(cw - bar, 0, cw, 0, dark, knotW, 'round');
      line(0, ch, bar, ch, dark, knotW, 'round');
      line(cw - bar, ch, cw, ch, dark, knotW, 'round');
    }
  } else if (disc === 'Crochet') {
    const hook = num(vp['hook_mm'], 4);
    const strands = num(vp['yarn_strands'], 1);
    const pattern = str(vp['stitch_pattern'], 'Half-Double Crochet');
    const fiber = Math.max(1, (hook * 0.36 + (strands - 1) * 0.75) * (scale / 6));
    const shW = Math.max(0.8, fiber * 0.85);
    if (pattern.includes('Open Mesh')) {
      line(0, t(fiber), cw, t(fiber), fiberHex, fiber, 'round');
      line(t(cw * 0.5), 0, t(cw * 0.5), ch, fiberHex, fiber, 'round');
    } else if (pattern.includes('Double Crochet')) {
      line(0, t(fiber), cw, t(fiber), fiberHex, fiber, 'round');
      line(cw * 0.42, 0, cw * 0.58, ch, fiberHex, fiber, 'round');
      line(cw * 0.58, 0, cw * 0.42, ch, dark, shW, 'round');
    } else if (pattern.includes('Single Crochet')) {
      fill(rgba(fiberHex, 185));
      line(1, ch * 0.2, cw * 0.5, ch * 0.9, dark, shW, 'round');
      line(cw - 1, ch * 0.2, cw * 0.5, ch * 0.9, dark, shW, 'round');
      line(0, t(ch * 0.15), cw, t(ch * 0.15), light, Math.max(0.8, fiber * 0.6));
    } else {
      line(0, t(ch * 0.18), cw, t(ch * 0.18), fiberHex, fiber, 'round');
      line(cw * 0.22, ch * 0.2, cw * 0.5, ch, fiberHex, fiber, 'round');
      line(cw * 0.78, ch * 0.2, cw * 0.5, ch, fiberHex, fiber, 'round');
      line(cw * 0.5, ch * 0.2, cw * 0.5, ch, dark, shW, 'round');
    }
  } else {
    const weave = str(vp['weave'], 'woven');
    if (weave === 'sheer_mesh') {
      const col = rgba(fiberHex, 140);
      line(0, 0, cw, ch, col, 1.2);
      line(cw, 0, 0, ch, col, 1.2);
    } else if (weave === 'open_woven') {
      fill(rgba(fiberHex, 215));
      line(0, 4, cw, 4, dark, 1);
      line(4, 0, 4, ch, dark, 1);
    } else if (weave === 'rib') {
      fill(rgba(fiberHex, 245));
      line(4, 0, 4, ch, dark, 2);
      line(12, 0, 12, ch, dark, 2);
    } else if (weave === 'twill') {
      fill(rgba(fiberHex, 252));
      line(0, ch, cw, 0, dark, 1.4);
    } else {
      fill(rgba(fiberHex, 245));
      line(0, ch / 2, cw, ch / 2, dark, 0.7);
      line(cw / 2, 0, cw / 2, ch, dark, 0.7);
    }
  }

  const data = g.getImageData(0, 0, cw, ch).data;
  const stride = cw * ch > 900 ? 2 : 1;
  let alphaSum = 0;
  let count = 0;
  for (let y = 0; y < ch; y += stride) {
    for (let x = 0; x < cw; x += stride) {
      alphaSum += data[(y * cw + x) * 4 + 3]! / 255;
      count++;
    }
  }
  return { canvas, widthCm: cw / scale, heightCm: ch / scale, coveragePct: (alphaSum / Math.max(1, count)) * 100 };
}
