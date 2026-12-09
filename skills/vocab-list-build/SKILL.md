---
name: vocab-list-build
description: "Build an English-to-target-language subject vocabulary table (English term, target-language term, and a definition written IN the target language) for an upcoming test, topic, or unit — for any subject and any target language, not just one language pair. Use this whenever a teacher asks for a bilingual glossary, vocab list, word list, or key-terms sheet \"in\" another language (Japanese, Spanish, Mandarin, Vietnamese, Arabic, French, etc.) for a test, exam, topic, or unit — including \"make a [language] vocab list for the [topic] test\", \"I have an EAL/D student who needs the key terms in [language]\", \"translate the key words for this unit into [language] with definitions\", or \"glossary for my [language]-speaking student\". Always pull the actual key terms from the real test/topic material rather than inventing generic ones."
---

# Building a bilingual subject vocabulary list

A teacher wants the key terms from a specific test or topic translated into
another language — with the *definition* also written in that language, not
just the word. This is normally for an EAL/D student, a bilingual learner,
or exam-language exposure. The two things that make this genuinely useful
rather than a generic glossary: the terms must come from what's actually
being taught/assessed, and the definitions must explain the term the way
it's used in that subject (not a dictionary entry for the everyday sense of
the word).

## Step 1 — Work out the scope

You need three things before building anything: the target language(s), the
topic/test, and where the terms come from. The teacher will usually give you
language and topic together ("Japanese vocab list for the calculus test");
if either is missing, ask.

For where the terms come from, in priority order:

1. **Search for the real source material first.** If you have access to the
   teacher's files (a connected drive/folder, uploaded files), look for the
   test, practice test, or unit materials for the named topic — the same way
   you'd look for any assessment. A topic folder often has a test in an
   `Assessment/Test` or similar subfolder and a practice/revision version
   nearby; both are useful, and cross-checking two versions of the same
   assessment is a good way to confirm you have the actual term set rather
   than one document's idiosyncratic phrasing.
