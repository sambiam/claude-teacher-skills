"""LaTeX subset -> real PowerPoint equation objects (OMML).

The maths in these decks must be equation objects, not pictures and not plain
text with a superscript: variables italicise properly, fractions get a real
bar, and the teacher can click in and edit.

Every equation is written the way PowerPoint itself writes one:

    <mc:AlternateContent>
      <mc:Choice Requires="a14">  ... <a14:m><m:oMath> ...   <- PowerPoint
      <mc:Fallback>               ... a matched picture ...  <- everything else

The fallback is rendered at exactly the same point size, so it is both a
faithful downlevel view and a reliable way to proof the deck outside
PowerPoint.

Supported: digits, letters, operators, \\frac{}{}, ^{}, \\text{}, \\div
\\times \\cdot \\pm \\le \\ge \\ne, arrows, and spacing.
"""
import os
import tempfile
import re
import copy

from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Inches, Emu
from PIL import Image

NAVY = "03045E"
RED = "B00020"

SYM = {
    r"\div": "÷", r"\times": "×", r"\cdot": "⋅", r"\pm": "±",
    r"\le": "≤", r"\ge": "≥", r"\ne": "≠", r"\neq": "≠",
    r"\rightarrow": "→", r"\leftarrow": "←", r"\Rightarrow": "⇒",
    r"\longrightarrow": "⟶", r"\longleftarrow": "⟵",
    r"\therefore": "∴", r"\checkmark": "✓",
    r"\quad": "   ", r"\qquad": "      ", r"\,": " ", r"\;": " ",
    r"\ ": " ", r"\:": " ",
}

_MPL = {r"\ne": r"\neq", r"\le": r"\leq", r"\ge": r"\geq",
        r"\longrightarrow": r"\rightarrow", r"\longleftarrow": r"\leftarrow"}


# ───────────────────────────────────────────────────────── LaTeX -> OMML
def _rpr(sz, color, ctrl=False):
    i = ' i="1"' if ctrl else ""
    return (f'<a:rPr lang="en-AU" sz="{sz}"{i} dirty="0">'
            f'<a:solidFill><a:srgbClr val="{color}"/></a:solidFill>'
            f'<a:latin typeface="Cambria Math" panose="02040503050406030204" '
            f'pitchFamily="18" charset="0"/></a:rPr>')


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _run(text, sz, color, normal=False):
    if not text:
        return ""
    nor = "<m:rPr><m:nor/></m:rPr>" if normal else ""
    return (f'<m:r>{nor}{_rpr(sz, color)}'
            f'<m:t xml:space="preserve">{_esc(text)}</m:t></m:r>')


def _ctrl(sz, color):
    return f"<m:ctrlPr>{_rpr(sz, color, ctrl=True)}</m:ctrlPr>"


class _P:
    def __init__(self, s, sz, color):
        self.s, self.i, self.sz, self.color = s, 0, sz, color

    def peek(self):
        return self.s[self.i] if self.i < len(self.s) else ""

    def _cmd(self):
        start = self.i
        self.i += 1
        if self.i < len(self.s) and not self.s[self.i].isalpha():
            self.i += 1
            return self.s[start:self.i]
        while self.i < len(self.s) and self.s[self.i].isalpha():
            self.i += 1
        return self.s[start:self.i]

    def _braced(self):
        while self.peek() == " ":
            self.i += 1
        if self.peek() != "{":
            ch = self.peek()
            self.i += 1
            return ch
        depth, start = 0, self.i
        while self.i < len(self.s):
            if self.s[self.i] == "{":
                depth += 1
            elif self.s[self.i] == "}":
                depth -= 1
                if depth == 0:
                    inner = self.s[start + 1:self.i]
                    self.i += 1
                    return inner
            self.i += 1
        raise ValueError("unbalanced { in " + self.s)

    def group(self):
        return _P(self._braced(), self.sz, self.color).parse()

    def parse(self):
        out, buf = [], ""

        def flush():
            nonlocal buf
            if buf:
                out.append(_run(buf, self.sz, self.color))
                buf = ""

        while self.i < len(self.s):
            c = self.peek()
            if c == "\\":
                cmd = self._cmd()
                if cmd == r"\frac":
                    flush()
                    num, den = self.group(), self.group()
                    out.append(f"<m:f><m:fPr>{_ctrl(self.sz, self.color)}</m:fPr>"
                               f"<m:num>{num}</m:num><m:den>{den}</m:den></m:f>")
                elif cmd == r"\text":
                    flush()
                    out.append(_run(self._braced(), self.sz, self.color,
                                    normal=True))
                elif cmd in SYM:
                    buf += SYM[cmd]
                else:
                    flush()
                    out.append(_run(cmd.lstrip("\\"), self.sz, self.color,
                                    normal=True))
            elif c == "^":
                self.i += 1
                if buf:
                    base = _run(buf[-1], self.sz, self.color)
                    buf = buf[:-1]
                    flush()
                else:
                    base = out.pop() if out else ""
                sup = self.group()
                out.append(f"<m:sSup><m:sSupPr>{_ctrl(self.sz, self.color)}"
                           f"</m:sSupPr><m:e>{base}</m:e>"
                           f"<m:sup>{sup}</m:sup></m:sSup>")
            elif c == "{":
                flush()
                out.append(self.group())
            else:
                buf += c
                self.i += 1
        flush()
        return "".join(out)


def _omath(latex, sz, color):
    return f"<m:oMath>{_P(latex, sz, color).parse()}</m:oMath>"


