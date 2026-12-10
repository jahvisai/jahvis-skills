# jah-repo-intake

Check any GitHub repo, skill or MCP server before you install it, and get a plain verdict.

![Example session: vetting a PDF skill repo](assets/demo.svg)

## What it produces

- A one-screen report on the repo: license, last update, and a safety tier (safe, safe after edits, do not install).
- A list of every command it runs, every file it touches outside its own folder, every web address it calls,
  and every key it reads (by name only).
- A check for hidden instructions that try to steer Claude.
- An overlap check against the skills, MCP servers and plugins you already have.
- A verdict (adopt, merge, adapt, watch or reject) and one next step.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Someone sends you a GitHub link and says "install this skill."
- You want to add an MCP server or plugin and are not sure what it does.
- You have a list of repos and want to know which are worth keeping.

Skip it for a skill you wrote yourself.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-repo-intake/` | You want to vet links from any folder, before anything lands in a project. |
| Project | `<your-project>/.claude/skills/jah-repo-intake/` | A team repo where everyone must vet tools the same way. Commit the folder. |

Recommendation: install it **globally**. Links arrive at any time, and the check must run before a repo touches any project.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-repo-intake skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-repo-intake/skills/jah-repo-intake) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-repo-intake/skills/jah-repo-intake ~/.claude/skills/
```

Run it with `/jah-repo-intake`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-repo-intake@jahvis-skills
```

Run it with `/jah-repo-intake:jah-repo-intake`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-repo-intake`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- [Git](https://git-scm.com/downloads) installed.
- Optional: the [GitHub CLI](https://cli.github.com/) for star and archive data.

## How to use it

```
/jah-repo-intake https://github.com/OWNER/REPO
```

1. It clones the repo into a temp folder and makes it read-only.
2. It reads every skill, script, hook and config file. It runs none of them.
3. It compares the repo with what you already have.
4. It gives the report and one next step. It copies a skill in only if you say yes.

Other prompts that trigger it:

- `Is this MCP server safe to add? <link>`
- `Vet these 3 repos and tell me which to keep.`

## Customize it

Edit `SKILL.md` in your copy:

- **Your red lines:** add to Step 3 anything that is always "do not install" for you (for example any hook).
- **Your install folder:** change `~/.claude/skills/` in Step 5 if you keep skills in a project.
- **Your list limit:** change "up to 10 per session" for longer lists.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-repo-intake` does not appear | Check the folder is `~/.claude/skills/jah-repo-intake/SKILL.md`, then run `/reload-skills` or start a new session. |
| Clone fails with "not found" | The repo is private or the link is wrong. Open it in your browser first. |
| It cannot delete the temp copy | The copy is read-only on purpose. Run `chmod -R u+w` on it first, then delete. |
| The verdict uses words you do not understand | Stop and ask it to explain that line. Do not install until you do. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
