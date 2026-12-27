# advertiser.json: the one facts file

Every ad skill reads this file first. It holds the facts about one advertiser: your own business or a client.
The skills hold the method and never a fact about one business.

- **Where it lives:** in the ads folder, next to `rules.md`. In a full work folder that is `marketing/ads/advertiser.json`.
- **Old folders keep working:** a folder with only `client.json` is read the same way and counts as `type: client`.
- **Who writes it:** the setup step (`jah-meta-client-intake`), the build command below, or you by hand.
- **Never in it:** a key, token or password. Only the NAME of a key.

## Make it

```bash
python3 scripts/advertiser.py init --folder . --type own --name "Your Business"
```

Makes the ads folder (four stage folders), `rules.md`, `winners.md` and a blank `advertiser.json`. It never overwrites a file.

```bash
python3 scripts/advertiser.py build --folder . --brand path/to/brand-folder --force
```

Builds `advertiser.json` from fact sheets. It reads `reference/` (`offer.md`, `customer.md`, `voice.md`, `config.md`, `brand/`) when the
folder has one, and a brand folder (`OFFER.md`, `PROOF.md`, `VOICE.md`, `AUDIENCE.md`, `DESIGN.md`) when you pass `--brand`.
It copies only what a script can read for sure (colors, fonts, a price under a Price heading, proof lines, competitors) and prints the
fields still blank. It never guesses: you or the skill fill the blanks from the same files.

- **Colors and fonts** come from the top block of `DESIGN.md` (`colors:`, `fonts:` or `typography:`), then from `tokens.json`
  (`color.<name>` and `font.<name>`) for what `DESIGN.md` did not give, or from `brand.json`. A color is placed only when its name
  says its job (for example `background` or `ground`, `text` or `ink`, `primary` or `action`, `accent`). Any other color is left out.
- **`--force`** runs it again over a file that exists. Every field already filled in is kept (your offer, competitors, people,
  open items). Only blanks are filled, and new proof lines and competitors are added.
- **`--force --fresh`** starts over from the fact sheets alone and drops what was filled in by hand.
- **The brand folder** is saved starting with `~/` when it sits under your home folder, so the file never holds your user name.

```bash
python3 scripts/advertiser.py show --folder .
```

Says what was found: the facts file, the layout, the rules in force and who may appear in a picture.

## The shape

```json
{
  "schema": 1,
  "type": "own",
  "key": "your-business",
  "name": "Your Business",
  "website": "https://example.com",
  "business_type": "creator, community or membership",
  "audience": "Who buys, in one sentence",
  "awareness": "problem-aware",
  "goal": {"result": "sales", "monthly_target": 40},
  "offer": {
    "what": "What you sell",
    "result": "The result it gives",
    "price": "$25 a month",
    "billing": "monthly",
    "deadline": "",
    "reason_to_act": "",
    "guarantee": "",
    "proof": ["212 members (counted 2026-01-05)"]
  },
  "economics": {
    "revenue_per_customer": null,
    "cost_to_deliver": null,
    "close_rate": null,
    "price_per_month": 25,
    "months_kept": 6,
    "max_cost_per_result": 40
  },
  "budget": {"monthly": 900, "approver": ""},
  "rules": ["One-line rules. The full set lives in rules.md"],
  "brand": {
    "colors": ["#2e9bff", "#d99a30"],
    "fonts": ["Outfit"],
    "logo": "design-system/logo/logo.svg",
    "logo_light": "design-system/logo/logo-white.svg",
    "design": {
      "mode": "dark",
      "palette": {"background": "#080a12", "text": "#f4eee1", "primary": "#2e9bff", "headline": "#8fcbff", "accent": "#d99a30"},
      "fonts": {"headline": "Outfit", "body": "Outfit", "label": "IBM Plex Mono"},
      "headline": {"colors": ["#2e9bff", "#8fcbff"], "never_colors": ["#d99a30"]},
      "banned_backgrounds": ["#ffffff"],
      "never": ["Plain-words design rules a person checks"]
    }
  },
  "people": [
    {"name": "Sam Owner", "role": "founder", "is_owner": true, "may_appear": true, "ai_ok": true,
     "references": ["2-creative/_photos/sam-1.jpg"], "identity_asset": ""}
  ],
  "references": {"photos": "2-creative/_photos", "screens": "", "notes": ""},
  "competitors": ["Competitor name or Facebook Page address"],
  "winners": [],
  "tools": {}, "access": {}, "open_items": [], "facts": [],
  "sources": {"brand_folder": "", "offer_file": "", "proof_file": ""}
}
```

## What each part is for

