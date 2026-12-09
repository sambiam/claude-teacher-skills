---
name: typed-solutions
description: "Write worked solutions as typed Word equations laid over the working spaces of a homework, practice test, test or worksheet .docx: one step per line, each continuation '=' under the first, real equation objects (stacked fractions, raised indices, radicals), one tick per mark, using the methods taught in the lessons. Used by every skill that makes solutions or answer sheets."
---

# Typed worked solutions (equations over the paper)

Produces a teacher copy of the student paper with the worked solutions typed into
every working space, set out the way a teacher writes them by hand — one step per
line, the `=` signs lined up down the page — but as real Word equations:

| Output | What it is |
|---|---|
| `<paper name> - SOLUTIONS.docx` | The student paper with each working space overlaid by a transparent text box of **Word equation objects** in red. Fractions are stacked with a real bar, indices are raised, radicals have a vinculum, brackets grow to fit, variables are italic and words and units are upright. Click any line in Word to edit it in the equation editor. The *Name:* field reads **WORKED SOLUTIONS (teacher copy)** in red. |

It is **the solutions step for every skill that produces worked solutions or an answer
sheet**: `test-build`, `practice-test-build`, `exam-revision-homework`,
`senior-homework-build` and `worksheet-build` all build the student paper and then
hand over to this skill. Their content rules still hold: solutions sit in the working
space of the actual paper, step-by-step working for multi-step questions, final
answers with units, and **one tick per mark** (method ticks on the method line,
answer ticks on the answer line).

Never type maths as plain text — no `x^2`, `x²` built from superscript formatting,
`a/b` slashes, `sqrt(x)` or `*`. Every line is an equation object built from the
markup below.

## Step 1 — Find the paper and confirm the method

1. Get the **finished student paper** (`... - printable.docx` for homework sheets; the
   student version of a test). Build only from the final paper: each text box is
   anchored to its working space.
2. If solutions already exist in another form, read them for mark allocation and
   answers, then **verify every answer yourself** before typing it.
3. **Check how each method was taught.** Find the lesson decks for each topic in the
   class folder, read the slide text and the teacher's ink on the worked-example
   slides (the `ink-progress` skill reads deck ink). Use the taught method, written the
   taught way, even when a shorter route exists. House conventions:

| Topic | How it is taught — reproduce this |
|---|---|
| Tangent | `y = f'(a)(x - a) + f(a)`: find f(a), find f'(x), evaluate f'(a), substitute, simplify. Never y − y₁ = m(x − x₁) or y = mx + c. |
| Normal | `y = -\frac{1}{f'(a)}(x - a) + f(a)` |
| Differentiating | Rewrite every term in index form first (√x = x^½, 6/x² = 6x⁻²), then `n × coefficient x^{n-1}` term by term, then simplify back to positive indices / surds. |
| Average rate of change | List a, b, f(a), f(b), then `ROC = \frac{f(b) - f(a)}{b - a}` |
| Instantaneous rate | f'(x), then substitute. |
| Stationary points / max / min | f'(x) = 0 → solve (factorise) → sign diagram → substitute into f → state `max = (x, y)` / `min = (x, y)` |
| Degrees ↔ radians | `\times \frac{\pi}{180}` and `\times \frac{180}{\pi}` |
| Arc / sector (radians) | `l = \theta r`, `A = \frac{1}{2}\theta r^2`; perimeter = 2r + l. Degrees versions `\frac{\theta}{360} \times 2\pi r`, `\frac{\theta}{360} \times \pi r^2`. Keep unrounded values until the final answer. |
| Surds | Split out the square factor (`\sqrt{25 \times 3}`); rationalise by multiplying top and bottom by the conjugate written in brackets. |
| Exponential factorising | Write terms with prime bases, find the HCF (`2^n \times 2^3 + 2^n = 2^n(2^3 + 1)`), or spot a perfect square / DOTS (`(2^x)^2 - 3^2`). |
| Expanding a square | Write it out as two brackets first: `(a + b)(a + b)`. |

If a topic is not in the table, look it up in the decks before writing anything — and
add the convention to this table when the teacher confirms it.

## Step 2 — Layout and notation (follow it)

- **One step per line.** Continuation lines start with `=`; the engine lines every
  `=` of a step up under the first line's `=` (an alignment block), exactly as it
  would be written down the page. A line without `=` (a statement such as
  `(2^x + 3)(2^x + 3)`) starts at the left, and its continuation lines follow it.
