# jah-parallel

Run several Claude Code sessions on one project at the same time, each in its own copy, and merge each back only after your checks pass.

![Example session: checking and landing parallel work](assets/demo.svg)

## What it produces

- One isolated Claude session per job, each in its own git worktree (a private copy of the project on its own branch).
- A `status` list: every open session, its new commits, and any unsaved files.
- A `land` step that runs your project's checks, then merges the work into the folder you normally open.
- A `clean` step that removes only the copies whose work has landed.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have 2 or more jobs on one project that change different files (a new page and a bug fix).
- Each job needs its own long session.
- You lost track of where a parallel session's work went.

Skip it when one session is enough, when jobs edit the same files, or when the work is research. Use a subagent for research.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-parallel/` | You want parallel sessions in any git project. |
| Project | `<your-project>/.claude/skills/jah-parallel/` | One team repo where everyone runs parallel work the same way. Commit the folder. |

Recommendation: install it **globally**. It works on any git project, and the script lives with the skill.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-parallel skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-parallel/skills/jah-parallel) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-parallel/skills/jah-parallel ~/.claude/skills/
```

Run it with `/jah-parallel`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-parallel@jahvis-skills
```

Run it with `/jah-parallel:jah-parallel`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-parallel`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) in the terminal or VS Code (`start` uses `claude --worktree`).
- [Git](https://git-scm.com/downloads) and a project with at least one commit.

Optional: run the script yourself from a terminal. Add this line to your shell profile (Option A path):

```bash
alias jah-parallel="bash ~/.claude/skills/jah-parallel/scripts/jah-parallel.sh"
```

If your sessions need `.env`, add a `.worktreeinclude` file at the project root with the line `.env`.

## How to use it

```
/jah-parallel Start two parallel sessions: "fix the booking bug" and "write the pricing page".
```

1. It opens one isolated session per job. Work each job in its own session.
2. `/jah-parallel status` shows commits and unsaved files for each.
3. `/jah-parallel land <session name>` runs your checks and merges one job back.
4. `/jah-parallel clean` removes the finished copies.

Other prompts that trigger it:

- `Do these two at the same time: the signup fix and the FAQ page.`
- `Where did the work from my other session go?`

## Customize it

Edit your copy of `scripts/jah-parallel.sh`:

- **Your checks:** change `run_gate` to run your own command, for example `npm test`.
- **No auto push:** delete the push block in `cmd_land` if you want to push by hand.
- **Session names:** change the `cut -c1-24` length in `cmd_start` for longer names.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-parallel` does not appear | Check the folder is `~/.claude/skills/jah-parallel/SKILL.md`, then run `/reload-skills` or start a new session. |
| "This project has no commits yet" | Make a first commit (`git add -A && git commit -m "first commit"`), then start again. |
| `land` says the check FAILED | Fix the error in that session, commit, then land again. Never skip the check. |
| `land` says the branch conflicts | The merge was undone. Open a session in your main folder and ask Claude to resolve the conflict. |
| A session cannot find `.env` | Add `.env` to a `.worktreeinclude` file at the project root, then start a new session. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
