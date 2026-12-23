"""Builds do now and lesson starter slides in Sam's house style.

    from starterkit import Deck, Q, Spicy, read_history
    d = Deck()                          # new deck from assets/template.pptx
    d = Deck('Year 7 do now bank.pptx') # or add to an existing bank; its slides are untouched
    d.do_now('Fractions L04', [Q(...), Q(...), Q(...), Q(...)], Spicy(...))
    d.bingo('Term 2 Week 8', [(6, 6), ...])
    d.save('Year 7 do now bank - Fractions.pptx')   # runs every check first

Positions, sizes and colours come from slides Sam edited by hand, so change content, not layout.
"""
import copy
import itertools
import math
import os
import re
import uuid
from dataclasses import dataclass, field

from PIL import ImageFont
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE as S
from pptx.enum.text import MSO_ANCHOR as M, PP_ALIGN as A
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.util import Inches as I, Pt

from anim import click_reveal
from omml import equation

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, '..', 'assets')
TEMPLATE = os.path.join(ASSETS, 'template.pptx')
FONT = os.path.join(ASSETS, 'fonts', 'Assistant.ttf')

NAVY, RED, BLUE = RGBColor(0, 0, 0x66), RGBColor(0xB0, 0, 0x20), RGBColor(0x8F, 0xD3, 0xF0)
WHITE, PALE, PINK = RGBColor(255, 255, 255), RGBColor(0xE6, 0xEB, 0xF5), RGBColor(0xFD, 0xEC, 0xEA)
P_NS = 'http://schemas.openxmlformats.org/presentationml/2006/main'
P14 = 'http://schemas.microsoft.com/office/powerpoint/2010/main'

# See references/spicy-types.md and references/starter-types.md
SPICY_TYPES = {'digit-cards', 'detective', 'find-all', 'missing-digits', 'choose-from-list', 'money-mix',
               'two-numbers', 'work-backwards', 'logic', 'arrange', 'shape', 'time', 'best-choice', 'other'}
DIGITS = {'digit-cards', 'missing-digits'}   # these feel alike to students, so keep them 3 or more apart
SPICY_GAP = 5     # a Spicy type may not come back within this many do nows
STARTER_GAP = 5   # nor a starter format within this many starters


# ------------------------------------------------------------------ content
@dataclass
class Q:
    """One do now question. Give words (`text`), maths (`eq`, LaTeX subset), or both.

    line=(start, end, jumps, arrow) draws a number line with the arrow on that jump; the answer is checked.
    draw=function(deck, slide, x, y) draws a picture under the words (about 5.3 in wide, 1.8 in tall).
    """
    answer: str
    text: str = ''
    eq: str = None
    line: tuple = None
    draw: object = None


@dataclass
class Spicy:
    """kind: one of SPICY_TYPES. text: list of short paragraphs, **bold** allowed.

    solve: a function that searches every possibility and returns the list of all correct answers.
    expect: the list you believe is right. The build stops unless they match, and the notes must show them.
    boxes: optional row such as '□□ + □□ = 7□'. draw: optional function(deck, slide, x, y, w).
    """
    kind: str
    text: list
    answer: str
    solve: object
    expect: list
    boxes: str = None
    draw: object = None


# ------------------------------------------------------------------ helpers
def _lines(par, size, width):
    """How many lines a paragraph takes at this size and width (inches)."""
    words, n, now = [], 1, 0.0
    for j, part in enumerate(par.split('**')):
        f = ImageFont.truetype(FONT, 100)
        f.set_variation_by_axes([700 if j % 2 else 400])
        for w in re.findall(r'\S+\s*', part):
            words.append((f.getlength(w.rstrip()) * size / 7200, f.getlength(w) * size / 7200))
    for bare, full in words:
        if now and now + bare > width:
            n, now = n + 1, 0.0
        now += full
    return n


def text_height(pars, size, width):
    """Height in inches of a text box, including its margins and paragraph gaps."""
    pars = pars if isinstance(pars, list) else [pars]
    return .1 + sum(_lines(t, size, width - .2) * size * 1.31 / 72 + 6 / 72 for t in pars)


