// Minimal stand-ins for the parts of ezdxf and reportlab that the Python exporters call. The generated exporters
// run against these, producing plain data (a DXF model and a list of PDF drawing operations) that the writers in
// dxfWriter.ts and pdfRender.ts turn into files.
export const RL_MM: any = 72.0 / 25.4;

export class DxfBlock {
  name: any;
  entities: any = [];
  constructor(name: any) {
    this.name = name;
  }
  addLwpolyline(pts: any, opts: any): any {
    this.entities.push({ kind: 'lwpolyline', layer: opts.dxfattribs.layer, closed: !!opts.close, pts: pts.map((p: any) => [p[0], p[1]]) });
  }
  addLine(a: any, b: any, opts: any): any {
    this.entities.push({ kind: 'line', layer: opts.dxfattribs.layer, a: [a[0], a[1]], b: [b[0], b[1]] });
  }
  addPoint(p: any, opts: any): any {
    this.entities.push({ kind: 'point', layer: opts.dxfattribs.layer, at: [p[0], p[1]] });
  }
  addText(text: any, opts: any): any {
    const at = opts.dxfattribs;
    this.entities.push({ kind: 'text', layer: at.layer, height: at.height, text, insert: [at.insert[0], at.insert[1]] });
  }
}

export class DxfDoc {
  header: any = {};
  layerList: any = [];
  blockList: any = [];
  inserts: any = [];
  layers: any = { add: (name: any, opts: any) => this.layerList.push({ name, color: opts && opts.color !== undefined ? opts.color : 7 }) };
  blocks: any = {
    new_: (opts: any) => {
      const b = new DxfBlock(opts.name);
      this.blockList.push(b);
      return b;
    },
  };
  modelspace(): any {
    return { addBlockref: (name: any, at: any) => this.inserts.push([name, [at[0], at[1]]]) };
  }
  toModel(): any {
    return {
      header: this.header,
      layers: this.layerList,
      blocks: this.blockList.map((b: any) => ({ name: b.name, entities: b.entities })),
      inserts: this.inserts,
    };
  }
}

export const ezdxf: any = { new_: (_version: any) => new DxfDoc() };

export class PdfPath {
  cmds: any = [];
  moveTo(x: any, y: any): any {
    this.cmds.push(['M', x, y]);
  }
  lineTo(x: any, y: any): any {
    this.cmds.push(['L', x, y]);
  }
  close(): any {
    this.cmds.push(['Z']);
  }
  rect(x: any, y: any, w: any, h: any): any {
    this.cmds.push(['R', x, y, w, h]);
  }
}

export class PdfCanvas {
  ops: any;
  constructor(pagesize: any) {
    this.ops = [['page_size', pagesize[0], pagesize[1]]];
  }
  setStrokeColorRGB(r: any, g: any, b: any): any {
    this.ops.push(['stroke_rgb', r, g, b]);
  }
  setFillColorRGB(r: any, g: any, b: any): any {
    this.ops.push(['fill_rgb', r, g, b]);
  }
  setLineWidth(w: any): any {
    this.ops.push(['line_width', w]);
  }
  setDash(...a: any[]): any {
    this.ops.push(['dash', a]);
  }
  beginPath(): any {
    return new PdfPath();
  }
  drawPath(path: any, opts: any): any {
    this.ops.push(['path', path.cmds, opts && opts.stroke !== undefined ? opts.stroke : 1, opts && opts.fill !== undefined ? opts.fill : 0]);
  }
  clipPath(path: any, _opts: any): any {
    this.ops.push(['clip', path.cmds]);
  }
  circle(x: any, y: any, r: any, opts: any): any {
    this.ops.push(['circle', x, y, r, opts && opts.stroke !== undefined ? opts.stroke : 1, opts && opts.fill !== undefined ? opts.fill : 0]);
  }
  rect(x: any, y: any, w: any, h: any): any {
    this.ops.push(['rect', x, y, w, h]);
  }
  setFont(name: any, size: any): any {
    this.ops.push(['font', name, size]);
  }
  drawString(x: any, y: any, s: any): any {
    this.ops.push(['text', x, y, s]);
  }
  saveState(): any {
    this.ops.push(['save']);
  }
  restoreState(): any {
    this.ops.push(['restore']);
  }
  showPage(): any {
    this.ops.push(['page']);
  }
  save(): any {
    // nothing to write: the operations are rendered by pdfRender.ts
  }
}

export const rlCanvas: any = { Canvas: (_filepath: any, opts: any) => new PdfCanvas(opts.pagesize) };
