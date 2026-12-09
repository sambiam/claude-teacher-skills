"""
typeddoc.py - write typed worked solutions, as real Word equation objects, over the working
grids of a homework / test / worksheet .docx.

    python typeddoc.py STUDENT.docx SOLUTIONS_SPEC.py OUT.docx [--pdf]

SOLUTIONS_SPEC.py defines
    SOL = {region_index: [part_lines, part_lines, ...], ...}   # one list per part column
          (a box region can be given as just its list of lines)
    part_lines = ['line markup', '= next line \\tick', '@sign + 15 -', ...]  (markup: see texmath.py)
    optional: FONT_PT (12), COLOR ('#C00000'), TICKS (True), SPLIT ({region: n}),
              HEADER ('WORKED SOLUTIONS (teacher copy)'; None leaves the name line alone)
    A spec written for the old handwritten engine works unchanged (U_CM, PEN_CM, NEAT, SEED are ignored).

Each part becomes one transparent text box laid over its working space, holding one
paragraph per step. A step and the continuation lines under it ('= ...') form an
alignment block, so every '=' sits under the first line's '=' exactly as it would be
written by hand. Run  python grids.py STUDENT.docx  first to see which region is which.
"""
import os, re, subprocess, sys, zipfile
from lxml import etree
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import texmath as tm
from grids import inventory, NS, q, W

DXA_CM = 2.54 / 1440
EMU_CM = 360000
PT_CM = 2.54 / 72
M = tm.M


# ---------------------------------------------------------------- blocks
def is_cont(line): return line.strip().startswith('=')
def is_sign(line): return line.strip().startswith('@sign')


def make_blocks(lines):
    blocks = []
    for L in lines:
        if is_sign(L): blocks.append({'kind': 'sign', 'rows': [L]})
        elif is_cont(L) and blocks and blocks[-1]['kind'] == 'eq': blocks[-1]['rows'].append(L)
        else: blocks.append({'kind': 'eq', 'rows': [L]})
    return blocks


def sign_tokens(L):
    return L.strip()[5:].split()


def block_size(b, pt, gap_pt):
    """(width_cm, height_cm) of a block at font size pt"""
    em = pt * PT_CM
    if b['kind'] == 'sign':
        toks = sign_tokens(b['rows'][0]); nroots = sum(1 for t in toks if t not in '+-')
        return (0.3 * 2 + 1.2 * (nroots + 1) + 0.8 * nroots), 2 * 1.45 * em + gap_pt * PT_CM
    lw = rw = 0; h = 0
    for k, row in enumerate(b['rows']):
        tree = tm.parse(row)
        lhs, rhs = tm.split_at_eq(tree) if k == 0 else ([], tree[1])
        if rhs is None: lhs, rhs = [], lhs
        w1 = tm.measure(('row', lhs))[0]; w2, a, d = tm.measure(('row', rhs))
        a = max(a, tm.measure(('row', lhs))[1]); d = max(d, tm.measure(('row', lhs))[2])
        lw = max(lw, w1); rw = max(rw, w2)
        h += (a + d + 0.22) * em
    return (lw + rw) * em, h + gap_pt * PT_CM


def place_part(lines, Wcm, Hcm, pt, overflow_cm=0.45, pad_x=0.2, pad_top=0.08):
    """Choose rows and size: one step per line if it fits; otherwise chain continuation steps
    across the line ('... = ... = ...') as a teacher does on the board; then allow a small
    run-over below the box; only then set the type smaller (never below 80%)."""
    for scale in (1.0, 0.92, 0.85, 0.8):
        p = pt * scale
        blocks = make_blocks(lines)
        def total(bs, gap=2.0): return pad_top + sum(block_size(b, p, gap)[1] for b in bs)
        while total(blocks) > Hcm + 0.12:
            best = None
            for bi, b in enumerate(blocks):
                if b['kind'] != 'eq': continue
                for i in range(len(b['rows']) - 1):
                    cand = dict(b, rows=b['rows'][:i] + [b['rows'][i] + ' ' + b['rows'][i + 1]] + b['rows'][i + 2:])
                    w = block_size(cand, p, 0)[0]
                    if w <= Wcm - 2 * pad_x and (best is None or w < best[0]): best = (w, bi, cand)
            if best is None: break
            blocks[best[1]] = best[2]
        widest = max(block_size(b, p, 0)[0] for b in blocks)
        if total(blocks) <= Hcm + overflow_cm and widest <= Wcm - 2 * pad_x + 0.2: break
    # spread spare height between blocks (neater than packing them at the top)
    used = total(blocks)
    gap = 2.0
    if used < Hcm and len(blocks) > 1:
        gap = min(10.0, 2.0 + (Hcm - used) / PT_CM / (len(blocks) - 1) * 0.6)
    used = total(blocks, gap)
    return blocks, p, gap, used, widest


