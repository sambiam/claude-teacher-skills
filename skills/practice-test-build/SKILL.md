---
name: practice-test-build
description: "Build the revision paper a maths class sits before the real topic test or exam, plus its typed worked-solutions answer sheet (Word) — same skills, weighting and question formats as the real paper, with new questions. Use for any practice test, revision test, practice exam, mock or pre-test, or to fix one that is too close to the real paper or short on fluency."
---

# Building a practice test

A practice test has one job: tell a student what they can't yet do, while
there's still time to fix it. Everything here follows from that.

Two ways to fail it, and the second is less obvious than the first:

**Too close to the real paper.** Mirroring it question-for-question with new
numbers produces a second form of the test. Students then revise the practice
paper as a rehearsal, arrive knowing the shape of every question, and someone
who has memorised the sequence scores well without being ready. The practice
paper stops measuring anything.

**Too far from it.** Swapping in question types the real paper never uses
(spot-the-error, true/false, fill-in-the-blanks) or making every question a
worded stretch produces a different paper. It starves students of the
repetitions they actually need the week before a test, trains formats they will
never meet, and the score misinforms them in the other direction.

The target sits between. Same skills, same weighting, same arithmetic
difficulty, **the same question formats as the real paper** — but new questions,
new contexts and new numbers. Roughly **60% of the marks routine fluency and 40%
complex**, with each core skill getting a real run of straightforward
repetitions before anything harder appears.

## Step 1: Find the real test

```bash
python scripts/find_test_sources.py "<class>/units/<topic>/" --templates "templates/"
```

Read the actual papers, most recent first. Filenames lie about years and
contents; the newest paper is the specification, and an older one may describe
a format the faculty has since abandoned. If the newest test differs
structurally from the one before it, the practice paper follows the newest, and
the report says so.

Also read any existing practice test in the folder. If it was built against an
older format, work out exactly which marks it now mis-trains — that comparison
is often the most useful thing to hand back.

Record from the real test before designing anything:

- Total marks, and marks per skill
- **Which question formats it uses** — direct solve/simplify, multi-part
  worded problems, "show that" steps, multiple choice, sketches, "hence"
  parts — and which it never uses
- Layout conventions: header, numbering, working grids, mark placement
- The page count

## Step 2: Confirm the brief

Take what the folder gives and ask about the rest in one go:

| Detail | Where to look |
|---|---|
| Which real test to match | folder, newest first — confirm if ambiguous |
| Topics taught but not on the test | unit outline; ask |
| Topics on the test the class hasn't reached | ask — the common rebuild trigger |
| Page limit | ask if not stated; four pages is the default for a topic test, while a full exam paper follows the real exam's length |
| Total marks | match the real test unless the content changes |

**Teacher instructions outrank the folder.** If they ask for a topic the real
paper doesn't assess, include it and flag the mismatch — they know what their
class has covered and may be adding it to the test. Don't silently drop
something they asked for on the grounds that the real paper lacks it. If they
later reverse the decision, that's information rather than a contradiction.

## Step 3: Design the paper

### Hold constant

Skills assessed, marks per skill (proportionally — an exact copy of the mark
scheme isn't needed), total marks, arithmetic difficulty, **question formats**,
and the faculty's layout conventions. A student should be able to read their
practice score as an estimate of their real one.

### Change the questions, not the formats

Every question is new — new numbers, new functions, new contexts, new order —
but it is asked **in a format the real paper uses**. Do not reuse a real-paper
question with the numbers changed, and do not reuse its worded contexts.

**Formats Sam uses — use these:**

| Format | Notes |
|---|---|
| Direct "solve / expand / simplify / differentiate / evaluate" | the bulk of the paper; multi-part runs (a)–(d) |
| Multi-step worded or applied problems with (a), (b), (c) parts | where most complex marks live |
| "Show that" step inside a multi-step question | **at least one per paper** — see below |
| Multiple choice | **only as one part of a multi-step question**, never a standalone MCQ section |
| Sketch on provided axes | when the real paper sketches |
| "Hence" parts that use an earlier result | |

**Formats not to use** (they don't appear on Sam's exams):

- Spot the error / explain the student's mistake
- True or false statements
- Fill in the blanks / complete the working
- Matching or card-sort style items
- Write your own question

### At least one "show that" in a multi-step question

Include at least one "show that" part, usually as part (a) of a multi-step
question, where it gives the result of a difficult step that the later parts
depend on. A student who can't do that step is given the answer and can still
continue — e.g. "a) State A and show that b = 1.2. b) In which year does the
population first exceed 2000?", or "a) Show that the area is
A = 120x − 2x². b) Hence find the maximum area." The stated result must be
exactly right (verify it), and the next part must genuinely need it.

