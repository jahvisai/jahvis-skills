---
name: jah-video-qc
description: "Visual and audio QC for a finished video render, so Claude judges it before the user ever watches it. Runs measured checks on duration vs the cut list, duplicate frames, freeze and black frames, loudness, the 2-second still-talking-head rule and vertical safe zones, then makes a labeled contact sheet to look at for what numbers cannot catch. Also does A/B render comparisons (SSIM). Triggers: QC this render, check this video before I watch it, is this render clean, compare these two renders, golden-render gate, static talking head check, /jah-video-qc."
---

# jah-video-qc: check a render before anyone watches it

**The point of this skill:** the user should never be the first set of eyes on a draft. Every render gets checked here
first. Clear defects get fixed and re-rendered without asking. Only real judgment calls (does this pacing feel right,
is this creative choice working) go to the user.

## When to run this

- **Every render, before it reaches the user.** Run `qc_render.py` the moment a render finishes, before saying it is
  ready.
- **Any A/B comparison** (two versions, before and after a change, a regression gate): use `qc_compare.py`.
- **Whenever the render has cuts** (nearly always), also run `qc_sheet.py` and actually **Read** the contact-sheet PNG.
  The checks catch what is measurable; the sheet is where you catch what is not (a bad expression frozen at a cut, a
  graphic in a bad spot, a continuity break).

## The escalation rule

1. **Run `qc_render.py`.** It never crashes the pipeline; it reports PASS, WARN, FAIL or SKIP for every check into a
   JSON and a Markdown report.
2. **Any FAIL is yours to fix, not the user's to see.** Re-run the step that caused it (adjust the loudness, re-cut
   the bad segment, add a zoom punch with jah-finish to break up a still stretch, re-export) and QC again. Loop until
   there are zero FAILs, or you have made two real attempts at a fix.
3. **WARNs are read, not ignored, but do not block.** Safe-zone and peak WARNs are rough heuristics: look at the sheet
   frame or listen at that time before deciding if it is real.
4. **Only bring it to the user when the numbers cannot settle it:** pacing, an unclear creative choice, or a defect
   you tried twice to fix. Bring the report and the sheet, not a raw video they have to sit through.
5. **Never hand the user a render that still has an open FAIL.**

## The pass/fail gate table

