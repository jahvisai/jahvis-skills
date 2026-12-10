# jah-codex-review

Have OpenAI Codex, a different AI, review your plan or your finished change before it ships. It can read but never edit.

![Example session: Codex inspects a checkout change](assets/demo.svg)

## What it produces

- **Plan mode:** a verdict on a plan before building (`approved`, `revise` or `blocked`), with each finding
  logged as accepted or rejected, up to 5 rounds.
- **Inspect mode:** a verdict on a finished change since a base commit, including brand new files.
- Numbered findings with severity, file and line, why it is real, and the smallest fix.
- A record file (`.planning/INSPECTION-<name>.json`) that goes invalid if the code changes later.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A change is over about 400 lines.
- A change touches payments, passwords or keys, or how the app deploys.
- Someone claims a safety feature works ("this lock stops double charges"), and you want it attacked.

Skip it for everyday bugs and small edits. Your normal tests and review are enough there.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-codex-review/` | You build in many projects and want a second AI on the risky ones. |
| Project | `<your-project>/.claude/skills/jah-codex-review/` | A team repo where every risky change must get this review. Commit the folder. |

Recommendation: install it **globally**. Risky changes happen in every project, and the helper works in any git repo.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-codex-review skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-codex-review/skills/jah-codex-review) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-codex-review/skills/jah-codex-review ~/.claude/skills/
```

Run it with `/jah-codex-review`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-codex-review@jahvis-skills
```

Run it with `/jah-codex-review:jah-codex-review`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-codex-review`.

## Set up

You need [Claude Code](https://code.claude.com/docs/en/overview), a project in [git](https://git-scm.com/downloads),
[Node.js](https://nodejs.org), Python 3.9 or newer, and a paid [ChatGPT](https://chatgpt.com/) plan.

1. Install Codex:

```bash
npm install -g @openai/codex
```

2. Sign in with your ChatGPT account and follow the browser page:

```bash
codex login
```

3. Check it:

```bash
codex login status
```

You should see `Logged in using ChatGPT`. The review uses your ChatGPT plan's limits, not a paid API key.

## How to use it

Before Claude builds, ask it to save the starting point:

```
Run git rev-parse HEAD and keep that commit as the base for the review.
```

After the build and your own checks:

```
/jah-codex-review inspect my changes since the base commit. The claim to test: customers are never charged twice.
```

1. Claude may ask to run one command outside its Bash sandbox. That is expected: Codex starts its own sandbox.
2. Codex reads the change and returns findings. It cannot edit anything.
3. Real findings go back to the session that wrote the change, to fix with a test.

To review a plan first: `/jah-codex-review review the plan in .planning/PLAN-checkout.md`.

## Customize it

Edit your copy:

- **Round caps:** pass `--max-rounds 3` to `plan` for fewer rounds.
- **What Codex hunts for:** edit `plan_prompt` and `inspect_prompt` in `scripts/xreview.py`.
- **Where logs go:** set `JAH_XREVIEW_HOME` to a folder of your choice.
- **When it fires:** change the "When it fires" list in `SKILL.md` to your own triggers.

After editing the script, run its tests: `python3 ~/.claude/skills/jah-codex-review/scripts/test_xreview.py`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-codex-review` does not appear | Check the folder is `~/.claude/skills/jah-codex-review/SKILL.md`, then run `/reload-skills` or start a new session. |
| `Operation not permitted` at startup | Claude's Bash sandbox blocked Codex. Allow that one command to run outside the sandbox. |
| "not logged in using ChatGPT" | Run `codex login` again. An API key login is refused on purpose. |
| Browser sign-in ends on a page that will not load | Copy the full `localhost:1455/...` address, swap `localhost` for `127.0.0.1`, and run `curl "<that address>"` in a terminal. |
| Exit 4: "tree changed" | A file changed during the review. Run `git status`, undo any change, and run again. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
