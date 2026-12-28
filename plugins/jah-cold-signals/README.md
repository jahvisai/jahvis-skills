# jah-cold-signals

A target says who could buy. A signal says who may need it now. This skill finds 5 to 8 signs you can check for free, tests each one on a real company, and gives each an end date.

![Example session](assets/demo.svg)

## What it produces

- `signals.json`: each signal, why it matters, how to check it free, how many days it stays fresh, and how strong it is.
- A short table with one real example per signal, its page and its date. You pick 1 to 3.

See a sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You know who you sell to and want to know who to write to first.
- Your cold emails open with praise because you have no real reason to write.

Skip it if you have no offer yet.

## Where to install it

**In your cold email folder (recommended):** the [starter](https://github.com/jahvisai/jahvis-cold-email-starter) already holds this skill and the 4 others in `.claude/skills/`. Copy the starter and you can stop here.

**For every folder:** `~/.claude/skills/jah-cold-signals/`.

## Install

**Option A: copy it in (best if you will change it)**

Open Claude Code and paste:

```
Install the jah-cold-signals skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-cold-signals/skills/jah-cold-signals) into ~/.claude/skills/
```

**Option B: install as a plugin (updates come to you, but do not edit it)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-cold-signals@jahvis-skills
```

**Check it worked:** type `/skills` and look for `jah-cold-signals`.

## Set up

- [Claude Code](https://code.claude.com/docs/en/overview).
- The [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter), opened as your folder. It holds `examples/target.example.md` and the `coldmail` commands this skill names. Python 3.9 or newer, on Mac or Linux.
- `target.md` in that folder: who you sell to, your offer, what you do and do NOT do.

## How to use it

```
/jah-cold-signals Find the signs that a company may need my offer now.
```

1. It reads your offer in `target.md`, or builds that file with you.
2. It looks at real companies, not memory: job posts, local news, company posts, public records.
3. It drops any sign that would fit every offer.
4. It shows a table. You pick.

It never sends an email.

## Customize it

Edit `SKILL.md` in your copy:

- **End dates:** change the days in the skill. The numbers there are our starting guesses.
- **Where it looks:** name the job board, licence site or local paper you trust.

## Troubleshooting

- **Every signal is "not found yet":** your target is too narrow or the sign is not public. Try a bigger area.
- **The signals look general:** add the exact problem you fix to `target.md`.

## Learn it step by step

This skill has a lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Email Marketing & Cold Outreach OS".

This is not legal advice. Cold email rules differ by country.

## License

MIT. See [LICENSE](../../LICENSE). Credits: [THIRD-PARTY.md](THIRD-PARTY.md).
