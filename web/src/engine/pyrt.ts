// Runtime helpers that reproduce the Python semantics the generated engine code relies on.

export function truthy(v: any): any {
  if (v === null || v === undefined || v === false || v === 0 || v === '') return false;
  if (Array.isArray(v)) return v.length > 0;
  if (typeof v === 'object') return Object.keys(v).length > 0;
  return true;
}
export function pyEq(a: any, b: any): any {
  if (a === b) return true;
  if (Array.isArray(a) && Array.isArray(b)) {
    if (a.length !== b.length) return false;
    for (let i = 0; i < a.length; i++) if (!pyEq(a[i], b[i])) return false;
    return true;
  }
  if (a && b && typeof a === 'object' && typeof b === 'object') {
    const ka = Object.keys(a);
    if (ka.length !== Object.keys(b).length) return false;
    for (const k of ka) if (!pyEq(a[k], b[k])) return false;
    return true;
  }
  return false;
}
export function pyIn(a: any, b: any): any {
  if (typeof b === 'string') return b.includes(a);
  if (Array.isArray(b)) return b.some((x: any) => pyEq(x, a));
  return a in b;
}
export function pyAdd(a: any, b: any): any {
  if (Array.isArray(a) && Array.isArray(b)) return [...a, ...b];
  return a + b;
}
export function pyMul(a: any, b: any): any {
  if (Array.isArray(b) || typeof b === 'string') { const t = a; a = b; b = t; }
  if (Array.isArray(a)) { let out: any = []; for (let i = 0; i < b; i++) out = out.concat(a); return out; }
  if (typeof a === 'string') return a.repeat(Math.max(0, b));
  return a * b;
}
export function pyMod(a: any, b: any): any { return ((a % b) + b) % b; }
export function pySlice(x: any, lo: any, hi: any): any { return x.slice(lo, hi); }
export function pyAt(x: any, i: any): any { return i < 0 ? x[x.length + i] : x[i]; }
export function pyGet(o: any, k: any, d: any = null): any {
  return o !== null && o !== undefined && Object.prototype.hasOwnProperty.call(o, k) ? o[k] : d;
}
export function pyMax(...args: any[]): any {
  const xs = args.length === 1 && (Array.isArray(args[0]) || typeof args[0] === 'string') ? Array.from(args[0]) : args;
  if (xs.length === 0) throw new Error('max() arg is an empty sequence');
  let best: any = xs[0];
  for (const x of xs) if (x > best) best = x;
  return best;
}
export function pyMin(...args: any[]): any {
  const xs = args.length === 1 && (Array.isArray(args[0]) || typeof args[0] === 'string') ? Array.from(args[0]) : args;
  if (xs.length === 0) throw new Error('min() arg is an empty sequence');
  let best: any = xs[0];
  for (const x of xs) if (x < best) best = x;
  return best;
}
export function pySum(xs: any): any { let s = 0; for (const x of xs) s += x; return s; }
export function pyAny(xs: any): any { for (const x of xs) if (truthy(x)) return true; return false; }
export function pyAll(xs: any): any { for (const x of xs) if (!truthy(x)) return false; return true; }
export function pyRange(a: any, b: any = undefined, step: any = undefined): any {
  if (b === undefined) { b = a; a = 0; }
  if (step === undefined) step = 1;
  const out: any = [];
  if (step > 0) for (let i = a; i < b; i += step) out.push(i);
  else for (let i = a; i > b; i += step) out.push(i);
  return out;
}
export function pyEnumerate(xs: any, start: any = 0): any { return Array.from(xs).map((v: any, i: any) => [i + start, v]); }
export function pyZip(...arrs: any[]): any {
  const n = Math.min(...arrs.map((a: any) => a.length));
  const out: any = [];
  for (let i = 0; i < n; i++) out.push(arrs.map((a: any) => a[i]));
  return out;
}
export function pyReversed(xs: any): any { return Array.from(xs).reverse(); }
function pyCmp(a: any, b: any): any {
  if (Array.isArray(a) && Array.isArray(b)) {
    for (let i = 0; i < Math.min(a.length, b.length); i++) { const c = pyCmp(a[i], b[i]); if (c !== 0) return c; }
    return a.length - b.length;
  }
  return a < b ? -1 : a > b ? 1 : 0;
}
export function pySorted(xs: any, key: any = undefined): any {
  const arr: any = Array.from(xs);
  const k = key === undefined ? (x: any) => x : key;
  return arr.map((v: any, i: any) => [k(v), i, v]).sort((p: any, q: any) => pyCmp(p[0], q[0]) || p[1] - q[1]).map((p: any) => p[2]);
}
export function pyNext(xs: any, dflt: any = null): any { return xs.length > 0 ? xs[0] : dflt; }
export function pyLen(x: any): any {
  if (Array.isArray(x) || typeof x === 'string') return x.length;
  return Object.keys(x).length;
}
export function pyStr(x: any): any {
  if (x === null || x === undefined) return 'None';
  if (x === true) return 'True';
  if (x === false) return 'False';
  return String(x);
}
export function pyRound(x: any): any {
  const r = Math.round(x);
  return Math.abs(x % 1) === 0.5 && r % 2 !== 0 ? r - 1 : r;
}
export function pyRoundN(x: any, n: any): any { const p = 10 ** n; return pyRound(x * p) / p; }
function fixedStr(x: any, prec: any): any {
  const neg = x < 0 || Object.is(x, -0);
  const ax = Math.abs(x);
  let s: any = ax.toFixed(prec);
  const longForm: any = ax.toFixed(Math.min(100, prec + 40));
  const frac: any = longForm.split('.')[1] ?? '';
  if (frac.charAt(prec) === '5' && /^0*$/.test(frac.slice(prec + 1))) {
    const trunc: any = prec === 0 ? longForm.split('.')[0] : longForm.split('.')[0] + '.' + frac.slice(0, prec);
    const lastDigit: any = parseInt(trunc.charAt(trunc.length - 1), 10);
    if (lastDigit % 2 === 0) s = trunc;
  }
  return neg ? '-' + s : s;
}
export function pyFmt(x: any, spec: any): any {
  const m = /^([+ ])?(?:\.(\d+))?f$/.exec(spec);
  if (!m) throw new Error('unsupported format spec ' + spec);
  const prec = m[2] === undefined ? 6 : parseInt(m[2], 10);
  let s = fixedStr(x, prec);
  if (m[1] && !s.startsWith('-')) s = m[1] + s;
  return s;
}
export function pyList(x: any): any { return Array.from(x); }
export function pyAnd(a: any, thunk: any): any { return truthy(a) ? thunk() : a; }
export function pyOr(a: any, thunk: any): any { return truthy(a) ? a : thunk(); }
export function pyRadians(x: any): any { return (x * Math.PI) / 180; }
export function pyDegrees(x: any): any { return (x * 180) / Math.PI; }
export function pyClear(a: any): any { a.length = 0; }
export function pyIsAlnum(c: any): any { return /[\p{L}\p{N}]/u.test(c); }

const ID_TABLE = new WeakMap<object, number>();
let idCounter = 0;
/** Python id(): a stable unique number per object. */
export function pyId(o: any): any {
  if (o === null || typeof o !== 'object') return o;
  let v = ID_TABLE.get(o);
  if (v === undefined) {
    v = ++idCounter;
    ID_TABLE.set(o, v);
  }
  return v;
}
export class PyIdMap {
  private m = new Map<number, any>();
  constructor(pairs: any) {
    for (const [k, v] of pairs) this.m.set(pyId(k), v);
  }
  get(key: any, dflt: any): any {
    return this.m.has(key) ? this.m.get(key) : dflt;
  }
}
export function pyIdMap(pairs: any): any {
  return new PyIdMap(pairs);
}
