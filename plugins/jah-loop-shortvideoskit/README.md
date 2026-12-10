# jah-loop-shortvideoskit

Build a short video that loops with no visible seam. Two versions of you talk, and the last line flows straight
back into the first, so viewers watch it twice. From script to final cut.

![Example session: script, approval gate, generation and loop checks](assets/demo.svg)

## What it produces

![Mock storyboard: 6 cuts from 3 clips, the first and last cut from one continuous clip](assets/loop-storyboard.png)

- A finished vertical video (`final.mp4`, 1080x1920, 30 fps) whose end runs into its start.
- A skit script with the loop split marked, plus a shot list (3 generated clips cut into 6 to 8 cuts).
- A production log of every paid generation, its cost and your yes.
- A QC report: size and frame rate, loudness, and a first-frame vs last-frame match score.
- `loop_script.json`, a record of how the loop works, so you can re-cut it later.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You want a Reel, TikTok or Short that people rewatch because it loops.
- You like the "two of me arguing" clone-cut skit format.
- You want the cost of every clip shown before it is made.

Skip it for one simple clip (use [jah-higgsfield](../jah-higgsfield)) or a single talking-head video.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-loop-shortvideoskit/` | You make videos from many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-loop-shortvideoskit/` | Your videos, `.env` keys and music live in one content folder. Commit the folder so teammates get it. |

Recommendation: install it **in your content project**. It saves runs to that project's `videos/loops/` folder
and reads keys from that project's `.env`.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-loop-shortvideoskit skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-loop-shortvideoskit/skills/jah-loop-shortvideoskit) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-loop-shortvideoskit/skills/jah-loop-shortvideoskit .claude/skills/
```

Run it with `/jah-loop-shortvideoskit`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-loop-shortvideoskit@jahvis-skills
```

Run it with `/jah-loop-shortvideoskit:jah-loop-shortvideoskit`. Plugin files are replaced on update, so do not
edit them.

**Check it worked:** type `/skills` and look for `jah-loop-shortvideoskit`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- A [Higgsfield](https://higgsfield.ai) account with credits, and its command line from
  [github.com/higgsfield-ai/cli](https://github.com/higgsfield-ai/cli). Sign in once with `higgsfield auth login`.
- A Higgsfield reference of the performer (a reference element or Soul-ID of you, or of someone who agreed to it).
- An [ElevenLabs](https://elevenlabs.io) account. Add two keys to your project's `.env` by name:
  `ELEVENLABS_API_KEY` and `ELEVENLABS_VOICE_ID`. Never paste them in chat. See
  [jah-secrets-workflow](../jah-secrets-workflow).
- [ffmpeg](https://ffmpeg.org/download.html) (includes ffprobe) and Python 3.
- A music track you have the rights to use.

## How to use it

```
/jah-loop-shortvideoskit Two versions of me arguing about whether AI will replace my job. The last line must flow into the first line.
```

1. It writes the skit and marks the loop split. Approve it (no credits are spent before this).
2. It shows the cost of each clip. Reply yes to generate.
3. It voices, cuts, mixes and checks the loop, then saves `final.mp4`.

Other prompts that trigger it:

- `Make a loop video from content/ideas/2026-12-09-frizz-day-two.md.`
- `Comma trick video: one speaker, no skit.` (method 1b)
- `Same loop, but add the zoom-sell pass.`

## Customize it

Edit your copy of the skill:

- **Where runs are saved:** change `videos/loops/` under "Run folder" in `SKILL.md`.
- **Your characters:** change the wardrobe (black shirt, white shirt) in `references/skit-script-template.md`.
- **Your loop bar:** change `--threshold 0.90` in Step 8 of `SKILL.md`.
- **Your loudness target:** change `loudnorm=I=-14` in `references/loop-recipes.md`.
- **A real second voice:** use `--voice-b <name>` and store that voice id in `.env` by name.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-loop-shortvideoskit` does not appear | Check the folder is `.claude/skills/jah-loop-shortvideoskit/SKILL.md` in the project you opened, then run `/reload-skills` or start a new session. |
| It stops before generating | That is GATE 1. Approve the script and split point to continue. |
| ElevenLabs returns `401` | The key is wrong or missing in `.env`. Fix it there, never in chat. |
| Frame check fails (SSIM under 0.90) | The last frame drifted from the first. Regenerate the loop-point shot with `--end-image` set to the opening still. |
| You hear a pop at the seam | Re-run the mix step; it adds 0.01 s fades at head and tail. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