### Give fluency enough volume

Variety is not a substitute for *repetitions*. Every core skill needs a real
run of straightforward parts before its harder variants — for a topic test
roughly **four or more**; for a full semester exam covering many skills,
multi-part runs of 3–4 parts on the core skills. Put the routine run first and
the complex items later, so every section still has an entry point for the
weakest student.

### End with one genuine stretch question

Around 4 marks, at the end, drawn from the same topic rather than a different
one. The best kind combines two skills the paper has already practised
separately and has a real decision at the start — for solving equations,
something like `5(2x − 3) + 4 = 39`, which needs expanding before the two-step
method applies. It can carry the paper's "show that" step. Keep the answer
clean and split the marks one per step.

### Course-specific exclusions

- **Year 11 Methods (growth and decay):** no hidden-quadratic exponential
  equations (e.g. 4ˣ − 6(2ˣ) + 8 = 0 solved by letting m = 2ˣ), unless Sam asks
  for one.
- **Year 8 solving equations:** no factorising.

### Check the split before building

Count the marks:

- **Routine** — direct solve/expand/simplify/differentiate/evaluate,
  sketches of a given function, single-step recall. Multi-step procedural
  counts here too; more steps is not a different kind of thinking.
- **Complex** — multi-step worded or applied problems, modelling (finding
  parameters from data), optimisation, "show that" and "hence" chains,
  working-backwards questions (e.g. find the point where the tangent has a
  given gradient), and the MCQ part inside a multi-step question.

Aim for 60/40. At 75/25 the paper is a rehearsal; at 50/50 it's a reasoning
test. Report the actual figure, and say which side of the line any judgement
call sits on — the teacher may see it differently.

### Tell the student what this is

One line under the title, in the student's own interest:

> This practice exam covers the same skills as the semester exam. Show all
> working.

Keep design notes about the paper out of the student document entirely.

## Step 4: Build the documents

Read `references/layout-and-formatting.md` before building.

Build from the **real test file**: open it with python-docx, strip the body
with `docx_math.clear_body(doc)`, and write the new content in. That inherits
the section setup, margins, header with the school crest, styles and fonts
exactly. Recreating the look produces a paper that is almost right, which both
students and teachers notice.

Change the title so it reads as practice — a header title usually lives in
`word/header*.xml` split across several runs (`'Algebra '` + `'T'` +
`'est A'`), so match on the pieces rather than the whole string.

Use `scripts/docx_math.py` for the equation objects and working grids:

```python
import sys; sys.path.insert(0, '<skill>/scripts')
from docx_math import mr, frac, sup, delim, add_math, eq_run, grid, slot, clear_body
```

Read its docstring first. Two silent traps cost the most time: an equation
element that starts or ends with `=`, and an unbalanced fragment inside a
bracket. Both look right in the source and render as `¿` in the PDF.

Keep every working grid a **top-level table** (not nested beside a
diagram): put diagrams above the grid. The solutions tools only find top-level
grids.

### Answer sheet (typed over the paper, Word only)

The answer sheet is **the finished student paper with the worked solutions
typed over it as Word equations**, one step per line with the `=` signs
aligned, using the `typed-solutions` skill. Load it and follow it; in short:

- Build only from the **final** practice paper — the solutions are anchored to
  its working-space cells.
- Work every answer first (Step 5), and check how each method was taught in
  the topic's lesson decks so the working matches the teaching.
- `python grids.py practice.docx`, write `spec.py` (one list of lines per
  part, `\tick` once per mark: method ticks on the method line, answer ticks
  on the answer), then
  `python typeddoc.py practice.docx spec.py "<…> SOLUTIONS.docx" --pdf`.
- The `--pdf` render is **for checking only**. Sam wants the answers as a
  **Word document only** — don't deliver or save a solutions PDF.
- Every answer needs a **fixed-height space** to write into. Answers with nowhere
  natural to sit — a blank in the question line, a circled MCQ option — get a
  small working grid or a `slot()` strip, blank on the student version.