# ---------------------------------------------------------------- XML
def para(gap_pt, keep=None):
    p = etree.Element(q('p'))
    ppr = etree.SubElement(p, q('pPr'))
    sp = etree.SubElement(ppr, q('spacing')); sp.set(q('before'), '0'); sp.set(q('after'), str(int(gap_pt * 20)))
    sp.set(q('line'), '240'); sp.set(q('lineRule'), 'auto')
    etree.SubElement(ppr, q('jc')).set(q('val'), 'left')
    return p


def eq_paragraph(block, st, gap_pt, ticks):
    p = para(gap_pt)
    omp = etree.SubElement(p, '{%s}oMathPara' % M)
    pr = etree.SubElement(omp, '{%s}oMathParaPr' % M)
    etree.SubElement(pr, '{%s}jc' % M).set('{%s}val' % M, 'left')
    trees = [tm.parse(r) for r in block['rows']]
    if not ticks: trees = [tm.strip_ticks(t) for t in trees]
    if len(trees) == 1:
        omp.append(tm.omath(tm.to_omml_items(('row', tm.lead(trees[0][1])), st)))
        return p
    rows = []
    lhs, rhs = tm.split_at_eq(trees[0])
    if rhs is None:                 # first line has no '=': each line on its own, left-aligned
        out = []
        for k, t in enumerate(trees):
            b = para(gap_pt if k == len(trees) - 1 else 2)
            mp = etree.SubElement(b, '{%s}oMathPara' % M)
            etree.SubElement(etree.SubElement(mp, '{%s}oMathParaPr' % M), '{%s}jc' % M).set('{%s}val' % M, 'left')
            mp.append(tm.omath(tm.to_omml_items(('row', tm.lead(t[1])), st)))
            out.append(b)
        return out
    rows.append((lhs, rhs))
    for t in trees[1:]: rows.append(([], t[1]))
    omp.append(tm.omath([tm.aligned(rows, st)]))
    return p


def sign_table(block, st, gap_pt):
    """number line, a tick at each root, signs above the line and roots below it"""
    toks = sign_tokens(block['rows'][0])
    cols = [];
    cols.append(('end', 0.3))
    for t in toks:
        if t in '+-': cols.append(('seg', 1.2, t))
        else: cols += [('rootL', 0.4, t), ('rootR', 0.4, t)]
    cols.append(('end', 0.3))
    dxa = lambda cm: str(int(round(cm / DXA_CM)))
    tbl = etree.Element(q('tbl'))
    tpr = etree.SubElement(tbl, q('tblPr'))
    tw_ = etree.SubElement(tpr, q('tblW')); tw_.set(q('w'), dxa(sum(c[1] for c in cols))); tw_.set(q('type'), 'dxa')
    tl = etree.SubElement(tpr, q('tblLayout')); tl.set(q('type'), 'fixed')
    mar = etree.SubElement(tpr, q('tblCellMar'))
    for e in ('left', 'right', 'top', 'bottom'):
        x = etree.SubElement(mar, q(e)); x.set(q('w'), '0'); x.set(q('type'), 'dxa')
    g = etree.SubElement(tbl, q('tblGrid'))
    for c in cols: etree.SubElement(g, q('gridCol')).set(q('w'), dxa(c[1]))
    col = st.color
    def cell(tr, w, span=1, borders=(), content=None):
        tc = etree.SubElement(tr, q('tc')); pr = etree.SubElement(tc, q('tcPr'))
        tw = etree.SubElement(pr, q('tcW')); tw.set(q('w'), dxa(w)); tw.set(q('type'), 'dxa')
        if span > 1: etree.SubElement(pr, q('gridSpan')).set(q('val'), str(span))
        bd = etree.SubElement(pr, q('tcBorders'))
        for e in ('top', 'left', 'bottom', 'right'):
            b = etree.SubElement(bd, q(e))
            if e in borders:
                b.set(q('val'), 'single'); b.set(q('sz'), '8'); b.set(q('color'), col)
            else: b.set(q('val'), 'nil')
        etree.SubElement(pr, q('vAlign')).set(q('val'), 'bottom' if content and content[0] == 'sign' else 'top')
        p = etree.SubElement(tc, q('p')); ppr = etree.SubElement(p, q('pPr'))
        s = etree.SubElement(ppr, q('spacing')); s.set(q('before'), '0'); s.set(q('after'), '0')
        etree.SubElement(ppr, q('jc')).set(q('val'), 'center')
        if content and content[0] == 'sign':           # a lone + or − as plain text (a lone operator
            r = etree.SubElement(p, q('r')); tm._wrpr(r, st)   # in an equation renders badly)
            t = etree.SubElement(r, q('t')); t.text = {'+': '+', '-': '−'}.get(content[1], content[1])
        elif content:
            p.append(tm.omath(tm.to_omml_items(('row', tm.lead(tm.parse(content[1])[1])), st)))
    r1 = etree.SubElement(tbl, q('tr'))
    h = etree.SubElement(etree.SubElement(r1, q('trPr')), q('trHeight')); h.set(q('val'), str(int(st.pt * 1.5 * 20))); h.set(q('hRule'), 'exact')
    for c in cols:
        if c[0] == 'seg': cell(r1, c[1], borders=('bottom',), content=('sign', c[2]))
        elif c[0] == 'rootL': cell(r1, c[1], borders=('bottom', 'right'))
        else: cell(r1, c[1], borders=('bottom',))
    r2 = etree.SubElement(tbl, q('tr'))
    k = 0
    while k < len(cols):
        c = cols[k]
        if c[0] == 'rootL': cell(r2, c[1] * 2, span=2, content=('root', c[2])); k += 2; continue
        cell(r2, c[1]); k += 1
    after = para(gap_pt)
    return [tbl, after]


