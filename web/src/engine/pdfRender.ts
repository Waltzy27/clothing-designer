import { jsPDF } from 'jspdf';

/** One drawing operation as recorded by the exporter, e.g. ['path', cmds, stroke, fill]. Units are PDF points, y up. */
export type PdfOp = readonly unknown[];

/** Replays the recorded operations onto a jsPDF document (jsPDF's y axis points down, so y is flipped). */
export function renderPdf(ops: readonly PdfOp[]): jsPDF {
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let doc: any = null;
  let pageW = 0;
  let pageH = 0;
  let needNewPage = false;
  const n = (v: unknown): number => v as number;
  const Y = (y: unknown): number => pageH - n(y);
  const rgb = (a: unknown, b: unknown, c: unknown): [number, number, number] => [
    Math.round(n(a) * 255),
    Math.round(n(b) * 255),
    Math.round(n(c) * 255),
  ];

  for (const op of ops) {
    const kind = op[0] as string;
    if (kind === 'page_size') {
      pageW = n(op[1]);
      pageH = n(op[2]);
      doc = new jsPDF({ unit: 'pt', format: [pageW, pageH], orientation: pageW > pageH ? 'landscape' : 'portrait' });
      continue;
    }
    if (!doc) throw new Error('PDF operations must start with a page size');
    if (kind === 'page') {
      needNewPage = true;
      continue;
    }
    if (needNewPage) {
      doc.addPage([pageW, pageH], pageW > pageH ? 'landscape' : 'portrait');
      needNewPage = false;
    }
    switch (kind) {
      case 'stroke_rgb':
        doc.setDrawColor(...rgb(op[1], op[2], op[3]));
        break;
      case 'fill_rgb': {
        const c = rgb(op[1], op[2], op[3]);
        doc.setFillColor(...c);
        doc.setTextColor(...c);
        break;
      }
      case 'line_width':
        doc.setLineWidth(n(op[1]));
        break;
      case 'dash':
        doc.setLineDashPattern(op[1] as number[], 0);
        break;
      case 'path': {
        const cmds = op[1] as unknown[][];
        const filled = n(op[3]) === 1;
        const stroked = n(op[2]) === 1;
        const style = filled && stroked ? 'FD' : filled ? 'F' : stroked ? 'S' : null;
        let start: [number, number] | null = null;
        let prev: [number, number] | null = null;
        const segs: number[][] = [];
        let closed = false;
        for (const c of cmds) {
          if (c[0] === 'M') {
            start = [n(c[1]), n(c[2])];
            prev = start;
          } else if (c[0] === 'L' && prev) {
            const next: [number, number] = [n(c[1]), n(c[2])];
            segs.push([next[0] - prev[0], -(next[1] - prev[1])]);
            prev = next;
          } else if (c[0] === 'Z') {
            closed = true;
          } else if (c[0] === 'R') {
            doc.rect(n(c[1]), Y(n(c[2]) + n(c[4])), n(c[3]), n(c[4]), style);
          }
        }
        if (start && segs.length > 0) doc.lines(segs, start[0], Y(start[1]), [1, 1], style, closed);
        break;
      }
      case 'circle':
        doc.circle(n(op[1]), Y(op[2]), n(op[3]), 'S');
        break;
      case 'rect':
        doc.rect(n(op[1]), Y(n(op[2]) + n(op[4])), n(op[3]), n(op[4]), 'S');
        break;
      case 'font':
        doc.setFont('helvetica', String(op[1]).includes('Bold') ? 'bold' : 'normal');
        doc.setFontSize(n(op[2]));
        break;
      case 'text':
        doc.text(String(op[3]), n(op[1]), Y(op[2]));
        break;
      case 'save':
        doc.saveGraphicsState();
        break;
      case 'restore':
        doc.restoreGraphicsState();
        break;
      case 'clip': {
        for (const c of op[1] as unknown[][]) {
          if (c[0] === 'R') doc.rect(n(c[1]), Y(n(c[2]) + n(c[4])), n(c[3]), n(c[4]), null);
        }
        doc.clip();
        doc.discardPath();
        break;
      }
      default:
        throw new Error(`Unknown PDF operation: ${kind}`);
    }
  }
  if (!doc) throw new Error('No PDF operations');
  return doc as jsPDF;
}
