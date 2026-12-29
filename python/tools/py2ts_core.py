
import ast, re, json
from pathlib import Path

JS_RESERVED = set("break case catch class const continue debugger default delete do else enum export extends false finally for function if import in instanceof new null return super switch this throw true try typeof var void while with yield let static implements interface package private protected public await async of arguments eval undefined NaN Infinity".split())

def camel(name):
    lead = len(name) - len(name.lstrip('_'))
    core = name.lstrip('_')
    if core.isupper() or core == '':
        out = core
    else:
        parts = core.split('_')
        out = parts[0] + ''.join(p[:1].upper() + p[1:] for p in parts[1:])
    if out == '': return '_' * max(1, lead)
    if out in JS_RESERVED: out += '_'
    return out

DATACLASS_FIELDS = {}
FUNC_SIGS = {}      # (cls or None, name) -> [param names]
FUNC_RET = {}
EXTERN = {          # python name -> (ts name, module)
    'cubic_bezier': ('cubicBezier', 'geometry'),
    'polyline_length': ('polylineLength', 'geometry'),
    'make_grainline': ('makeGrainline', 'geometry'),
    'linspace': ('linspace', 'geometry'),
    'offset_polygon': ('offsetPolygon', 'polygon'),
    'recompute_piece_geometry': ('recomputePieceGeometry', 'polygon'),
    'cutout_perimeter': ('cutoutPerimeter', 'polygon'),
    'compute_live_seam_deltas': ('computeLiveSeamDeltas', 'geometry'),
    'create_piece': ('createPatternPiece', 'types'),
}
CTORS = {'PatternPiece': 'createPatternPiece', 'GenerationResult': 'createGenerationResult',
         'CutoutFeature': 'createCutoutFeature', 'HardwareAnchor': 'createHardwareAnchor'}
NUM_FUNCS = {'len','int','float','abs','round','sum'}
MATH_MAP = {'sin':'Math.sin','cos':'Math.cos','hypot':'Math.hypot','sqrt':'Math.sqrt','acos':'Math.acos','atan2':'Math.atan2','floor':'Math.floor','ceil':'Math.ceil','radians':'pyRadians','degrees':'pyDegrees','tan':'Math.tan','pow':'Math.pow','atan':'Math.atan','asin':'Math.asin','fabs':'Math.abs','cosh':'Math.cosh','sinh':'Math.sinh','tanh':'Math.tanh','asinh':'Math.asinh','exp':'Math.exp','log':'Math.log','log10':'Math.log10','trunc':'Math.trunc'}

def ann_type(a):
    if a is None: return None
    if isinstance(a, ast.Name):
        n = a.id
        if n in ('float','int'): return 'num'
        if n == 'str': return 'str'
        if n == 'bool': return 'bool'
        if n == 'Point2D': return 'pt'
        if n in ('List','list','Tuple','tuple'): return 'list'
        if n in ('Dict','dict'): return 'dict'
        if n in DATACLASS_FIELDS: return n
        return None
    if isinstance(a, ast.Subscript) and isinstance(a.value, ast.Name):
        b = a.value.id
        sl = a.slice
        if b in ('List','list'):
            e = ann_type(sl)
            return 'list:' + e if e else 'list'
        if b in ('Tuple','tuple'):
            elts = sl.elts if isinstance(sl, ast.Tuple) else [sl]
            if len(elts) == 2 and all(ann_type(e) == 'num' for e in elts): return 'pt'
            return 'list'
        if b in ('Dict','dict'): return 'dict'
    return None

class Ctx:
    def __init__(self, ts, cls=None):
        self.ts = ts; self.cls = cls; self.env = {}; self.imports = set(); self.errors = []