- Red (`#C00000`), Cambria Math, 12 pt by default. Multiplication is ×, never `*` or
  a dot between numbers. Fractions are stacked (`\frac`), never `a/b`. Indices are
  raised (`^`), fractional indices as small stacked fractions (`x^{\frac{1}{2}}`).
- Minimal words: `max`, `min`, `so`, `ROC`, units (`cm`, `L/min`, `°`). No sentences
  unless the question asks for an explanation.
- No boxes round answers. Ticks go at the end of the line that earns the mark.
- **When space is short, do not squash the type.** Steps are first run across the
  line (`… = … = …`), as on the board; then the last line may run a little below the
  box (up to about one grid row); only as a last resort is the type set smaller
  (never below 80 %). `typeddoc.py` makes these choices in that order and reports
  what it did.

## Step 3 — Write the solutions spec

Run the inventory to number the working spaces:

```bash
python grids.py "STUDENT.docx"
```
```
grid 0: 4 rows (1.80 cm), parts=3 widths(cm)=[6.0, 6.0, 6.0], marks=3 :: 1. Write in the form ... a) | b) | c)
grid 6: 7 rows (3.15 cm), parts=1 widths(cm)=[17.99], marks=3 :: 7. Find f'(x) ...
box 0: 1 rows (1.94 cm), parts=1 widths(cm)=[6.06], marks=None :: 1)  Find the volume.
```

It recognises every working space the plugin's skills make:

| Kind | Made by | What a region is |
|---|---|---|
| `grid` | exam-revision-homework (dashed 0.45 cm squares), test-build / practice-test-build (`grid()`) | one squared grid; its part columns come from an a) b) c) label row inside the grid's first row or a borderless label table straight above it |
| `box` | worksheet-build, senior-homework-build (a row of empty answer boxes under a row of questions); test-build `slot()` strips | each empty working cell is its own region |

If side-by-side parts are only labelled inline in the question text (so the grid shows
`parts=1`), split it with `SPLIT = {region: n}`. Then write `spec.py`, keyed by region
index:

```python
SOL = {
 0: [ [r"\sqrt[3]{7} = 7^{\frac{1}{3}} \tick"],                 # part a)
      [r"\sqrt{125} = \sqrt{5^3}", r"= 5^{\frac{3}{2}} \tick"],   # part b)
      [...] ],                                                   # part c)
 6: [ [r"f(x) = 4x^3 - 6x^{-2} + 5x^{\frac{1}{2}} \tick",
       r"f'(x) = 3 \times 4x^{3-1} - 2 \times -6x^{-2-1} + \frac{1}{2} \times 5x^{\frac{1}{2}-1}",
       r"= 12x^2 + 12x^{-3} + \frac{5}{2}x^{-\frac{1}{2}} \tick",
       r"= 12x^2 + \frac{12}{x^3} + \frac{5}{2\sqrt{x}} \tick"] ],
}
# a box region may be given as just its list of lines:  3: [r"V = 6 \times 4 \times 3", r"= 72 \text{ cm}^3"],
# optional: FONT_PT = 12   COLOR = '#C00000'   TICKS = True   SPLIT = {0: 3}
#           HEADER = 'WORKED SOLUTIONS (teacher copy)'  (None to leave the name line alone)
```

Markup (a LaTeX subset — use raw strings):

| Write | Get |
|---|---|
| `x^2`, `x^{-3}`, `x^{\frac{1}{2}}`, `x_1` | indices and subscripts |
| `\frac{a}{b}` (`\dfrac` too) | stacked fraction |
| `\sqrt{x}`, `\sqrt[3]{27}` | radicals |
| `( … )`, `[ … ]` | brackets, grown to fit what they enclose; `(2)^2` puts the index on the bracket |
| `\pi \theta \alpha \times \div \cdot \pm \le \ge \lt \gt \ne \approx \infty \to \therefore \deg` (or `^\circ`) | π θ α × ÷ ⋅ ± ≤ ≥ < > ≠ ≈ ∞ → ∴ ° |
| `\sin \cos \tan \ln \log`, `f'` or `f^{\prime}` | upright function names / a prime |
| `max`, `so`, `cm` — any run of two or more letters | upright words (a single letter is an italic variable, so write a one-letter unit as `\text{L}`) |
| `\text{ L/min}` | upright text, spaces kept |
| `\quad` / `\,` | wide gap / thin gap |
| `\tick` | one mark tick (✓) at that point, normally the end of the line |
| a line `@sign + 15 -` | sign diagram: number line, a tick at each root, signs above and roots below |

