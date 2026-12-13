// GENERATED from Clothes_Designer_v8.py by python/tools/py2ts.py. Edit the generator or the Python source, not this file.
// @ts-nocheck
/* eslint-disable */
import { cutoutPerimeter } from './polygon';
import { pyAdd, pyFmt, pyIn, pyStr, truthy } from './pyrt';

export function formatHardwareAndCutoutBom(result: any): any {
  let hwLines: any, cutLines: any, p: any, mult: any, hw: any, symMult: any, spec: any, c: any, perim: any, out: any;
  ;[hwLines, cutLines] = [[], []];
  for (p of result.pieces) {
    mult = ((pyIn("Cut 2", p.cutQty) || pyIn("2 Cups", p.cutQty)) ? 2 : 1);
    for (hw of p.hardware) {
      symMult = ((p.onFold && hw.cxCm > 1.5) ? 2 : mult);
      if (pyIn("Grommet", hw.hwType)) {
        spec = `${pyStr(hw.count * symMult)} grommets (spacing ${pyFmt(hw.heightCm / (Math.max(1, hw.count - 1)), ".1f")} cm)`;
      } else if (pyIn("Metal Neckpiece", hw.hwType)) {
        spec = `${pyStr(symMult)}x Curved Bar (${pyFmt(hw.widthCm, ".1f")} cm span) | ${hw.attachmentMode}`;
      } else if ((pyIn("O-Ring", hw.hwType) || pyIn("D-Ring", hw.hwType))) {
        spec = `${pyStr(symMult)}x ${pyFmt(hw.widthCm * 10, ".0f")} mm Ring | ${hw.attachmentMode}`;
      } else if (pyIn("Chain Strap", hw.hwType)) {
        spec = `${pyStr(symMult)}x Chain (${pyFmt(Math.max(25, hw.widthCm), ".0f")} cm + ${pyStr(symMult * 2)} jump rings)`;
      } else if ((pyIn("Boning", hw.hwType) || pyIn("Underwire", hw.hwType))) {
        spec = `${pyStr(symMult)}x ${pyFmt(Math.max(hw.widthCm, hw.heightCm), ".1f")} cm Rigging + Channel Tape`;
      } else {
        spec = `${pyStr(symMult)}x (${pyFmt(hw.widthCm, ".1f")} × ${pyFmt(hw.heightCm, ".1f")} cm) | ${hw.attachmentMode}`;
      }
      hwLines.push(`  • [${p.name}] ${hw.hwType}: ${spec}`);
    }
    for (c of p.cutouts) {
      perim = cutoutPerimeter(c);
      symMult = ((p.onFold && c.cxCm > c.widthCm * 0.45) ? 2 : mult);
      cutLines.push(`  • [${p.name}] ${c.shape} Cutout (${pyFmt(c.widthCm, ".1f")}×${pyFmt(c.heightCm, ".1f")} cm): ${pyStr(symMult)}x | Binding: ${pyFmt(pyAdd(perim, 3), ".1f")} cm`);
    }
  }
  if ((!(truthy(hwLines)) && !(truthy(cutLines)))) {
    return "";
  }
  out = ["", "=== NON-FIBER HARDWARE & CUTOUT BILL OF MATERIALS (BOM) ==="];
  if (truthy(hwLines)) {
    out.push("HARDWARE ITEMS:");
    out.push(...hwLines);
  }
  if (truthy(cutLines)) {
    out.push("CUTOUTS & BINDING STRIPS:");
    out.push(...cutLines);
  }
  return out.join("\n");
}

