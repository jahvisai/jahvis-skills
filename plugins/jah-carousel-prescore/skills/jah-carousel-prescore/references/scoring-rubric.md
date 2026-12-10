# Scoring rubric: jah-carousel-prescore

How every candidate spec is scored. Read this in Phase 4.

## Total: 0 to 95 points, plus a pass/fail brand check

| Dimension | Max | Why it matters |
|---|---|---|
| Hook strength | 25 | Slide 1 does most of the work. The biggest single predictor. |
| Topic fit | 20 | If the slides do not deliver on the topic, no hook saves it. |
| Swipe motivation | 20 | Decides whether people reach the CTA. Saves and shares come from full reads. |
| Info density | 15 | Real substance is what earns saves. |
| Hook framework fit | 10 | Does the hook match a proven pattern? Low weight on purpose. |
| CTA strength | 5 | Quality of the last-slide action. |

5 points are held back on purpose, so a spec can never claim a perfect score before it is posted.

## Hook strength (max 25)

| Check | Pts | Full marks if |
|---|---|---|
| Specificity | 5 | A number, tool name, amount or named thing ("$5K", "11 tools") instead of "many" or "tons". |
| Framework fit | 5 | Matches a Tier S or A pattern (see below). Tier B = 2. None = 0. |
| Banned-opener clean | 5 | No banned opener. **Any banned opener: this is 0 and the brand check fails.** |
| Promise clarity | 5 | A reader knows in under 2 seconds what they get if they swipe. |
| Audience fit | 5 | The pain, outcome or tool matters to the user's audience (from `brand/AUDIENCE.md` if present). |

## Topic fit (max 20)

| Check | Pts |
|---|---|
| Cover slide clearly stakes the topic | 4 |
| Every body slide covers part of the topic (no filler) | 8 |
| No decoration-only slides | 4 |
| CTA ties back to the topic | 4 |

## Swipe motivation (max 20)

Score each slide pair (1 to 2, 2 to 3, and so on) from 0 to 3:

- 3: strong unfinished promise, contradiction or next-item tease
- 2: implied continuation
- 1: the slide ends on a complete thought
- 0: the slide could be the last one

`swipe_score = round(sum / (3 * (slides - 1)) * 20)`

Cliffhangers that work: "Here's what works for tool #2:", "5 down, 4 to go", "Most people stop here. Here's what
they miss:".

## Info density (max 15)

Words per slide (max 10): 35+ = 10, 30 to 34 = 7, 25 to 29 = 4, under 25 = 0.

Concrete content (max 5): +1 for each non-CTA slide with a UI mockup or a real use case, up to 5.

## Hook framework fit (max 10)

Use the user's `brand/hook-frameworks.md` if it exists. Otherwise use these defaults:

| Tier | Points | Patterns |
|---|---|---|
| S | 10 | Contrarian punch ("Stop doing X."), specific result ("How I got X in Y days"), mistake callout ("You are doing X wrong") |
| A | 7 | Numbered list with a payoff ("7 tools that replace X"), before/after, "the X nobody tells you" |
| B | 4 | Plain how-to ("How to do X"), plain question |
| None | 0 | No clear pattern |

## CTA strength (max 5)

| CTA | Pts |
|---|---|
| Comment a specific keyword for a clear reward | 5 |
| Comment trigger with a weak reward | 3 |
| Save or share | 3 |
| Link in bio with a clear reward | 3 |
| Follow | 2 |
| "Let me know" or no clear action | 0 |

## Brand check (pass/fail, checked first)

Read from `brand/carousel-rules.md` if it exists. Any failure rejects the candidate, whatever its score.

| Check | Pass when |
|---|---|
| Banned openers | Slide 1 has none (user's list, plus the defaults below) |
| Handles | Every slide carries the user's handle(s), if the rules file lists any |
| Colors | Each slide's `color_target` is in the user's palette, if the rules file lists one |
| Info floor | No non-CTA slide is under 30 words |
| Banned words | None of the user's banned words appear |

Default banned openers: "In today's fast-paced world", "Let's dive in", "Here's the thing", "Game-changer",
"You won't believe", "AI is changing everything", "Did you know" (as the whole hook).

## Score to verdict

| Score | Verdict |
|---|---|
| 85+ | Viral Ready |
| 75 to 84 | Strong (approved at the default target of 75) |
| 60 to 74 | Needs Improvement, iterate |
| Under 60 | Weak, iterate or escalate |
| Any brand check failed | Weak, whatever the number |