NSDECL = ('xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" '
          'xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
          'xmlns:wp="http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing" '
          'xmlns:wps="http://schemas.microsoft.com/office/word/2010/wordprocessingShape" '
          'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
          'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math"')


def textbox_run(docpr_id, offx_cm, offy_cm, w_cm, h_cm, z, content):
    E = lambda cm: int(round(cm * EMU_CM))
    x = ('<w:r %s><w:rPr><w:noProof/></w:rPr><mc:AlternateContent><mc:Choice Requires="wps"><w:drawing>'
         '<wp:anchor distT="0" distB="0" distL="0" distR="0" simplePos="0" relativeHeight="%d" behindDoc="0" locked="0" layoutInCell="1" allowOverlap="1">'
         '<wp:simplePos x="0" y="0"/><wp:positionH relativeFrom="column"><wp:posOffset>%d</wp:posOffset></wp:positionH>'
         '<wp:positionV relativeFrom="paragraph"><wp:posOffset>%d</wp:posOffset></wp:positionV>'
         '<wp:extent cx="%d" cy="%d"/><wp:effectExtent l="0" t="0" r="0" b="0"/><wp:wrapNone/>'
         '<wp:docPr id="%d" name="Solution %d"/><wp:cNvGraphicFramePr/>'
         '<a:graphic><a:graphicData uri="http://schemas.microsoft.com/office/word/2010/wordprocessingShape">'
         '<wps:wsp><wps:cNvSpPr txBox="1"/><wps:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="%d" cy="%d"/></a:xfrm>'
         '<a:prstGeom prst="rect"><a:avLst/></a:prstGeom><a:noFill/><a:ln><a:noFill/></a:ln></wps:spPr>'
         '<wps:txbx><w:txbxContent/></wps:txbx>'
         '<wps:bodyPr rot="0" vert="horz" wrap="square" lIns="0" tIns="0" rIns="0" bIns="0" anchor="t" anchorCtr="0"><a:noAutofit/></wps:bodyPr>'
         '</wps:wsp></a:graphicData></a:graphic></wp:anchor></w:drawing></mc:Choice></mc:AlternateContent></w:r>') % (
        NSDECL, z, E(offx_cm), E(offy_cm), E(w_cm), E(h_cm), docpr_id, docpr_id, E(w_cm), E(h_cm))
    run = etree.fromstring(x)
    box = run.find('.//' + q('txbxContent'))
    for el in content: box.append(el)
    return run


