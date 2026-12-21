# jah-static-ads

Make the static images for your Meta ads from your own photos. Drop photos of your product, place or team in a folder. The skill makes new scenes around your real product with an AI image tool (Codex, Gemini, fal.ai or Higgsfield), checks every picture against the real photo, and draws every word with code so there are no typos. It makes each ad in 3 sizes, checks Meta's safe zones and writes the launch-sheet rows.

![Example session: making static ads for a made-up outdoor bottle brand from one reference photo](assets/demo.svg)

## What it produces

- A reference pack (`brand/references/pack.json`): what each of your photos shows and what must stay exact (shape, label, logo, colour, face).
- New scenes made from those photos, kept untouched in `creative/<idea>/source/`, plus a side-by-side picture (`compare-N.png`) so you can check them against the real thing.
- One folder per idea in `creative/<idea>/` with `1x1.png`, `4x5.png` and `9x16.png`.
- A contact sheet (`creative/contact-sheet.png`) and rows in `launch-sheet.json` (ad name, copy, link, UTM tags, an `ai` block, `approved: false`).
- A style picked for you: `python3 scripts/ads.py choose` names the best style and a runner-up with the reason, what is missing, the picture price, and every style ruled out (no real review, no written OK, health or legal ads, no product photo). It asks for a missing fact and never guesses.
- 13 ad styles, each with its own section (when it wins, layout, copy pattern, shot prompt pattern, backup) and an example: [references/styles.md](skills/jah-static-ads/references/styles.md). The text-led styles (checklist, stat, review, compare, problem and fix, text thread, native caption, offer card) are full designs in your brand colors, not small text on a flat field.

![Contact sheet of the 13 sample ads in three sizes](assets/example-ads.png)

Everything in `examples/` is a SAMPLE for a made-up business (Trailmark). The bottle photo was made with the Codex image tool and used as the reference, so you can see the path without any client data. The review, the rating and the stat are made up and each ad says so. See [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have approved ad ideas in `brief.json` and need the images.
- You have real photos of the product, place or team and want more scenes than the photos give you (in use, on location, in a hand, flat lay).
- You have no photos yet but a web address you own, or only text: it can still make places and scenes, never your product.
- You want 1:1, 4:5 and 9:16 versions of the same ad without opening a design tool.

Skip it for video ads (use the video skill) and for putting ads into Meta (use the ad-builder skill). It never refuses silently: it will not make fake customers, generated results, a before and after, a product that does something it does not, or a real person's face without their written OK. See [references/safety.md](skills/jah-static-ads/references/safety.md) for the rules and the official sources.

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
- A client folder with `client.json` and `brief.json` (the intake and brief skills make them). To try it first, copy `skills/jah-static-ads/example/trailmark/`.
- Reference photos in `brand/references/` (product from two angles, place, team, logo).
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
/jah-static-ads Make the approved static ads for this client folder. My photos are in brand/references/. Show me each new picture next to the real photo before you use it.
```

1. It checks the setup (`doctor`) and builds the reference pack from your photos (`refs`). With a web address instead: `from-url <address>` reads one public page, shows the photos and facts, and saves nothing until you say you may use them.
2. It picks a style per idea and writes a shot plan (`shotplan`) with the price and anything it will refuse.
3. It makes the new scenes (`generate`). If an engine fails, hits a limit or refuses, it tries the next one. A paid engine waits for your yes.
4. It opens `compare-N.png`. You check scene, shape, label text, logo, colours, hands, face and claims. A weak picture is redone, up to 2 times, with what was wrong added to the prompt. You confirm.
5. For the bold-type, feature-callout and product-hero styles you mark where the product is in each picture (`box`, you see a pink frame to check). It renders every size and fails on: text that does not fit, sits in a Meta safe zone, touches the product, or is hard to read (4.5 to 1 for small text, 3 to 1 for large, measured on the real pixels). It then shows the contact sheet.
6. After you approve, it adds `launch-sheet.json` rows.

The commands (you can run them yourself, each with `--client <folder>`): `python3 scripts/ads.py doctor | styles | refs | from-url | plan | shotplan | generate | likeness | box | render | sheet | launch | check`.

The tests: `python3 -m unittest discover -s tests` from `skills/jah-static-ads/` (127 tests, about two minutes). They use fake replies for every engine and every fallback: no network call, no money, no Codex run. The render tests need Chrome.

Not tested live when this was written: the Gemini, fal.ai and Higgsfield engines with a real key, and `from-url` against a real shop. Codex with reference photos was tested for real. Run `doctor` and one `generate` with your own key before a client job.

## Customize it

Edit your copy of the skill:

- **Brand colors, font, logo:** `brand/brand.json`, `brand/logo.svg`, `brand/logo-white.svg` in the client folder.
- **Engines, order, spend cap, redo count:** `creative/settings.json`.
- **Model ids and prices:** the `SETTINGS` block in `scripts/engines.py`. Check the source page first.
- **Styles:** `references/styles.json` maps each style to a layout. Add a layout as a function in `scripts/layouts.py` and its name in `LAYOUTS`.
- **What is refused:** `scripts/rules.py`. Make it stricter, never looser.
- **Fonts:** the editorial and bold-type looks ask for Didot and Impact. A computer without them falls back to Georgia and a bold condensed sans, and the checks still run on what it draws.
- **Safe zones and sizes:** the numbers at the top of `scripts/ads.py`.
- **Rules your client has** ("no prices", "no people"): add them to `rules` in `client.json`; the skill reads them before writing copy.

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
| `0 concepts to render` | Run `plan`. Check `brief.json` has an idea with `status: approved` and `format: static`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
