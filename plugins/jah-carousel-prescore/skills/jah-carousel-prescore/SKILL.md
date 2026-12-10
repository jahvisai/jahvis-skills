---
name: jah-carousel-prescore
description: Score a carousel idea BEFORE any slide is designed. Scans 8 to 12 top competitor carousels, extracts what wins, writes 3 candidate specs, scores them on a 95-point rubric with the user's brand rules as a pass/fail gate, iterates weak ones, then saves an approved spec.json, a creative brief and platform-tailored captions (Instagram, LinkedIn, X). Use when the user says "make a carousel", "draft a carousel about X", "remix this carousel", "score this carousel idea", "carousel brief", "prescore", or before writing any carousel brief.
---

# jah-carousel-prescore

Phase 0 of every carousel. It audits the idea before the brief is written and before any pixels are made. A spec
costs seconds to redo. A rendered carousel costs credits and hours.

**The brief is an output of this skill, not an input.** A brief written first leaks the wrong hook pattern, breaks
brand rules and drifts off topic. This skill is the only step that has both the competitor signal and the brand
rules loaded, so it writes the brief.

This skill never generates images. It is text and image analysis only.

## Invocation

```
/jah-carousel-prescore --topic "<topic>" --intent "<educate|promote|hook|story|recap>" [flags]
```

| Flag | Default | Meaning |
|---|---|---|
| `--topic "<text>"` | required | What the carousel is about |
| `--intent` | `educate+promote` | One or more of `educate`, `promote`, `hook`, `story`, `recap` |
| `--platforms` | `instagram,linkedin` | Which platforms to benchmark |
| `--source-material <path>` | none | A transcript, notes or old brief to anchor the spec |
| `--slide-count <N or auto>` | `auto` | Force a slide count, or let the scan decide |
| `--target-score <N>` | `75` | Minimum score to approve |
| `--max-iter <N>` | `3` | Rewrite rounds before asking the user |
| `--candidates <N>` | `3` | Specs per round |
| `--scrape-mode` | `hybrid` | `apify`, `brightdata`, `hybrid` or `manual` |
| `--dry-run` | off | Run and report, write nothing |

## The user's files (read if present)

| File (default path in the project) | Used for |
|---|---|
| `brand/carousel-rules.md` | Handles, palette hexes, slide size, banned words, CTA layout. The pass/fail brand check. |
| `brand/hook-frameworks.md` | The user's own hook tiers and banned openers. Overrides the defaults in the rubric. |
| `brand/VOICE.md` | Caption voice. |
| `brand/AUDIENCE.md` | Who the carousel is for. Used in the audience-fit score. |

If a file is missing, use the defaults in `references/scoring-rubric.md` and say so once.

## Pipeline

| # | Phase | What happens |
|---|---|---|
| 1 | Competitor scan | Find 8 to 12 top carousels on the topic from the last 90 days |
| 2 | Pattern extract | Winning hooks, swipe cadence, words per slide, CTA style |
| 3 | Spec generate | 3 candidate specs with real spread (different hook patterns, slide counts) |
| 4 | Spec score | 95-point rubric plus the brand check (`references/scoring-rubric.md`) |
| 5 | Iterate or approve | Rewrite only the weak slides, up to `--max-iter` rounds |
| 6 | Brief | Write `notes.md` from the approved spec |
| 7 | Captions | Write `captions.md` for each platform (`references/captions.md`) |

### Phase 1: Competitor scan

- **Apify (if connected):** use an Instagram or LinkedIn search actor from the Apify store. Filter to carousels
  (2+ slides), posted in the last 90 days, with above-median engagement for the niche.
- **Bright Data (fallback):** if Apify finds fewer than 5 or fails, use the Bright Data scraper.
- **Manual:** if neither is connected, or `--scrape-mode manual`, ask the user to paste 5 to 12 carousel links
  or screenshots. Read what you can from each.

Save per post: URL, platform, slide count, hook text, swipe pattern, CTA, likes, comments, saves (when shown).
Write them to `output/<date>-<slug>/run/competitors.json`. Never download more than the slides you analyze.

### Phase 2: Pattern extract

Read the competitor slides (image analysis when slides are images). Write `run/patterns.json`: hook patterns
with counts, average words per slide, cliffhanger types used between slides, CTA types, typical slide count.

### Phase 3: Spec generate

Write `--candidates` specs to `run/candidates/`. Each uses a different hook pattern from the scan. Each slide
has a role, text, a visual concept, a color target from the user's palette, a layout hint and a words-per-slide
target.

### Phase 4: Spec score

Score each candidate with `references/scoring-rubric.md`. Run the brand check first. Write `run/scores/`. If two
scoring passes disagree by more than 10 points, use the lower one.

### Phase 5: Iterate or approve

- Best candidate at or above `--target-score` and brand check passed: approve it.
- Otherwise rewrite the weakest slides of the top candidate and score again, up to `--max-iter` rounds.
- Still under target: write `run/escalation.md` with why each round failed. Ask the user to lower the target,
  change the angle, or paste better hook examples.
- Brand rule vs hook conflict: show the conflict and let the user choose.

### Phase 6: Brief (`notes.md`)

```markdown
# Creative brief: "<topic>" carousel

Date: YYYY-MM-DD
Prescore status: Approved, Candidate N, XX/95, <verdict>

1. Summary (2 to 3 lines)
2. What the competitor scan showed (3 to 5 bullets, with links)
3. Why this candidate won (scores by dimension)
4. Slide-by-slide spec (text, visual, color, layout)
5. Design notes (palette, fonts, handles from brand/carousel-rules.md)
6. Production checklist
7. Captions: see captions.md
8. Open questions for the user
```

Do not put a caption draft in the brief. Captions live only in `captions.md`.

### Phase 7: Captions (`captions.md`)

Follow `references/captions.md`. One section each for Instagram, LinkedIn and an X thread. Same comment keyword
on all three.

## Output

```
output/<YYYY-MM-DD>-<slug>/
  spec.json      the approved spec (input for whoever designs the slides)
  notes.md       the creative brief
  captions.md    Instagram, LinkedIn, X thread
  run/           competitors.json, patterns.json, candidates/, scores/, escalation.md (if any)
```

`output/` is in the current project. Create it if it does not exist.

### spec.json shape

```json
{
  "version": "1.0",
  "approved_at": "2026-12-09T14:30:00Z",
  "score": 87,
  "verdict": "Viral Ready",
  "topic": "Skin care mistakes after a facial",
  "intent": ["educate"],
  "platforms": ["instagram", "linkedin"],
  "slide_count": 8,
  "hook": { "primary": "Stop washing your face the night of a facial.", "framework": "Contrarian punch", "score": 23 },
  "cta": { "comment_trigger": "GLOW" },
  "slides": [
    { "num": 1, "role": "hook", "text": "...", "visual_concept": "...", "color_target": "#...", "layout_hint": "...", "info_density_target": 18 }
  ],
  "swipe_pattern": "Each slide ends on the next mistake's cost.",
  "competitors_referenced": [ { "url": "...", "key_learning": "..." } ],
  "brand_checks": { "banned_openers_clean": true, "handles_present": true, "palette_ok": true, "info_floor_30_words": true }
}
```

## After posting (optional)

If the user reports results 48 hours after posting: a hook that clearly beat their average goes into
`brand/hook-frameworks.md` as Tier S or A; a hook that clearly flopped goes under banned openers. Ask before
writing to that file.

## Rules

- Score against outside signals first. Brand rules are a pass/fail gate at the end, not the rubric.
- Never invent engagement numbers. If a scan returns none, say so and score from patterns only.
- Never generate images and never post anything.
