# jah-ad-builder

Takes your finished ads and gets them into Meta **paused**, for your own business, a student project or a client. It
checks the offer and the copy, decides where each ad goes (an existing ad set, a new ad set or a new campaign) and says
why, writes the ad package, checks it, and drafts everything through the `jah-meta` skill. It does not design ads and
it never turns an ad on.

![Example session: drafting paused ads](assets/demo.svg)

## What it produces

- `ad-package.json` in the launch folder (`launch/` in an old flat folder, `3-launches/` in a staged one): the structure decision with the reason, the copy, the links, the money and what your yes covered.
- `draft-commands.md` and `.json`: the exact commands, in order, every create with `--status PAUSED`.
- `build-record.json`: the Meta id of everything built, and anything sent with no id yet. A retry never prints a second create until that item is looked up and recorded.
- Paused campaign, ad set, creatives and ads in your Meta account, read back to confirm they say PAUSED.
- A short list of the steps only Ads Manager can do.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have approved ads (pictures or videos, copy, a landing page) and need them in the ad account.
- You are unsure whether a new ad belongs in the same ad set or a new one.

Skip it for turning ads on: that is the go-live step in `jah-meta`, with your Approve click.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ad-builder/` | You run ads for more than one business, or want it everywhere. |
| Project | `<your-project>/.claude/skills/jah-ad-builder/` | One project holds your ads folder. Commit the folder. |

## Install

**Option A: copy it in (best if you will customize it)**

```
Install the jah-ad-builder skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ad-builder/skills/jah-ad-builder) into ~/.claude/skills/
```

**Option B: install as a plugin**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ad-builder@jahvis-skills
```

Run it with `/jah-ad-builder:jah-ad-builder`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ad-builder`.

## Set up

You need:

- The `jah-meta` skill installed and `jah-meta check` showing OK, and Meta's official ads CLI that it uses [1].
- An ads folder with `advertiser.json` (or an old `client.json`), an approved `brief.json` and the finished pictures. `kpis.json` is advised: without it you get a warning that there is no stop rule yet.
- Optional: a `rules.md` next to `advertiser.json` with your own rules. It can change the default headline limits, dashes and hype words.
- `META_AD_ACCOUNT_ID`, `META_PAGE_ID` and `META_PIXEL_ID` in the ads folder's `.env` file. The skill reads only those 3 IDs from `.env`, never a token.
- Python 3.9 or newer.

## How to use it

```
/jah-ad-builder Draft the ads in this folder in Meta, paused. Tell me where each one goes first.
```

1. It reads the folder and scores the offer (4 parts).
2. It looks at the account (read only) and decides where each ad goes.
3. It asks: is this about housing, credit, employment, politics, gambling or financial products?
4. It writes and validates the package, then the commands. It builds only when your recorded yes says "build, switched off".
5. It checks every place the ad account is written agrees, puts that account on every command (`jah-meta --account act_...`), runs the commands one at a time, records each new id, and reads every ad back as PAUSED.
6. You do the Ads Manager steps it lists.

## Customize it

Edit your copy of the skill:

- **Naming:** the pattern in `references/copy-guide.md`.
- **Your rules of thumb:** `references/structure-rules.md` (50 results a week, add ads in batches) and `references/launch-and-scale.md` (the 20 percent step is our own rule, change it).
- **Offer check:** the 4 parts in `references/offer-and-money.md`.
- **Copy limits for one advertiser:** add lines to their `rules.md` under `## Defaults changed`, for example `- Headline max characters: 60`. No skill edit needed.
- **Package defaults:** `advantage_audience`, `billing_event`, `countries` and `start_time` in `templates/ad-package.example.json`.
- **Limits:** `LEARNING_RESULTS_PER_WEEK` in `scripts/ad_package.py`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `special_ad_categories is missing` | Answer the question, then write `[]` for none or the category name. |
| `ids.page_id is missing` | Add `META_PAGE_ID` and `META_PIXEL_ID` to the ads folder's `.env`. |
| `ad account mismatch` | Two files name different ad accounts. Fix the wrong one before anything is built. |
| `REFUSED. The recorded yes is ...` | Write `"approval": {"covers": "build, switched off", ...}` only after the approver said exactly that. |
| `file not found` | The path in `files` is relative to the ads folder. Check the name. |
| "Not approved" from `jah-meta` | Stop. Ask the person. Do not retry unless they say so. |
| An ad shows ACTIVE | Pause it with `jah-meta ad update <id> --status PAUSED`, then find out how it was turned on. This skill never does it. |
| Meta rejects the ad set | Read the CLI's own help for ad set creation and compare. The package keys follow that help text. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## Sources

1. [Meta Ads CLI overview](https://developers.facebook.com/documentation/ads-commerce/ads-ai-connectors/ads-cli/ads-cli-overview)

## License

MIT. See [LICENSE](../../LICENSE).
