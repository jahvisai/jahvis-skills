# jah-video-qc

Checks a finished video render for frozen or black frames, wrong loudness, long still stretches and safe-zone problems, before you watch it.

![Example session: a FAIL, a fix, then a PASS](assets/demo.svg)

## What it produces

- A QC report (Markdown and JSON) with PASS, WARN, FAIL or SKIP and the numbers for every check.
- An overall verdict line, for example `**Verdict: FAIL**` with `loudness_lufs | FAIL | -17.2 LUFS outside band`.
- A contact sheet PNG: one frame every 2 seconds plus one right after each cut, labeled with the time.
- With two renders, a side-by-side comparison with an SSIM score (how alike they look).

![Contact sheet from a test render](assets/contact-sheet.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Every final render, before you or a client watch it.
- After jah-finish, to confirm the zooms broke up every still stretch.
- When you change an edit step and want to prove the new render matches the old one.

Skip it on a quick throwaway draft you will not publish.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-video-qc/` | You export video from many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-video-qc/` | Your renders and cut lists live in one content folder. Commit the folder. |

Recommendation: install it **in your content project**. It reads that project's cut list and the zoom plan jah-finish writes next to each render.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-video-qc skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-video-qc/skills/jah-video-qc) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-video-qc/skills/jah-video-qc .claude/skills/
```

Run it with `/jah-video-qc`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-video-qc@jahvis-skills
```

Run it with `/jah-video-qc:jah-video-qc`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-video-qc`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- [ffmpeg](https://ffmpeg.org) (includes `ffprobe`).
- Python 3 with `numpy` and `Pillow` (`pip install numpy Pillow`), or [uv](https://docs.astral.sh/uv/) so the scripts can fetch them on the fly.
- A rendered video. For the duration check, also its cut list at `transcript/cuts.json` (format in `SKILL.md`).

## How to use it

```
/jah-video-qc Check outputs/reel-04-finished.mp4
```

1. It runs every check and prints the verdict with numbers.
2. It fixes any FAIL itself (for example, raises a quiet mix) and checks again, up to two real tries.
3. It reads the contact sheet and tells you only the judgment calls the numbers cannot settle.

Other prompts that trigger it:

- `Is this render clean? outputs/promo-v3.mp4`
- `Compare promo-v2.mp4 and promo-v3.mp4 and tell me what changed.`
- `Run jah-video-qc on my latest render, then open its contact sheet and tell me one thing the numbers cannot catch.`

## Customize it

Edit `SKILL.md` in your copy, and pass flags to the scripts:

- **Loudness target:** the pass band is -16 to -12 LUFS (target -14), a common social video target. Change it in `scripts/qc_render.py` if you publish to a platform with a different target.
- **Still-stretch rule:** `--min-static 2.0` and `--calm-thresh 6`. Raise them for a calmer style.
- **Duplicate-frame gate:** `--dup-thresh 8` (percent).
- **Safe-zone bands:** `SAFE_TOP_FRAC`, `SAFE_BOT_FRAC` and the Reel fractions at the top of `scripts/qc_lib.py`.
- **Label fonts:** drop `.ttf` files in `<project>/assets/fonts/`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-video-qc` does not appear | Check the folder is `.claude/skills/jah-video-qc/SKILL.md` in this project, then run `/reload-skills` or start a new session. |
| `ModuleNotFoundError: numpy` | Run `pip install numpy Pillow`, or run the scripts with the `uv run` line in `SKILL.md`. |
| Duration check is WARN "no --edl given" | Pass `--edl transcript/cuts.json`. |
| `static_talking_head` FAILs on a screen recording | This check is for talking-head video. A screen recording has no face, so read it as advice only. |
| Three checks say SKIP | Normal. They are optional checkers (audio QA, content presence, built overlays) that are not shipped here. SKIP never blocks a PASS. |

Limits: the screen-recording profile and the three optional checkers (audio QA, content presence, built overlay safe zones) from the original version depend on tools that are not public. They report SKIP here.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
