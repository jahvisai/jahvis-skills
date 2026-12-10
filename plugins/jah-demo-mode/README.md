# jah-demo-mode

Makes Claude short, calm and question-free while you screen-record a demo, so its replies are easy to read aloud.

![Example take: short replies that follow a run card](assets/demo.svg)

## What it produces

- Replies of two or three sentences, with no warnings, no menus and no questions during the take.
- A demo that follows your rehearsed run card (`demo-studio/runs/<lesson>/RUN-CARD.md`) beat by beat.
- A quiet notes file, `POST-RECORDING.md`, for anything worth fixing later.
- A short wrap-up after you stop: what went wrong, your notes, and a cleanup step.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are recording a tutorial, a course lesson or a sales demo where Claude works on screen.
- You read Claude's replies aloud and need them short.
- You already practiced the demo once and wrote a run card.

Skip it for a talking-only segment where Claude does nothing on screen.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-demo-mode/` | You film demos inside many different project folders. |
| Project | `<your-project>/.claude/skills/jah-demo-mode/` | You only ever film inside one project. Commit the folder. |

Recommendation: install it **globally**. You record inside whatever project you are demoing, so the skill must load everywhere.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-demo-mode skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-demo-mode/skills/jah-demo-mode) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-demo-mode/skills/jah-demo-mode ~/.claude/skills/
```

Run it with `/jah-demo-mode`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-demo-mode@jahvis-skills
```

Run it with `/jah-demo-mode:jah-demo-mode`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-demo-mode`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A screen recorder.
- A run card for your demo at `demo-studio/runs/<lesson>/RUN-CARD.md` in the project you will film. It lists the happy path, the downtime assets and the hazards. The jah-film skill writes one for you during a practice pass, or you can write it by hand (see the sample).

## How to use it

```
/jah-demo-mode client-onboarding
```

1. It reads the run card for `client-onboarding` and says one line: ready.
2. You start talking. It does each beat and replies in two or three sentences.
3. When you say "I stopped recording", it gives you the wrap-up and the cleanup step.

Other prompts that trigger it:

- `I am recording now, demo mode for the intro lesson.`
- `Filming this lesson now: client-onboarding.`

## Customize it

Edit `SKILL.md` in your copy:

- **Run card folder:** change `demo-studio/runs/` to wherever you keep your demo plans.
- **Your own rules:** add a `demo-studio/DEMO-MODE.md` file (for example "never open the browser", "always use the demo account"). The skill reads it and lets it win.
- **Reply length:** change "two or three sentences" if your style is shorter or longer.
- **Cleanup script:** add `demo-studio/tools/teardown_demo.sh` and the wrap-up will hand you that command.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-demo-mode` does not appear | Check the folder is `~/.claude/skills/jah-demo-mode/SKILL.md`, then run `/reload-skills` or start a new session. |
| It says the practice pass has not been run | No run card was found. Create `demo-studio/runs/<lesson>/RUN-CARD.md`, or run jah-film first. |
| Replies are still long | Start a fresh session and run `/jah-demo-mode` before anything else, so the rules are the first thing it reads. |
| It still asks a question | Add "never ask me anything during a take" to `demo-studio/DEMO-MODE.md`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
