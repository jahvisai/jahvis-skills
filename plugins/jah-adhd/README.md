# jah-adhd

Get the answer first in every reply: numbered steps, your state restated, and one small next action at the end.

![Example session: a reply shaped by jah-adhd](assets/demo.svg)

## What it produces

- Replies whose first line is the answer or the action.
- Numbered steps, at most five per list, each one complete.
- A one-line status each turn ("Step 2 of 4 done").
- Time in your minutes, and one next action under two minutes at the end.
- No openers like "Great question" and no closers like "Hope this helps".

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You read Claude's replies between calls or meetings and need the point fast.
- You lose track of where a long task is.
- Long answers with the key line at the bottom slow you down.

Skip it when you want long, detailed answers all day. It changes the writing, not the quality of the work.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-adhd/` | It is about how YOU read, so you want it in every project. |
| Project | `<your-project>/.claude/skills/jah-adhd/` | Only one project needs this reply style. |

Recommendation: install it **globally**. Your reading style does not change from project to project.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-adhd skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-adhd/skills/jah-adhd) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-adhd/skills/jah-adhd ~/.claude/skills/
```

Run it with `/jah-adhd`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-adhd@jahvis-skills
```

Run it with `/jah-adhd:jah-adhd`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-adhd`.

## Set up

Nothing to set up. You need [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).

**Optional, always on:** to use it in every session without typing the command, add this line to your
`~/.claude/CLAUDE.md` (Option A path):

```
@~/.claude/skills/jah-adhd/SKILL.md
```

Delete the line to turn it off again.

## How to use it

```
/jah-adhd
```

1. Type it once at the start of a session. It stays on for the whole session.
2. Ask anything as normal.
3. Say `stop adhd mode` or `normal mode` to turn it off.

It only runs when you type the command. Claude does not pick it on its own.

Ask `Walk me through how an email sequence works.` to get a long answer on purpose. The skill steps aside for explanations.

## Customize it

Edit `SKILL.md` in your copy:

- **List cap:** change "Cap lists at five" in rule 9 to the number you like.
- **Banned phrases:** add the openers and closers that annoy you to rule 10.
- **Your rules:** add rows to "When other rules win" for anything your own `CLAUDE.md` says.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-adhd` does not appear | Check the folder is `~/.claude/skills/jah-adhd/SKILL.md`, then run `/reload-skills` or start a new session. |
| Replies drift back to long after a while | Type `/jah-adhd` again, or use the always-on line in Set up. |
| It is too short for a hard topic | Say "explain" or "walk me through". It writes the full version. |
| It stays on when you do not want it | Say `normal mode`. If you added the always-on line, delete it. |

## Credit

Adapted from [ayghri/i-have-adhd](https://github.com/ayghri/i-have-adhd) (MIT). The ten rules are theirs.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
