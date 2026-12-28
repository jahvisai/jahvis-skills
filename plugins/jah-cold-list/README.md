# jah-cold-list

A short list of the right people beats a long list of strangers. This skill finds the decision maker, saves one true fact with its page, finds an address without guessing, and checks that the address belongs to the same business.

![Example session](assets/demo.svg)

## What it produces

- `list.csv`: email, name, company, title, city and the page it came from.
- `facts.json`: 1 true fact per person, the exact sentence that proves it, and when it goes stale.
- A count of who was dropped and why.

See a sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You need a first list of 5 to 50 people.
- You bought a list before and got bounces.

Skip it for thousands of names. Use a list tool for that.

## Where to install it

**In your cold email folder (recommended):** the [starter](https://github.com/jahvisai/jahvis-cold-email-starter) already holds this skill and the 4 others in `.claude/skills/`. Copy the starter and you can stop here.

**For every folder:** `~/.claude/skills/jah-cold-list/`.

## Install

**Option A: copy it in (best if you will change it)**

Open Claude Code and paste:

```
Install the jah-cold-list skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-cold-list/skills/jah-cold-list) into ~/.claude/skills/
```

**Option B: install as a plugin (updates come to you, but do not edit it)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-cold-list@jahvis-skills
```

**Check it worked:** type `/skills` and look for `jah-cold-list`.

## Set up

- [Claude Code](https://code.claude.com/docs/en/overview).
- The [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter), opened as your folder. It holds `examples/target.example.md` and the `coldmail` commands this skill names. Python 3.9 or newer, on Mac or Linux.
- `target.md` in that folder: who you sell to, your offer, what you do and do NOT do.

## How to use it

```
/jah-cold-list Build my first list: 5 people from target.md. Free sources first.
```

1. It starts with companies that show one of your signals now.
2. It drops wrong titles, chains and companies outside your area before you pay for anything.
3. It looks for an address the person or company shows openly. A paid finder fills gaps only after you say yes to the price.
4. You upload the addresses to a checker. Only checked ones stay.

It never sends an email.

## Customize it

Edit `SKILL.md` in your copy:

- **Sources:** name the licence site or register for your trade.
- **Paid finder:** name yours. With none, the skill stays free.

## Troubleshooting

- **Few addresses found:** normal with free sources. Loosen 1 rule in `target.md`, or allow a paid finder.
- **The checker says "catch-all" or "unknown":** that person is left out on purpose. The address may bounce.

## Learn it step by step

This skill has a lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Email Marketing & Cold Outreach OS".

This is not legal advice. Cold email rules differ by country.

## License

MIT. See [LICENSE](../../LICENSE). Credits: [THIRD-PARTY.md](THIRD-PARTY.md).
