# jah-finish

Adds the polish layer to a locked talking-head cut: a slight opening zoom, sparing zoom cuts, a zoom-out ending, and sound effects mixed under your voice.

![Example session: zoom plan, riser and sound bed](assets/demo.svg)

## What it produces

- A new render with a slight zoom in on the first second, small zoom punches so no still talking-head stretch runs past 2 seconds, and a zoom out on the last shot.
- Sound design under your voice: a riser that peaks on your first word, a sound for each motion graphic, and real sounds for things that have one.
- A zoom plan file (`<out>.finish-plan.json`) that says what happened and why, for jah-video-qc to check.
- The same cut points and the same voice level as before. It never re-cuts.

![Zoom plan for a 20 second cut](assets/zoom-timeline.svg)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Your cut is trimmed and locked, and graphics, B-roll and camera angles are already in.
- The video looks accurate but flat.
- You want sound effects placed on the beat without hand-dragging them in an editor.

Skip it for a short clip that needs no motion, or a cut that is still changing.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-finish/` | You edit video in many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-finish/` | Your videos, transcripts and sound files live in one content folder. Commit the folder. |

Recommendation: install it **in your content project**. It reads that project's cut list, transcript and `assets/sfx/` sounds.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-finish skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-finish/skills/jah-finish) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-finish/skills/jah-finish .claude/skills/
```

Run it with `/jah-finish`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-finish@jahvis-skills
```

Run it with `/jah-finish:jah-finish`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-finish`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Python 3 and [ffmpeg](https://ffmpeg.org) (includes `ffprobe`).
- A locked cut, its cut list at `transcript/cuts.json` and word times at `transcript/words.json` (formats in `SKILL.md`, "Project files it uses").
- Your own sound files in `assets/sfx/`, including a riser named `hook-rise.mp3`. Free, licensed sounds: [Pixabay sound effects](https://pixabay.com/sound-effects/).
- Optional: [sox](https://sourceforge.net/projects/sox/) for the reverb throw (`brew install sox` on a Mac).
- Optional, macOS only: `pip install numpy Pillow pyobjc-framework-Vision pyobjc-framework-Quartz` for the speaker matte.

## How to use it

```
/jah-finish Polish outputs/reel-04.mp4. The price card covers 20.0s to 24.5s.
```

1. It writes `occupied.json` for scenes that already have a graphic, B-roll or a camera angle, so they get no zoom.
2. It runs the zoom plan, reads it back to you, and renders. Frame count in must equal frame count out.
3. It places the riser and the other sounds under your voice in one pass, then tells you to add captions and run jah-video-qc.

Other prompts that trigger it:

- `Add the hook punch and SFX to this cut before captions.`
- `Run the pattern-interrupt pass on reel-04.`

## Customize it

Edit `SKILL.md` and `references/zoom-policy.md` in your copy:

- **Opening move:** the default is a zoom in to 1.08x. Use `--hook-style pull-back` for a 1.3x to 1.0x pull back.
- **Still-stretch budget:** 2.0 seconds by default (`--budget-sec`). Raise it for a calmer style.
- **Sound folder and levels:** change `assets/sfx/` and the -12dB default to match your library.
- **Safe zones:** add `video/safe-zones.md` with the boxes for the platforms you post to.
- **File paths:** change `transcript/cuts.json` and `transcript/words.json` if your edit step saves elsewhere.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-finish` does not appear | Check the folder is `.claude/skills/jah-finish/SKILL.md` in this project, then run `/reload-skills` or start a new session. |
| `Frame count check: FAIL` | The render dropped or added frames. Check the input plays cleanly in a player, then run it again. |
| The riser lands in the wrong place | The master was spliced. Run `hook_rise.py` with `--cuts transcript/cuts.json`. |
| `hook-rise.mp3` not found | Put a riser at `assets/sfx/hook-rise.mp3` in your project, or pass `--sfx <path>`. |
| Sounds are too quiet to hear | Use `sfx_bed.py` for many sounds, not many `sfx_peak_align.py` calls in a row. |
| Reverb throw says sox is missing | Install sox (`brew install sox`), then run it again. |

Limits: the speaker matte (`subject_matte.py`) uses Apple Vision and runs on macOS only. No sound files ship with this repo; bring your own.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
