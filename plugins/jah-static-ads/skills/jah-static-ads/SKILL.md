---
name: jah-static-ads
description: Make static Meta ad images for any advertiser (your own business, a student or a client). It starts from the competitor ads you picked, then makes a realistic AI photoshoot (real people from their own reference photos), a native post or screen look, or a text card as the last choice. Words are set by code, brand rules and claims are checked, 1x1, 4x5 and 9x16. Use for "make static ads", "ad images", "which ad style" or "new ad creative". Not for video ads. It never touches Meta.
---

# jah-static-ads

Static ads that learn from ads that already work. Every idea copies the structure of a winner you picked, never its picture. The picture is a realistic AI photoshoot made from your own references, a native look drawn in code (a notes list, a calendar, a message thread, a founder post), or, last, a text card. The words are set in code, so they are always spelled right.

## What it needs

- An ads folder with `advertiser.json` (or an old `client.json`) and `brief.json` with approved ideas. A staged folder (`marketing/ads/1-research`, `2-creative/<batch>`, `3-launches`) and an old flat folder both work.
- `picked.md` from the research skill (`1-research/picked.md`, or `research/picked.md` in a flat folder): the ads you want yours to be like.
- Google Chrome. Set `CHROME_PATH` if the script cannot find it.
- A picture engine (`doctor` shows which are ready): Codex (signed in, free in your plan), Gemini (`GEMINI_API_KEY`), fal.ai (`FAL_KEY`) or Higgsfield. Keys are read from `.env` by name. Never paste a key into chat.
- Python 3.9 or newer. No packages.

Run `python3 <skill folder>/scripts/ads.py <command> --folder <ads folder>` (`--client` still works).

## Rules (the script enforces them)

1. **Winners first.** Every approved static idea names its pick in `learns_from` (the pick id from `picked.md`). No pick, no plan, no render. No competitor? Pick your own past winner or any Ad Library ad into `picked.md`.
2. **A competitor's picture is never sent to an image model.** Write the winner's structure in words (`static_design.spec`) and build a new prompt with your own colors, words, offer and photos. Never carry over their logo, name, faces, exact words, numbers, claims or product shots.
3. **Real people only as themselves.** An AI photoshoot of a real person is allowed when they are listed in `people` in advertiser.json and may appear. Own business with nobody listed: list yourself, `"people": [{"name": "...", "role": "founder", "is_owner": true}]`. Never a stranger shown as a real person, never a public figure, never an invented founder, customer or reviewer. Ask once before a person's photo is sent to an image service; only that person judges their likeness.
4. **Honesty cannot be switched off.** No made-up review or customer quote (review and member-win words are copied from proof word for word). No AI-made before and after. No invented number: every number, price, percent, count or date on the picture must be in your offer or proof. Keep Meta's AI label and the untouched source picture.
5. **How careful one advertiser is lives in that advertiser's `rules.md`, never in the skill.** Under `## AI pictures`: `- People made from their reference photos: yes` (default yes), `- Written OK on file before any real person is shown: no` (default no; yes brings back the consent file in the photos folder's `consent/`, on top of the `people` list and never in place of it: a person with an OK file who is not listed is refused, and the other switches are still checked), `- Product only from a real photo of it: no` (default no), `- Children: no` (default no).
6. **Brand rules hold.** With `brand.design` in advertiser.json the render fails on a light background for a dark brand (or the reverse), a banned background, or a headline color the rules forbid. There is no flag to skip it.
7. **Money first.** A paid engine shows its price and waits for a yes (`--yes`). Never add `--yes` before the person says yes. The price is held in `spend.json` before the request goes out. If the reply is lost, it stays held as uncertain, counts toward the cap and the run stops: check the provider before retrying.
8. Nothing here sends anything to Meta. Launching goes through the ad-builder skill, paused.

## Steps

