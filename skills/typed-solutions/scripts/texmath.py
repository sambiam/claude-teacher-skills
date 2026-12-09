"""
texmath.py - LaTeX-subset markup -> real Word equation objects (OMML), plus a size estimate.

The markup is the same one handwritten-solutions used, so an existing spec
works unchanged, and it accepts ordinary LaTeX on top:

    x^2  x^{-3}  x_1  \\frac{a}{b}  \\dfrac  \\sqrt{x}  \\sqrt[3]{x}  ( ) [ ]  (auto-sized)
    \\pi \\theta \\alpha \\beta \\times \\div \\cdot \\pm \\le \\ge \\lt \\gt \\ne \\approx
    \\infty \\to \\therefore \\deg  ^\\circ  \\sin \\cos \\tan \\ln \\log  f'  f^{\\prime}
    \\text{words}  \\mathrm{cm}   \\quad  \\,   \\tick   \\left( \\right) (ignored)

Words: a run of two or more letters that is not a function name (max, min,
so, ROC, cm, is) is set upright as plain text, the way it reads on a page.
Single letters are italic variables, so write a one-letter unit as
\\text{L} or \\text{m}.

    from texmath import parse, to_omml_items, measure
    tree = parse(r"f'(x) = 12x^2 + \\frac{12}{x^3} \\tick")
"""
import re
from lxml import etree
from PIL import ImageFont

M = 'http://schemas.openxmlformats.org/officeDocument/2006/math'
W = 'http://schemas.openxmlformats.org/wordprocessingml/2006/main'
XML_SPACE = '{http://www.w3.org/XML/1998/namespace}space'

SYM = {'pi': 'π', 'theta': 'θ', 'alpha': 'α', 'beta': 'β', 'gamma': 'γ', 'lambda': 'λ', 'mu': 'μ',
       'sigma': 'σ', 'phi': 'φ', 'Delta': 'Δ', 'Sigma': 'Σ', 'times': '×', 'div': '÷', 'cdot': '⋅',
       'deg': '°', 'circ': '°', 'therefore': '∴', 'gt': '>', 'lt': '<', 'le': '≤', 'leq': '≤',
       'ge': '≥', 'geq': '≥', 'pm': '±', 'mp': '∓', 'prime': '′', 'infty': '∞', 'to': '→',
       'rightarrow': '→', 'Rightarrow': '⇒', 'implies': '⇒', 'approx': '≈', 'neq': '≠', 'ne': '≠',
       'dollar': '$', '%': '%', 'ldots': '…', 'dots': '…', 'cdots': '⋯', 'in': '∈', 'checkmark': '✓'}
FUNCS = {'sin', 'cos', 'tan', 'ln', 'log', 'exp', 'lim', 'sec', 'csc', 'cot', 'min', 'max'}
IGNORE = {'left', 'right', 'big', 'Big', 'bigg', 'displaystyle', 'textstyle', '!', ';', ':', ' '}
OPS = set('=+−×÷<>≤≥±∓≈≠→⇒∈')
TICK = '✓'


# ------------------------------------------------------------------ parser
def tokenize(s):
    toks = []; i = 0
    while i < len(s):
        c = s[i]
        if c == '\\':
            m = re.match(r'\\([A-Za-z]+|.)', s[i:]); toks.append('\\' + m.group(1)); i += len(m.group(0))
            if s[i:i + 1] == ' ' and m.group(1).isalpha(): i += 1
        else:
            toks.append(c); i += 1
    return toks


