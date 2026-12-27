# jah-ads-audit

A read-only health check for a Meta (Facebook and Instagram) ad account. A script reads the account with GET
requests only, counts everything, and writes a plain audit with a ranked fix list. Claude explains it. Nothing in
Meta is changed.

![Example session: auditing an ad account](assets/demo.svg)

## What it produces

- `1-research/account/audit-YYYY-MM-DD.md` (in an old flat folder, `reference/`): the audit. Seven sections (setup, tracking,
  structure, spend with no results, ad fatigue, delivery limits, spend by country and placement), a ranked fix list with an owner and minutes on every line, and a list called
  **What this audit cannot see**.
- `numbers.json`, in the same folder: every number the audit used. Anything Meta did not send is `null` ("not returned" in the audit), never 0.
- `1-research/ad-strategy-reference.md` (in an old flat folder, `reference/`): account snapshot, what works, what does not, open gaps with owners. Later ad
  skills read it. Your notes in it are kept between runs.
- A setup-only audit when the account is new or empty (no campaigns yet).

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You just got access to an ad account (your own, a student's or a client's) and want to know what you are walking into.
- Results got worse, or someone else changed the account, and you want to know where to look first.
- Before you set the next month's budget.

Skip it for a quick look at yesterday's spend. A daily glance in Ads Manager is faster.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ads-audit/` | You audit more than one account. Each ads folder keeps its own `.env`. |
| Project | `<ads-folder>/.claude/skills/jah-ads-audit/` | One business per folder, and you want the skill to travel with it. |

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-audit skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-audit/skills/jah-ads-audit) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-ads-audit/skills/jah-ads-audit ~/.claude/skills/
```

Run it with `/jah-ads-audit`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-audit@jahvis-skills
```

Run it with `/jah-ads-audit:jah-ads-audit`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-audit`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Python 3.9 or newer (`python3 --version`). The skill uses only what Python ships with.
- An ads folder (with `advertiser.json` or an old `client.json`, both optional) and a `.env` file (there, or in the work folder above it) holding two names: `META_ACCESS_TOKEN` (a key that can read ads, the
  `ads_read` permission is enough) and `META_AD_ACCOUNT_ID` (starts with `act_`). Make sure `.env` is listed in
  `.gitignore`.
- Optional: `kpis.json` in the same folder with `goal_event` (for example `lead`) and your cost limits. A starter
  is in `skills/jah-ads-audit/templates/kpis.example.json`. Without a goal event, results show as **no data**.

Test it with made-up data first:

```bash
python3 -m unittest discover -s ~/.claude/skills/jah-ads-audit/tests
```

## How to use it

```
/jah-ads-audit Audit the ad account in this folder. The result that counts is leads. Read only.
```

1. It checks the key names exist (it never shows a value).
2. It runs `scripts/audit.py`, which reads the account and writes the two files.
3. It reads the status of each section, then the ranked fix list, then **What this audit cannot see**.
4. You decide what to fix. Pausing or budget changes go through `jah-meta`, where you click Approve.

Other prompts that trigger it:

- `What is wrong with the ads in this account?`
- `Do a first look at this ad account.`

## Customize it

Edit `scripts/audit.py` in your copy:

- The rules that judge an ad live in `kpis.json` under `rules`: `stop_base_multiple`, `watch_multiple`, `stop_per_result_multiple`, `min_days`, `ignore_recent_days`, `keep_min_results`, `keep_multiple`, `scale_min_results`, `scale_window_days`, `scale_step_pct`, `scale_every_days`, `fatigue_frequency`, `fatigue_ctr_drop_pct`, `fatigue_cost_rise_pct`. A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again.
- `DEFAULTS` in `scripts/ad_rules.py`: the same rules, used when `kpis.json` leaves one out.
- `MIN_IMPRESSIONS`: views an ad needs before a fatigue verdict.
- `EXPECTED_OBJECTIVE`: which campaign objective fits which goal.
- The `minutes` on each `F.add(...)` line: your own time estimates.
- `DEFAULT_VERSION` in `scripts/metaapi.py`: the Meta API version. If calls fail with a version error, change it to a version Meta lists as current.

## Troubleshooting

| Problem | Fix |
|---|---|
| `META_ACCESS_TOKEN and META_AD_ACCOUNT_ID must both be set` | Add both names to `.env` in the ads folder. Run it from that folder or pass `--folder`. |
| `CORE READ FAILED account` | The key cannot read this account, or it expired. Check the account is shared with the key's user. Nothing was written. |
| A section says **no data** | The key may lack a permission for it (the pixel and page reads need more than `ads_read`). The audit lists it under Read errors. |
| A number says "not returned" | Meta did not send it. It is never shown as 0. |
| Spend by country says not returned | The key could not read the breakdown, or there was no spend. Nothing is flagged then. |
| Results say no data | Set `goal_event` in `kpis.json`, or pass `--goal-event lead`. |
| "event was recorded 0 times" | Either nobody converted or tracking is off. Prove tracking before you judge any ad. |
| Calls fail with a version error | Set `META_API_VERSION` in `.env` to a version Meta lists as current, or edit `DEFAULT_VERSION`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), in the Meta Ads Systems course.

## License

MIT. See [LICENSE](../../LICENSE).