| # | Check | Method | Gate | On fail |
|---|---|---|---|---|
| a | Duration vs cut list | ffprobe duration vs the sum of cut-list segment lengths | 50ms tolerance | FAIL: timeline drift, re-export |
| b | Frame duplication | ffmpeg `signalstats` YDIF, frame-to-frame luma diff | FAIL if 8% or more duplicate frames | re-encode, check source fps |
| c | Freeze runs | ffmpeg `freezedetect`, 3 frames | any run of 3+ frames FAILs, **except** a run under 0.5s wholly inside a `covered` interval | inspect and re-render that span |
| d | Black frames | ffmpeg `blackdetect` (d=0.1, pic_th=0.98, pix_th=0.10) | an unexplained run of 0.2s or more is FAIL; shorter is WARN (likely a cut boundary) | re-export, check the transition |
| e | Loudness, LUFS | `ebur128` integrated LUFS | PASS in [-16, -12] (target -14.0); else FAIL | re-mix at a new gain |
| e | Loudness, true peak | `ebur128 peak=true` | WARN if above -1 dBTP (advisory) | check limiter, re-mix |
| e | Loudness, voice peak | `volumedetect` max_volume | WARN if outside [-6, -5] dBFS (advisory; voice-only cuts) | compare by ear |
| f | **Still talking head** | motion score: mean abs frame diff, 160x90 gray at 6fps, split at every cut, every known interrupt (jah-finish's `finish-plan.json`) and every zoom spike | FAIL if any interrupt-free stretch over 2.0s has mean motion under 6 | add a zoom punch inside that stretch, or trim it |
| g | Safe zones | edge-density heuristic on sampled frames, top 200px and bottom 300px bands (9:16 only), plus a Reel cross-check of the bottom 25% | WARN if flagged; **SKIP** on non-9:16 renders | look at the sheet frame before acting |
| h | Audio QA (optional) | runs `<project>/.claude/skills/rough-cut/scripts/audio-qa.py` if the user has one, for a render at `<job>/outputs/<job>.mp4` with `transcript/cuts.json` | folded in as WARN, FAIL or PASS; **SKIP** when absent | follow that script's guidance |
| i | Content presence (optional) | runs `<project>/tools/framecheck/framecheck.py` if the user has one, one beat per cut-list segment | FAIL if a segment reads as empty; **SKIP** when absent | re-render that segment |
| j | Built overlay safe zones (optional) | measures built graphics against `engine/layout.py` if the project has one | FAIL if a built element breaks the box; **SKIP** when absent | move the element |

### `covered` intervals

jah-finish's `punch_policy.py` writes a `covered` list into `finish-plan.json`: spans already owned by a multicam
angle, a full-frame scene or an overlay card, each with a `kind`. Three checks read it differently:

| Check | What it credits | Why |
|---|---|---|
| f, still talking head | every kind | the span already carries a pattern interrupt |
| c, freeze runs | every kind, but only holds under 0.5s | a graphic holding a pose is not a stalled render; half a second of stillness still is |
| i, content presence | `kind: fullframe` ONLY | a multicam angle is real footage that must still show; a full-frame scene is not |

**Untagged intervals are not credited by check i.** A gate defaults to strict.

Overall verdict = FAIL if any check FAILs, else WARN if any WARNs, else PASS. **SKIP is neutral**: a check that does
not apply (safe zones on a 16:9 render, an optional checker that is not installed) never holds a clean render back
from PASS.

---

## Scripts

Python 3 with `numpy` and `Pillow`, plus ffmpeg. If those packages are not installed globally, run through `uv`:

```bash
uv run --python 3.12 --with numpy --with pillow python <script> ...
```

Labels are drawn with Pillow, so ffmpeg does not need `drawtext`. Optional label fonts: put `Outfit-700.ttf` or
`IBMPlexMono-SemiBold.ttf` in `<project>/assets/fonts/`; otherwise the default font is used.

### `scripts/qc_render.py`, single-render QC

```bash
python3 scripts/qc_render.py RENDER.mp4 \
    --edl transcript/cuts.json [--interrupts path/to/finish-plan.json] \
    [--job-dir path/to/job] [--out-dir path] \
    [--calm-thresh 6] [--spike-thresh 20.6] [--min-static 2.0] \
    [--dup-thresh 8] [--ydif-thresh 0.08]
```

Writes `<out-dir>/qc-<stem>.json` and `.md` (default `<out-dir>` = `<render folder>/qc/`). Prints every check with
numbers, plus the report paths. Read those; do not re-derive them.

`--edl` is optional, but without it the duration check is a WARN. Always pass it when you have `cuts.json`.

`--interrupts` points at a known-interrupts file (`{"interrupts":[{"t":seconds,"kind":...}]}`) and is found
automatically as `<render>.finish-plan.json` when left out. Those times are used as known breakpoints for check f, on
top of the cuts and the motion-spike fallback.

### `scripts/qc_sheet.py`, a contact sheet Claude can read

```bash
python3 scripts/qc_sheet.py RENDER.mp4 \
    --edl transcript/cuts.json [--every 2.0] [--out-dir path] \
    [--compare OTHER.mp4 --compare-label ZOOM --render-label BASE]
```

- Always writes `<out-dir>/contact-sheet.png`: a labeled grid, one frame every `--every` seconds plus one frame right
  after each cut (gold border marks a cut frame). **Read this image directly.**
- With `--compare`, also writes `<out-dir>/microscope.mp4` (both renders side by side, 0.7s around every cut) and
  `<out-dir>/sheet-cut-NN.png` per cut. Read those too.

### `scripts/qc_compare.py`, two-render comparison

```bash
python3 scripts/qc_compare.py A.mp4 B.mp4 \
    [--edl transcript/cuts.json] [--ssim-gate 0.98] [--out-dir path] \
    [--label-a A] [--label-b B]
```

Reports SSIM mean and min (ffmpeg `ssim`), duration delta and LUFS delta as PASS, WARN or FAIL. `--ssim-gate`
defaults to 0.98, the golden-render gate: a re-render of the same project should be near-identical. Writes
`<out-dir>/qc-compare.json` and `.md`.

---

## Notes on the checks that need explaining

**Still talking head (f):** no stretch of still talking head should run past about 2 seconds. The motion series (mean
abs difference between 160x90 gray frames at 6fps) is split at every cut, every known interrupt, and every motion
spike over `--spike-thresh` (a zoom punch, camera move or graphic pop). Each interrupt-free span longer than
`--min-static` (2.0s) with a whole-span mean under `--calm-thresh` (6) is a FAIL with its time span printed. It uses
the span mean, not a per-frame test, because real footage jitters around 6 all the time. Spike frames are left out of
both sides, so a punch is never counted as part of a still stretch.

**Known interrupts vs the spike fallback (f):** a small 1.12x, 10-frame punch is subtle. When jah-finish writes
`<out>.finish-plan.json`, those times are trusted directly. The spike fallback (default **20.6**) covers renders with
no plan: on a test clip, a 1.12x punch peaked at 25.78 against a calm baseline peak of 12.11, so 20.6 sits between
them. Prefer a real plan whenever one exists.

**Safe zones (g)** are rough: an edge-density test on the top and bottom bands every 2s, only for about 9:16 vertical
video (SKIP otherwise). It flags "something with edges is here", not "this is surely an overlay". Look at the sheet
frame first.

**Loudness (e):** integrated LUFS in [-16, -12] (target -14) is the one hard gate. True peak and voice peak are
advisory, because a file alone does not say if music is mixed in.

---

## Folder conventions

- Reports and sheets go to `<render folder>/qc/` (or `qc/compare-<a>-vs-<b>/` for `qc_compare.py`). Use `--out-dir`
  to keep them with a project (for example `projects/<job>/qc/`).
- The cut list is `cuts.json`: `{"segments":[{"clip","start","end","transcript"}]}` on the SOURCE timeline. Default
  path `transcript/cuts.json`.
- These scripts never change the render or the project; they only write into `qc/`.