Keep each line to what would be written by hand: a substitution line, a simplification
line, the answer with units.

**Ticks follow the paper.** Assessments and homework with `[n marks]` get one `\tick`
per mark (typeddoc checks the count against the paper). Worksheet answer sheets and
other unmarked sheets set `TICKS = False` — answers and working only.

**From an exam-revision-homework `content.py`:** `python from_homework_content.py
content.py WEEK > spec.py` drafts the spec from the week's `T(text, ticks)` solution
lines (one region per working block, in order). Always edit the draft into the taught
methods and one-step-per-line layout before building. A full worked example (an
11 Methods revision week) is in `example_spec_week3.py` — copy its shape, not its
content.

## Step 4 — Build

```bash
python typeddoc.py "STUDENT.docx" spec.py "OUT - SOLUTIONS.docx" --pdf
```

It prints, per part, the height used against the box, any run-over below the box, any
reduced size, any line wider than its box (`!!`), and **ticks vs the `[n marks]`
printed under each grid**. Fix every `!!` line and any tick/mark mismatch before going
on.

## Step 5 — Check every page

Render the PDF at ~110 dpi and look at **every page**:

- every part's working sits in its own working space, clear of the left border;
- nothing collides with the question text, the part labels, or `[n marks]`;
- run-overs below a box are small (≤ about one grid row) and don't reach the next question;
- the number of ticks per question equals its marks.

**The PDF is a LibreOffice preview, and LibreOffice draws Word equations imperfectly:**
equations come out black instead of red, grown brackets can show as `|x|`, and the
`=` column of an alignment block may not line up. None of these happen in Word. Judge
position, spacing, overflow and tick counts from the preview; judge alignment and
colour by opening the `.docx` in Word if one is available, or by trusting the spec.

Fix by editing the spec (shorten a line, split a long line into two, put two short
steps on one line with `=`) and rebuild. Never hand-edit the XML; the whole document
is regenerated from the spec.

## Step 6 — Save and report

Save beside the student paper: `<paper name> - SOLUTIONS.docx`, plus the spec as
`<paper name> - solutions spec.py` so a later fix is a rebuild, not a redo. Deliver
the Word document; the PDF is for checking only unless the teacher asks for one.

Report in two or three lines: where the file is, any box where the working ran below
the grid or was set smaller, and anything the teacher should check. Then ask for
feedback and note whether each point is **standing** (fold into this skill:
conventions table, notation rules, engine defaults) or **situational** (this paper
only: change the spec).

## How it works (for maintenance)

- `texmath.py` — the markup parser, the OMML writer (`m:sSup`, `m:f`, `m:rad`, `m:d`
  with explicit bracket characters, upright `m:nor` runs for words and ticks) and a
  size estimate in em used for layout. An alignment block is an `m:m` matrix with a
  right-justified and a left-justified column, split at the first line's `=`, the
  same structure Word uses for aligned equations. A zero-width space is put in front
  of any cell that is empty or starts with an operator, because LibreOffice shows
  those as `¿`. An unknown command raises an error naming it — add it to `SYM`.
- `typeddoc.py` — per part: blocks (a step and its `=` continuations), layout (one step
  per line → chain sideways → run slightly below → shrink; spare height spread between
  blocks), then one transparent, borderless text box (`wps:wsp`, `wrapNone`,
  `layoutInCell`) anchored in the working space's first row under the part's left
  edge, holding one display-equation paragraph per block. Sign diagrams are small
  borderless tables inside the same text box. Nothing in the student paper's own
  layout changes, so the solutions paginate exactly like the student paper.
- `grids.py` — finds the working spaces: squared grids (tables with ≥10 grid columns:
  exact-height working rows, part splits from a label row inside or a label table
  above, the `[n marks]` line below) and answer boxes (empty cells ≥ 0.9 cm tall in any
  other table, including `slot()` strips).
- `from_homework_content.py` — drafts a spec from an exam-revision-homework
  `content.py` week.

## Getting the scripts

Everything is bundled with this skill in its `scripts/` folder. Copy them into a
working folder before Step 3:

```bash
mkdir -p sol_build && cp "<path to this skill>/scripts/"*.py sol_build/ && cd sol_build
pip install lxml pillow --break-system-packages -q 2>/dev/null
```

LibreOffice (`soffice`) is needed for `--pdf`; install `libreoffice-math` too, or every
Word equation renders as a blank.