def read_history(*paths):
    """Print and return what is already in these banks, oldest first, so new slides can differ."""
    out = []
    for path in paths:
        prs = Presentation(path)
        names = _sections(prs)
        for i, s in enumerate(prs.slides, 1):
            kind = next((sh.name[5:] for sh in s.shapes if sh.name.startswith('Type ')), None)
            title = s.shapes.title.text_frame.text if s.shapes.title is not None else ''
            words = ' / '.join(sh.text_frame.text.replace('\n', ' ') for sh in s.shapes
                               if sh.has_text_frame and '5. Spicy' in sh.text_frame.text)
            out.append(dict(file=os.path.basename(path), slide=i, where=names.get(s.slide_id, ''), title=title,
                            type=kind, spicy=words))
            print(f'{i:>3}  {names.get(s.slide_id, ""):<30} {title:<28} {kind or "(not tagged)":<18} {words}')
    return out


def _sections(prs):
    return {int(x.get('id')): sec.get('name') for sec in prs.part._element.iter(f'{{{P14}}}section')
            for x in sec.iter(f'{{{P14}}}sldId')}


# ------------------------------------------------------------------ the deck
class Deck:
    def __init__(self, base=None, recent_spicy=(), recent_starters=()):
        """recent_*: types already used just before these slides, oldest first (from read_history)."""
        self.new = base is None
        self.prs = Presentation(base or TEMPLATE)
        self.layout = next(l for l in self.prs.slide_layouts if l.name == 'Title and body')
        self.old = [s.slide_id for s in self.prs.slides]
        self.sections = _sections(self.prs)
        self.spicy, self.starters = list(recent_spicy), list(recent_starters)
        tpl = Presentation(TEMPLATE)
        self._notes = copy.deepcopy(tpl.slides[0].notes_slide.notes_text_frame._txBody.getparent())
        self.want_timer = False
        self.problems = []

    # -------- drawing tools, also usable inside your own draw functions (inches)
    def text(self, s, x, y, w, h, pars, size, align=A.LEFT, colour=NAVY, anchor=M.TOP):
        b = s.shapes.add_textbox(I(x), I(y), I(w), I(h))
        f = b.text_frame
        f.word_wrap, f.vertical_anchor = True, anchor
        self._put(f, pars, size, align, colour)
        return b

    @staticmethod
    def _put(f, pars, size, align, colour, bold=False):
        for i, par in enumerate(pars if isinstance(pars, list) else [pars]):
            q = f.paragraphs[0] if i == 0 else f.add_paragraph()
            q.alignment, q.space_after = align, Pt(6)
            for j, t in enumerate(par.split('**')):
                if t:
                    r = q.add_run()
                    r.text, r.font.name, r.font.size = t, 'Assistant', Pt(size)
                    r.font.bold, r.font.color.rgb = bold or bool(j % 2), colour

    def rect(self, s, x, y, w, h, fill=WHITE, line=NAVY, pt=2.25, name=None, kind=S.RECTANGLE, t=None, size=28):
        b = s.shapes.add_shape(kind, I(x), I(y), I(w), I(h))
        b.shadow.inherit = False
        b.fill.solid()
        b.fill.fore_color.rgb = fill
        b.line.color.rgb, b.line.width = line, Pt(pt)
        if name:
            b.name = name
        if t is not None:
            f = b.text_frame
            f.word_wrap, f.vertical_anchor = True, M.MIDDLE
            self._put(f, t, size, A.CENTER, NAVY, True)
            for q in f.paragraphs:
                q.space_after = Pt(0)
            for row in (t if isinstance(t, list) else [t]):
                self._fit(f'**{row}**', size, w, size * 1.31 / 72 + .19, f'card "{row}"')
        return b

    @staticmethod
    def line(s, x1, y1, x2, y2, pt=2.25, colour=NAVY):
        c = s.shapes.add_connector(1, I(x1), I(y1), I(x2), I(y2))
        c.line.color.rgb, c.line.width = colour, Pt(pt)
        return c

    def number_line(self, s, x, y, w, a, b, jumps, at):
        self.line(s, x, y, x + w, y, 3)
        for i in range(jumps + 1):
            self.line(s, x + w * i / jumps, y - .13, x + w * i / jumps, y + .13)
        for px, v in ((x, a), (x + w, b)):
            self.text(s, px - .6, y + .12, 1.2, .5, f'{v:,}', 22, A.CENTER)
        ax = x + w * at / jumps
        self.rect(s, ax - .13, y - .55, .26, .4, RED, RED, 1, 'Arrow', S.DOWN_ARROW)
        self.text(s, ax - .4, y - 1.02, .8, .5, '**?**', 24, A.CENTER, RED)
        return a + (b - a) * at / jumps

    def strip(self, s, x, y, h, widths, shaded):
        """A bar split into parts, e.g. strip(s, x, y, .8, [.6]*8, {0, 1, 2}) shows 3/8."""
        for i, w in enumerate(widths):
            self.rect(s, x, y, w, h, BLUE if i in shaded else WHITE)
            x += w

    def dots(self, s, x, y, rows, d=.27, gap=.36):
        """Rows of dots, e.g. dots(s, x, y, [5, 5, 5])."""
        g = s.shapes.add_group_shape()
        g.name = 'Dots'
        for r, n in enumerate(rows):
            for c in range(n):
                o = g.shapes.add_shape(S.OVAL, I(x + c * gap), I(y + r * gap), I(d), I(d))
                o.fill.solid()
                o.fill.fore_color.rgb = NAVY
                o.line.fill.background()
                o.shadow.inherit = False

    def pie(self, s, cx, cy, r, parts, shaded):
        """A circle split into equal parts."""
        for k in range(parts):
            f = s.shapes.build_freeform(int(I(cx)), int(I(cy)), scale=1.0)
            a0, da = -math.pi / 2 + k * 2 * math.pi / parts, 2 * math.pi / parts / 40
            f.add_line_segments([(int(I(cx + r * math.cos(a0 + t * da))), int(I(cy + r * math.sin(a0 + t * da))))
                                 for t in range(41)], close=True)
            q = f.convert_to_shape()
            q.shadow.inherit = False
            q.fill.solid()
            q.fill.fore_color.rgb = BLUE if k < shaded else WHITE
            q.line.color.rgb, q.line.width = NAVY, Pt(2.25)

    def vee(self, s, x, y, w):
        """Five empty circles in a V: two lines of 3 that share the bottom circle. For 'arrange' Spicies."""
        pts = [(.35, 0), (.9, .38), (1.45, .76), (2, .38), (2.55, 0)]
        for a, b in zip(pts, pts[1:]):
            self.line(s, x + a[0], y + a[1] + .2, x + b[0], y + b[1] + .2)
        for a, b in pts:
            self.rect(s, x + a - .2, y + b, .4, .4, kind=S.OVAL)

    def boxes(self, s, x, y, row, width=2.85):
        """A row of digit boxes and symbols, shrunk to fit the width."""
        def size(w, k):
            return sum(w + .06 if c == '□' else .08 if c == ' ' else k for c in row)
        w, k = next(((w, k) for w, k in ((.42, .38), (.36, .31), (.3, .26), (.26, .22)) if size(w, k) <= width), (0, 0))
        if not w:
            self.problems.append(f'box row "{row}" is too long for the Spicy box')
            return
        for ch in row:
            if ch == '□':
                self.rect(s, x, y, w, w + .04, WHITE, NAVY, 2)
                x += w + .06
            elif ch == ' ':
                x += .08
            else:
                self.text(s, x + k / 2 - .25, y - .08, .5, .5, ch, 22, A.CENTER)
                x += k

    # -------- shared slide parts
    def _fit(self, pars, size, w, h, what):
        need = text_height(pars, size, w)
        if need > h + .02:
            self.problems.append(f'{what}: text needs {need:.2f} in but has {h:.2f} in. Shorten the words.')

    def _slide(self, where, title, notes, y=.15, h=.8):
        s = self.prs.slides.add_slide(self.layout)
        for ph in list(s.placeholders):
            if ph.placeholder_format.type not in (1, 3):
                ph._element.getparent().remove(ph._element)
        t = s.shapes.title
        t.left, t.top, t.width, t.height = I(.25), I(y), I(12), I(h)
        f = t.text_frame
        f.text, f.vertical_anchor = title, M.MIDDLE
        q = f.paragraphs[0]
        q.alignment, r = A.LEFT, q.runs[0]
        r.font.name, r.font.size, r.font.color.rgb = 'Belanosima', Pt(36), NAVY
        n = s.notes_slide
        if n.notes_text_frame is None:
            n.shapes._spTree.append(copy.deepcopy(self._notes))
        n.notes_text_frame.text = notes if isinstance(notes, str) else '\n'.join(notes)
        self.sections[s.slide_id] = where
        return s

    def _starter(self, kind, where, title, instruction, notes):
        if kind in self.starters[-STARTER_GAP + 1:]:
            self.problems.append(f'{where}: "{kind}" was used in the last {STARTER_GAP - 1} starters. Pick another format.')
        self.starters.append(kind)
        s = self._slide(where, title, notes)
        s.shapes.title.name = 'Type ' + kind
        if instruction:
            self.text(s, .25, .95, 12.5, .6, instruction, 28)
            self._fit(instruction, 28, 12.5, .72, f'{where} instruction')
        return s

    def _answer(self, s, x, y, w, t, size=24):
        return self.text(s, x, y, w, .5, f'**{t}**', size, A.CENTER, RED).shape_id

    # -------- do now
    def do_now(self, where, questions, spicy):
        assert len(questions) == 4, 'a do now has four questions and a Spicy'
        s = self._slide(where, 'Do now: in your book',
                        [f'{i}. {q.answer}' for i, q in enumerate(questions, 1)] + [f'5. Spicy: {spicy.answer}'], .02, .75)
        self.line(s, 6.3, .85, 6.3, 7.4)
        self.line(s, 0, 4, 13.33, 4)
        cells = ((.25, .85, 5.3, 3.0), (6.45, .85, 6, 3.0), (.25, 4.1, 5.3, 3.2), (6.45, 4.1, 2.9, 3.2))
        for n, ((x, y, w, h), q) in enumerate(zip(cells, questions), 1):
            what, small = f'{where} Q{n}', n == 4
            self.text(s, x, y, .55, .6, f'**{n}.**', 28)
            th = 0
            if q.text:
                self.text(s, x + .5, y, w, .7, q.text, 28)
                th = text_height(q.text, 28, w)
                self._fit(q.text, 28, w, h, what)
            if q.eq:
                ey = y + (.33 if not q.text else max(1.25, th + .35))
                equation(s, q.eq, x + .65, ey, sz=3200 if small else 3600, color='000066', max_w=w - .3)
            if q.line or q.draw:
                if small:
                    self.problems.append(f'{what}: no room for a picture beside the Spicy. Move it to Q1, Q2 or Q3.')
                if th > 1.25:
                    self.problems.append(f'{what}: keep the words to two lines when there is a picture.')
            if q.line:
                v = self.number_line(s, x + .9, y + 1.95 + (.15 if th > .7 else 0), 4.3, *q.line)
                if f'{v:,g}' != q.answer.replace('−', '-'):
                    self.problems.append(f'{what}: the arrow is at {v:,g}, not {q.answer}')
            if q.draw:
                q.draw(self, s, x + .6, y + max(1.2, th + .1))
            self._check_sum(q, what)
        self._spicy(s, where, spicy)
        return s

    def _check_sum(self, q, what):
        m = q.eq and re.fullmatch(r'([\d\s.+−×÷()-]|\\times|\\div)+=\s*', q.eq)
        if m:
            e = q.eq.rstrip('= ').replace(r'\times', '*').replace(r'\div', '/').replace('×', '*').replace('÷', '/').replace('−', '-')
            r = re.fullmatch(r'([\d,]+) remainder (\d+)', q.answer)
            if r and '/' in e:
                a, b = (int(n) for n in e.split('/'))
                if divmod(a, b) != (int(r[1]), int(r[2])):
                    self.problems.append(f'{what}: {q.eq} is {a // b} remainder {a % b}, not {q.answer}')
                return
            v = eval(e, {'__builtins__': {}})
            if f'{v:,g}' != q.answer.replace('−', '-') and str(v) != q.answer:
                self.problems.append(f'{what}: {q.eq} is {v:,g}, not {q.answer}')

    def _spicy(self, s, where, sp):
        what = f'{where} Spicy'
        if sp.kind not in SPICY_TYPES:
            self.problems.append(f'{what}: unknown type "{sp.kind}"')
        if sp.kind in self.spicy[-SPICY_GAP + 1:]:
            self.problems.append(f'{what}: "{sp.kind}" was used in the last {SPICY_GAP - 1} do nows. Pick another type.')
        if sp.kind in DIGITS and DIGITS & set(self.spicy[-2:]):
            self.problems.append(f'{what}: another "use these digits" Spicy is too close. Pick another type.')
        self.spicy.append(sp.kind)
        found = list(sp.solve())
        if sorted(map(str, found)) != sorted(map(str, sp.expect)):
            self.problems.append(f'{what}: the search found {found}, not {sp.expect}')
        shown = set(re.findall(r'\d+', sp.answer.replace(',', '')))
        lost = [v for v in sp.expect if not set(re.findall(r'\d+', str(v))) <= shown]
        if lost:
            self.problems.append(f'{what}: the notes answer does not show {lost}')
        joined = ' '.join(sp.text)
        if re.search(r'for example|e\.g|such as|hint', joined, re.I):
            self.problems.append(f'{what}: no examples or hints. Pose the question more clearly.')
        if len(joined.split()) > 40:
            self.problems.append(f'{what}: {len(joined.split())} words. Keep it under 40.')
        self.rect(s, 9.95, 4.2, 3.2, 3.1, PINK, RED, 2, name='Type ' + sp.kind)
        extra = .75 if sp.boxes else 0
        pars = ['**5. Spicy**'] + sp.text
        self.text(s, 10.02, 4.23, 3.08, 3, pars, 20)
        self._fit(pars, 20, 3.08, 3.05 - extra, what)
        if sp.boxes:
            self.boxes(s, 10.15, 6.6, sp.boxes)
        if sp.draw:
            before = len(s.shapes)
            sp.draw(self, s, 10.1, 4.23 + text_height(pars, 20, 3.08), 2.9)
            if any(sh.top + sh.height > I(7.26) or sh.left + sh.width > I(13.12) for sh in list(s.shapes)[before:]):
                self.problems.append(f'{what}: the picture runs out of the box. Make it smaller or cut words.')

    def sprint_timer(self):
        """Put Sam's fluency sprint slide (2-minute timer) at the end of a new deck."""
        self.want_timer = True

    # -------- lesson starters (each fills one slide; answers go in the notes)
    def higher_or_lower(self, where, cards):
        """cards: 8 of (words on the card, value). Cards then answers appear one click at a time."""
        assert len(cards) == 8
        w = [''] + ['Higher' if b[1] > a[1] else 'Lower' if b[1] < a[1] else 'The same' for a, b in zip(cards, cards[1:])]
        s = self._starter('higher-or-lower', where, 'Higher or lower?',
                          'Is the new card **higher**, **lower** or **the same** as the card before it?',
                          [f'{i}. {c[1]:,}' + (f' ({w[i - 1].lower()})' if i > 1 else '') for i, c in enumerate(cards, 1)])
        if not {'Higher', 'Lower', 'The same'} <= set(w):
            self.problems.append(f'{where}: use at least one higher, one lower and one the same.')
        g = []
        for i, (t, _) in enumerate(cards):
            x, y = .5 + (i % 4) * 3.13, (1.8, 4.25)[i // 4]
            b = self.rect(s, x, y, 2.93, 1.6, WHITE if i else PALE, t=t, size=36 if isinstance(t, str) else 26, name=f'Card {i + 1}')
            if i:
                g += [[b.shape_id], [self._answer(s, x, y + 1.62, 2.93, w[i])]]
        click_reveal(s, *g)
        self.text(s, .5, 6.6, 12.3, .55, 'Thumb up: higher      Thumb down: lower      Flat hand: the same', 22, A.CENTER)
        return s

    def where_is_the_arrow(self, where, lines):
        """lines: 4 of (start, end, position from 0 to 1). Only the ends are marked, so students estimate."""
        assert len(lines) == 4
        v = [round(a + (b - a) * f, 6) for a, b, f in lines]
        s = self._starter('where-is-the-arrow', where, 'Where is the arrow?',
                          'Write your best guess for each arrow. The closest guess wins.', [f'Line {i}: {x:,g}' for i, x in enumerate(v, 1)])
        g, X, W = [], 1.5, 8.6
        for i, (a, b, f) in enumerate(lines):
            y = 2.65 + i * 1.35
            o = [self.line(s, X, y, X + W, y, 3), self.line(s, X, y - .15, X, y + .15, 3), self.line(s, X + W, y - .15, X + W, y + .15, 3),
                 self.text(s, X - .75, y + .12, 1.5, .5, f'{a:,g}', 24, A.CENTER), self.text(s, X + W - .75, y + .12, 1.5, .5, f'{b:,g}', 24, A.CENTER),
                 self.rect(s, X + W * f - .16, y - .62, .32, .5, RED, RED, 1, 'Arrow', S.DOWN_ARROW), self.text(s, .25, y - .3, .6, .6, f'**{i + 1}.**', 28)]
            if i:
                g.append([q.shape_id for q in o])
            g.append([self._answer(s, 10.9, y - .32, 2.1, f'{v[i]:,g}', 32)])
        click_reveal(s, *g)
        return s

    def find_the_mistake(self, where, cards, answer):
        """cards: 6 statements, exactly one wrong (a string, or a list of two short lines)."""
        assert len(cards) == 6
        s = self._starter('find-the-mistake', where, 'Find the mistake',
                          '**Exactly one** of these is wrong. Which one? What should it be?', answer)
        for i, t in enumerate(cards):
            x, y = .4 + (i % 3) * 4.22, (1.8, 4.55)[i // 3]
            self.rect(s, x, y, 4.05, 2.5, t=t, size=34, name=f'Card {"ABCDEF"[i]}')
            self.text(s, x + .08, y + .03, .6, .6, f'**{"ABCDEF"[i]}**', 28)
        return s

    def number_of_the_day(self, where, number, question, bonus, answer):
        s = self._starter('number-of-the-day', where, 'Number of the day', '', answer)
        self.text(s, 1, 1.35, 11.33, 3, f'**{number}**', 180, A.CENTER, anchor=M.MIDDLE)
        self.text(s, 1, 4.75, 11.33, .8, f'**{question}**', 36, A.CENTER)
        self.text(s, 1, 5.7, 11.33, .7, bonus, 30, A.CENTER, RED)
        return s

    def which_one(self, where, draws, reasons):
        """Which one doesn't belong? draws: 4 items, each a string or function(deck, slide, x, y) for a
        6.15 x 2.4 in card. reasons: one true reason for each of A to D."""
        assert len(draws) == len(reasons) == 4
        s = self._starter('which-one-doesnt-belong', where, 'Which one doesn’t belong?', 'Find a reason why **each one** doesn’t belong.',
                          [f'{l}: {r}' for l, r in zip('ABCD', reasons)] + ['Other reasons can be right too.'])
        for l, d, (x, y) in zip('ABCD', draws, ((.35, 1.75), (6.8, 1.75), (.35, 4.3), (6.8, 4.3))):
            self.rect(s, x, y, 6.15, 2.4, name=f'Card {l}', t=d if isinstance(d, str) else None, size=54)
            self.text(s, x + .1, y + .03, .6, .6, f'**{l}**', 28)
            if not isinstance(d, str):
                d(self, s, x, y)
        self.text(s, .25, 6.8, 12.8, .6, '“___ doesn’t belong because …”', 26, A.CENTER, RED)
        return s

    def bingo(self, where, questions, title='Bingo'):
        """questions: 12 of (words, answer), all answers different. Students pick 6 numbers."""
        assert len(questions) == 12 and len({a for _, a in questions}) == 12, '12 questions with 12 different answers'
        s = self._starter('bingo', where, title, 'Choose **6** of these numbers. Cross them off as their questions come up.',
                          [f'{i}. {q} = {a:,g}' for i, (q, a) in enumerate(questions, 1)])
        for q, a in questions:
            self._check_sum(Q(f'{a:,g}', eq=q + '='), f'{where} bingo {q}')
        for i, v in enumerate(sorted(a for _, a in questions)):
            self.rect(s, .4 + (i % 4) * 1.75, 1.85 + (i // 4) * 1.75, 1.6, 1.6, t=f'{v:,g}', size=40 if v < 1000 else 28)
        self.rect(s, 7.75, 1.85, 5.2, 5.1, PALE)
        g = []
        for i, (q, _) in enumerate(questions):
            o = self.rect(s, 8.05, 2.15, 4.6, 4.5, t=q, size=66 if len(q) < 8 else 44, name=f'Question {i + 1}')
            g.append([o.shape_id, self.text(s, 8.12, 2.2, 1, .6, f'**{i + 1}.**', 28).shape_id])
        click_reveal(s, *g)
        return s

    def same_but_different(self, where, pairs, answers):
        """pairs: 3 of (left, right). answers: 3 lines saying what is the same and what is different."""
        s = self._starter('same-but-different', where, 'Same but different', 'How is each pair **the same**? How is it **different**?',
                          [f'{l}: {a}' for l, a in zip('ABC', answers)])
        for i, (a, b) in enumerate(pairs):
            y = 1.8 + i * 1.85
            self.text(s, .35, y + .45, .7, .7, f'**{"ABC"[i]}**', 32)
            for x, t in ((1.2, a), (7.2, b)):
                self.rect(s, x, y, 5.7, 1.65, t=t, size=40 if isinstance(t, str) else 28)
        return s

    def always_sometimes_never(self, where, statements, answers):
        s = self._starter('always-sometimes-never', where, 'Always, sometimes or never?', '', [f'{i}. {a}' for i, a in enumerate(answers, 1)])
        assert len(statements) == len(answers) == 4
        for i, t in enumerate(statements):
            y = 1.2 + i * 1.3
            self.rect(s, .4, y, 12.5, 1.12)
            self.text(s, .55, y, .7, 1.12, f'**{i + 1}.**', 30, anchor=M.MIDDLE)
            self.text(s, 1.2, y, 11.5, 1.12, t, 30, anchor=M.MIDDLE)
            self._fit(t, 30, 11.5, .8, f'{where} statement {i + 1}')
        self.text(s, .4, 6.55, 12.5, .65, 'Give an example or a reason for each one.', 28, A.CENTER, RED)
        return s

    def find_the_partners(self, where, cards, rule, pairs_with, instruction, words=None):
        """cards: 9 values, 4 pairs and one left over. pairs_with(a, b) -> True for partners.
        words: optional labels for the cards. rule: how to write a pair in the notes, e.g. '{} × {}'."""
        assert len(cards) == 9
        words = words or [f'{c:,g}' if not isinstance(c, str) else c for c in cards]
        pr = [(i, j) for i, j in itertools.combinations(range(9), 2) if pairs_with(cards[i], cards[j])]
        used = [k for p in pr for k in p]
        if len(pr) != 4 or len(set(used)) != 8:
            self.problems.append(f'{where}: need exactly 4 separate pairs, found {[(words[i], words[j]) for i, j in pr]}')
            return None
        left = next(k for k in range(9) if k not in used)
        s = self._starter('find-the-partners', where, 'Find the partners', instruction,
                          [rule.format(words[i], words[j]) for i, j in pr] + [f'Left over: {words[left]}'])
        for i, t in enumerate(words):
            self.rect(s, 1.9 + (i % 3) * 3.25, 1.85 + (i // 3) * 1.8, 3.05, 1.6, t=t, size=48 if len(t) < 8 else 32)
        return s

    def would_you_rather(self, where, rounds, unit=''):
        """rounds: 3 of (left words, left value, right words, right value). Words are two short lines."""
        assert len(rounds) == 3 and all(a[1] != a[3] for a in rounds)
        s = self._starter('would-you-rather', where, 'Would you rather have …?', 'Vote first. Then work out which one gives you **more**.',
                          [f'{i}. {unit}{b:,g} or {unit}{e:,g}: {" ".join(c if e > b else a)} is more' for i, (a, b, c, e) in enumerate(rounds, 1)])
        g = []
        for i, (a, b, c, e) in enumerate(rounds):
            y = 1.75 + i * 1.85
            o = [self.text(s, .3, y + .45, .7, .7, f'**{i + 1}.**', 30), self.rect(s, 1.05, y, 3.9, 1.65, t=a), self.text(s, 6.5, y + .45, .7, .7, 'or', 30, A.CENTER), self.rect(s, 7.25, y, 3.9, 1.65, t=c)]
            if i:
                g.append([q.shape_id for q in o])
            g.append([self._answer(s, 4.95, y + .5, 1.5, f'{unit}{b:,g}', 30), self._answer(s, 11.2, y + .5, 1.6, f'{unit}{e:,g}', 30)])
        click_reveal(s, *g)
        return s

    def guess_my_number(self, where, clues, pool, tests, answer):
        """Clues appear one at a time and students cross out what can't be right. pool: the 12 numbers shown.
        tests: one function per clue; together they must leave only `answer`, and no clue may be wasted."""
        assert len(pool) == 12 and 3 <= len(clues) == len(tests) <= 5
        left, notes = list(pool), []
        for c, t in zip(clues, tests):
            now = [n for n in left if t(n)]
            if len(now) == len(left):
                self.problems.append(f'{where}: the clue "{c}" removes nothing')
            left = now
            notes.append(', '.join(f'{n:,g}' for n in left))
        if left != [answer]:
            self.problems.append(f'{where}: the clues leave {left}, not {answer}')
        s = self._starter('guess-my-number', where, 'Guess my number', 'Use each clue to cross out numbers. Which one is mine?',
                          [f'Left after clue {i}: {n}' for i, n in enumerate(notes, 1)])
        for i, v in enumerate(pool):
            self.rect(s, .4 + (i % 4) * 1.6, 1.85 + (i // 4) * 1.75, 1.45, 1.6, t=f'{v:,g}', size=36 if v < 1000 else 26)
        g = []
        for i, c in enumerate(clues):
            y = 1.85 + i * 1.03
            b = self.rect(s, 7.1, y, 5.85, .93, PALE if i % 2 else WHITE, name=f'Clue {i + 1}')
            t = self.text(s, 7.2, y, 5.7, .93, f'**{i + 1}.** {c}', 26, anchor=M.MIDDLE)
            self._fit(f'**{i + 1}.** {c}', 26, 5.7, .75, f'{where} clue {i + 1}')
            if i:
                g.append([b.shape_id, t.shape_id])
        click_reveal(s, *g)
        return s

    def make_the_target(self, where, numbers, targets, rule='Use each number once at most. You can use +, −, × and ÷.'):
        """numbers: 4 or 5 small numbers. targets: 3 of (target, one way to make it). Ways are checked."""
        s = self._starter('make-the-target', where, 'Make the target', rule, [f'{t}: one way is {w}' for t, w in targets])
        for t, w in targets:
            used = sorted(map(int, re.findall(r'\d+', w)))
            pool = sorted(numbers)
            ok = all(used.count(u) <= pool.count(u) for u in used)
            if not ok or abs(eval(w.replace('×', '*').replace('÷', '/').replace('−', '-'), {'__builtins__': {}}) - t) > 1e-9:
                self.problems.append(f'{where}: {w} does not make {t} with {numbers}')
        n, w = len(numbers), 1.9
        x0 = (13.33 - n * w - (n - 1) * .3) / 2
        for i, v in enumerate(numbers):
            self.rect(s, x0 + i * (w + .3), 1.95, w, 1.7, PALE, t=str(v), size=60)
        for i, (t, _) in enumerate(targets):
            self.rect(s, 1.4 + i * 3.7, 4.35, 3.2, 1.9, WHITE, RED, 3, t=str(t), size=66, name=f'Target {i + 1}')
        self.text(s, 1, 6.45, 11.33, .6, 'Can you find more than one way?', 28, A.CENTER, RED)
        return s

    # -------- check and save
    def save(self, path):
        if os.path.exists(path):
            raise SystemExit(f'{path} already exists. Save under a new name so nothing of Sam\'s is overwritten.')
        prs, lst = self.prs, self.prs.slides._sldIdLst
        if self.new:
            timer = list(lst)[0]
            lst.remove(timer)
            if self.want_timer:
                lst.append(timer)
                self.sections[int(timer.get('id'))] = 'Fluency sprint timer'
            else:
                prs.part.drop_rel(timer.rId)
        else:
            for el in list(lst):   # keep the timer slide last when adding to a bank
                if self.sections.get(int(el.get('id'))) == 'Fluency sprint timer':
                    lst.remove(el)
                    lst.append(el)
        for s in prs.slides:
            if s.slide_id in self.old:
                continue
            if any(sh.top + sh.height > I(7.55) or sh.left + sh.width > I(13.4) for sh in s.shapes):
                self.problems.append(f'{self.sections[s.slide_id]}: something runs off the slide')
            words = ' '.join(t.text or '' for t in s._element.iter(qn('a:t')))
            if re.search('intervention', words, re.I):
                self.problems.append(f'{self.sections[s.slide_id]}: never write "intervention" on a slide')
        if self.problems:
            raise SystemExit('NOT SAVED. Fix these first:\n- ' + '\n- '.join(dict.fromkeys(self.problems)))
        self._write_sections()
        prs.core_properties.title = os.path.splitext(os.path.basename(path))[0]
        prs.save(path)
        print('Saved', path, '|', len(prs.slides), 'slides')
        print('Spicy types:', ', '.join(self.spicy) or 'none', '| Starters:', ', '.join(self.starters) or 'none')

    def _write_sections(self):
        root = self.prs.part._element
        for ext in list(root.iter(f'{{{P_NS}}}ext')):
            if ext.find(f'{{{P14}}}sectionLst') is not None:
                ext.getparent().remove(ext)
        groups = []
        for el in self.prs.slides._sldIdLst:
            name = self.sections.get(int(el.get('id')), 'Other')
            if not groups or groups[-1][0] != name:
                groups.append((name, []))
            groups[-1][1].append(el.get('id'))
        esc = lambda t: t.replace('&', '&amp;').replace('<', '&lt;').replace('"', '&quot;')
        body = ''.join(f'<p14:section name="{esc(n)}" id="{{{str(uuid.uuid4()).upper()}}}"><p14:sldIdLst>'
                       + ''.join(f'<p14:sldId id="{i}"/>' for i in ids) + '</p14:sldIdLst></p14:section>' for n, ids in groups)
        lst = root.find(f'{{{P_NS}}}extLst')
        if lst is None:
            lst = parse_xml(f'<p:extLst xmlns:p="{P_NS}"/>')
            root.append(lst)
        lst.insert(0, parse_xml(f'<p:ext xmlns:p="{P_NS}" uri="{{521415D9-36F7-43E2-AB2F-B90AF26B5E84}}">'
                                f'<p14:sectionLst xmlns:p14="{P14}">{body}</p14:sectionLst></p:ext>'))
