# jah-static-ads

Make the static images for your Meta ads, for any advertiser: your own business, a student or a client. The skill starts from the competitor ads you picked as winners, copies their structure (never their picture), and makes a realistic AI photoshoot from your own references, real people included when they are listed as themselves. It can also draw native looks in code (a notes list, a calendar, a message thread, a founder post, a dashboard screenshot, a member win) and, last, a text card. Every word is set by code, your brand rules and every number on the picture are checked, and each ad comes in 3 sizes with Meta's safe zones.

![Example session: making static ads for a made-up outdoor bottle brand from one reference photo](assets/demo.svg)

## What it produces

- A list of the ads you learn from (`ads.py winners`, read from `picked.md`), and a route per idea: photoshoot, native or card.
- A reference pack (`pack.json` in your photos folder): what each of your photos shows and what must stay exact (shape, label, logo, colour, face).
- New scenes made from those photos, kept untouched in `creative/<idea>/source/`, plus a side-by-side picture (`compare-N.png`) so you can check them against the real thing.
- One folder per idea in `creative/<idea>/` with `1x1.png`, `4x5.png` and `9x16.png`.
- A contact sheet (`creative/contact-sheet.png`) and rows in `launch-sheet.json` (ad name, copy, link, UTM tags, an `ai` block, `approved: false`).
- A route and style picked for you: `python3 scripts/ads.py choose` starts from the picked ad, then your reference pack, and uses the points table only to break a tie. It names the route, the style, a reason tied to the pick, what is missing, the engine and the price. Missing photos never drop an idea to a text card: the picture is generated.
- 24 ad styles in three routes, each with its own section and an example: [references/styles.md](skills/jah-static-ads/references/styles.md). Routes, the photoshoot prompt recipe and the native looks: [references/routes.md](skills/jah-static-ads/references/routes.md).
- A brand check and a claims check on every render: a light background on a dark brand, a forbidden headline color or a number that is not in your offer or proof fails the build.

![Contact sheet of sample ads in three sizes](assets/example-ads.png)

