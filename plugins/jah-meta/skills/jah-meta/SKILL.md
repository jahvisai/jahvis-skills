---
name: jah-meta
description: Read, draft and change Meta (Facebook and Instagram) ads safely from Claude. Uses Meta's official ads CLI with a lock, so nothing turns on, changes a budget or gets deleted until a person clicks Approve. Use for "how are my ads doing", "list my campaigns", "pull ad results", "draft this campaign", "pause that ad", "turn on this ad", "change the budget", "is Meta connected".
---

# jah-meta: Meta ads with a lock

Run every Meta ads command through `scripts/jah_meta.py` in this skill's folder (written `jah-meta` below):

```bash
python3 "<this skill's folder>/scripts/jah_meta.py" check
```

Run it outside the sandbox: it needs the internet, the `.env` file and the approval pop-up.

## First time

1. Run `jah-meta check`. Three `OK` lines mean it is ready.
2. "Not installed": run `uv tool install meta-ads` (or `pip install meta-ads`, Python 3.12 or newer). Mac or Linux only.
3. "No Meta key found": the person saves a system user token as `META_ACCESS_TOKEN` in their `.env` file, and their ad account as `META_AD_ACCOUNT_ID` (starts with `act_`). Never ask
   them to paste it in chat, and never print it.

## What runs straight away, and what asks

| Straight away | Asks the person first |
|---|---|
| Reading anything | Turning anything on |
| Dry runs (campaigns only) | Budgets, bids, spend caps, schedules |
| New campaigns, ad sets, ads and creatives, made PAUSED | Swapping an ad's creative, archiving, deleting |
| Pausing and renaming | Catalogs, pixels, and anything it does not recognize |

On a Mac a pop-up shows the ad account, the current status and budget, and the change. It closes as a no after 100
seconds. On Linux the person types YES in their own terminal.

## Rules

- Before a change that asks, tell the person in one line what the pop-up will say, so they can look for it.
- Only the person clicks Approve. Never click it, script it, or reach Meta another way to get around it.
- If it says "Not approved", stop. Do not try again unless the person asks.
- Budgets are in cents: `--daily-budget 5000` is $50.00 a day. Say the dollar amount out loud before drafting.
- Housing, credit, jobs, finance, politics and gambling ads need `--special-ad-categories`. Ask if unsure.
- Read the notes it prints. "Do not trust this" and "may be more" mean the list is not complete.
- After a change, read the item back and report its real status.

## Common commands

```bash
jah-meta campaign list
jah-meta insights get --date-preset last_7d --fields campaign_name,spend,impressions,clicks,ctr,actions
jah-meta insights get --campaign-id <id> --breakdown age
jah-meta campaign create --name "Test" --objective OUTCOME_LEADS --daily-budget 2000 --execution-options validate_only
jah-meta campaign update <id> --status PAUSED
jah-meta adset create --help
```

Every yes and no is saved in `~/.jah-meta/approvals.jsonl`.

## More than one client

Name each one in `.env`, then put `--client <name>` right after `jah-meta`:

```
# ACME_META_AD_ACCOUNT_ID: the Acme ad account
ACME_META_AD_ACCOUNT_ID=act_123
# ACME_META_ACCESS_TOKEN: optional, a key that can only reach this client
ACME_META_ACCESS_TOKEN=
```

- Once one client is named, every command must say whose ads. Never guess: ask the person.
- Keep client ads in their own Meta app, apart from any app that runs your own posts, comments and DMs. One app is
  enough for all clients. Give each client its own system user and key, so a mistake or a leak reaches one client only.
  Meta allows very few system users until the app has Full Access. Until a client has its own key, the shared `META_ACCESS_TOKEN` is used.
- `jah-meta check` shows each client's account and which key it uses.

## What the lock does not cover

It covers this tool, and `scripts/meta_guard.py` stops Claude from using `meta` directly for changes. Ads Manager, other
ad tools and custom scripts are outside it. Keep an account spending limit set in Meta too.

## Guard hook

`scripts/meta_guard.py` is a PreToolUse hook. It blocks `meta ads ... create/update/delete` typed straight into Bash and tells Claude to use `jah-meta`. The plugin install turns it on by itself. With the copy-in install, add it yourself: see "Copy-in route: turn on the guard" in the README.

## Test

```bash
python3 -m unittest discover -s tests -v
```
