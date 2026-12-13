import { boolOp, boundsOf } from './clip';
import type { Shape } from './clip';
import { mirrorPieceShapes, buildPieceShape } from './polygon';
import { pyFmt, pyGet, pyRound } from './pyrt';

/** Python: the Crochet branch of recompute_result_tables_and_manifest. Mutates `result`. */
// eslint-disable-next-line @typescript-eslint/no-explicit-any
export function crochetTable(result: any, bomTxt: string): void {
  const vp = result.vizParams;
  const mainPanel = result.pieces[0];
  const sts10: number = pyGet(vp, 'sts_per_10', 14.0);
  const rows10: number = pyGet(vp, 'rows_per_10', 10.0);
  const hookMm: number = pyGet(vp, 'hook_mm', 4.0);
  const yarnStrands: number = pyGet(vp, 'yarn_strands', 1);
  const stsPerCm = sts10 / 10.0;
  const rowsPerCm = rows10 / 10.0;

  const full: Shape[] = mainPanel.onFold ? mirrorPieceShapes(mainPanel) : [buildPieceShape(mainPanel)];
  let minX = Infinity;
  let minY = Infinity;
  let maxX = -Infinity;
  let maxY = -Infinity;
  for (const s of full) {
    const b = boundsOf(s.outer);
    minX = Math.min(minX, b.minX);
    minY = Math.min(minY, b.minY);
    maxX = Math.max(maxX, b.maxX);
    maxY = Math.max(maxY, b.maxY);
  }
  const totalH = Math.max(1.0, maxY - minY);
  const totalRows = Math.max(4, pyRound(totalH * rowsPerCm));
  const rowsOut: string[][] = [];
  let prevSts: number | null = null;
  let totalStitches = 0;
  const step = Math.max(1, Math.floor(totalRows / 24));

  for (let r = 1; r <= totalRows; r++) {
    const yCurr = maxY - (r / totalRows) * totalH;
    const strip: Shape = {
      outer: [
        [minX - 10, yCurr - 0.12],
        [maxX + 10, yCurr - 0.12],
        [maxX + 10, yCurr + 0.12],
        [minX - 10, yCurr + 0.12],
      ],
      holes: [],
    };
    const inter = boolOp('intersect', full, [strip]);
    if (inter.length === 0) continue;
    const segs = inter
      .map((s) => boundsOf(s.outer))
      .filter((b) => b.maxX - b.minX > 0.3)
      .sort((a, b) => a.minX - b.minX);
    if (segs.length === 0) continue;
    const spanW = segs.reduce((acc, b) => acc + (b.maxX - b.minX), 0);
    const sts = Math.max(3, pyRound(spanW * stsPerCm));
    totalStitches += sts;
    if (r === 1 || r === totalRows || r % step === 0 || segs.length > 1) {
      let action: string;
      if (segs.length >= 2) {
        const first = segs[0]!;
        const second = segs[1]!;
        const last = segs[segs.length - 1]!;
        const lSts = Math.max(2, pyRound((first.maxX - first.minX) * stsPerCm));
        const gapCh = Math.max(2, pyRound(Math.max(0.5, second.minX - first.maxX) * stsPerCm));
        const rSts = Math.max(2, pyRound((last.maxX - last.minX) * stsPerCm));
        action = `CUTOUT SPLIT: Left ${lSts} sts | Ch ${gapCh} (skip) | Right ${rSts} sts`;
      } else if (prevSts === null) {
        action = `Foundation Chain ${sts + 2}, work ${sts} sts`;
      } else if (sts > prevSts) {
        action = `Increase +${sts - prevSts} sts evenly`;
      } else if (sts < prevSts) {
        action = `Decrease -${prevSts - sts} sts evenly`;
      } else {
        action = 'Work even';
      }
      if (r === 1 || r === totalRows || r % step === 0 || (segs.length > 1 && r % Math.max(1, Math.floor(step / 2)) === 0)) {
        rowsOut.push([String(r), pyFmt(r / rowsPerCm, '.1f'), pyFmt(spanW, '.1f'), String(sts), action]);
      }
      prevSts = sts;
    }
  }

  const yarnM = (totalStitches * yarnStrands * Math.max(2.0, result.pieces.length * 0.7) * (hookMm / 4.0) * 2.6) / 100.0;
  result.craftTableHeaders = ['Row #', 'Height (cm)', 'Panel Width (cm)', 'Stitch Count', 'Shaping / Cutout Action'];
  result.craftTableRows = rowsOut;
  result.seamMapText =
    `CROCHET GAUGE & YARN PLAN — ${result.styleTitle}\n` +
    `Stitch Pattern: ${pyGet(vp, 'stitch_pattern', '')} | Yarn Held: ${yarnStrands} strand(s) | Tie Strands: ${pyGet(vp, 'tie_strands', 2)}\n` +
    `Gauge: ${pyFmt(sts10, '.1f')} sts × ${pyFmt(rows10, '.1f')} rows per 10 cm | Hook: ${pyFmt(hookMm, '.1f')} mm\n` +
    `Estimated Total Yarn: ${pyFmt(yarnM, '.0f')} m (${pyFmt(yarnM * 1.0936, '.0f')} yd)` +
    bomTxt;
}
