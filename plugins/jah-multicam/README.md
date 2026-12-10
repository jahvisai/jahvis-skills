# jah-multicam

Turns a short span of one talking-head take into a multi-camera clip, with hard cuts on your speech beats. Your face, room, voice and lip sync stay the same.

![Example session: beats, checkpoint, generation and drift check](assets/demo.svg)

## What it produces

- A beats report: every word with its time, the breaths, and four suggested cut points.
- A phrase table with four refined cuts, shown to you before anything is spent.
- A filled, fixed prompt for Higgsfield's `gemini_omni` model (Gemini Omni Flash).
- A multi-angle clip, conformed from 720p24 to your project size (for example 1080x1920), plus a timing drift check.

![Five virtual camera shots from one take](assets/shots.svg)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A talking-head video feels flat and you want a multi-camera look on one span.
- You already trimmed the video and have a word-level transcript.
- The video is over about 30 seconds and you want a pattern interrupt after the first 5 seconds.

Skip it on raw footage, on the first 5 seconds of a video, or when you do not want to spend Higgsfield credits.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-multicam/` | You edit video in many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-multicam/` | Your videos, transcripts and edit steps live in one content folder. Commit the folder. |

Recommendation: install it **in your content project**. It reads that project's transcripts and rough cuts, so it belongs next to them.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-multicam skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-multicam/skills/jah-multicam) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-multicam/skills/jah-multicam .claude/skills/
```

Run it with `/jah-multicam`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-multicam@jahvis-skills
```

Run it with `/jah-multicam:jah-multicam`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-multicam`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Python 3 and [ffmpeg](https://ffmpeg.org) (includes `ffprobe`).
- A [Higgsfield](https://higgsfield.ai) account with credits, and its command line tool. Install and sign in:

```bash
curl -fsSL https://raw.githubusercontent.com/higgsfield-ai/cli/main/install.sh | sh
higgsfield auth login
higgsfield model get gemini_omni
```

The last command should print the `gemini_omni` model details. No Google account is needed.

- A trimmed rough cut and its word-level transcript at `transcript/words.json` (format in `SKILL.md`, "Transcript format"). Any tool that gives word times works, for example [WhisperX](https://github.com/m-bain/whisperX).

Optional self-test: `bash .claude/skills/jah-multicam/tests/run.sh` checks the beats script against known outputs.

## How to use it

```
/jah-multicam Use 12.0s to 19.8s of outputs/reel-04.mp4
```

1. It runs the beats script and confirms the span is 8.5 seconds or less.
2. It shows a phrase table, four cut points, the prompt and the credit cost, then waits for your yes.
3. It runs the Higgsfield job, conforms the 720p24 render to your size, and checks timing drift before you splice it in.

Other prompts that trigger it:

- `Add camera angle cuts to this reel between 20s and 28s.`
- `Make a Gemini Omni multicam prompt for this span.`

## Customize it

Edit `SKILL.md` in your copy:

- **Transcript path:** change `transcript/words.json` to where your transcription step saves words.
- **Angles:** swap any of the four default angles for a preset from the "Angle presets" table. Keep them static (no zooms or pans).
- **Output size:** change the conform target (1080x1920) if you make 16:9 videos.
- **Drift gate:** 120ms mean is the tested limit. Lower it if you want stricter lip sync.

Do not edit the frozen template text. Its odd lines are tested and intentional.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-multicam` does not appear | Check the folder is `.claude/skills/jah-multicam/SKILL.md` in this project, then run `/reload-skills` or start a new session. |
| Beats report says `OVER_CAP: true` | The span is over 8.5 seconds. Pick a shorter span and run it again. |
| `higgsfield: command not found` | Run the install command in Set up, then open a new terminal. |
| The render cuts off the last word | The span was too long or was raw footage. Use a trimmed span of 8.5 seconds or less. |
| Drift check fails | Regenerate once (it costs credits), or skip multi-camera on this span. |
| Search for "Google Omni" finds nothing | The engine is `gemini_omni` on Higgsfield. There is no product called Google Omni. |

Limit: the drift check is done by Claude with your own transcription tool. This repo ships no separate drift script.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE). Adapted from the MIT licensed `multicam` skill by The Creator Stack by pauloshimas. Their license is kept at [skills/jah-multicam/LICENSE](skills/jah-multicam/LICENSE).
