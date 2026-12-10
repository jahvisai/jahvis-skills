# jah-hook-engine

Give it one content idea in plain words. Get back scored angles, a menu of ready-to-film hooks and a drafted
script, saved to one file you own.

![Example session: one idea turned into angles, hooks and a script](assets/demo.svg)

## What it produces

- 3 to 5 angles for your idea, each scored out of 10 with a one-line reason.
- A menu of 6 hooks for the angle you pick. Each hook has 4 layers: the spoken line, the text overlay, the
  first-frame visual and the audio.
- A beat-sheet script (short bullets, not a wall of text) with one CTA, a rehook for longer videos and a
  seamless loop plan for Reels, TikToks and Shorts.
- One markdown file per idea in `content/ideas/`, so your ideas, hooks and scripts stay in one place.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have a topic but no idea how to open the video.
- You want several angles to choose from before you commit to one.
- You want a script you can film from, in your own voice, with a CTA that does not break the loop.

Skip it for long lesson scripts that need a custom outline. To grade hooks you already wrote, see the hook lessons in the
[JAHVIS AI community](https://www.skool.com/jahvis-ai).

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-hook-engine/` | You make content from many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-hook-engine/` | Your ideas, brand voice and hooks live in one content folder. Commit the folder so teammates get it. |

Recommendation: install it **in your content project**. It reads your `brand/` files and saves to
`content/ideas/`, so it works best next to them.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-hook-engine skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-hook-engine/skills/jah-hook-engine) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-hook-engine/skills/jah-hook-engine .claude/skills/
```

Run it with `/jah-hook-engine`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-hook-engine@jahvis-skills
```

Run it with `/jah-hook-engine:jah-hook-engine`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-hook-engine`.

## Set up

Nothing is required. You need [Claude Code](https://code.claude.com/docs/en/overview) and a project folder.

For hooks that sound like you, add any of these files to your project (all optional, plain markdown):

| File | What to put in it |
|---|---|
| `brand/VOICE.md` | How you talk: a few rules and 3 sample captions you wrote. |
| `brand/BANNED-PHRASES.md` | Words you never use, one per line. |
| `brand/PILLARS.md` | Your 3 to 5 content topics. |
| `brand/STORIES.md` | True results and stories you can cite. The skill never invents proof. |
| `content/hooks/hook-library.md` | Hooks you have saved from videos that did well. |
| `content/offers.md` | Your offers and the comment keyword for each. |

## How to use it

```
/jah-hook-engine Why frizz comes back two days after a salon blowout
```

1. It lists 3 to 5 scored angles. Reply with a number.
2. It shows 6 hooks with all 4 layers. Reply with a letter.
3. It may ask 1 to 3 short questions, then saves the script to `content/ideas/`.

Other prompts that trigger it:

- `Give me angles for: meal prep for night-shift nurses.`
- `Turn content/ideas/2026-12-09-frizz-day-two.md into a script.`
- `Give me a different hook for angle 2.`

## Customize it

Edit `SKILL.md` in your copy:

- **Your file paths:** the table "The user's files" lists every path. Change `brand/` or `content/ideas/` to match
  your folders.
- **Your hook rules:** change the "Built-in voice gate" (for example allow 18-word hooks).
- **Your script shape:** edit "Step 7: Save and check" to change the sections in each idea file.
- **Skip the questions:** use `--auto` to take the top angle and hook in one pass.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-hook-engine` does not appear | Check the folder is `.claude/skills/jah-hook-engine/SKILL.md` in the project you opened, then run `/reload-skills` or start a new session. |
| Hooks do not sound like you | Add `brand/VOICE.md` with 3 captions you wrote yourself, then run it again. |
| It says a brand file is missing | That is fine. It uses its built-in rules. Add the file when you are ready. |
| Angles feel generic | Paste 2 or 3 links to videos on the topic that did well, so it has real signal. |
| The script invents a number | Tell it the real number, or add it to `brand/STORIES.md`. It must cite or ask, never guess. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