class _P:
    def __init__(s, toks): s.t = toks; s.i = 0
    def peek(s): return s.t[s.i] if s.i < len(s.t) else None
    def take(s): s.i += 1; return s.t[s.i - 1]

    def row(s, stop=None):
        items = []
        while s.peek() is not None and s.peek() != stop:
            a = s.atom()
            if a is None: continue
            while s.peek() in ('^', '_'):
                op = s.take(); arg = s.arg()
                if op == '^' and arg[1] and arg[1][0] == ('ch', '°') and len(arg[1]) == 1:
                    a = ('row', [a, ('ch', '°')]); continue
                if op == '^' and a[0] == 'sub': a = ('subsup', a[1], a[2], arg)
                elif op == '_' and a[0] == 'sup': a = ('subsup', a[1], arg, a[2])
                else: a = ('sup' if op == '^' else 'sub', a, arg)
            items.append(a)
        if stop and s.peek() == stop: s.take()
        return ('row', _group(items))

    def arg(s):
        while s.peek() == ' ': s.take()
        if s.peek() == '{': s.take(); return s.row('}')
        a = s.atom()
        return ('row', [a] if a is not None else [])

    def atom(s):
        t = s.take()
        if t == '{': return s.row('}')
        if t in ('\\frac', '\\dfrac', '\\tfrac'): a = s.arg(); b = s.arg(); return ('frac', a, b)
        if t == '\\sqrt':
            idx = None
            if s.peek() == '[': s.take(); idx = s.row(']')
            return ('sqrt', s.arg(), idx)
        if t == '\\tick': return ('tick',)
        if t in ('\\text', '\\mathrm', '\\textrm', '\\operatorname', '\\mbox'):
            s.take() if s.peek() == '{' else None
            txt = ''
            depth = 0
            while s.peek() is not None and not (s.peek() == '}' and depth == 0):
                c = s.take()
                depth += c == '{'; depth -= c == '}'
                txt += c[1:] if c.startswith('\\') and len(c) == 2 else c
            s.take() if s.peek() == '}' else None
            return ('word', txt)
        if t == '\\,': return ('space', ' ')
        if t == '\\quad': return ('space', '  ')
        if t == '\\qquad': return ('space', '    ')
        if t.startswith('\\'):
            name = t[1:]
            if name in IGNORE: return None
            if name in FUNCS: return ('func', name)
            if name in SYM: return ('ch', SYM[name])
            if name in '{}[]()|%$&#_': return ('ch', name)
            raise KeyError('unknown command \\' + name + ' (add it to SYM in texmath.py)')
        if t == ' ': return ('sp',)
        if t == '-': return ('ch', '−')
        if t == '*': return ('ch', '×')
        if t == "'": return ('ch', '′')
        if t == '}': return None
        return ('ch', t)


def _group(items):
    """letters -> words; matched brackets -> delimiters; spaces kept only next to words"""
    out = []; k = 0
    while k < len(items):                                   # runs of 2+ letters become words / functions
        it = items[k]
        if it[0] == 'ch' and it[1].isalpha() and it[1].isascii():
            j = k
            while j < len(items) and items[j][0] == 'ch' and items[j][1].isalpha() and items[j][1].isascii(): j += 1
            w = ''.join(x[1] for x in items[k:j])
            if j - k >= 2:
                out.append(('func', w) if w in FUNCS else ('word', w)); k = j; continue
        out.append(it); k += 1
    # brackets
    def match(seq):
        res = []; stack = []
        for it in seq:
            if it[0] == 'ch' and it[1] in '([':
                stack.append((it[1], len(res))); res.append(it)
            elif it[0] == 'ch' and it[1] in ')]' and stack:
                o, at = stack.pop()
                inner = res[at + 1:]; del res[at:]
                res.append(('delim', o, ('row', inner), it[1]))
            elif it[0] in ('sup', 'sub', 'subsup') and it[1][0] == 'ch' and it[1][1] in ')]' and stack:
                o, at = stack.pop()
                inner = res[at + 1:]; del res[at:]
                res.append((it[0], ('delim', o, ('row', inner), it[1][1])) + tuple(it[2:]))
            else:
                res.append(it)
        return res
    out = match(out)
    # spaces: keep (as a text space) only where a word, function or tick is beside it
    res = []
    for n, it in enumerate(out):
        if it[0] == 'sp':
            prev = out[n - 1] if n else None; nxt = out[n + 1] if n + 1 < len(out) else None
            if any(x and (x[0] in ('word', 'func', 'tick') or (x[0] in ('sup', 'sub') and x[1][0] == 'word')) for x in (prev, nxt)):
                res.append(('space', ' '))
            continue
        res.append(it)
    return res


def parse(markup):
    return _P(tokenize(markup.strip())).row()


def count_ticks(node):
    if not isinstance(node, tuple) or not node: return 0
    if node[0] == 'tick': return 1
    if node[0] == 'row': return sum(count_ticks(c) for c in node[1])
    return sum(count_ticks(c) for c in node[1:] if isinstance(c, tuple))


def strip_ticks(node):
    if node[0] == 'row':
        return ('row', [strip_ticks(c) for c in node[1] if c[0] != 'tick'])
    return node


def split_at_eq(tree):
    """(lhs_items, rhs_items) split before the first top-level '=' ; rhs None when there is no '='"""
    items = tree[1]
    for k, it in enumerate(items):
        if it == ('ch', '='):
            return items[:k], items[k:]
    return items, None


# ------------------------------------------------------------------ OMML
class Style:
    def __init__(self, pt=12, color='C00000', font='Cambria Math'):
        self.pt = pt; self.color = color.lstrip('#'); self.font = font