# ---------------------------------------------------------------- main
def build(student, spec_path, out, make_pdf=False):
    spec = {}; exec(open(spec_path, encoding='utf-8').read(), spec)
    SOL = spec['SOL']; PT = spec.get('FONT_PT', 12); COL = spec.get('COLOR', '#C00000')
    TICKS = spec.get('TICKS', True); SPLIT = spec.get('SPLIT', {}); HEADER = spec.get('HEADER', 'WORKED SOLUTIONS (teacher copy)')
    st = tm.Style(PT, COL)
    zin = zipfile.ZipFile(student); files = {n: zin.read(n) for n in zin.namelist()}
    root = etree.fromstring(files['word/document.xml'])
    ids = [int(x) for x in root.xpath('//wp:docPr/@id', namespaces={'wp': 'http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing'})]
    docpr = max(ids + [0]) + 1; z = 251800000
    grids = inventory(root); report = []; tick_total = mark_total = 0; nbox = 0
    for gi, parts in SOL.items():
        plist = [parts] if parts and isinstance(parts[0], str) else parts
        nt = sum(tm.count_ticks(tm.parse(l)) for part in plist for l in part if not is_sign(l))
        exp = grids[gi]['marks']; tick_total += nt; mark_total += exp or 0
        if TICKS and exp is not None and nt != exp: report.append('!! region %d: %d ticks but the paper says [%d marks]' % (gi, nt, exp))
    for gi, parts in SOL.items():
        gd = grids[gi]; DX = DXA_CM
        rowh = [h * DX for h in gd['heights']]; H = sum(rowh); cols = gd['cols']; parts_w = gd['parts']
        if gi in SPLIT: parts_w = [sum(parts_w) / SPLIT[gi]] * SPLIT[gi]
        x_start = gd['x0'] * DX
        if isinstance(parts, list) and parts and isinstance(parts[0], str): parts = [parts]
        for pj, lines in enumerate(parts):
            Wcm = parts_w[pj] * DX if pj < len(parts_w) else (sum(cols) * DX - x_start)
            ox = x_start; x_start += Wcm
            if not lines: continue
            blocks, p, gap, used, widest = place_part(lines, Wcm, H, PT)
            st.pt = p
            note = ''
            if used > H: note += ' (runs %.2f cm below box)' % (used - H)
            if p < PT * 0.99: note += ' at %.0f%% size' % (p / PT * 100)
            if widest > Wcm - 0.2: note += '  !! widest line %.1f cm is wider than the %.1f cm box' % (widest, Wcm)
            report.append('%s %d part %d: %.2f of %.2f cm used%s' % (gd['kind'], gi, pj, used, H, note))
            content = []
            for b in blocks:
                if b['kind'] == 'sign': content += sign_table(b, st, gap)
                else:
                    ep = eq_paragraph(b, st, gap, TICKS)
                    content += ep if isinstance(ep, list) else [ep]
            # anchor in the first working row, in the cell under the part's left edge
            tc = None; cx = 0; tc_x = 0
            for t in gd['rows'][0].findall('w:tc', NS):
                sp = t.find('w:tcPr/w:gridSpan', NS); sp = int(sp.get(q('val'))) if sp is not None else 1
                left = sum(cols[:cx]) * DX if cols else 0
                if tc is None or left <= ox + 0.2 + 1e-6: tc = t; tc_x = left
                cx += sp
            par = tc.find('w:p', NS)
            if par is None: par = etree.SubElement(tc, q('p'))
            pad_x = 0.2
            offx = ox + pad_x - tc_x - gd['margin'] * DX
            box_h = max(H - 0.08, used * 1.15 + 0.2)
            par.append(textbox_run(docpr, offx, 0.08, Wcm - 2 * pad_x, box_h, z, content))
            docpr += 1; z += 1; nbox += 1
    if HEADER:
        for t in root.iter(q('t')):
            if t.text and t.text.strip().startswith('Name:'):
                t.text = HEADER
                r = t.getparent(); rpr = r.find('w:rPr', NS)
                if rpr is None: rpr = etree.Element(q('rPr')); r.insert(0, rpr)
                c = rpr.find('w:color', NS)
                if c is None: c = etree.SubElement(rpr, q('color'))
                c.set(q('val'), COL.lstrip('#')); break
    files['word/document.xml'] = etree.tostring(root, xml_declaration=True, encoding='UTF-8', standalone=True)
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as zo:
        for n in ['[Content_Types].xml'] + [n for n in files if n != '[Content_Types].xml']: zo.writestr(n, files[n])
    report.append('ticks %d / marks %d%s' % (tick_total, mark_total, '' if not TICKS or tick_total == mark_total else '   <-- CHECK'))
    print('\n'.join(report)); print('%d solution text boxes written -> %s' % (nbox, out))
    if make_pdf:
        od = os.path.dirname(os.path.abspath(out))
        subprocess.run(['soffice', '--headless', '--convert-to', 'pdf', '--outdir', od, out],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=240)
        print('pdf ->', os.path.splitext(out)[0] + '.pdf  (for checking only)')


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser(); ap.add_argument('student'); ap.add_argument('spec'); ap.add_argument('out')
    ap.add_argument('--pdf', action='store_true')
    a = ap.parse_args(); build(a.student, a.spec, a.out, a.pdf)