2. **A typed list is just as valid.** If the teacher gives you the terms
   directly ("make a Spanish glossary for: gradient, tangent, stationary
   point"), use exactly that list — don't go hunting for a file they didn't
   mention.
3. **If neither is available** (no file found, no folder access, no typed
   list), don't guess a generic subject-agnostic term list. Ask the teacher
   for either an example of the test/assessment, or which sections of the
   textbook/syllabus have been covered — either is enough to derive a real,
   scoped list from.

## Step 2 — Extract the terms and their structure

Pull the actual document text (e.g. `pandoc file.docx -t plain`) rather than
working from the filename or your own assumptions about the topic. Read
through it and pull out the subject-specific vocabulary a student would need
to understand the questions — not filler words, and not every noun, but the
terms whose meaning is load-bearing for answering the question (a term like
"stationary point" or "conjugation" matters; "find" or "consider" doesn't).

Group the terms the way the source material is structured — by question
type or sub-topic — rather than as one flat alphabetical list. This mirrors
how the test is organised and makes the glossary easier to study from
section by section. Aim for genuine coverage of what's tested, not an
arbitrary round number — a comprehensive test generates more terms than a
two-page skills check, and that's fine.

## Step 3 — Write the target-language content

For each term you need two things in the target language:

- **The term itself** (the standard translation used in that subject in
  that language — not a literal word-for-word translation if the field has
  its own established vocabulary).
- **A definition written entirely in the target language**, explaining what
  the term means *as used in this subject*, in a sentence or two. This is
  the part that makes the list worth building — a translated word alone
  doesn't teach a student what a stationary point is, but a real definition
  does. Write these the way a textbook in that language would define the
  term, not as a translated English dictionary definition.

If you don't have native-level confidence in the target language, this is
still worth doing carefully rather than skipping the definition — draw on
how the term is actually defined/taught in that language's curriculum
materials where you can (a web search for the term plus the subject, in that
language, often turns up exactly this), and keep definitions concise and
precise rather than padded, since an imprecise definition is worse than a
short accurate one.

Add a pronunciation/reading aid where that language's learners conventionally
use one when meeting a new term (furigana for Japanese, pinyin for Chinese)
— see the language/script table below for the convention per language
family, and for which scripts need a font override to render correctly in
Word versus which render fine with no special handling.

## Step 4 — Build the document

Write the script below to `build_vocab_docx.js` (it needs the `docx` npm
package — check with `node -e "require('docx')"` before installing, it's
often already available), then write a JSON spec describing your table (see
the worked example below) and run:

```bash
node build_vocab_docx.js spec.json output.docx
```

Column headers should name the language explicitly, e.g. `"Japanese Term"` /
`"Japanese Definition (日本語での定義)"` — a teacher juggling several classes
and possibly several languages needs the file self-explanatory at a glance,
not just from its filename.

### The builder script

```javascript
#!/usr/bin/env node
/**
 * build_vocab_docx.js — generic English -> target-language subject
 * vocabulary table, grouped into sections. Reads a JSON spec, writes a docx.
 * Usage: node build_vocab_docx.js <spec.json> <output.docx>
 */
const fs = require("fs");
const {
  Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell,
  WidthType, HeadingLevel, ShadingType, AlignmentType, VerticalAlign,
} = require("docx");

const [, , specPath, outPath] = process.argv;
if (!specPath || !outPath) {
  console.error("Usage: node build_vocab_docx.js <spec.json> <output.docx>");
  process.exit(1);
}

const spec = JSON.parse(fs.readFileSync(specPath, "utf8"));

const PAGE_W = 11906; // A4 width, DXA
const MARGIN = 720;
const USABLE = PAGE_W - MARGIN * 2;

// Column width ratios: English term / target term / definition.
const ratios = spec.columnRatios || [0.28, 0.24, 0.48];
const COL_EN = Math.round(USABLE * ratios[0]);
const COL_TARGET = Math.round(USABLE * ratios[1]);
const COL_DEF = USABLE - COL_EN - COL_TARGET;

const HEADER_FILL = "1F3864";
const SECTION_FILL = "D9E2F3";

const targetFont = spec.language && spec.language.font ? spec.language.font : undefined;
const rtl = !!(spec.language && spec.language.rtl);

function headerCell(text, width) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    shading: { type: ShadingType.CLEAR, fill: HEADER_FILL, color: "auto" },
    verticalAlign: VerticalAlign.CENTER,
    margins: { top: 100, bottom: 100, left: 120, right: 120 },
    children: [new Paragraph({
      bidirectional: rtl,
      alignment: rtl ? AlignmentType.RIGHT : undefined,
      children: [new TextRun({ text, bold: true, color: "FFFFFF", size: 21, font: targetFont })],
    })],
  });
}

function bodyCell(text, width, opts = {}) {
  return new TableCell({
    width: { size: width, type: WidthType.DXA },
    verticalAlign: VerticalAlign.CENTER,
    margins: { top: 90, bottom: 90, left: 120, right: 120 },
    children: [new Paragraph({
      bidirectional: opts.targetLang ? rtl : false,
      alignment: opts.targetLang && rtl ? AlignmentType.RIGHT : undefined,
      children: [new TextRun({
        text,
        size: opts.size || 21,
        bold: !!opts.bold,
        italics: !!opts.italics,
        font: opts.targetLang ? targetFont : undefined,
      })],
    })],
  });
}

function sectionRow(title) {
  return new TableRow({
    children: [new TableCell({
      columnSpan: 3,
      width: { size: USABLE, type: WidthType.DXA },
      shading: { type: ShadingType.CLEAR, fill: SECTION_FILL, color: "auto" },
      margins: { top: 90, bottom: 90, left: 120, right: 120 },
      children: [new Paragraph({
        bidirectional: rtl,
        children: [new TextRun({ text: title, bold: true, size: 21, color: "1F3864", font: targetFont })],
      })],
    })],
  });
}

function termRow([en, target, def]) {
  return new TableRow({
    children: [
      bodyCell(en, COL_EN),
      bodyCell(target, COL_TARGET, { bold: true, targetLang: true }),
      bodyCell(def, COL_DEF, { targetLang: true }),
    ],
  });
}

const tableRows = [
  new TableRow({
    tableHeader: true,
    children: [
      headerCell(spec.headers[0], COL_EN),
      headerCell(spec.headers[1], COL_TARGET),
      headerCell(spec.headers[2], COL_DEF),
    ],
  }),
];

for (const sec of spec.sections) {
  tableRows.push(sectionRow(sec.title));
  for (const term of sec.terms) tableRows.push(termRow(term));
}

const table = new Table({
  width: { size: USABLE, type: WidthType.DXA },
  columnWidths: [COL_EN, COL_TARGET, COL_DEF],
  rows: tableRows,
});

const doc = new Document({
  sections: [{
    properties: {
      page: {
        size: { width: PAGE_W, height: 16838 },
        margin: { top: MARGIN, bottom: MARGIN, left: MARGIN, right: MARGIN },
      },
    },
    children: [
      new Paragraph({
        heading: HeadingLevel.HEADING_1,
        children: [new TextRun({ text: spec.title, bold: true, size: 32 })],
      }),
      new Paragraph({
        spacing: { after: 200 },
        children: [new TextRun({ text: spec.subtitle, italics: true, size: 20, color: "555555" })],
      }),
      table,
    ],
  }],
});

Packer.toBuffer(doc).then((buf) => {
  fs.writeFileSync(outPath, buf);
  console.log("written:", outPath);
});
```

### Worked example spec

```json
{
  "title": "Differential Calculus — Key Vocabulary",
  "subtitle": "English–Japanese glossary for the Differential Calculus test (Year 11 Mathematical Methods)",
  "headers": ["English Term", "Japanese Term", "Japanese Definition (日本語での定義)"],
  "language": { "font": "Noto Sans CJK JP", "rtl": false },
  "sections": [
    {
      "title": "変化率と極限 — Rates of Change & Limits",
      "terms": [
        ["Average rate of change", "平均変化率（へいきんへんかりつ）", "区間の始めと終わりでの関数の値の変化量を、その区間の長さ（xの変化量）で割った値。"],
        ["Limit", "極限（きょくげん）", "xがある値に限りなく近づくとき、関数f(x)が近づいていく値。"]
      ]
    }
  ]
}
```

## Step 5 — Verify before delivering

Render the docx and actually look at it — this catches font substitution
problems (boxes instead of characters) that are easy to introduce and easy
to miss if you only check that the script ran without error, especially for
scripts you haven't built before:

```bash
soffice --headless --convert-to pdf output.docx
pdftoppm -jpeg -r 100 output.pdf page
```

(If a bundled `scripts/office/soffice.py` wrapper is available in your
environment's docx skill, prefer that; otherwise call `soffice` directly as
above.)

Then read the resulting `page-*.jpg` images. Confirm every target-language
cell shows real glyphs (not tofu boxes), the table fits the page width
without overflow, and section headers read correctly.

This visual check only catches missing or wrong *glyphs* — it won't catch a
reading aid that renders fine but is simply incorrect, like a pinyin tone
mark on the wrong vowel or a furigana reading that doesn't match the kanji.
Those are content errors, not rendering errors, so double-check reading
aids specifically (they're easy to mistype even when you know the language
well) rather than assuming a clean-looking render means everything is right.

## Step 6 — Deliver

Name the file `<topic>_vocab_en_<langcode>.docx` (e.g.
`calculus_vocab_en_ja.docx`, `trigonometry_vocab_en_fr.docx`) using the
standard two-letter language code. Send it to the teacher, and when their
files are reachable, save it alongside the source test/topic material (the
same folder the test came from) rather than somewhere generic — that's
where they'll look for it again, and where a relief teacher or the
student's support staff would expect to find it too.

## Multiple languages or classes at once

If a teacher wants the same topic in more than one language (e.g. for a
class with several EAL/D backgrounds), build one document per language
rather than combining languages into one table — each still needs its own
column headers, and mixing scripts in one narrow column reads poorly and
makes the file harder for a student to use independently.

## Language and script handling

The builder script takes a `language.font` and `language.rtl` setting per
language. Use this table to decide what to pass. The goal in every case is
the same: the target-language text must actually render as readable glyphs
in Word, not boxes — and for scripts with a reading-aid convention, the
reading aid should be included the way that language's learners actually
see it.

| Language family | Example languages | `language.font` | `language.rtl` | Reading aid convention |
|---|---|---|---|---|
| CJK (needs an explicit font) | Japanese, Chinese, Korean | `"Noto Sans CJK JP"` / `"Noto Sans CJK SC"` (simplified) / `"Noto Sans CJK TC"` (traditional) / `"Noto Sans CJK KR"` | `false` | Japanese: furigana in parentheses after the term, e.g. 平均変化率（へいきんへんかりつ）. Chinese: pinyin with tone marks after the term, e.g. 导函数 (dǎo hánshù) — double-check every tone mark, they're easy to mistype. Korean: usually no reading aid needed (hangul is already phonetic) |
| Latin script, incl. accented/diacritic languages | Spanish, French, German, Italian, Portuguese, Vietnamese, Turkish, Polish | omit (`null`/undefined) — confirmed to render correctly with ordinary Word fonts, including heavy-diacritic languages like Vietnamese | `false` | None needed — the term itself is readable. For Vietnamese, tone marks are part of the spelling already; don't add a separate romanization |
| Right-to-left, Arabic script | Arabic, Persian/Farsi, Urdu | omit — see caveat below | `true` | Include a transliteration in parentheses if the class doesn't yet read the script fluently, e.g. مشتق (mushtaqq) |
| Right-to-left, Hebrew script | Hebrew | omit — see caveat below | `true` | Optional transliteration in parentheses |
| Indic scripts | Hindi, Bengali, Tamil, etc. | omit — see caveat below | `false` | Optional transliteration in parentheses |
| Other Latin-adjacent | Greek, Russian/Cyrillic | omit | `false` | None typically needed |

**Why CJK gets an explicit font override and others don't:** Word's default
document fonts don't include CJK glyphs, so without an override some
versions of Word render Japanese/Chinese/Korean as boxes. `Noto Sans CJK
JP/SC/TC/KR` is confirmed (rendered and visually checked) to display
correctly, and if the person opening the file doesn't have that exact font,
Word substitutes an equivalent CJK-capable font automatically. Latin-script
languages — including heavily-accented ones like Vietnamese and French —
were tested and render correctly with ordinary Word fonts already, so
setting a font override there is a downgrade, not a safety net.

**Caveat on Arabic/Hebrew/Indic scripts:** these get the right
document-structure handling (`rtl: true` sets right-to-left paragraph
direction and right alignment for target-language columns), but the
font-substitution behaviour for these scripts hasn't been visually verified
the way CJK and the Latin-script languages have. After building a vocab
list in one of these scripts, always run the render-and-check step and look
specifically for boxes/tofu before delivering it — if you see them, try
setting `language.font` to a script-appropriate font name (e.g. `"Arial"`
or `"Times New Roman"` for Arabic — both carry a complex-script variant on
Windows) and re-render.

When a language isn't in this table, pick the closest script family and
follow its row. When genuinely unsure whether a script needs a font
override, build a short 2-3 term sample, render it, and look at the image
before running the full list.