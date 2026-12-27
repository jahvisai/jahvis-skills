# jah-meta

Read, draft and change Meta (Facebook and Instagram) ads from Claude, with a lock. Claude can look at your campaigns,
pull results, draft new ads and pause things on its own. Turning anything on, changing a budget, a bid or a schedule,
swapping an ad or deleting needs a person to click **Approve** in a pop-up. Claude cannot click it.

![Example session: check, list, dry run, pause](assets/demo.svg)

## What it produces

- Answers about your ads: campaigns, ad sets, ads, spend and results, as real numbers from Meta.
- New campaigns, ad sets and ads, always made **PAUSED**, so nothing goes live by accident.
- A dry run: Meta checks a new campaign and says yes or no without creating it.
- A written log of every Approve and every "no" in `~/.jah-meta/approvals.jsonl`.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You run Meta ads for your own business or for clients and want Claude to do the reading and the clicking.
- You want a person to stay in charge of anything that spends money.
- You want one safe way for Claude to reach Meta: Meta's official ads command line tool, not a custom script.

It does not make pictures or videos, write copy or build the plan. Other skills do that.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-meta/` | You use it from many folders or for more than one ad account. |
| Project | `<your-project>/.claude/skills/jah-meta/` | One project holds everything. |

Recommendation: install it **globally**.

## Install

Pick one way. The lock works with both. The guard hook, which stops Claude from using `meta` directly, comes on by itself with the plugin and needs one extra step with the copy-in route.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-meta skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-meta/skills/jah-meta) into ~/.claude/skills/. Then add its guard hook to ~/.claude/settings.json exactly as the plugin README describes under "Copy-in route: turn on the guard".
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-meta/skills/jah-meta ~/.claude/skills/
```

Run it with `/jah-meta`.

### Copy-in route: turn on the guard

A copied skill has no hook until you add one. Open `~/.claude/settings.json` and add this. If you already have a `hooks` section, add only the `PreToolUse` item to it:

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash",
        "hooks": [
          { "type": "command", "command": "python3 \"$HOME/.claude/skills/jah-meta/scripts/meta_guard.py\"" }
        ]
      }
    ]
  }
}
```

Restart Claude Code. Test it: ask Claude to run a Meta delete directly with the `meta` command. It must refuse and point you to `jah-meta`. For a project install, use `"$CLAUDE_PROJECT_DIR/.claude/skills/jah-meta/scripts/meta_guard.py"` in the project's `.claude/settings.json`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-meta@jahvis-skills
```

Run it with `/jah-meta:jah-meta`. The plugin turns the guard hook on by itself. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-meta`. Then run the check in the next section.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) and a Mac or Linux computer. Meta's ads tool does not run on Windows [1].
- Python 3.12 or newer, then Meta's official ads tool: `uv tool install meta-ads` (or `pip install meta-ads`) [1].
- A Meta ad account and a key (a system user access token) that can manage it. Meta's Business Settings (System users) makes the key; give it access to your ad account, or your client's.
- A `.env` file in your home folder or the folder you work in, with these two lines. Keep it out of git and never paste it into chat:

```
META_ACCESS_TOKEN=your key here
META_AD_ACCOUNT_ID=act_1234567890
```

Then check:

```bash
python3 ~/.claude/skills/jah-meta/scripts/jah_meta.py check
```

Three `OK` lines (the tool, then each account found) mean it is ready. With the plugin, ask Claude: "Run jah-meta check".

## How to use it

Ask Claude:

```
/jah-meta Check that Meta is connected, list my campaigns, and show last week's spend and results.
```

```
/jah-meta Dry-run a new leads campaign called Test at $20 a day. Do not create it.
```

```
/jah-meta Pause the campaign called Spring Special.
```

To turn an ad on or change a budget, ask the same way. A pop-up opens on your Mac with the ad account, the item, its current status and budget, and the change. Click **Approve** to run it. If you do nothing for 100 seconds it counts as no.

Budgets are in cents: `--daily-budget 2000` is $20.00 a day.

Run the same commands yourself in a terminal:

```bash
python3 ~/.claude/skills/jah-meta/scripts/jah_meta.py campaign list
python3 ~/.claude/skills/jah-meta/scripts/jah_meta.py insights get --date-preset last_7d --fields campaign_name,spend,impressions,clicks,ctr
```

## Customize it

- **Which changes ask:** `needs_yes` in `scripts/jah_meta.py`. `SAFE_UPDATE` lists the only update flags that run straight away (`--name`, `--status`, `--fields`), and every other flag asks. `MONEY` lists the flags the pop-up shows as dollars. Run the tests after any change.
- **How long the pop-up waits:** `giving up after 100` inside `POPUP` in `scripts/jah_meta.py`.
- **Where the log goes:** `LOG` in `scripts/jah_meta.py`.
- **Which key and account:** `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID` in your `.env`.
- **More than one ad account (several businesses, or clients):** add `<NAME>_META_AD_ACCOUNT_ID=act_...` and, if that account has its own key, `<NAME>_META_ACCESS_TOKEN=`. Then every command needs `--client <name>` right after `jah-meta`.
- **The rules Claude follows:** `SKILL.md`.
- **What the guard blocks:** `scripts/meta_guard.py`. It reads the text of each Bash command. It stops a Meta ad change that does not go through `jah-meta`, also when the program, the object or the action is held in a shell variable, the words sit in a list inside a Python or Node one-liner, or the change runs inside a `jah-meta` command (in `$( )` or backticks). It cannot see inside a script file, a command hidden as base64, or a tool other than Bash. So it is a safety net, not a lock: keep a spending limit set on the ad account in Meta.

## Troubleshooting

| Problem | Fix |
|---|---|
| `check` says the Meta ads CLI is not installed | Run `uv tool install meta-ads`. It needs Python 3.12 or newer. |
| `check` says no Meta key was found | Add `META_ACCESS_TOKEN` to your `.env` file. Do not paste it into chat. |
| It says there are several ad accounts and stops | Set `META_AD_ACCOUNT_ID`, add `--account act_...`, or name an account with `--client`. |
| No pop-up appears | Run Claude Code outside the sandbox: a pop-up cannot open from inside it. On Linux, type YES in the terminal that started Claude. |
| "Not approved" | You, or the timeout, said no. Nothing changed. Ask again only if you want to. |
| A list looks short | Read the notes it prints. "May be more" means the list was capped. Ask for a bigger `--limit`. |
| The guard does not block a direct `meta` change | The hook is not on. Plugin: check `/plugin`. Copy-in: add the hook from the install section and restart Claude Code. |

The lock covers this tool. Ads Manager, other ad tools and your own scripts are outside it. Keep an account spending limit set in Meta too.

## Test

```bash
cd ~/.claude/skills/jah-meta
python3 -m unittest discover -s tests -v
```

## Sources

1. [meta-ads on PyPI (Meta's official ads command line tool)](https://pypi.org/project/meta-ads/)

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
