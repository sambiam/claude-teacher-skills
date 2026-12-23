---
name: do-now-starter-build
description: "Make do nows (four recall questions plus a Spicy) and double-lesson starters as PowerPoint slides in Sam's style, using the bundled template, 2-minute sprint timer and checked slide code. Varies the Spicy types and starter formats so students don't get bored. Use whenever do nows, lesson starters, recall slides, a fluency sprint slide, bingo, higher or lower, would you rather or 'something to start the lesson' are needed, or when adding to the Year 7 or Year 8 starter bank: 'make do nows for the fractions unit', 'more lesson starters', 'a week of do nows', 'another Spicy'. For a full lesson deck use deck-build; for a whole-lesson rich task use sa-task-design."
---

# Do nows and lesson starters

Makes slides that go straight on the screen: a **do now** for the start of any lesson, and a **starter** for the
start of a double. The students are often the ones who find maths hard, so the slides must look clean, read easily
and never feel babyish or the same as yesterday.

## Files

- `assets/template.pptx`: Sam's theme and layouts, plus the fluency sprint slide with its 2-minute timer video.
- `assets/fonts/`: Assistant and Belanosima. Copy to `~/.fonts` and run `fc-cache` before rendering.
- `scripts/starterkit.py`: builds and checks every slide. Read its docstrings before the first use.
- `references/spicy-types.md`: 13 kinds of Spicy, each with a model. **Read before writing any Spicy.**
- `references/starter-types.md`: 12 starter formats and when each fits. Read before writing starters.

Needs python-pptx, matplotlib and Pillow. If `assets/` or `scripts/` is missing, reinstall the plugin. Don't
rebuild the layout from memory.

## Steps

1. **Find out what has been taught.** Read the unit plan for the lessons just before each slide's lesson. With no
   plan, ask for the topic and the last few lessons. Never put in something not taught yet.
2. **See what has been used.** Run `read_history(...)` on the existing banks. Slides marked "(not tagged)" show
   their Spicy text, so work out their type yourself. Pass the last few types to
   `Deck(recent_spicy=[...], recent_starters=[...])` so the variety carries on from the bank.
3. **Plan the variety first.** List the slides with a Spicy type or starter format beside each, then write them.
   Choosing types as you go drifts back to "use these digits once each".
4. **Write and build** with the kit. It refuses to save until every check passes; fix the question, not the check.
5. **Render and look at every slide** (`soffice --headless --convert-to pdf`, then `pdftoppm`). Read each Spicy as
   a 12-year-old would: is there any second way to take it?
6. **Deliver** the deck as a new file, or add to a bank with `Deck('bank.pptx')` and save under a new name. Sam
   edits slides by hand, so never overwrite a file. Say plainly that the timer and click reveals still need a
   run in PowerPoint, because a render can't show them.

## Do nows

Four questions and a Spicy: **two from the last lesson, one from the lesson before, one from an earlier topic.**
Mix the look of them too: a picture, a number line, words, a bare calculation. Four bare sums is a dull slide, so
use at least one question that isn't one where the topic allows.

- Questions fill the whole screen in four quarters, with short plain wording. Q4 is narrow because the Spicy sits
  beside it, so keep it short and put pictures in Q1 to Q3.
- Don't reuse numbers or stories from the unit check, weekly quiz or exit tickets, or students rehearse them.

## The Spicy

This is what Sam cares about most, and what is easiest to get wrong. It should:

- use **familiar content and simple words**, and no more advanced maths than the class has met
- take **at least a couple of minutes**, through careful thinking or choosing between possibilities, not
  recalling a fact, one routine step or bigger numbers
- be something **everyone can start**, with trying things out as a fair way in
- have **one clear meaning**, with no explanation needed. If it feels like it needs an example, the question is
  the problem: rethink it and pose it more clearly. Never add an example or a hint.

Sam's own model: *"Use the digits 1, 4, 6 and 8 once each to make a number as close as possible to 5,000."*

Clear and unclear versions of one idea:

- Unclear: "My top and bottom multiply to make 36. I am less than one whole. Find all of me."
- Clear: "What fraction am I? **top × bottom = 36**, **bottom − top = 9**" (3/12)

Ways to make it clear: state facts as short separate lines, ask one question, say how many answers there are if
there is more than one ("Find **both** ways"), and give the measuring rule ("round to 50, nearest 10").

Prove the answer. `solve` must search every possibility and return all correct answers, and `expect` is what you
believe. If the search finds extra answers, tighten the question or ask for all of them.

### Variety

The kit blocks a Spicy type used in the last 4 do nows, and keeps the two "use these digits" types apart. Aim
higher than the minimum: across 10 do nows use at least 8 types, and change the feel each day between numbers,
a story, a picture, a puzzle and a decision. Vary contexts and names as well. A type is only fresh if the
**thinking** is different, not just the story.

If nothing on the menu suits, invent one that meets the rules, use `other`, and tell Sam about it.

## Starters for doubles

About 5 minutes, before the sprint and weekly quiz. It should get everyone answering, on whiteboards, by voting or
out loud, on content from the last week or two. The kit blocks a format used in the last 4 starters. Alternate a
quick game (bingo, higher or lower) with a talking one (which one doesn't belong, same but different).

## House rules

- Never write "intervention" anywhere students can see, and no headers or footers.
- No answer slides. Speaker notes hold **only the answers**, never how to run the slide. Click-to-reveal answers
  inside a starter game are fine.
- The Spicy box has square corners and sits on the right.
- Keep the sprint slide exactly as it is in the template ("Markers down until I say go").
- PowerPoint section names say which lesson or week a slide is for. Nothing on the slide does.

## Example

```python
import sys; sys.path.insert(0, '<skill folder>/scripts')
from starterkit import Deck, Q, Spicy

d = Deck(recent_spicy=['two-numbers', 'choose-from-list'])
d.do_now('Multiplication and Division L09', [
    Q('3 remainder 2', eq='17 ÷ 5 ='),
    Q('5 groups', '20 counters are put in groups of 4. How many groups?'),
    Q('150', 'What number is the arrow pointing to?', line=(0, 200, 4, 3)),
    Q('2,400', 'Round 2,360 to the nearest 100.')],
    Spicy('find-all',
          ['Find all the numbers less than 30 that have:', '**remainder 1** when you divide by 4',
           '**remainder 2** when you divide by 3.'],
          answer='5, 17 and 29',
          solve=lambda: [n for n in range(30) if n % 4 == 1 and n % 3 == 2],
          expect=[5, 17, 29]))
d.sprint_timer()                      # only if the deck should carry the timer slide
d.save('Year 7 do nows - Division.pptx')
```
