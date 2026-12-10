# jah-systems-audit

Give each topic you repeat a rules folder, and check later that the rules still match what you really do.

![Example session: auditing the client-onboarding rules](assets/demo.svg)

## What it produces

- A `system/` folder for one topic with three parts: `research/` (ideas not decided), `rules.md` (finished
  rules) and `lessons.md` (new findings).
- An audit table that sorts each new finding as keep, replace, edit, new or reject.
- A proposed `rules.md` diff that changes nothing until you approve it.
- An optional lint report on your `CLAUDE.md` and `AGENTS.md` files (too long, wrong wrapper, copies).

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A process (client onboarding, ad launches, web builds) lives in old chats and one person's head.
- You have saved SOPs and notes for a topic and want them turned into one set of rules.
- A few weeks have passed and you want to fold what you learned back into the rules.

Skip it for one long file that needs cleanup. That is an editing job, not a rules folder.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-systems-audit/` | You keep rules for topics across many folders and projects. |
| Project | `<your-project>/.claude/skills/jah-systems-audit/` | Only one project has topics, and teammates should get the skill too. Commit the folder. |

Recommendation: install it **globally**. Your topics live in many places, and one copy can audit all of them.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-systems-audit skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-systems-audit/skills/jah-systems-audit) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-systems-audit/skills/jah-systems-audit ~/.claude/skills/
```

Run it with `/jah-systems-audit`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-systems-audit@jahvis-skills
```

Run it with `/jah-systems-audit:jah-systems-audit`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-systems-audit`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A folder that holds your work.
- One topic you repeat, for example `client-onboarding`.

## How to use it

```
/jah-systems-audit client-onboarding
```

1. It looks for `client-onboarding/system/`. If there is none, it proposes a place and asks you first.
2. Later, add findings to `lessons.md` and files to `research/`.
3. Run the same command again. It sorts each finding and shows the `rules.md` change.
4. Approve or reject. Nothing changes without your yes.

Other prompts that trigger it:

- `Review my meta-ads research.`
- `Lint my context files.`

## Customize it

Edit `SKILL.md` in your copy:

- **Folder name:** change `system/` to the name you use, for example `sop/`.
- **Where it searches:** raise `-maxdepth 4` in Step 0 if your topics sit deeper.
- **Lint limits:** change the 120, 30 and 200 line limits to match your own rules.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-systems-audit` does not appear | Check the folder is `~/.claude/skills/jah-systems-audit/SKILL.md`, then run `/reload-skills` or start a new session. |
| It says "nothing new to review" | Every lesson is already marked merged and `research/` is empty. Add a finding to `lessons.md` first. |
| It cannot find your topic | Open Claude Code in the folder above the topic, or tell it the path. |
| It proposes rules you never wrote | Reject them. It should only use what is in `research/` and `lessons.md`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
