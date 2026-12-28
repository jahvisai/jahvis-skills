# jah-cold-campaign

You ran the steps by hand once. This skill runs them in order for the next group, asks before it loosens a rule or spends money, and counts every person once.

![Example session](assets/demo.svg)

## What it produces

- `target.md`: your target, tested on 5 companies you know.
- A list, facts and drafts, ready for you to approve.
- A campaign note with the count, so the next run skips everyone already seen.

See a sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Your first campaign taught you something and you want the next group.
- You want the same campaign in a new area or trade.

Skip it until you have done signals, list and emails by hand once.

## Where to install it

**In your cold email folder (recommended):** the [starter](https://github.com/jahvisai/jahvis-cold-email-starter) already holds this skill and the 4 others in `.claude/skills/`. Copy the starter and you can stop here.

**For every folder:** `~/.claude/skills/jah-cold-campaign/`.

## Install

**Option A: copy it in (best if you will change it)**

Open Claude Code and paste:

```
Install the jah-cold-campaign skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-cold-campaign/skills/jah-cold-campaign) into ~/.claude/skills/
```

**Option B: install as a plugin (updates come to you, but do not edit it)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-cold-campaign@jahvis-skills
```

**Check it worked:** type `/skills` and look for `jah-cold-campaign`.

## Set up

- [Claude Code](https://code.claude.com/docs/en/overview).
- The [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter), opened as your folder. It holds `examples/target.example.md` and the `coldmail` commands this skill names. Python 3.9 or newer, on Mac or Linux.
- `target.md` in that folder: who you sell to, your offer, what you do and do NOT do.

## How to use it

```
/jah-cold-campaign Run it again for a new area: [AREA]. Skip everyone already seen.
```

1. It agrees the target with you and tests it on 5 real companies.
2. It runs `jah-cold-signals`, `jah-cold-list` and `jah-cold-email-writer`. Install those 3 too.
3. It asks before it loosens 1 rule, and before anything that costs money.
4. It stops at drafts. You approve and send.

It never sends an email.

## Customize it

Edit `SKILL.md` in your copy:

- **Size:** change the suggested number of people.
- **The count table:** add a column you care about, such as language.

## Troubleshooting

- **It cannot find a skill:** install the other 3, or copy the starter, which has all 5.
- **The rows do not add up:** ask "Which people are in no column?" before you approve drafts.

## Learn it step by step

This skill has a lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Email Marketing & Cold Outreach OS".

This is not legal advice. Cold email rules differ by country.

## License

MIT. See [LICENSE](../../LICENSE). Credits: [THIRD-PARTY.md](THIRD-PARTY.md).
