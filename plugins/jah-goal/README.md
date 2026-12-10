# jah-goal

Turn a vague ask into a written goal file, where every row names the check that proves it, before any work starts.

![Example session: turning a vague ask into a goal contract](assets/demo.svg)

## What it produces

- A contract file, `.planning/GOAL-<name>.md`, that survives `/clear` and a new session.
- One goal sentence, a Done table where every row has a check that can fail, and non-goals.
- The decisions that are yours (money, scope, anything customers see), each with a default.
- A plan table: which model and which session or helper does each step.
- A `## Result` section at the end with PASS, FAIL or NOT RUN for every row.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- The ask is loose ("get past customers back for spring") and you need it checkable.
- The work will take more than one session.
- You want to see the plan and your decisions before Claude starts.

Skip it for a small fix. It says "small ask, no contract" and does the work.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-goal/` | You want goal contracts in every project. |
| Project | `<your-project>/.claude/skills/jah-goal/` | A team repo where every big ask must start with a contract. Commit the folder. |

Recommendation: install it **globally**. Vague asks happen in every project, and the contract lands in each project's own `.planning/` folder.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-goal skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-goal/skills/jah-goal) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-goal/skills/jah-goal ~/.claude/skills/
```

Run it with `/jah-goal`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-goal@jahvis-skills
```

Run it with `/jah-goal:jah-goal`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-goal`.

## Set up

Nothing to set up. You need [Claude Code](https://code.claude.com/docs/en/overview) and a project folder.

## How to use it

```
/jah-goal Get past customers back for spring: send them a seasonal offer email.
```

1. It checks `.planning/` and your notes for an earlier goal like this one.
2. It writes `.planning/GOAL-<name>.md` and shows it to you.
3. It asks only the decisions that are yours, each with a default.
4. It does the work, runs every check, and adds `## Result` to the file.

Edit any vague row until you could run its check yourself, then tell Claude to go.

It only runs when you type the command. Claude does not pick it on its own.

## Customize it

Edit `SKILL.md` in your copy:

- **Where the file goes:** change `.planning/GOAL-<slug>.md` to the folder you use, for example `docs/goals/`.
- **Your decision list:** add to "Decisions for the user" what must always be yours (for example any price).
- **The size gate:** change "under about three steps" in Step 0 if it writes contracts too often or too rarely.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-goal` does not appear | Check the folder is `~/.claude/skills/jah-goal/SKILL.md`, then run `/reload-skills` or start a new session. |
| It says "small ask, no contract" | The ask is small. Add more to the ask, or say "write the contract anyway". |
| A Done row says "looks good" | Ask it to replace that row's check with a command or a thing you can see that could fail. |
| A new session does not know the plan | Tell it: "Read .planning/GOAL-<name>.md and continue from the first row without a Result." |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