def _wrpr(parent, st, italic=None):
    rpr = etree.SubElement(parent, '{%s}rPr' % W)
    f = etree.SubElement(rpr, '{%s}rFonts' % W)
    for a in ('ascii', 'hAnsi', 'cs'): f.set('{%s}%s' % (W, a), st.font)
    if italic: etree.SubElement(rpr, '{%s}i' % W)
    etree.SubElement(rpr, '{%s}color' % W).set('{%s}val' % W, st.color)
    etree.SubElement(rpr, '{%s}sz' % W).set('{%s}val' % W, str(int(round(st.pt * 2))))
    etree.SubElement(rpr, '{%s}szCs' % W).set('{%s}val' % W, str(int(round(st.pt * 2))))
    return rpr


def mrun(text, st, plain=False, upright=False):
    r = etree.Element('{%s}r' % M)
    if plain or upright:
        mp = etree.SubElement(r, '{%s}rPr' % M)
        if plain: etree.SubElement(mp, '{%s}nor' % M)
        else: etree.SubElement(mp, '{%s}sty' % M).set('{%s}val' % M, 'p')
    _wrpr(r, st)
    t = etree.SubElement(r, '{%s}t' % M); t.text = text; t.set(XML_SPACE, 'preserve')
    return r


def _ctrl(el, tag, st):
    pr = etree.SubElement(el, '{%s}%sPr' % (M, tag))
    c = etree.SubElement(pr, '{%s}ctrlPr' % M)
    _wrpr(c, st, italic=True)
    return pr


def _sub(el, tag, node, st):
    e = etree.SubElement(el, '{%s}%s' % (M, tag))
    for k in to_omml_items(node, st): e.append(k)
    return e


def to_omml_items(node, st):
    """OMML elements for a parse node (a row returns its children flattened)"""
    k = node[0]
    if k == 'row':
        out = []; buf = ''
        def flush():
            nonlocal buf
            if buf: out.append(mrun(buf, st)); buf = ''
        for it in node[1]:
            if it[0] == 'ch':
                c = it[1]
                # keep operators in a run with what follows them: a math run that is only '=' (or
                # ends in '=') renders as an inverted question mark in LibreOffice
                buf += c; continue
            flush(); out.extend(to_omml_items(it, st))
        flush()
        return out
    if k == 'ch': return [mrun(node[1], st)]
    if k == 'lead': return [mrun('\u200b', st)]
    if k == 'word': return [mrun(node[1], st, plain=True)]
    if k == 'func': return [mrun(node[1], st, upright=True)]
    if k == 'space': return [mrun(node[1], st, plain=True)]
    if k == 'sp': return []
    if k == 'tick': return [mrun(' ' + TICK, st, plain=True)]
    if k == 'sup':
        el = etree.Element('{%s}sSup' % M); _ctrl(el, 'sSup', st)
        _sub(el, 'e', node[1], st); _sub(el, 'sup', node[2], st); return [el]
    if k == 'sub':
        el = etree.Element('{%s}sSub' % M); _ctrl(el, 'sSub', st)
        _sub(el, 'e', node[1], st); _sub(el, 'sub', node[2], st); return [el]
    if k == 'subsup':
        el = etree.Element('{%s}sSubSup' % M); _ctrl(el, 'sSubSup', st)
        _sub(el, 'e', node[1], st); _sub(el, 'sub', node[2], st); _sub(el, 'sup', node[3], st); return [el]
    if k == 'frac':
        el = etree.Element('{%s}f' % M); _ctrl(el, 'f', st)
        _sub(el, 'num', node[1], st); _sub(el, 'den', node[2], st); return [el]
    if k == 'sqrt':
        el = etree.Element('{%s}rad' % M)
        pr = _ctrl(el, 'rad', st)
        if node[2] is None:
            etree.SubElement(pr, '{%s}degHide' % M).set('{%s}val' % M, '1')
            pr.insert(0, pr[-1])
            etree.SubElement(el, '{%s}deg' % M)
        else:
            _sub(el, 'deg', node[2], st)
        _sub(el, 'e', node[1], st); return [el]
    if k == 'delim':
        el = etree.Element('{%s}d' % M)
        pr = etree.SubElement(el, '{%s}dPr' % M)
        etree.SubElement(pr, '{%s}begChr' % M).set('{%s}val' % M, node[1])   # explicit: LibreOffice
        etree.SubElement(pr, '{%s}endChr' % M).set('{%s}val' % M, node[3])   # draws the default as |
        etree.SubElement(pr, '{%s}sepChr' % M).set('{%s}val' % M, '')
        etree.SubElement(pr, '{%s}grow' % M)
        c = etree.SubElement(pr, '{%s}ctrlPr' % M); _wrpr(c, st, italic=True)
        _sub(el, 'e', node[2], st); return [el]
    raise ValueError(node)


def lead(items):
    """A math element that starts with '=' (or another operator) shows as an inverted question
    mark in LibreOffice; an invisible zero-width space in front fixes it and changes nothing in Word."""
    if not items or (items[0][0] == 'ch' and items[0][1] in OPS):   # an empty cell shows as ¿ too
        return [('lead',)] + list(items)
    return list(items)