Everything in `examples/` is a SAMPLE for a made-up business (Trailmark). The bottle photo was made with the Codex image tool and used as the reference, so you can see the path without any client data. The review, the rating and the stat are made up and each ad says so. See [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You picked winning ads with the research skill and have approved ad ideas in `brief.json`.
- You have real photos of the product, place or team and want more scenes than the photos give you (in use, on location, in a hand, flat lay).
- You have no photos yet: the picture is generated from text and your references (your advertiser's `rules.md` can say the product only comes from a real photo).
- You want 1:1, 4:5 and 9:16 versions of the same ad without opening a design tool.

Skip it for video ads (use the video skill) and for putting ads into Meta (use the ad-builder skill). It never refuses silently: it will not make fake customers, generated results, a before and after, a product that does something it does not, or a real person who was not listed as themselves, and it never invents a review, a result or a number. A written OK file is asked for only when the advertiser's `rules.md` switches it on. See [references/safety.md](skills/jah-static-ads/references/safety.md) for the rules and the official sources.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-static-ads/` | You make ads for more than one client. |
| Project | `<your-client-folder>/.claude/skills/jah-static-ads/` | One client folder, and you want the skill saved with it. |

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code and paste:

```
Install the jah-static-ads skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-static-ads/skills/jah-static-ads) into ~/.claude/skills/
```

**Option B: install as a plugin (best if you want updates and no edits)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-static-ads@jahvis-skills
```

Run it with `/jah-static-ads`. Check it worked: type `/skills` and look for `jah-static-ads`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- [Google Chrome](https://www.google.com/chrome/). The script draws the ads with it.
- An ads folder with `advertiser.json` (or an old `client.json`), `brief.json` and `picked.md` (the intake, research and brief skills make them). A staged folder (`marketing/ads/1-research`, `2-creative`, `3-launches`) and an old flat folder both work. To try it first, copy `skills/jah-static-ads/example/trailmark/`.
- Any reference material you have: photos of the people to show, the product or place, screenshots, results, member wins, reviews. None is fine.
- At least one picture engine. `python3 scripts/ads.py doctor` shows which are ready:

| Engine | What you need | Cost per picture |
|---|---|---|
| Codex image tool (first choice) | The Codex app or CLI signed in to a ChatGPT plan | $0 extra, counts toward your plan's limits |
| Gemini (`gemini-nano-banana-3`) | `GEMINI_API_KEY` in the client's `.env` ([Google AI Studio](https://aistudio.google.com)) | about $0.05 (2K) |
| fal.ai (`fal-ai/nano-banana-2/edit`) | `FAL_KEY` in `.env` ([fal.ai](https://fal.ai)) | $0.08 at 1K, $0.12 at 2K, $0.16 at 4K (set `fal_resolution`; the price shown follows it). Backup `fal-ai/nano-banana-pro/edit`, $0.15 |
| Higgsfield (optional) | `npm i -g @higgsfield/cli`, then `higgsfield auth login` | plan credits |

Gemini's page lists 4:5 and 9:16 (checked 2026-12-20), so no cropping is needed. Prices are from each company's page on 2026-12-19 and change. The ids and prices live in one block at the top of `scripts/engines.py`, each with its source page. A paid engine shows its price and waits for your yes, and stops at the spend cap in `creative/settings.json` (default $5). Each ad makes two pictures (9:16 and 4:5), so double the price when you count.

If Codex says its default model is not allowed on your ChatGPT account, add `{"codex_model": "<a model your account allows>"}` to `creative/settings.json`.

## How to use it

```
/jah-static-ads Make the approved static ads for my ads folder. Start from the ads I picked, and show me the master picture before you make the other sizes.
```

1. It checks the setup (`doctor`) and lists the picked ads (`winners`). No picks: it stops and sends you to the research skill.
2. It asks once what reference material you have and builds the pack (`refs`).
3. It picks the route and style per idea (`choose`), then plans (`plan`, `shotplan`) with the price and anything it will refuse.
4. It makes ONE master picture (`generate --master`), checks every word in it, and after your yes makes the other shapes (`--variants`). A real person: a stand-in design first, then a pass with their own photo, after they say yes to sending it.
5. It renders every size with the brand check and the claims check (`render`), then shows the contact sheet (`sheet`, or `sheet --variants <idea>`).
6. After you approve, it adds `launch-sheet.json` rows.

The commands (you can run them yourself, each with `--folder <folder>`): `python3 scripts/ads.py doctor | winners | styles | choose | refs | from-url | plan | shotplan | generate | likeness | box | render | brandcheck | sheet | launch | check`.

The tests: `python3 -m pytest -q tests` from `skills/jah-static-ads/` (about two and a half minutes). They use fake replies for every engine and every fallback: no network call, no money, no Codex run. The render tests need Chrome.

Not tested live when this was written: the Gemini, fal.ai and Higgsfield engines with a real key, and `from-url` against a real shop. Codex with reference photos was tested for real. Run `doctor` and one `generate` with your own key before a client job.

## Customize it

Edit your copy of the skill:

- **Brand rules:** `brand.design` in advertiser.json (mode, palette and fonts by job, headline colors and never colors, banned backgrounds). Old folders: `brand/brand.json` or `brand.colors`. Logo: `brand/logo.svg` and `logo-white.svg`.
- **Engines, order, spend cap, redo count:** `creative/settings.json`.
- **Model ids and prices:** the `SETTINGS` block in `scripts/engines.py`. Check the source page first.
- **Styles:** `references/styles.json` maps each style to a layout. Add a layout as a function in `scripts/layouts.py` and its name in `LAYOUTS`.
- **How careful one advertiser is:** that advertiser's `rules.md` (`## AI pictures`: people from their photos, a written OK file, product only from a real photo, children). Never in the skill. The honesty rules cannot be switched off.
- **Fonts:** the editorial and bold-type looks ask for Didot and Impact. A computer without them falls back to Georgia and a bold condensed sans, and the checks still run on what it draws.
- **Safe zones and sizes:** the numbers at the top of `scripts/ads.py`.
- **Rules your client has** ("no prices", "no people"): add them to `rules` in advertiser.json; the skill reads them before writing copy.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Chrome not found` | Install Google Chrome, or set `CHROME_PATH` to its file. |
| `Codex's default model is not allowed` | Set `codex_model` in `creative/settings.json` to a model your plan allows. |
| `several new pictures appeared` | You ran two `generate` commands at once. Run one at a time. |
| Exit code 2 and a price | A paid engine is next. Say yes, then add `--yes`. |
| `spend cap` | You reached the cap. Raise `spend_cap_usd` in `creative/settings.json` on purpose, or use Codex. |
| `REFUSED` | The idea asks for something the skill will not make. The message says what is allowed instead. |
| The picture changed the label or logo | Mark it with `likeness --fail label_text,logo`, then `generate` again. After 2 redos use the real photo. |
| `text too long for its box` / `outside the safe box` | Shorten the headline or logo in `concept.json`, then render again. |
| `learns_from is empty or matches no pick` | Add the ad you learn from to `picked.md` and its id to the idea's `learns_from`. Run `ads.py winners`. |
| `is not in your offer or proof` | Add the number to your offer or proof if it is true, or cut it. |
| `0 concepts to render` | Run `plan`. Check `brief.json` has an idea with `status: approved` and `format: static`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
