// Writes a DXF file (AutoCAD R12 ASCII, millimetres) from the model that the generated exporter produces.
// R12 is the most widely readable flavour (pattern CAD, DrapeXD and CLO3D all read it) and needs no object handles.

export interface DxfModelEntity {
  kind: 'lwpolyline' | 'line' | 'point' | 'text';
  layer: string;
  closed?: boolean;
  pts?: number[][];
  a?: number[];
  b?: number[];
  at?: number[];
  height?: number;
  text?: string;
  insert?: number[];
}

export interface DxfModel {
  header: Record<string, number>;
  layers: Array<{ name: string; color: number }>;
  blocks: Array<{ name: string; entities: DxfModelEntity[] }>;
  inserts: Array<[string, number[]]>;
}

const num = (v: number): string => (Number.isInteger(v) ? v.toFixed(1) : String(v));

export function writeDxf(model: DxfModel): string {
  const out: string[] = [];
  const pair = (code: number, value: string | number): void => {
    out.push(String(code), String(value));
  };
  const xyz = (base: number, p: number[]): void => {
    pair(base, num(p[0]!));
    pair(base + 10, num(p[1]!));
    pair(base + 20, '0.0');
  };

  pair(0, 'SECTION');
  pair(2, 'HEADER');
  pair(9, '$ACADVER');
  pair(1, 'AC1009');
  for (const [name, value] of Object.entries(model.header)) {
    pair(9, name);
    pair(70, value);
  }
  pair(0, 'ENDSEC');

  pair(0, 'SECTION');
  pair(2, 'TABLES');
  pair(0, 'TABLE');
  pair(2, 'LTYPE');
  pair(70, 1);
  pair(0, 'LTYPE');
  pair(2, 'CONTINUOUS');
  pair(70, 0);
  pair(3, 'Solid line');
  pair(72, 65);
  pair(73, 0);
  pair(40, '0.0');
  pair(0, 'ENDTAB');
  pair(0, 'TABLE');
  pair(2, 'LAYER');
  pair(70, model.layers.length + 1);
  for (const layer of [{ name: '0', color: 7 }, ...model.layers]) {
    pair(0, 'LAYER');
    pair(2, layer.name);
    pair(70, 0);
    pair(62, layer.color);
    pair(6, 'CONTINUOUS');
  }
  pair(0, 'ENDTAB');
  pair(0, 'ENDSEC');

  const writeEntity = (e: DxfModelEntity): void => {
    if (e.kind === 'lwpolyline') {
      pair(0, 'POLYLINE');
      pair(8, e.layer);
      pair(66, 1);
      pair(70, e.closed ? 1 : 0);
      for (const p of e.pts!) {
        pair(0, 'VERTEX');
        pair(8, e.layer);
        xyz(10, p);
      }
      pair(0, 'SEQEND');
      pair(8, e.layer);
    } else if (e.kind === 'line') {
      pair(0, 'LINE');
      pair(8, e.layer);
      xyz(10, e.a!);
      xyz(11, e.b!);
    } else if (e.kind === 'point') {
      pair(0, 'POINT');
      pair(8, e.layer);
      xyz(10, e.at!);
    } else {
      pair(0, 'TEXT');
      pair(8, e.layer);
      xyz(10, e.insert!);
      pair(40, num(e.height!));
      pair(1, e.text!);
    }
  };

  pair(0, 'SECTION');
  pair(2, 'BLOCKS');
  for (const b of model.blocks) {
    pair(0, 'BLOCK');
    pair(8, '0');
    pair(2, b.name);
    pair(70, 0);
    xyz(10, [0, 0]);
    pair(3, b.name);
    for (const e of b.entities) writeEntity(e);
    pair(0, 'ENDBLK');
    pair(8, '0');
  }
  pair(0, 'ENDSEC');

  pair(0, 'SECTION');
  pair(2, 'ENTITIES');
  for (const [name, at] of model.inserts) {
    pair(0, 'INSERT');
    pair(8, '0');
    pair(2, name);
    xyz(10, at);
  }
  pair(0, 'ENDSEC');
  pair(0, 'EOF');
  return out.join('\n') + '\n';
}
