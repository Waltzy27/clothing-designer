#!/usr/bin/env python3
"""Translate the pure-drafting part of the single-file Python source (v10) into TypeScript.

Usage (from the repo root):
    python python/tools/py2ts.py python/source/Clothes_Designer_v10.py web/src/engine

Writes catalogs.ts, sloper.ts, accessories.ts, performance.ts, bom.ts and generators.ts.
Hand-written files (types, geometry, clip, polygon, crochet, factories, pyrt) are never touched.
"""
import ast
import copy
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import py2ts_core as core  # noqa: E402
import split_v8  # noqa: E402

ORDER = ['catalogs', 'sloper', 'accessories', 'performance', 'bom', 'drapexd', 'generators', 'exporters']
HAND = {
    'exportShims': ['RL_MM', 'ezdxf', 'rlCanvas'],
    'drapexdHand': ['notchDartsIntoPerimeter', 'autoMatchedArcNotches', 'unfoldPieceFor3d', 'calculateBoltNesting'],
    'geometry': ['dedupeClosedRing', 'cubicBezier', 'polylineLength', 'makeGrainline', 'linspace', 'computeLiveSeamDeltas', 'generateHardwareGeometry'],
    'polygon': ['offsetPolygon', 'recomputePieceGeometry', 'cutoutPerimeter'],
    'types': ['createPatternPiece', 'frameBust', 'cupDiffCm', 'estimatedCupLabel'],
    'factories': ['createGenerationResult', 'createCutoutFeature', 'createHardwareAnchor'],
    'crochet': ['crochetTable'],
}


def patch_export(n):
    """Exporters write files with ezdxf/reportlab; the TypeScript version returns the document instead."""
    n = copy.deepcopy(n)
    if n.name == 'export_dxf_aama':
        for s in n.body:
            if isinstance(s, ast.Assign) and isinstance(s.targets[0], ast.Name) and s.targets[0].id == 'orig_by_id':
                s.value = ast.parse('py_id_map(export_pairs)', mode='eval').body
        n.body = [s for s in n.body if not (isinstance(s, ast.With) or (isinstance(s, ast.Expr) and isinstance(s.value, ast.Call)
                  and getattr(s.value.func, 'attr', '') == 'saveas'))]
        n.body.append(ast.parse('return doc').body[0])
    elif n.name in ('export_pdf_a0', 'export_pdf_tiled'):
        n.body.append(ast.parse('return c').body[0])
    return n


def main(src_path, out_dir):
    src = Path(src_path).read_text(encoding='utf-8')
    tree = ast.parse(src)
    module_of = split_v8.MODULE_OF
    core.DATACLASS_FIELDS.clear(); core.FUNC_SIGS.clear(); core.FUNC_RET.clear()
    for n in tree.body:
        if isinstance(n, ast.ClassDef) and module_of.get(n.name) == 'models':
            core.DATACLASS_FIELDS[n.name] = {b.target.id: (b.value is not None, None) for b in n.body if isinstance(b, ast.AnnAssign)}
    for n in tree.body:
        if isinstance(n, ast.ClassDef) and n.name in core.DATACLASS_FIELDS:
            for b in n.body:
                if isinstance(b, ast.AnnAssign):
                    core.DATACLASS_FIELDS[n.name][b.target.id] = (b.value is not None, core.ann_type(b.annotation))
                if isinstance(b, ast.FunctionDef):
                    core.DATACLASS_FIELDS[n.name][b.name] = (True, core.ann_type(b.returns))
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            core.FUNC_SIGS[(None, n.name)] = [a.arg for a in n.args.args]
            core.FUNC_RET[(None, n.name)] = core.ann_type(n.returns)
        if isinstance(n, ast.ClassDef) and n.name.endswith('Engine'):
            for b in n.body:
                if isinstance(b, ast.FunctionDef):
                    core.FUNC_SIGS[(n.name, b.name)] = [a.arg for a in b.args.args]
                    core.FUNC_RET[(n.name, b.name)] = core.ann_type(b.returns)

    mods = {}
    for mod in ['catalogs', 'sloper', 'accessories', 'performance', 'generators']:
        nodes = []
        for n in tree.body:
            top = split_v8.top_name(n)
            if top and module_of.get(top) == mod:
                if isinstance(n, ast.FunctionDef) and n.name == 'recompute_result_tables_and_manifest':
                    n = copy.deepcopy(n)
                    first_if = [s for s in n.body if isinstance(s, ast.If)][0]
                    first_if.body = ast.parse('crochet_table(result, bom_txt, phys_txt)').body
                nodes.append(n)
        mods[mod] = nodes
    mods['bom'] = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'format_hardware_and_cutout_bom']
    HAND_PY = {'notch_darts_into_perimeter', 'auto_matched_arc_notches', 'unfold_piece_for_3d', 'calculate_bolt_nesting', 'export_companion_obj_wrapped'}
    seen = set()
    exp_nodes = []
    for n in tree.body:
        top = split_v8.top_name(n)
        if top and module_of.get(top) == 'export' and top not in HAND_PY:
            exp_nodes.append(patch_export(n))
    mods['exporters'] = exp_nodes
    mods['drapexd'] = [n for n in tree.body if (split_v8.top_name(n) and (module_of.get(split_v8.top_name(n)) == 'drapexd' or split_v8.top_name(n) == 'solve_catenary_curve')
                                                 and split_v8.top_name(n) not in HAND_PY)]

    emitted = {}
    for mod in ORDER:
        e = core.Emitter(True); c = core.Ctx(True); lines = []
        for n in mods[mod]:
            if isinstance(n, ast.Assign):
                nm = n.targets[0].id
                lines.append(f'export const {nm}: any = {e.expr(n.value, c)};')
                c.env[nm] = e.ty(n.value, c)
            elif isinstance(n, ast.FunctionDef):
                lines += e.func(n, c, 0, export=True); lines.append('')
            elif isinstance(n, ast.ClassDef):
                lines.append(f'export class {n.name} {{')
                for b in n.body:
                    if isinstance(b, ast.FunctionDef):
                        lines += e.func(b, c, 1, static=True); lines.append('')
                lines += ['}', '']
            lines.append('')
        emitted[mod] = '\n'.join(lines)

    exports = {m: set(re.findall(r'^export (?:const|function|class) (\w+)', code, flags=re.M)) for m, code in emitted.items()}
    ext = {}
    for m, ns in HAND.items():
        for nm in ns: ext[nm] = m
    rt = (Path(out_dir) / 'pyrt.ts').read_text(encoding='utf-8')
    for nm in re.findall(r'^export function (\w+)', rt, flags=re.M): ext[nm] = 'pyrt'
    for m, ns in exports.items():
        for nm in ns: ext[nm] = m

    out = Path(out_dir)
    for mod in ORDER:
        code = emitted[mod]
        by_mod = {}
        for nm, m in ext.items():
            if m == mod or nm in exports[mod]: continue
            if re.search(r'(?<![\w.$"\'`])' + re.escape(nm) + r'\b', code):
                by_mod.setdefault(m, []).append(nm)
        head = ['// GENERATED from the single-file Python source by python/tools/py2ts.py. Edit the generator or the Python source, not this file.',
                '// @ts-nocheck', '/* eslint-disable */']
        head += [f"import {{ {', '.join(sorted(ns))} }} from './{m}';" for m, ns in sorted(by_mod.items())]
        (out / f'{mod}.ts').write_text('\n'.join(head) + '\n\n' + code, encoding='utf-8')
        print(f'{mod}.ts  {len(code.splitlines())} lines')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2])