1. **Setup.** `ads.py doctor`: folder layout, facts file, logo files (`brand.logo`, `brand.logo_light`), picks, engines, spend so far. Headline limits come from the defaults (`rules.md` can change them).
2. **Winners.** `ads.py winners` lists the picks with picture, days running, why and look. None? Stop: "No picked ads yet. Run the research skill, build the board and pick the ads you want yours to be like. Then come back."
3. **References.** Ask once what real material exists: photos of the people to show, the product or place, screenshots of the real thing, results, member or customer wins, reviews. Drop them in the photos folder (`2-creative/_photos/` or `brand/references/`) and run `ads.py refs`: fill `kind` (product, place, team, service, logo, person, screenshot, result, social_post, community, other), `shows` and `must_stay_exact`. Nothing real on file never stops the run: the picture is generated.
4. **Choose the route.** `ads.py choose --idea <id>` (`--json`, `--apply`). A style or route the idea already names wins. Then what the picked ad's picture is (a screenshot, words only, an offer stack, a person), then loose words in its look, then the reference pack. The points table only breaks a tie. It names the route (photoshoot, native or card), the style, one reason tied to the pick, what is missing, the engine and the price. Open only that style: `ads.py styles --id <style>`. Read `references/routes.md`.
5. **Plan.** `ads.py plan`, then `ads.py shotplan`. The batch says `"test": "hook"` (same picture, new words) or `"angle"` (a new idea). Each concept records `learns_from`, the pick's look and the route. Read refusals to the person before spending.
6. **Generate, master then variants.** `ads.py generate --idea <id> --master` makes ONE picture. Check every word in it letter by letter. After its yes, `--variants` makes the other shapes from it. A real person goes in two steps: a described stand-in first, then `--person-pass --photo-ok "Their Name"` (the picked design, then their own photo, two tries at most). To judge the stand-in as a finished ad first, `ads.py render --idea <id> --preview` draws it in the layout with the words, stamped PREVIEW and saved as `<size>.preview.png`, which is never launched. A hook test is `--edit` (one reference, `edit.keep`, version 1 untouched).
7. **Compare.** Open `compare-N.png`. Record `ads.py likeness --idea <id> --attempt N --pass` or `--fail words,face --note "..."`. After two word failures the picture is made with no words and code sets them. A picture of a person also needs their place marked, so the words go beside them: `ads.py box --idea <id> --size <size> --auto`, then open the box picture (the frames must cover head, hands and body). `--pass` is refused without it. Only the person confirms: `--confirm "Their Name"`.
8. **Render, with the brand check and the claims check.** `ads.py render` (or `--check-only`; `ads.py brandcheck` runs the same checks). 1x1, 4x5 and 9x16, text in the safe box, and under it on 9:16 a band (your photo faded in, or the brand background with a soft glow) so no tall ad has an empty third. Over a person the words sit in the empty space the shot left, on a soft dark panel, and the person stays bright. It fails on text that does not fit, words on a marked person or product, a clash, hard-to-read text, a broken brand rule or a number not in your offer or proof, and prints the `design.never` list to check by eye. A size that fails is kept only as `<size>.failed.png`, to look at. Never launch it. An ad stopped before drawing has its older pictures set aside the same way. `--check-only` and `brandcheck` only read: they never save, move or remove a picture.
9. **Sheet.** `ads.py sheet --zones` for every ad, `ads.py sheet --variants <idea>` for one idea's variants side by side. Open it and read every ad.
10. **Launch sheet.** `ads.py launch --campaign <name>`, then `ads.py check`.
11. **Report.** Which ads were made, the pick each learns from, which pictures are AI, what was spent, what is left to approve.

## Folder made before picks existed

`plan` stops when an approved idea has no pick, and names every one. There is no flag to skip it. To fix the folder:

1. Run the research skill and build the board.
2. Pick the ads you want yours to be like (they go in `picked.md`).
3. Add `"learns_from": {"pick": "pick-N"}` to each idea in `brief.json`.

`ads.py winners` shows the pick ids. Then run `ads.py plan` again.

## Customize it

- **Brand:** `brand.design` in advertiser.json (mode, palette by job, fonts by job, headline colors and never colors, banned backgrounds, never list). Old folders: `brand.colors`, `brand.fonts` or `brand/brand.json`. Every font file in the brand fonts folder is loaded.
- **Engines and caps:** `settings.json` in the creative folder. Model ids and prices: `SETTINGS` in `scripts/engines.py`.
- **Styles:** `references/styles.json` and `styles.md`; routes and native looks: `references/routes.md`; fields: `references/brief-shape.md`.

## Tests

From the skill folder: `python3 -m pytest -q tests`. No network, no engine, no key. Render tests use Chrome; without it they are skipped, and a skipped test is not a pass.

## Stop and ask when

- An idea has no pick, or the pick is not in `picked.md`.
- The script says REFUSED: explain it in plain words and offer the allowed option. Never work around it.
- The person's likeness failed two tries: use their real photo.
- A brand or claims check fails and changing copy or layout does not fix it.