class Emitter:
    def __init__(self, ts=True):
        self.ts = ts

    # ---------- type inference ----------
    def ty(self, n, c):
        if isinstance(n, ast.Constant):
            v = n.value
            if isinstance(v, bool): return 'bool'
            if isinstance(v, (int, float)): return 'num'
            if isinstance(v, str): return 'str'
            return None
        if isinstance(n, ast.Name): return c.env.get(n.id)
        if isinstance(n, ast.JoinedStr): return 'str'
        if isinstance(n, ast.UnaryOp):
            if isinstance(n.op, ast.Not): return 'bool'
            return 'num' if self.ty(n.operand, c) == 'num' else None
        if isinstance(n, ast.Compare): return 'bool'
        if isinstance(n, ast.BoolOp):
            ts_ = {self.ty(v, c) for v in n.values}
            return ts_.pop() if len(ts_) == 1 else None
        if isinstance(n, ast.IfExp):
            a, b = self.ty(n.body, c), self.ty(n.orelse, c)
            return a if a == b else None
        if isinstance(n, ast.BinOp):
            a, b = self.ty(n.left, c), self.ty(n.right, c)
            if isinstance(n.op, (ast.Sub, ast.Div, ast.FloorDiv, ast.Pow)): return 'num'
            if isinstance(n.op, ast.Mod): return 'num' if a == 'num' else (None if a is None else a)
            if a == 'num' and b == 'num': return 'num'
            if isinstance(n.op, ast.Add):
                if a == 'str' and b == 'str': return 'str'
                if a and b and a.startswith('list') and b.startswith('list'): return a if a == b else 'list'
                if (a and a.startswith('list')) or (b and b.startswith('list')): return 'list'
                if a == 'pt' and b == 'pt': return 'list:num'
            if isinstance(n.op, ast.Mult):
                if (a and a.startswith('list')) or (b and b.startswith('list')): return 'list'
                if a == 'str' or b == 'str': return 'str'
            return None
        if isinstance(n, ast.Attribute):
            bt = self.ty(n.value, c)
            if bt in DATACLASS_FIELDS: return DATACLASS_FIELDS[bt].get(n.attr, (None, None))[1]
            if isinstance(n.value, ast.Name) and n.value.id == 'math' and n.attr == 'pi': return 'num'
            return None
        if isinstance(n, ast.Subscript):
            bt = self.ty(n.value, c)
            if isinstance(n.slice, ast.Slice): return bt if bt and bt.startswith('list') else None
            if bt == 'pt': return 'num'
            if bt and bt.startswith('list:'): return bt[5:]
            return None
        if isinstance(n, (ast.List, ast.ListComp, ast.GeneratorExp)):
            if isinstance(n, ast.List) and n.elts:
                ets = {self.ty(e, c) for e in n.elts}
                if len(ets) == 1 and None not in ets: return 'list:' + ets.pop()
            if isinstance(n, ast.ListComp):
                c2 = self.comp_env(n.generators, c)
                et = self.ty(n.elt, c2)
                return 'list:' + et if et else 'list'
            return 'list'
        if isinstance(n, ast.Tuple):
            if len(n.elts) == 2 and all(self.ty(e, c) == 'num' for e in n.elts): return 'pt'
            return 'list'
        if isinstance(n, ast.Dict): return 'dict'
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                if f.id in NUM_FUNCS: return 'num'
                if f.id in ('max', 'min'):
                    ts_ = {self.ty(a, c) for a in n.args}
                    return 'num' if ts_ == {'num'} else None
                if f.id == 'str': return 'str'
                if f.id in ('list', 'sorted', 'reversed'):
                    return self.ty(n.args[0], c) if n.args and (self.ty(n.args[0], c) or '').startswith('list') else 'list'
                if f.id in CTORS: return {'PatternPiece': 'PatternPiece', 'GenerationResult': 'GenerationResult', 'CutoutFeature': 'CutoutFeature', 'HardwareAnchor': 'HardwareAnchor'}[f.id]
                r = FUNC_RET.get((None, f.id))
                return r
            if isinstance(f, ast.Attribute):
                if isinstance(f.value, ast.Name):
                    if f.value.id == 'math': return 'num'
                    if f.value.id == 'np' and f.attr == 'linspace': return 'list:num'
                    r = FUNC_RET.get((f.value.id, f.attr))
                    if r: return r
                if f.attr in ('get',): return None
                if f.attr in ('join', 'upper', 'lower'): return 'str'
                if f.attr in ('startswith', 'endswith'): return 'bool'
        return None

    def comp_env(self, gens, c):
        c2 = Ctx(c.ts, c.cls); c2.env = dict(c.env)
        for g in gens:
            it = self.ty(g.iter, c2)
            self.bind(g.target, self.elem_of(g.iter, it, c2), c2)
        return c2

    def elem_of(self, itnode, it, c):
        if isinstance(itnode, ast.Call) and isinstance(itnode.func, ast.Name):
            if itnode.func.id == 'range': return 'num'
            if itnode.func.id == 'enumerate': return ('enum', self.elem_of(itnode.args[0], self.ty(itnode.args[0], c), c))
            if itnode.func.id == 'zip': return ('zip', [self.elem_of(a, self.ty(a, c), c) for a in itnode.args])
        if it == 'pt': return 'num'
        if it and it.startswith('list:'): return it[5:]
        return None

    def bind(self, target, t, c):
        if isinstance(target, ast.Name):
            c.env[target.id] = t if not isinstance(t, tuple) else None
        elif isinstance(target, ast.Tuple):
            if isinstance(t, tuple) and t[0] == 'enum' and len(target.elts) == 2:
                self.bind(target.elts[0], 'num', c); self.bind(target.elts[1], t[1], c)
            elif isinstance(t, tuple) and t[0] == 'zip':
                for e, tt in zip(target.elts, t[1]): self.bind(e, tt, c)
            elif t == 'pt':
                for e in target.elts: self.bind(e, 'num', c)
            else:
                for e in target.elts: self.bind(e, None, c)

    def is_bool(self, n, c):
        return self.ty(n, c) in ('bool', 'num', 'str') or isinstance(n, ast.Compare)

    # ---------- expressions ----------
    def cond(self, n, c):
        """Emit n as a JS boolean test."""
        if isinstance(n, ast.BoolOp):
            op = ' && ' if isinstance(n.op, ast.And) else ' || '
            return '(' + op.join(self.cond(v, c) for v in n.values) + ')'
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.Not):
            return '!' + self.paren(self.cond(n.operand, c))
        if isinstance(n, ast.Compare): return self.expr(n, c)
        t = self.ty(n, c)
        e = self.expr(n, c)
        if t in ('bool', 'num', 'str'): return e
        return f'truthy({e})'

    def paren(self, s):
        return s if re.fullmatch(r'[\w.$]+|\([^()]*\)', s) else f'({s})'

    def expr(self, n, c):
        m = getattr(self, 'e_' + type(n).__name__, None)
        if not m: raise NotImplementedError(f'expr {type(n).__name__} line {getattr(n, "lineno", "?")}')
        return m(n, c)

    def e_Constant(self, n, c):
        v = n.value
        if v is None: return 'null'
        if v is True: return 'true'
        if v is False: return 'false'
        if isinstance(v, str): return json.dumps(v, ensure_ascii=False)
        if isinstance(v, float):
            if v == int(v) and abs(v) < 1e15: return str(int(v)) if True else repr(v)
            return repr(v)
        return repr(v)

    def e_Name(self, n, c):
        if n.id in ('True', 'False', 'None'): return {'True': 'true', 'False': 'false', 'None': 'null'}[n.id]
        if n.id in EXTERN: 
            c.imports.add(n.id); return EXTERN[n.id][0]
        return camel(n.id)

    def e_JoinedStr(self, n, c):
        out = '`'
        for v in n.values:
            if isinstance(v, ast.Constant):
                out += v.value.replace('\\', '\\\\').replace('`', '\\`').replace('${', '\\${')
            else:
                spec = None
                if v.format_spec is not None:
                    spec = ''.join(x.value for x in v.format_spec.values)
                inner = self.expr(v.value, c)
                if spec: out += '${pyFmt(' + inner + ', ' + json.dumps(spec) + ')}'
                else:
                    out += '${' + (inner if self.ty(v.value, c) == 'str' else 'pyStr(' + inner + ')') + '}'
        return out + '`'

    def e_List(self, n, c): return '[' + ', '.join(self.expr(e, c) for e in n.elts) + ']'
    e_Tuple = e_List

    def e_Dict(self, n, c):
        items = []
        for k, v in zip(n.keys, n.values):
            if k is None: items.append('...' + self.expr(v, c)); continue
            if isinstance(k, ast.Constant) and isinstance(k.value, str):
                kk = json.dumps(k.value, ensure_ascii=False)
            else:
                kk = '[' + self.expr(k, c) + ']'
            items.append(f'{kk}: {self.expr(v, c)}')
        return '{' + ', '.join(items) + '}'

    def e_UnaryOp(self, n, c):
        if isinstance(n.op, ast.Not): return '!' + self.paren(self.cond(n.operand, c))
        o = self.paren(self.expr(n.operand, c))
        return ('-' if isinstance(n.op, ast.USub) else '+') + o

    def e_BinOp(self, n, c):
        a, b = self.expr(n.left, c), self.expr(n.right, c)
        ta, tb = self.ty(n.left, c), self.ty(n.right, c)
        op = n.op
        pa = lambda s: self.paren(s) if not re.fullmatch(r'-?[\w.$]+', s) else s
        if isinstance(op, ast.Add):
            if ta == 'num' and tb == 'num': return f'{pa(a)} + {pa(b)}'
            if ta == 'str' and tb == 'str': return f'{pa(a)} + {pa(b)}'
            return f'pyAdd({a}, {b})'
        if isinstance(op, ast.Sub): return f'{pa(a)} - {pa(b)}'
        if isinstance(op, ast.Mult):
            if (ta and (ta.startswith('list') or ta == 'str')) or (tb and (tb.startswith('list') or tb == 'str')): return f'pyMul({a}, {b})'
            return f'{pa(a)} * {pa(b)}'
        if isinstance(op, ast.Div): return f'{pa(a)} / {pa(b)}'
        if isinstance(op, ast.FloorDiv): return f'Math.floor({pa(a)} / {pa(b)})'
        if isinstance(op, ast.Mod): return f'pyMod({a}, {b})'
        if isinstance(op, ast.Pow): return f'{pa(a)} ** {pa(b)}'
        raise NotImplementedError(f'binop {type(op).__name__}')

    def e_BoolOp(self, n, c):
        # value-preserving and/or
        vals = [self.expr(v, c) for v in n.values]
        if all(self.ty(v, c) == 'bool' for v in n.values):
            return '(' + (' && ' if isinstance(n.op, ast.And) else ' || ') + ''.join([]) .join([]) + ')' if False else '(' + (' && ' if isinstance(n.op, ast.And) else ' || ').join(vals) + ')'
        fn = 'pyAnd' if isinstance(n.op, ast.And) else 'pyOr'
        out = vals[-1]
        for v in reversed(vals[:-1]):
            out = f'{fn}({v}, () => {out})'
        return out

    def e_Compare(self, n, c):
        parts = []
        left = n.left
        for op, right in zip(n.ops, n.comparators):
            a, b = self.expr(left, c), self.expr(right, c)
            ta, tb = self.ty(left, c), self.ty(right, c)
            simple = (ta in ('num', 'str', 'bool')) or (tb in ('num', 'str', 'bool'))
            if isinstance(op, (ast.Is, ast.IsNot)):
                none_r = isinstance(right, ast.Constant) and right.value is None
                s = f'{self.paren(a)} == null' if none_r else f'{a} === {b}'
                if isinstance(op, ast.IsNot): s = f'{self.paren(a)} != null' if none_r else f'{a} !== {b}'
            elif isinstance(op, ast.Eq): s = f'{a} === {b}' if simple else f'pyEq({a}, {b})'
            elif isinstance(op, ast.NotEq): s = f'{a} !== {b}' if simple else f'!pyEq({a}, {b})'
            elif isinstance(op, ast.In): s = f'pyIn({a}, {b})'
            elif isinstance(op, ast.NotIn): s = f'!pyIn({a}, {b})'
            else:
                sym = {ast.Lt: '<', ast.LtE: '<=', ast.Gt: '>', ast.GtE: '>='}[type(op)]
                s = f'{a} {sym} {b}'
            parts.append(s)
            left = right
        return ' && '.join(parts) if len(parts) > 1 else parts[0]

    def e_IfExp(self, n, c):
        return f'({self.cond(n.test, c)} ? {self.expr(n.body, c)} : {self.expr(n.orelse, c)})'

    def e_Attribute(self, n, c):
        if isinstance(n.value, ast.Name) and n.value.id == 'math' and n.attr == 'pi': return 'Math.PI'
        if n.attr == 'length' and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Name) and n.value.func.id == 'generate_cutout_polygon':
            c.imports.add('cutout_perimeter')
            return 'cutoutPerimeter(' + ', '.join(self.expr(a, c) for a in n.value.args) + ')'
        return f'{self.paren(self.expr(n.value, c))}.{camel(n.attr)}'

    def e_Subscript(self, n, c):
        base = self.expr(n.value, c)
        sl = n.slice
        if isinstance(sl, ast.Slice):
            lo = self.expr(sl.lower, c) if sl.lower else 'undefined'
            hi = self.expr(sl.upper, c) if sl.upper else 'undefined'
            return f'pySlice({base}, {lo}, {hi})'
        idx = self.expr(sl, c)
        if isinstance(sl, ast.Constant) and isinstance(sl.value, str): return f'{self.paren(base)}[{idx}]'
        neg = (isinstance(sl, ast.UnaryOp) and isinstance(sl.op, ast.USub)) or (isinstance(sl, ast.BinOp) and isinstance(sl.op, ast.Sub) and self.ty(n.value, c) != 'dict')
        if neg: return f'pyAt({base}, {idx})'
        return f'{self.paren(base)}[{idx}]'

    def e_Lambda(self, n, c):
        c2 = Ctx(c.ts, c.cls); c2.env = dict(c.env); c2.imports = c.imports
        ps = ', '.join(camel(a.arg) for a in n.args.args)
        return f'({ps}) => {self.expr(n.body, c2)}'

    def e_ListComp(self, n, c):
        c2 = self.comp_env(n.generators, c); c2.imports = c.imports
        body = f'_r.push({self.expr(n.elt, c2)});'
        for g in reversed(n.generators):
            for cond_ in reversed(g.ifs): body = f'if ({self.cond(cond_, c2)}) {{ {body} }}'
            body = f'for (const {self.target_decl(g.target)} of {self.iter_expr(g.iter, c2)}) {{ {body} }}'
        return f'(() => {{ const _r: any[] = []; {body} return _r; }})()' if self.ts else f'(() => {{ const _r = []; {body} return _r; }})()'
    e_GeneratorExp = e_ListComp

    def target_decl(self, t):
        if isinstance(t, ast.Name): return camel(t.id)
        if isinstance(t, ast.Tuple): return '[' + ', '.join(self.target_decl(e) for e in t.elts) + ']'
        raise NotImplementedError('target')

    def iter_expr(self, it, c):
        return self.expr(it, c)

    def e_Starred(self, n, c): return '...' + self.expr(n.value, c)

    def e_Call(self, n, c):
        f = n.func
        args = [self.expr(a, c) for a in n.args]
        kw = {k.arg: k.value for k in n.keywords}
        if isinstance(f, ast.Name):
            nm = f.id
            if nm in CTORS:
                fields = list(DATACLASS_FIELDS[nm].keys())
                obj = {}
                for fld, a in zip(fields, n.args): obj[fld] = self.expr(a, c)
                for k, v in kw.items(): obj[k] = self.expr(v, c)
                return f'{CTORS[nm]}({{' + ', '.join(f'{camel(k)}: {v}' for k, v in obj.items()) + '})'
            if nm == 'len':
                t = self.ty(n.args[0], c)
                return f'{self.paren(args[0])}.length' if t and (t.startswith('list') or t in ('str', 'pt')) else f'pyLen({args[0]})'
            if nm in ('max', 'min'):
                if len(n.args) >= 2 and all(self.ty(a, c) == 'num' for a in n.args) and not kw:
                    return f'Math.{nm}({", ".join(args)})'
                return f'py{nm.capitalize()}({", ".join(args)})'
            if nm == 'abs': return f'Math.abs({args[0]})'
            if nm == 'int': return f'Math.trunc({args[0]})'
            if nm == 'float': return args[0]
            if nm == 'round':
                return f'pyRound({args[0]})' if len(args) == 1 else f'pyRoundN({", ".join(args)})'
            if nm == 'str': return f'pyStr({args[0]})'
            if nm == 'sum': return f'pySum({args[0]})'
            if nm == 'list': return f'pyList({args[0]})' if args else '[]'
            if nm == 'sorted':
                key = self.expr(kw['key'], c) if 'key' in kw else 'undefined'
                return f'pySorted({args[0]}, {key})'
            if nm == 'reversed': return f'pyReversed({args[0]})'
            if nm == 'enumerate': return f'pyEnumerate({", ".join(args)})'
            if nm == 'zip': return f'pyZip({", ".join(args)})'
            if nm == 'range': return f'pyRange({", ".join(args)})'
            if nm == 'any': return f'pyAny({args[0]})'
            if nm == 'all': return f'pyAll({args[0]})'
            if nm == 'next': return f'pyNext({", ".join(args)})'
            if nm == 'id': return f'pyId({args[0]})'
            if nm == 'isinstance': raise NotImplementedError('isinstance')
            if nm == 'compute_live_seam_deltas':
                c.imports.add(nm); return f'computeLiveSeamDeltas({self.paren(args[0])}.pieces)'
            sig = FUNC_SIGS.get((None, nm))
            return self.call_with_sig(self.e_Name(f, c), sig, n, args, kw, c)
        if isinstance(f, ast.Attribute):
            at = f.attr
            if isinstance(f.value, ast.Name):
                b = f.value.id
                if b == 'math':
                    if at in MATH_MAP: return f'{MATH_MAP[at]}({", ".join(args)})'
                    raise NotImplementedError('math.' + at)
                if b == 'np' and at == 'linspace':
                    c.imports.add('linspace')
                    ep = self.expr(kw['endpoint'], c) if 'endpoint' in kw else 'true'
                    return f'linspace({", ".join(args)}, {ep})'
                if b in ('SloperEngine', 'AccessoriesEngine', 'PerformanceEngine'):
                    sig = FUNC_SIGS.get((b, at))
                    return self.call_with_sig(f'{b}.{camel(at)}', sig, n, args, kw, c, cls=b)
            base = self.expr(f.value, c)
            bt = self.ty(f.value, c)
            if at == 'append': return f'{self.paren(base)}.push({args[0]})'
            if at == 'extend': return f'{self.paren(base)}.push(...{args[0]})'
            if at == 'insert': return f'{self.paren(base)}.splice({args[0]}, 0, {args[1]})'
            if at == 'get': return f'pyGet({base}, {", ".join(args)})'
            if at == 'items': return f'Object.entries({base})'
            if at == 'keys': return f'Object.keys({base})'
            if at == 'values': return f'Object.values({base})'
            if at == 'startswith': return f'{self.paren(base)}.startsWith({args[0]})'
            if at == 'endswith': return f'{self.paren(base)}.endsWith({args[0]})'
            if at == 'join': return f'{args[0]}.join({base})'
            if at == 'upper': return f'{self.paren(base)}.toUpperCase()'
            if at == 'lower': return f'{self.paren(base)}.toLowerCase()'
            if at == 'copy': return f'pyList({base})'
            if at == 'pop': return f'{self.paren(base)}.pop({", ".join(args)})'
            if at == 'clear': return f'pyClear({base})'
            if at == 'isalnum': return f'pyIsAlnum({base})'
            call_args = list(args)
            if kw:
                call_args.append('{' + ', '.join(f'{k}: {self.expr(v, c)}' for k, v in kw.items()) + '}')
            return f'{self.paren(base)}.{camel(at)}({", ".join(call_args)})'
        raise NotImplementedError('call target')

    def call_with_sig(self, fname, sig, n, args, kw, c, cls=None):
        if not kw:
            return f'{fname}({", ".join(args)})'
        if sig is None: raise NotImplementedError(f'kwargs to unknown {fname} line {n.lineno}')
        pos = list(args)
        for p in sig[len(pos):]:
            if p in kw: pos.append(self.expr(kw[p], c))
            else: pos.append('undefined')
        while pos and pos[-1] == 'undefined': pos.pop()
        extra = set(kw) - set(sig)
        if extra: raise NotImplementedError(f'unknown kwargs {extra}')
        return f'{fname}({", ".join(pos)})'

    # ---------- statements ----------
    def collect_assigned(self, body):
        names = []
        def add_target(t):
            if isinstance(t, ast.Name):
                if t.id not in names: names.append(t.id)
            elif isinstance(t, (ast.Tuple, ast.List)):
                for e in t.elts: add_target(e)
        def walk(stmts):
            for s in stmts:
                if isinstance(s, ast.Assign):
                    for t in s.targets: add_target(t)
                elif isinstance(s, (ast.AugAssign, ast.AnnAssign)): add_target(s.target)
                elif isinstance(s, ast.For):
                    add_target(s.target); walk(s.body); walk(s.orelse)
                elif isinstance(s, (ast.If, ast.While)):
                    walk(s.body); walk(s.orelse)
        walk(body)
        return names

    def stmts(self, body, c, ind):
        out = []
        for s in body: out.extend(self.stmt(s, c, ind))
        return out

    def assign_target(self, t, c):
        if isinstance(t, ast.Name): return camel(t.id)
        if isinstance(t, (ast.Tuple, ast.List)): return '[' + ', '.join(self.assign_target(e, c) for e in t.elts) + ']'
        if isinstance(t, ast.Attribute): return self.e_Attribute(t, c)
        if isinstance(t, ast.Subscript):
            return f'{self.paren(self.expr(t.value, c))}[{self.expr(t.slice, c)}]'
        raise NotImplementedError('target ' + type(t).__name__)

    def stmt(self, s, c, ind):
        P = '  ' * ind
        if isinstance(s, ast.Assign):
            vt = self.ty(s.value, c)
            v = self.expr(s.value, c)
            lines = []
            for t in s.targets:
                tgt = self.assign_target(t, c)
                pre = ';' if tgt.startswith('[') else ''
                lines.append(f'{P}{pre}{tgt} = {v};')
                self.bind(t, vt, c)
            return lines
        if isinstance(s, ast.AnnAssign):
            t = ann_type(s.annotation)
            if s.value is None: self.bind(s.target, t, c); return []
            v = self.expr(s.value, c)
            vt = self.ty(s.value, c) or t
            self.bind(s.target, vt, c)
            return [f'{P}{self.assign_target(s.target, c)} = {v};']
        if isinstance(s, ast.AugAssign):
            tgt = self.assign_target(s.target, c)
            v = self.expr(s.value, c)
            tt, vt = self.ty(s.target, c), self.ty(s.value, c)
            if isinstance(s.op, ast.Add) and not (tt == 'num' and vt == 'num') and not (tt == 'str' and vt == 'str'):
                return [f'{P}{tgt} = pyAdd({tgt}, {v});']
            sym = {ast.Add: '+', ast.Sub: '-', ast.Mult: '*', ast.Div: '/'}.get(type(s.op))
            if sym is None: raise NotImplementedError('augop')
            return [f'{P}{tgt} {sym}= {v};']
        if isinstance(s, ast.Expr):
            if isinstance(s.value, ast.Constant): return []
            return [f'{P}{self.expr(s.value, c)};']
        if isinstance(s, ast.Return):
            return [f'{P}return {self.expr(s.value, c) if s.value else ""};'.replace('return ;', 'return;')]
        if isinstance(s, ast.If):
            out = [f'{P}if ({self.cond(s.test, c)}) {{']
            out += self.stmts(s.body, c, ind + 1)
            orelse = s.orelse
            while orelse:
                if len(orelse) == 1 and isinstance(orelse[0], ast.If):
                    e = orelse[0]
                    out.append(f'{P}}} else if ({self.cond(e.test, c)}) {{')
                    out += self.stmts(e.body, c, ind + 1)
                    orelse = e.orelse
                else:
                    out.append(f'{P}}} else {{')
                    out += self.stmts(orelse, c, ind + 1)
                    orelse = []
            out.append(f'{P}}}')
            return out
        if isinstance(s, ast.For):
            it = self.expr(s.iter, c)
            self.bind(s.target, self.elem_of(s.iter, self.ty(s.iter, c), c), c)
            tgt = self.assign_target(s.target, c)
            out = [f'{P}for ({tgt} of {it}) {{' if not tgt.startswith('[') else f'{P}for ({tgt} of {it}) {{']
            out += self.stmts(s.body, c, ind + 1)
            out.append(f'{P}}}')
            return out
        if isinstance(s, ast.While):
            out = [f'{P}while ({self.cond(s.test, c)}) {{']
            out += self.stmts(s.body, c, ind + 1); out.append(f'{P}}}')
            return out
        if isinstance(s, ast.Continue): return [f'{P}continue;']
        if isinstance(s, ast.Break): return [f'{P}break;']
        if isinstance(s, ast.Pass): return []
        if isinstance(s, ast.FunctionDef):
            return self.func(s, c, ind, nested=True)
        raise NotImplementedError(f'stmt {type(s).__name__} line {s.lineno}')

    def params(self, fn, c):
        a = fn.args
        names = [x.arg for x in a.args]
        defaults = [None] * (len(names) - len(a.defaults)) + list(a.defaults)
        out = []
        for nm, d, arg in zip(names, defaults, a.args):
            c.env[nm] = ann_type(arg.annotation)
            s = camel(nm)
            if self.ts: s += ': any'
            if d is not None: s += ' = ' + self.expr(d, c)
            out.append(s)
        return out

    def func(self, fn, c0, ind, nested=False, static=False, export=False):
        P = '  ' * ind
        c = Ctx(c0.ts, c0.cls); c.imports = c0.imports
        c.env = dict(c0.env) if nested else {}
        ps = self.params(fn, c)
        ret = ': any' if self.ts else ''
        if static: head = f'{P}static {camel(fn.name)}({", ".join(ps)}){ret} {{'
        elif nested: head = f'{P}function {camel(fn.name)}({", ".join(ps)}){ret} {{'
        else: head = f'{P}{"export " if export and self.ts else ""}function {camel(fn.name)}({", ".join(ps)}){ret} {{'
        out = [head]
        pnames = {x.arg for x in fn.args.args}
        hoist = [n for n in self.collect_assigned(fn.body) if n not in pnames]
        if hoist:
            decl = ', '.join(camel(h) + (': any' if self.ts else '') for h in hoist)
            out.append(f'{P}  let {decl};')
        out += self.stmts(fn.body, c, ind + 1)
        out.append(f'{P}}}')
        return out

RUNTIME_NAMES = ['pyIsAlnum','truthy','pyEq','pyIn','pyAdd','pyMul','pyMod','pySlice','pyAt','pyGet','pyMax','pyMin','pySum','pyAny','pyAll','pyRange','pyEnumerate','pyZip','pyReversed','pySorted','pyNext','pyLen','pyStr','pyFmt','pyRound','pyRoundN','pyList','pyAnd','pyOr','pyRadians','pyDegrees','pyClear']


# ---- property rewrite: BodyMeasurements @property -> helper function calls
PROPS = {'frame_bust': 'frameBust', 'cup_diff_cm': 'cupDiffCm', 'estimated_cup_label': 'estimatedCupLabel'}
_plain_attribute = Emitter.e_Attribute


def _attribute_with_props(self, n, c):
    if n.attr in PROPS and self.ty(n.value, c) == 'BodyMeasurements':
        return f'{PROPS[n.attr]}({self.expr(n.value, c)})'
    return _plain_attribute(self, n, c)


Emitter.e_Attribute = _attribute_with_props
EXTERN['crochet_table'] = ('crochetTable', 'crochet')
EXTERN['_dedupe_closed_ring'] = ('dedupeClosedRing', 'geometry')
