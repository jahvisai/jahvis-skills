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
3. "No Meta key found": the person saves a system user token as `META_ACCESS_TOKEN` in their `.env` file, and the ad account (theirs, or their client's) as `META_AD_ACCOUNT_ID` (starts with `act_`). Never ask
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

## Drafting finished ads: use the ad builder

To put finished ads into Meta, route to the `jah-ad-builder` skill. It writes the commands this tool runs, with these guards:

- Same ad account: before every build, budget change and switch-on, the account must match the ad package and `advertiser.json` (or an old `client.json`). A mismatch stops the run.
- A build record: each built item is saved by its Meta id, and a retry reads it first, so nothing is built twice.
- Named countries only (never worldwide, never only a list to leave out), and a start time on every ad set.
- The recorded yes covers exactly "build sheet only" or "build, switched off". Switching ads on is a separate, named yes here.
- One ad set per angle with 3 to 5 ads, a budget from what the advertiser can afford to lose in a week, and a winner copied by its creative id.

## More than one ad account

One business needs only `META_AD_ACCOUNT_ID`. When you run ads for more than one business (several of your own, or
clients), name each ad account in `.env`, then put `--client <name>` right after `jah-meta` (the flag name is kept for
older setups; it picks a named ad account):

```
# ACME_META_AD_ACCOUNT_ID: the Acme ad account
ACME_META_AD_ACCOUNT_ID=act_123
# ACME_META_ACCESS_TOKEN: optional, a key that can only reach this account
ACME_META_ACCESS_TOKEN=
```

- Once one account is named, every command must say whose ads. Never guess: ask the person.
- When you run ads for other people, keep their ads in their own Meta app, apart from any app that runs your own posts,
  comments and DMs. One app is enough for all of them. Give each its own system user and key, so a mistake or a leak
  reaches one account only. Meta allows very few system users until the app has Full Access. Until an account has its
  own key, the shared `META_ACCESS_TOKEN` is used.
- `jah-meta check` shows each named account and which key it uses.

## What the lock does not cover

It covers this tool. `scripts/meta_guard.py` is a second net: it reads the text of each Bash command and stops a Meta ad change that
does not go through `jah-meta`, also when the program, the object or the action is held in a shell variable the words sit in a
list inside a one-liner, or the change runs inside a `jah-meta` command (in `$( )` or backticks). It cannot see inside a script file, a command hidden as base64 or other code, or a tool other than Bash.
Ads Manager, other ad tools and custom scripts are outside it too. So never write a Meta change into a script to run later, and keep
an account spending limit set in Meta.

## Guard hook

`scripts/meta_guard.py` is a PreToolUse hook. It blocks `meta ads ... create/update/delete` typed straight into Bash and tells Claude to use `jah-meta`. The plugin install turns it on by itself. With the copy-in install, add it yourself: see "Copy-in route: turn on the guard" in the README.

## Test

```bash
python3 -m unittest discover -s tests -v
```
