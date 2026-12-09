# DOCX production

How to build the worksheet and answer sheet so the mathematics is real Word
equation content and the layout survives printing. Use the `docx` skill for
general file mechanics; this file covers what that skill doesn't: equations,
working boxes, and checking that what you built is what you meant.

## Contents

- Page setup
- The working-space pattern
- Drawing diagrams
- Equations (OMML) — verified code
- Building the answer sheet from the same source
- Rendering and checking
- Editing an existing worksheet

## Page setup

- A4 portrait. A requested page count is a target to design towards, not a
  constraint to sacrifice the mathematics to. When the content won't fit, cut
  questions first — and add a page before shrinking type or figures. A
  three-page sheet that can be read beats a two-page sheet that can't, the
  teacher can drop a section in seconds, and a squeezed diagram is not
  recoverable at the photocopier.
- Margins around 1000–1440 DXA (0.7–1.0") so nothing is lost to the
  photocopier's edge.
- Body text 11–12 pt minimum; section headings clearly larger and bold.
- Section colour is optional and must survive greyscale printing — never carry
  meaning in colour alone.
- Whitespace between question groups so sections are visually distinct. No
  decorative borders or clip art.

`docx` (npm) is preinstalled — `require('docx')` directly. Tables need
`columnWidths` on the table *and* `width` on every cell, both in
`WidthType.DXA`; column widths must sum to the table width.

## The working-space pattern

Working space goes directly beneath the questions it belongs to: a row of
questions, then a row of blank boxes under it, then the next row of questions.
Never two rows of questions above one large shared space — a student must be
able to see which box is theirs at a glance.

Leave the boxes empty. Don't print the word "Working" inside them.

Set the box row height with `rule: "atLeast"` and size it to the work
required: a one-step simplification needs far less than a three-step
rearrangement. Spicy questions leave the grid entirely — full width, numbered
heading, equations on separate lines, generous space beneath.

Verified pattern (4 columns across a 9360 DXA text width):

```js
const {Table, TableRow, TableCell, WidthType, BorderStyle,
       Paragraph, TextRun, Math, MathRun, MathSuperScript} = require('docx');

const COL  = 2340;                                          // 4 × 2340 = 9360
const none = {style: BorderStyle.NONE,   size: 0, color: "FFFFFF"};
const box  = {style: BorderStyle.SINGLE, size: 4, color: "BFBFBF"};

const questionCell = (label, mathChildren) => new TableCell({
  width: {size: COL, type: WidthType.DXA},
  borders: {top: none, bottom: none, left: none, right: none},
  children: [new Paragraph({children: [
    new TextRun({text: label + ")  ", bold: true}),
    new Math({children: mathChildren}),               // label and equation
  ]})],                                               // share one paragraph
});

const workingCell = () => new TableCell({
  width: {size: COL, type: WidthType.DXA},
  borders: {top: box, bottom: box, left: box, right: box},
  children: [new Paragraph("")],
});

const row = new Table({
  columnWidths: [COL, COL, COL, COL],
  width: {size: 9360, type: WidthType.DXA},
  rows: [
    new TableRow({children: [/* four questionCell(...) */]}),
    new TableRow({height: {value: 1400, rule: "atLeast"},
                  children: [workingCell(), workingCell(),
                             workingCell(), workingCell()]}),
  ],
});
```

## Drawing diagrams

Generate figures as images — `matplotlib` is available — rather than assembling
them from Word shapes — draw the geometry only and put the labels on with the
`diagram-labels` skill, so a teacher can move or correct them in Word — and
check them the way you check equations: by looking at
them, at the size they will actually be printed.

**Every label must be unmistakably attached to the edge it measures.** This is
where generated diagrams fail, and the failure is not cosmetic. A height label
that drifts up against the slanted side of a parallelogram teaches the exact
misconception the worksheet was built to prevent, and a student who reads the
picture correctly gets marked wrong. Put a side label outside the figure, along
its edge, offset perpendicular to that edge; put a perpendicular-height label
beside the dashed height segment itself, not out at the margin where the nearest
line is a side. Rotating a shape rotates its geometry, so compute every offset
from the rotated edge — an offset that looks right at 0° lands inside the shape
at 90°, which is why a set that renders cleanly in one orientation can fall
apart in another.

**Size each figure to its labels, not to the space left on the page.** A shape
carrying five labels needs room for five labels; squeeze it and they collide,
overlap the outline, or drift to the wrong edge. Text is drawn at a fixed point
size while the drawing scales, so shrinking a figure closes label gaps far
faster than it shrinks the shape. If the labels don't fit, the figure is too
small — enlarge it and take the extra page.

**Keep the picture self-consistent.** "Not drawn to scale" excuses the
proportions, not the relationships: a right-angle marker has to sit on an actual
perpendicular, a side you called longer should be drawn longer, and a figure
described as a right trapezium must be drawn with a right angle. Students read
these cues whether or not you intended them to.

Then render, and read every figure at print size asking one question of each
label: *which single edge does this measure?* If it takes a moment to decide,
the student will get it wrong. Do this before assessing anything else about the
page — a beautifully laid out sheet of mislabelled diagrams is worth nothing.

## Equations (OMML) — verified code

Use the `docx` library's `Math*` classes. They emit `<m:oMath>` — genuine Word
equation objects that Word opens and edits as equations. Never fake notation
with plain text (`x^3`, `3/5`, `*`).

```js
const {Math, MathRun, MathFraction, MathSuperScript, MathRadical} = require('docx');

const sup  = (base, power) => new MathSuperScript({
  children:   [new MathRun(base)],
  superScript:[new MathRun(power)],
});

// 3x² × 4x³
new Math({children: [
  new MathRun("3"), sup("x", "2"),
  new MathRun("×4"), sup("x", "3"),
]});

// (6x⁴)/(10x²)
new MathFraction({
  numerator:  [new MathRun("6"), sup("x", "4")],
  denominator:[new MathRun("10"), sup("x", "2")],
});

// x^(2/3) — a fraction inside the superscript
new MathSuperScript({
  children:   [new MathRun("x")],
  superScript:[new MathFraction({numerator:  [new MathRun("2")],
                                 denominator:[new MathRun("3")]})],
});
```

Multiplication is `×` (U+00D7) inside a `MathRun` — not `*`, not a centred
dot, not the letter x. Indices must be true superscripts, fractions true
fractions, and fractional indices must render as a fraction in the exponent.

A `Math` object can sit in a paragraph alongside `TextRun`s, so question
labels and equations share one line without a text-mode approximation.

## Building the answer sheet from the same source

Generate the worksheet and the `typed-solutions` spec from one script with a
single question data structure, then build the answer sheet by laying the typed
working over the final worksheet's empty boxes (`typeddoc.py`). The worksheet's
own boxes are never edited, so the two files paginate identically. That is what
guarantees the two files stay aligned — hand-copying question order between two
scripts is where answers drift onto the wrong questions.

Regenerate the answer sheet after any change to the worksheet, and always from
the final worksheet content.

## Rendering and checking

Two checks, and they catch different failures.

**1. Read the equations back.** `pandoc` converts OMML to LaTeX, which makes
every exponent, numerator, denominator, bracket, sign and multiplication
symbol readable at a glance:

```bash
pandoc -t markdown worksheet.docx
```

Compare that output against the questions you intended. Syntactically valid
XML proves nothing about whether the exponent landed on the right base.

**2. Render and look at the pages.**

```bash
python /mnt/skills/public/docx/scripts/office/soffice.py --headless --convert-to pdf worksheet.docx
pdftoppm -jpeg -r 100 worksheet.pdf page
ls page-*.jpg     # then read the images
```

**LibreOffice renders equations as blank space unless `libreoffice-math` is
installed.** The document is fine; the renderer isn't. If equations are
missing from the PDF, install it once and re-render — otherwise the layout
check is meaningless, because the space equations occupy won't be represented:

```bash
apt-get update && apt-get install -y libreoffice-math   # no sudo in this container
```

Inspect every page for: intended page count, equation rendering, every diagram
label attached to the right edge and clear of the outline, line wrapping, table
dimensions, working-box height, sensible page breaks, headings not orphaned at
the foot of a page, a Spicy section that isn't cramped, and — on the answer
sheet — every answer sitting under its own question. Revise and
re-render until it's right. Never deliver an unrendered file.

For symbolic verification of the answers themselves, `sympy` is available:
expand, simplify, factor, solve, and check claimed equivalences with
`simplify(a - b) == 0`.

## Editing an existing worksheet

`docx-js` cannot open an existing file. To change a worksheet the teacher has
already edited, unzip it, edit `word/document.xml`, and rezip — see the `docx`
skill. Preserve their wording and ordering; regenerating from scratch throws
away deliberate changes.

If the existing worksheet was produced from a build script that still exists,
editing the script and rebuilding is cleaner — but only when nothing has been
changed in Word since, or those changes are lost.
