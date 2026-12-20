# jah-ads-brief

Fix the offer before you make one ad. It scores the client's offer on 4 parts, shows the weak part with 3 ways to fix
it, then writes 8 to 10 ad ideas with full copy. Each idea learns from a competitor ad that ran for months.

![Example session: scoring an offer and writing the brief](assets/demo.svg)

## What it produces

- `brief.json`: the offer score, 3 fixes, and 8 to 10 ideas. Each idea has a format, hook, main point, full copy, the competitor ad it learns from, the rule it must pass, and a `status`.
- `brief.md`: the same thing in plain words, made from `brief.json` by a script.
- A check result: errors for made-up proof, fake deadlines, banned words, copied wording and headlines that are too long.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have `research.md` and are ready to turn it into ad ideas the client can vote on.
- A client's offer feels weak and you want to know which part to fix before you spend money.
- You want every idea to follow the client's own rules, such as "Never say painless".

Skip it before you have competitor research. Run [jah-ads-research](../jah-ads-research/) first.

## Where to install it

- **Global (recommended):** `~/.claude/skills/jah-ads-brief/`. Every client project can use it.
- **Project:** `<your-project>/.claude/skills/jah-ads-brief/`. Commit the folder with the rest of the project.

Recommendation: install it **globally**.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-brief skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-brief/skills/jah-ads-brief) into ~/.claude/skills/
```

Run it with `/jah-ads-brief`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-brief@jahvis-skills
```

Run it with `/jah-ads-brief:jah-ads-brief`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-brief`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) and Python 3 (no packages to install).
- `client.json` with the `offer` filled in: `what`, `price`, `deadline` (leave empty or `null` if there is none), `guarantee` and `proof` (a list of real lines such as "4.8 stars from 212 Google reviews"). Add `rules`, a list of plain sentences like `"Never say painless"`.
- `research.md` and `research/ads-raw.json` from [jah-ads-research](../jah-ads-research/).

Smallest `client.json` that works:

```json
{"name": "My Client",
 "offer": {"what": "Free quote and first visit", "price": "$99", "deadline": null,
           "guarantee": "", "proof": ["4.8 stars from 212 Google reviews"]},
 "rules": ["Never say cheap"]}
```

## How to use it

```
/jah-ads-brief Score the offer and write the creative brief for this client.
```

1. It reads `client.json`, `research.md` and `research/ads-raw.json`.
2. It scores the offer, names the weak part and writes 3 fixes.
3. It writes 8 to 10 ideas into `brief.json` and checks them. It fixes every error.
4. It renders `brief.md`. Every idea starts as `proposed`.

When the client votes, record each answer:

```bash
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py set-status i03 approved
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py set-status i04 change --note "Say 30 days"
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py summary
```

Run the check yourself any time:

```bash
python3 ~/.claude/skills/jah-ads-brief/scripts/validate_brief.py brief.json --client client.json
```

Run the tests: `cd ~/.claude/skills/jah-ads-brief && python3 -m unittest discover -s tests`.

## Customize it

Edit `SKILL.md` and the scripts in your copy:

- **Headline limit:** `MAX_HEADLINE = 27` in `validate_brief.py`, or pass `--max-headline 40`.
- **Number of ideas:** `MIN_IDEAS` and `MAX_IDEAS`.
- **Copy counts:** `COPY_COUNTS` (3 primary texts, 3 headlines, 2 descriptions).
- **Words you never allow:** add a rule to the client's `rules`, such as `"Never say cheap"`. Or add words to the `HYPE` pattern for warnings.
- **Offer rubric:** edit the 1, 3 and 5 descriptions in `templates/offer-rubric.md`.
- **Your own deadline words:** the `URGENCY` pattern in `validate_brief.py`.

## Troubleshooting

- **`/jah-ads-brief` does not appear:** check the folder is `~/.claude/skills/jah-ads-brief/SKILL.md`, then run `/reload-skills` or start a new session.
- **`research.md` is missing:** run jah-ads-research first. The ideas must learn from real ads.
- **`is a deadline, but client.json offer.deadline is empty`:** the copy sounds urgent and there is no real deadline. Reword it, or add the real date to `client.json` first.
- **`the number in ... is not in client.json offer`:** the copy uses a number the client has not given. Ask the client for the real fact or take the number out.
- **`headline is N characters`:** shorten it to 27 or fewer so Facebook's feed does not cut it off.
- **`copies 6 words in a row`:** the idea reuses a competitor's wording. Write your own words for the same structure.
- **A WARN says a client rule cannot be checked:** a script cannot read it. Read every idea against that rule yourself.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