| Key | What it is | Who reads it |
|---|---|---|
| `type` | `own` (your own business) or `client`. Own skips the intake form, the plan page and the agency fields. You approve your own ads. | Every skill |
| `business_type` | The kind of business in plain words. "creator, community or membership" is one of the kinds. | Chooser, brief, landing page |
| `goal.result` | What counts as a result: `sales`, `leads`, a booked call, a join. | KPIs, audit, report, tracking check |
| `offer` | What you sell, the price, the proof and the one true reason to act now. Empty `deadline` and `reason_to_act` mean there is none, and none is invented. | Brief, static ads, video ads, landing page |
| `offer.billing` | `one_time` or `monthly`. A monthly offer is valued by `price_per_month` times `months_kept`. | KPIs |
| `economics` | The money. A lead business fills `revenue_per_customer` and `close_rate`. A store or membership fills price fields and skips close rate. | KPIs, optimizer |
| `budget.approver` | Who says yes to an ad. Blank on an own-business run means you. | Ad builder, plan page |
| `brand.design` | The full design rules: light or dark, the palette by job, fonts by job, which colors a headline may and may never use. The static ads brand check fails a build that breaks them. Optional `pattern: "rings"` draws an accent ring and dot under a tall (9:16) card. Left out, that space is the plain background with a soft glow. | Static ads, video ads, landing page |
| `brand.logo`, `brand.logo_light` | Where your logo file is, and the light version for dark backgrounds. A full path, a `~/` path, or a path inside the ads folder or your brand folder. Leave both empty when the brand folder holds `logo.svg` and `logo-white.svg` at its top. A path that points at no file stops the render and is listed by `ads.py doctor`. | Static ads |
| `brand.colors`, `brand.fonts` | The short form older folders use. Still read when `design` is empty. | Same |
| `people` | The real people who may appear in a picture, each with reference photos. An AI photoshoot of a listed person uses their photos as the reference. Nobody else is shown as a real person. | Static ads, video ads |
| `references` | Where the photos and screen captures are. | Static ads, video ads |
| `competitors` | Who to study. | Research |
| `sources` | Where the long-form facts live (a brand folder, an offer file). Claims are traced to these. | Brief, static ads |

## rules.md: this advertiser's own rules

`rules.md` sits next to `advertiser.json`. It beats the defaults in `ad_defaults.json`, and every skill says which set it used.
The scripts read these lines. Everything else in the file is read by the skill as plain rules.

```markdown
## AI pictures

- People made from their reference photos: yes
- Children: no
- Written OK on file before any real person is shown: no
- Product only from a real photo of it: no

## Defaults changed

- Headline max characters: 60
- Hype words allowed: yes
```

| Line | Default | What "yes" does |
|---|---|---|
| People made from their reference photos | yes | Studio-quality AI pictures of the people listed in `people` are allowed |
| Children | no | AI pictures and video prompts that show a child are allowed (a kids brand switches this on) |
| Written OK on file before any real person is shown | no | A signed note is needed in the photos folder under `consent/` for each person |
| Product only from a real photo of it | no | The product is never drawn from text, only from a reference photo |

What no line can switch off, because it is about truth and Meta's policy: no made-up review or customer quote, no invented number,
no AI-made before and after, only true deadlines, and Meta's AI label stays on.

## picked.md: the ads you want yours to be like

Research ends with a board of competitors' longest-running image ads. You pick the ones you want yours to be like.
Each pick is one block in `picked.md`. Every ad idea names the pick it learns from (`learns_from`), and an idea with
none fails the brief check and the static and video ad checks.

```markdown
## pick-1
- ad_id: 1234567890
- advertiser: Example Academy
- format: image
- days_running: 212
- picture: board/example-academy-1.jpg
- link: https://www.facebook.com/ads/library/?id=1234567890
- copies: 4
- why: founder face, one proof number, the price is shown
- look: 4:5, founder photo fills the frame, short headline across the top third, about a fifth of it is text, plain room behind
- do_not_copy: their logo, name, faces, exact words, numbers, claims and product shots
```

In a brief, an idea points at it like this: `"learns_from": {"pick": "pick-1"}`. You can also pick one of your own
past winners (advertiser `ours`, no ad id).

How a pick is used:

- `picture` is saved into the research folder when you pick, because Meta's links stop working.
- `copies` is how many near-identical copies of the ad are running. Many copies is a sign it works.
- `look` describes how the ad is built, in words. Those words are what the build step works from.
- `do_not_copy` is always there. We learn from how a pick is built and never copy it.
- A competitor's picture is never sent to an image tool. Reference pictures are your own photos only.
- An ad that has run under 14 days is too new to pick as a winner. The board lists those apart.

## Where files live

| File | New folder (stages) | Old folder (flat) |
|---|---|---|
| Facts | `advertiser.json` | `client.json` |
| Research, picked ads | `1-research/research.md`, `1-research/picked.md` | `research.md`, `research/picked.md` |
| Targets | `1-research/kpis.json` | `kpis.json` |
| Brief | `2-creative/<dated batch>/brief.json` | `brief.json` |
| Reference photos | `2-creative/_photos/` | `brand/references/` |
| Drafts and finished ads | `2-creative/<dated batch>/drafts/`, `final/` | `creative/` |
| Launch sheet | `3-launches/launch-sheet.json` | `launch-sheet.json` |
| Reports | `4-reports/` | `reports/` |
| Weekly decisions, who gets the report, your own customer list | `4-reports/decisions/`, `4-reports/delivery.json`, `4-reports/customer-records.csv` | `decisions/`, `delivery.json`, `customer-records.csv` |

In a staged folder only `rules.md`, `winners.md` and the facts file sit in the ads folder itself. Every other file has a stage folder.

A script finds the right place itself: `advertiser.locate(folder).file("brief.json")`.
