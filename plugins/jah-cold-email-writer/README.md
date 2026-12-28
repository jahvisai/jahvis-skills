# jah-cold-email-writer

Version 1. We make no promise about replies. The skill opens with 1 true fact, fits the offer to the company, gives something useful and asks 1 small question.

![Example session](assets/demo.svg)

## What it produces

- `drafts.json`: a first email of 50 to 90 words and a follow-up of at most 60 words for each person.
- A list of people left blank, with the reason.

See a sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have a list with a true fact for each person.
- Your emails would still make sense with another company name in them.

Skip it for newsletters or people who already know you.

## Where to install it

**In your cold email folder (recommended):** the [starter](https://github.com/jahvisai/jahvis-cold-email-starter) already holds this skill and the 4 others in `.claude/skills/`. Copy the starter and you can stop here.

**For every folder:** `~/.claude/skills/jah-cold-email-writer/`.

## Install

**Option A: copy it in (best if you will change it)**

Open Claude Code and paste:

```
Install the jah-cold-email-writer skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-cold-email-writer/skills/jah-cold-email-writer) into ~/.claude/skills/
```

**Option B: install as a plugin (updates come to you, but do not edit it)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-cold-email-writer@jahvis-skills
```

**Check it worked:** type `/skills` and look for `jah-cold-email-writer`.

## Set up

- [Claude Code](https://code.claude.com/docs/en/overview).
- The [cold email starter](https://github.com/jahvisai/jahvis-cold-email-starter), opened as your folder. It holds `examples/target.example.md` and the `coldmail` commands this skill names. Python 3.9 or newer, on Mac or Linux.
- `target.md` in that folder: who you sell to, your offer, what you do and do NOT do.

## How to use it

```
/jah-cold-email-writer Write both emails for the people in facts.json.
```

1. It reads your offer, your "we do" and "we do NOT do" lists, and the saved fact.
2. It links the fact to a chore the reader probably has. No link means a blank.
3. It writes both emails and tests each one: swap the company name, prove every claim, say it out loud.
4. You approve each email yourself.

It never sends an email.

## Customize it

Edit `SKILL.md` in your copy:

- **Your voice:** paste 3 emails you wrote yourself and say "sound like these".
- **The follow-up:** change the days in `config.json` of the starter.

## Troubleshooting

- **Too many blanks:** the facts are weak. Go back to `jah-cold-list`.
- **It sounds stiff:** say the line out loud, then type what you said.

## Learn it step by step

This skill has a lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Email Marketing & Cold Outreach OS".

This is not legal advice. Cold email rules differ by country.

## License

MIT. See [LICENSE](../../LICENSE). Credits: [THIRD-PARTY.md](THIRD-PARTY.md).