def omath(items):
    o = etree.Element('{%s}oMath' % M)
    for k in items: o.append(k)
    return o


def aligned(rows, st):
    """an alignment block: rows of (lhs_items_nodes, rhs_items_nodes) -> m:m with a right- and a
    left-justified column, so every '=' sits under the first line's '='"""
    m = etree.Element('{%s}m' % M)
    pr = etree.SubElement(m, '{%s}mPr' % M)
    etree.SubElement(pr, '{%s}baseJc' % M).set('{%s}val' % M, 'top')
    etree.SubElement(pr, '{%s}plcHide' % M).set('{%s}val' % M, '1')
    etree.SubElement(pr, '{%s}rSpRule' % M).set('{%s}val' % M, '0')
    etree.SubElement(pr, '{%s}cGpRule' % M).set('{%s}val' % M, '3')
    etree.SubElement(pr, '{%s}cGp' % M).set('{%s}val' % M, '0')
    mcs = etree.SubElement(pr, '{%s}mcs' % M)
    for jc in ('right', 'left'):
        mc = etree.SubElement(etree.SubElement(mcs, '{%s}mc' % M), '{%s}mcPr' % M)
        etree.SubElement(mc, '{%s}count' % M).set('{%s}val' % M, '1')
        etree.SubElement(mc, '{%s}mcJc' % M).set('{%s}val' % M, jc)
    c = etree.SubElement(pr, '{%s}ctrlPr' % M); _wrpr(c, st, italic=True)
    for lhs, rhs in rows:
        mr = etree.SubElement(m, '{%s}mr' % M)
        for side in (lhs, rhs):
            e = etree.SubElement(mr, '{%s}e' % M)
            for k in to_omml_items(('row', lead(side)), st): e.append(k)
    return m


# ------------------------------------------------------------------ size estimate (em units)
_FONT = None
def _word_w(text):
    global _FONT
    if _FONT is None:
        for f in ('Caladea-Regular.ttf', 'DejaVuSerif.ttf', 'LiberationSerif-Regular.ttf'):
            try: _FONT = ImageFont.truetype(f, 100); break
            except OSError: continue
    if _FONT is None: return 0.5 * len(text)
    return _FONT.getlength(text) / 100.0

NARROW = set("ijlft1.,;:'′|!")
WIDE = set('mwMW')
def _ch_w(c):
    if c in '=≈≠<>≤≥→⇒∈': return 1.25
    if c in '+−×÷±∓': return 1.1
    if c in '()[]': return 0.38
    if c in NARROW: return 0.3
    if c in WIDE: return 0.85
    if c.isupper(): return 0.68
    return 0.52


def measure(node):
    """(width, ascent, descent) in em of the font size"""
    k = node[0]
    if k == 'row':
        w = 0; a = 0.72; d = 0.22
        for it in node[1]:
            iw, ia, idd = measure(it); w += iw; a = max(a, ia); d = max(d, idd)
        return w, a, d
    if k == 'ch': return _ch_w(node[1]), 0.72, 0.22
    if k in ('word', 'func'): return _word_w(node[1]) + (0.15 if k == 'func' else 0), 0.72, 0.22
    if k == 'space': return {' ': 0.28, ' ': 0.17}.get(node[1], len(node[1]) * 1.0), 0.72, 0.22
    if k in ('sp', 'lead'): return 0, 0.72, 0.22
    if k == 'tick': return 0.95, 0.72, 0.22
    if k in ('sup', 'sub', 'subsup'):
        bw, ba, bd = measure(node[1])
        s = 0.65
        if k == 'sup': ew, ea, ed = measure(node[2]); return bw + s * ew + 0.05, max(ba, 0.32 + s * (ea + ed)), bd
        if k == 'sub': ew, ea, ed = measure(node[2]); return bw + s * ew + 0.05, ba, max(bd, 0.15 + s * (ea + ed))
        sw, sa, sd = measure(node[2]); pw, pa, pd = measure(node[3])
        return bw + s * max(sw, pw) + 0.05, max(ba, 0.32 + s * (pa + pd)), max(bd, 0.15 + s * (sa + sd))
    if k == 'frac':
        nw, na, nd = measure(node[1]); dw, da, dd = measure(node[2])
        return max(nw, dw) + 0.25, 0.35 + na + nd, -0.15 + da + dd
    if k == 'sqrt':
        w, a, d = measure(node[1])
        iw = measure(node[2])[0] * 0.6 if node[2] else 0
        return w + 0.8 + iw, a + 0.15, d
    if k == 'delim':
        w, a, d = measure(node[2])
        return w + 0.8, a + 0.05, d + 0.05
    raise ValueError(node)
