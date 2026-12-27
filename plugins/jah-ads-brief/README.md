# jah-ads-brief

Fix the offer before you make one ad, then write ideas from the competitor ads you picked. It works for your own
business, a student project or a client. It scores the offer on 4 parts from your own offer and proof files, shows the
weak part with 3 ways to fix it, then writes 8 to 10 ad ideas with full copy. Each idea learns from one picked ad.

![Example session: scoring an offer and writing the brief](assets/demo.svg)

## What it produces

- `brief.json`: the offer score, 3 fixes, and 8 to 10 ideas. Each idea has a format, hook, main point, full copy in your voice, the pick it learns from, that pick's structure in words, the rule it must pass, and a `status`.
- `brief.md`: the same thing in plain words, made from `brief.json` by a script.
- A check result: errors for a missing or unmatched pick, made-up proof, fake deadlines, banned words and copied wording; notes for the defaults (headline length, words on the image, hype words, dashes) that your own `rules.md` can change.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You ran [jah-ads-research](../jah-ads-research/) and picked the ads you want yours to be like.
- Your offer feels weak and you want to know which part to fix before you spend money.
- You want every idea to follow your own rules, such as "Never say cheap".

Skip it before you have picks. Run [jah-ads-research](../jah-ads-research/) first: it ends with `picked.md`.

## Where to install it

- **Global (recommended):** `~/.claude/skills/jah-ads-brief/`. Every project can use it.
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
- An ads folder with `advertiser.json` (or an old `client.json`). The `offer` holds `what`, `price`, `deadline` (empty when there is none), `reason_to_act` (empty when there is none), `guarantee` and `proof` (real lines such as "212 members, counted 2026-01-05"). Long-form facts can live in `reference/offer.md` and a proof sheet instead: the brief reads them too.
- `picked.md` (at least one pick), `research.md` and `ads-raw.json` from [jah-ads-research](../jah-ads-research/).
- Optional: `rules.md` next to `advertiser.json` with your own rules and changed defaults, for example `- Headline max characters: 60`.

Smallest `advertiser.json` that works:

```json
{"type": "own", "name": "My Business", "business_type": "creator, community or membership",
 "offer": {"what": "A monthly membership for home bakers", "price": "$25 a month", "deadline": "",
           "guarantee": "", "proof": ["212 members, counted 2026-01-05"]},
 "rules": ["Never say cheap"]}
```

## How to use it

```
/jah-ads-brief Score my offer and write the creative brief from my picks.
```

1. It runs `brief.py start`. With no picks it stops and sends you to the research skill.
2. It reads your facts, your offer and proof sheets, and each pick (it opens the picture and notes what makes it work).
3. It scores the offer, names the weak part and writes 3 fixes. It never invents proof or a deadline.
4. It writes 8 to 10 ideas into `brief.json`, each learning from one pick, and checks them. It fixes every error.
5. It renders `brief.md`. Every idea starts as `proposed`.
6. For your own business you approve ideas right in the chat. For a client, the approval step is the plan page skill.

Record each answer:

```bash
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py set-status i03 approved
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py set-status i04 change --note "Say 30 days"
python3 ~/.claude/skills/jah-ads-brief/scripts/brief.py summary
```

Run the check yourself any time:

```bash
python3 ~/.claude/skills/jah-ads-brief/scripts/validate_brief.py --folder .
```

Run the tests: `cd ~/.claude/skills/jah-ads-brief && python3 -m unittest discover -s tests`.

## Customize it

- **Your own defaults:** add lines to `rules.md` under `## Defaults changed`: `- Headline max characters: 60`, `- Headline warn characters: 30`, `- On-image max words: 20`, `- Hype words allowed: yes`, `- Dashes allowed: yes`, `- Price in ideas: no`. The check prints which set it used.
- **One run only:** `validate_brief.py --max-headline 60`.
- **Number of ideas:** `MIN_IDEAS` and `MAX_IDEAS` in `validate_brief.py`.
- **Copy counts:** `COPY_COUNTS` (3 primary texts, 3 headlines, 2 descriptions).
- **Words you never allow:** add a rule to `rules` in `advertiser.json` or to `rules.md`, such as `- Never say cheap`.
- **Kinds of business:** `BUSINESS_TYPES` in `brief.py` lists the true reasons to act that usually fit each kind. Any other kind is used as you wrote it.
- **Offer rubric:** edit the 1, 3 and 5 descriptions in `templates/offer-rubric.md`.
- **Your own deadline words:** the `URGENCY` pattern in `validate_brief.py`.

The honesty checks (no made-up number, review or quote, no fake deadline) cannot be switched off.

## Troubleshooting

- **`/jah-ads-brief` does not appear:** check the folder is `~/.claude/skills/jah-ads-brief/SKILL.md`, then run `/reload-skills` or start a new session.
- **`STOP: no picked ads yet`:** run jah-ads-research to the end: build the board, pick the ads you want yours to be like.
- **`learns_from is empty` or `matches no pick`:** set the idea's `learns_from` to a pick id from `picked.md`, for example `{"pick": "pick-1"}`.
- **`is a deadline, but offer.deadline is empty`:** the copy sounds urgent and there is no real deadline. Reword it, or add the real date to `advertiser.json` first.
- **`the number in ... is in none of the advertiser's offer, proof or fact sheets`:** add the real fact to `advertiser.json` or `reference/offer.md`, or take the number out.
- **`headline is N characters (limit 40)`:** shorten it, or raise the limit in `rules.md`. Over 27 is only a note.
- **`copies 6 words in a row` or `repeats the picked ad's headline`:** write your own words for the same structure.
- **A WARN says a rule cannot be checked:** a script cannot read it. Read every idea against that rule yourself.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