# ───────────────────────────────────────────────────────── fallback render
_IMGDIR = tempfile.mkdtemp(prefix="starter-eq-")   # the skill folder may be read-only
os.makedirs(_IMGDIR, exist_ok=True)
_seq = [0]
DPI = 300


def _text_to_mathrm(m):
    """mathtext drops plain spaces inside \\mathrm, so escape every one."""
    return r"\mathrm{" + m.group(1).replace(" ", r"\ ") + "}"


def _to_mathtext(latex):
    out = re.sub(r"\\text\{([^{}]*)\}", _text_to_mathrm, latex)
    for k, v in _MPL.items():
        out = out.replace(k, v)
    return out


def _render(latex, sz, color):
    """Render at exactly sz/100 points so the fallback matches the equation."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    _seq[0] += 1
    path = os.path.join(_IMGDIR, f"fb{_seq[0]:04d}.png")
    fig = plt.figure(figsize=(0.01, 0.01))
    fig.text(0, 0, f"${_to_mathtext(latex)}$", fontsize=sz / 100.0,
             color="#" + color)
    fig.savefig(path, dpi=DPI, transparent=True, bbox_inches="tight",
                pad_inches=0.02)
    plt.close(fig)
    with Image.open(path) as im:
        w, h = im.size
    return path, w / DPI, h / DPI


# ───────────────────────────────────────────────────────── public API
_MC = ('xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006" '
       'xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main" '
       'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math" '
       'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
       'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
       'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"')


def equation(slide, latex, x, y, sz=3200, color=NAVY, anchor="lc",
             max_w=None):
    """Place one equation object. anchor: 'lc' left/middle, 'cc' centred,
    'rc' right/middle, 'lt' left/top. Returns (left, top, width, height)."""
    png, w, h = _render(latex, sz, color)
    if max_w and w > max_w:
        sz = int(sz * max_w / w)
        png, w, h = _render(latex, sz, color)

    left = {"l": x, "c": x - w / 2, "r": x - w}[anchor[0]]
    top = {"t": y, "c": y - h / 2, "b": y - h}[anchor[1]]

    pic = slide.shapes.add_picture(png, Inches(left), Inches(top),
                                   Inches(w), Inches(h))
    pad = 0.35
    box = slide.shapes.add_textbox(Inches(left - pad / 2), Inches(top - pad / 2),
                                   Inches(w + pad), Inches(h + pad))
    box.text_frame.word_wrap = False
    box.text_frame._bodyPr.set("anchor", "ctr")
    _set_eq(box, latex, sz, color)

    sid = _wrap(slide, box, pic)
    return left, top, w, h, sid


def _set_eq(shape, latex, sz, color):
    body = shape.text_frame._txBody
    for p in body.findall(qn("a:p")):
        body.remove(p)
    body.append(parse_xml(
        f'<a:p xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
        f'xmlns:a14="http://schemas.microsoft.com/office/drawing/2010/main" '
        f'xmlns:m="http://schemas.openxmlformats.org/officeDocument/2006/math">'
        f'<a:pPr algn="ctr"/><a14:m><m:oMathPara><m:oMathParaPr>'
        f'<m:jc m:val="centerGroup"/></m:oMathParaPr>'
        f'{_omath(latex, sz, color)}</m:oMathPara></a14:m>'
        f'<a:endParaRPr lang="en-AU" sz="{sz}" dirty="0"/></a:p>'))


def _wrap(slide, eq_shape, pic_shape):
    """Put the equation shape in mc:Choice and the picture in mc:Fallback."""
    tree = slide.shapes._spTree
    eq_el, pic_el = eq_shape._element, pic_shape._element
    tree.remove(eq_el)
    tree.remove(pic_el)
    alt = parse_xml(f"<mc:AlternateContent {_MC}>"
                    f'<mc:Choice Requires="a14"/><mc:Fallback/>'
                    f"</mc:AlternateContent>")
    sid = eq_shape.shape_id
    pic_el.find(qn("p:nvPicPr")).find(qn("p:cNvPr")).set("id", str(sid))
    alt[0].append(eq_el)
    alt[1].append(pic_el)
    tree.append(alt)
    return sid


def equation_lines(slide, lines, x, y, sz=2600, gap=0.62, color=NAVY,
                   note_x=None, note_sz=1400):
    """Vertical worked solution, one line under the last, as a teacher writes.

    lines: list of latex strings, or (latex, note) pairs. The note is set to
    the right in small italic text — '(-4 from both sides)'.
    """
    from pptx.util import Pt
    ids = []
    yy = y
    for item in lines:
        latex, note = (item, None) if isinstance(item, str) else item
        if latex:
            ids.append(equation(slide, latex, x, yy, sz=sz, color=color,
                                anchor="lc")[4])
        if note:
            nx = note_x if note_x is not None else x + 3.0
            tb = slide.shapes.add_textbox(Inches(nx), Inches(yy - 0.24),
                                          Inches(4.4), Inches(0.48))
            tb.text_frame.word_wrap = False
            tb.text_frame._bodyPr.set("anchor", "ctr")
            p = tb.text_frame.paragraphs[0]
            r = p.add_run()
            r.text = note
            r.font.size = Pt(note_sz / 100)
            r.font.italic = True
            r.font.color.rgb = _rgb(color)
        yy += gap
    return ids


def _rgb(hexstr):
    from pptx.dml.color import RGBColor
    return RGBColor.from_string(hexstr)
