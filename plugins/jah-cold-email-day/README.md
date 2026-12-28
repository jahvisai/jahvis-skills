# jah-cold-email-day

A good reply can go cold in 2 days, and a missed "stop" is worse. This skill reads what came in, sorts it, and tells you the one thing that needs you today.

![Example session](assets/demo.svg)

## What it produces

- Each reply with a label, how fast to answer and a short draft answer.
- The reason nothing went out, in 1 sentence, with the fix.
- The counts: sent, replies, stops, bounces.

See a sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Every working day while a campaign runs.
- Something stopped sending and you want to know why.

Skip it before your first campaign is live.

## Where to install it

**In your cold email folder (recommended):** the [starter](https://github.com/jahvisai/jahvis-cold-email-starter) already holds this skill and the 4 others in `.claude/skills/`. Copy the starter and you can stop here.

**For every folder:** `~/.claude/skills/jah-cold-email-day/`.

## Install

**Option A: copy it in (best if you will change it)**

Open Claude Code and paste:

```
Install the jah-cold-email-day skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-cold-email-day/skills/jah-cold-email-day) into ~/.claude/skills/
```

**Option B: install as a plugin (updates come to you, but do not edit it)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-cold-email-day@jahvis-skills
```

**Check it worked:** type `/skills` and look for `jah-cold-email-day`.

## Set up

- [Claude Code](https://code.claude.com/docs/en/overview).
- The [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter), opened as your folder. It holds `examples/target.example.md` and the `coldmail` commands this skill names. Python 3.9 or newer, on Mac or Linux.
- `target.md` in that folder: who you sell to, your offer, what you do and do NOT do.

## How to use it

```
/jah-cold-email-day Run today's check.
```

1. It does a practice run: it reads mail and sends nothing.
2. It shows each reply with a label and a short answer.
3. You send the answer from your own mailbox.
4. It ends with 1 line: what needs you today.

It never sends an email.

## Customize it

Edit `SKILL.md` in your copy:

- **Labels and speed:** edit the reply table in the skill.
- **Answers:** add your real answers to common questions in `target.md`. Missing facts show as [NEED FACT].

## Troubleshooting

- **"Replies could not be read":** the mailbox password or folder name is wrong. Nothing is sent until it is fixed. That is on purpose.
- **A stop landed in spam:** run `python3 -m coldmail folders` and add the spam folder to `config.json`.

## Learn it step by step

This skill has a lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Email Marketing & Cold Outreach OS".

This is not legal advice. Cold email rules differ by country.

## License

MIT. See [LICENSE](../../LICENSE). Credits: [THIRD-PARTY.md](THIRD-PARTY.md).