- Ticks are only `\tick`s. Never write a ✓ inside the working.

`references/solutions-overlay.md` still defines what the answer sheet must
contain and where the marks go; its "derived document" and raster production
methods are superseded.

## Step 5: Verify

```bash
python scripts/check_marks.py practice.docx --expect 40
python scripts/check_marks.py practice.docx --solutions "<…> SOLUTIONS.docx"
python scripts/check_layout.py practice.docx --solutions "<…> SOLUTIONS.docx" --max-pages 4
```

Ticks are checked by `typeddoc.py` against the `[n marks]` printed under each
working space — if the paper says `[4 marks]` once for parts (a)–(d), the
four ticks are spread across those parts in that one space.

`check_layout.py` catches what the source can't show: the real page count, a
blank or nearly-empty final page, and whether the answer sheet paginates
identically to the student paper.

**Install `libreoffice-math` first** — without it LibreOffice silently drops
every equation and the rendered pages show blank working spaces where the
mathematics should be. The script warns if it's missing.

**Work every answer independently with sympy.** Solve each equation, expand
each expression, substitute the answer back into the original. For a
multiple-choice part, evaluate every option to confirm exactly one is true.
For a "show that", confirm the stated result is exactly what the working
produces. An answer generated alongside its question has not been checked.

Then look at the rendered pages:

- [ ] Every skill on the real test appears, with proportional weight
- [ ] No skill the real test doesn't assess, unless the teacher asked for it
- [ ] Every question uses a format the real paper uses — no spot-the-error,
      true/false, fill-in-the-blanks, matching or write-your-own
- [ ] Any multiple choice sits inside a multi-step question
- [ ] At least one "show that" inside a multi-step question, with later parts
      that depend on it
- [ ] No course-specific excluded question types (see Step 3)
- [ ] Each core skill has a run of straightforward parts before its harder ones
- [ ] The first question of each section is accessible to the weakest student
- [ ] No question is a real-test question with the numbers changed, and no
      real-test context reused
- [ ] Routine/complex split counted, reported, and near 60/40
- [ ] One stretch question, from the same topic, at the end
- [ ] Nothing collides with the header
- [ ] Working boxes roomy enough for the working each question needs
- [ ] No question split from its box or its marks line by a page break
- [ ] No blank or nearly-blank final page; within the page limit
- [ ] No `¿` and no plain-text mathematics anywhere
- [ ] Answer sheet matches the student paper page for page
- [ ] Solutions sit in their boxes, one step per line with `=` aligned, every
      line an equation object, working in the taught method
- [ ] Ticks per question equal its marks (typeddoc: `ticks n / marks n`)

## Step 6: Save and report

Into the topic folder's revision area (or beside the real exam if that's
where Sam keeps it), with the year, never over an existing paper:

```
<topic>/Revision/<Year> <Topic> Practice Test.docx
<topic>/Revision/<Year> <Topic> Practice Test SOLUTIONS.docx
<topic>/Revision/<Year> <Topic> Practice Test - solutions spec.py
```

No solutions PDF.

The report is where the teacher checks the judgement calls. Give them:

- Marks per skill, next to the real test's marks per skill
- The routine/complex split as a number, and any item whose classification is
  arguable
- Where the "show that" and any multiple-choice part sit, and what each
  depends on
- If an older practice test existed: which of its marks the format change made
  obsolete
- Anything included or excluded against what the real paper does, and why
- A plain statement that the paper needs a human read before it goes to
  students

Say that last line every time. The scripts catch arithmetic and pagination, not
judgement — whether a question is fair for *this* class is the teacher's call,
and the paper is never "ready to hand out" on this skill's say-so.

## Reference files

- `references/question-design.md` — question design rules, difficulty balance
- `references/layout-and-formatting.md` — working spaces, page discipline,
  mathematical formatting
- `references/solutions-overlay.md` — what answer sheets contain, ticks, mark
  placement (production now via `typed-solutions`)
- `typed-solutions` skill — writes the answer sheet as typed equations over
  the paper
- `scripts/docx_math.py` — Word equation objects and layout primitives
- `scripts/check_marks.py` — mark and tick arithmetic
- `scripts/check_layout.py` — page count, blank pages, pagination parity
