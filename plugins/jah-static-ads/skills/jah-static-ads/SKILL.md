---
name: jah-static-ads
description: Make static Meta ad images for a client from the ideas approved in brief.json. The skill first CHOOSES the style (python3 scripts/ads.py choose): best style, runner-up, the reason, what is missing, the picture price and every style ruled out (no real review, no written OK, health or legal ads, no product photo). Then it starts from the client's own reference photos, makes new scenes with them as references (Codex image tool first, then Gemini, fal.ai or Higgsfield, with a price shown, a yes first and a spend cap), and compares every picture with the real photo. Every word is drawn by code, so there are no typos. Renders 1x1, 4x5 and 9x16 in 13 styles, keeps text out of Meta's safe zones, builds a contact sheet and writes launch-sheet.json rows. It refuses fake customers, fake results, a changed product and a face without written permission. Use for "make static ads", "ad images", "which ad style", "new ad creative" or "ads for [client]". Not for video ads. It never touches Meta.
---

# jah-static-ads

Static ads made at home. Your real photos are the **reference**: the AI makes new scenes around your real product, place or team. The words are drawn by code, so a headline change is a re-render and an image model never draws text.

## What it needs

- A client folder with `client.json` and `brief.json` (the brief lists approved ideas).
- Google Chrome installed. Set `CHROME_PATH` if the script cannot find it.
- At least one picture engine (`python3 scripts/ads.py doctor` shows which are ready):
  1. **Codex** (recommended, no key): the Codex app or CLI signed in to a ChatGPT plan. Free inside your plan.
  2. **Gemini**: `GEMINI_API_KEY` in the client's `.env`. About $0.05 a picture.
  3. **fal.ai**: `FAL_KEY` in `.env`. Nano Banana 2 edit, $0.08 a picture at 1K ($0.12 at 2K, $0.16 at 4K; set `fal_resolution` in settings and the price shown follows it). Backup: Nano Banana Pro edit, $0.15 (`fal_model`).
  4. **Higgsfield**: only if you already pay for it. Install its CLI and list `higgsfield` in `creative/settings.json`.
- Python 3.9 or newer. No packages to install. The script reads `.env` itself: never `source` it, never paste a key into chat.

The script is `scripts/ads.py` in this skill folder. Run it from the client folder, or name the folder after the command: `python3 <skill folder>/scripts/ads.py choose --client <client folder> --idea <id>`.

New client with no files yet? Copy the shape of `example/trailmark/client.json` and its `brief.json`, and leave out what the client has not told you.

## Rules (do not skip)

1. **Ideas first.** Only ideas with `status: "approved"` and `format: "static"` in `brief.json` get made. Never invent an idea the person did not approve. Before you make one, check it has a reason to act that is true right now (`references/ideas.md`): a date, an event, a place or a real limit. If it has none, tell the person and let them decide.
2. **References first.** The product only ever appears from a real photo of it, attached as a reference. With no photos at all you may still make people, places and scenes from text, but never the product.
3. **Compare every picture with the real thing.** Open the side-by-side picture the script makes. Check scene, shape, label text, logo, colours, hands, face and claims. Redo up to 2 times. After that use the real photo. A person confirms before the picture is used.
4. **The refusals (the script enforces them):**
   - No fake customers, patients, reviewers, staff or owners. An AI person can be a made-up hiker, never "our customer".
   - No generated results, and no before and after made with AI. Only two real client photos, the client's written OK and a check of Meta's live Health and Wellness policy.
   - No product doing what it does not do, and no changed shape, label, colour or logo.
   - No real person's face without their written OK saved in `brand/references/consent/`. For a new AI scene of them, the OK must say AI-made pictures are fine.
   - No invented numbers, awards, ratings or quotes. A stat needs a source and a link. A review is copied word for word from `client.json` `offer.proof`.
5. **Keep Meta's AI labels.** Never strip or hide picture metadata. The original AI picture is kept untouched in `creative/<idea>/source/`, the finished ad carries a note, and the launch row says it uses AI. Meta may add "AI info": leave it.
6. **Money first.** A free engine runs without asking. A paid engine shows its price and waits for a yes (`--yes`), and stops at your spend cap. Never add `--yes` before the person says yes.
7. **The words come from the brief.** Do not rewrite the headline unless the person asks.
8. Nothing here sends anything to Meta. Launching goes through the ad-builder skill, which drafts the ads paused.

## Steps

1. **Check the setup.** `python3 scripts/ads.py doctor`. It lists the engines that are ready, the model ids, the sources and what has been spent. No key value is shown.
2. **Get the reference photos.** No photos at all? Go to step 4: `choose` also offers styles that need none. The student drops photos in `brand/references/` (product from 2 angles, place, team, service, logo). Or run `python3 scripts/ads.py from-url <address>`: it reads ONE public page, lists the photos and facts, and saves nothing until the owner says they may use them (then add `--confirm-rights "Their Name"`).
3. **Build the reference pack.** `python3 scripts/ads.py refs` lists the photos in `brand/references/pack.json`. Open every photo yourself. Fill `kind`, `shows` (one plain sentence) and `must_stay_exact` (shape, label text, logo, colour, face). Run `refs` again until it says the pack is complete. If a person is in a photo, add their name and ask for their written OK.
4. **Choose the style.** `python3 scripts/ads.py choose --idea <id>` (add `--json` to read it as data, `--apply` to write the style into `brief.json`). It reads `client.json`, `brief.json` and `brand/references` and answers: best style, runner-up, a one-sentence reason each, what is missing, the picture engine and price, and the styles ruled out with the reason. It never guesses: a fact it lacks (business type, how much buyers know, the audience) comes back as a question. Ask the person those questions, then open ONLY that style's section: `python3 scripts/ads.py styles --id <style>`. Add `static_design` to the idea (see `references/brief-shape.md`): `style`, `shot` and the copy fields. The person can overrule the choice, but a ruled-out style stays refused.
5. **Plan.** `python3 scripts/ads.py plan`, then `python3 scripts/ads.py shotplan`. It shows every picture to make, which engine goes first, the price, and anything that will be refused. Read it to the person. Fix refusals before spending anything.
6. **Generate.** `python3 scripts/ads.py generate --idea <id>`. It makes a tall 9:16 picture and a 4:5 picture (each picture is planned with empty space for the words: bottle right third in 4:5, low with clear sky in 9:16; the 1:1 is cut from the 4:5; change it per idea with `shot.compose`). On failure, rate limit or refusal it moves to the next engine. A paid engine waits: the script exits with code 2 and shows the price. Run it again with `--yes` after the person says yes. If it stops with "Codex's default model is not allowed", set `"codex_model"` in `creative/settings.json`.
7. **Compare.** Open `creative/<idea>/compare-N.png`: real photos on the left, new pictures on the right. Look hard. Then record it: `python3 scripts/ads.py likeness --idea <id> --attempt N --pass --na hands,face` or `--fail scene,label_text --note "what is wrong"`. A fail adds that to the next prompt, and you run `generate` again. Show the person the compare picture. Only after they say yes: `likeness --idea <id> --attempt N --confirm "Their Name"`.
8. **Draw the product box.** For the editorial, bold-type and feature-callout styles (`bold-type`, `feature-callout`, `product-hero`), open each picture and mark where the product is: `python3 scripts/ads.py box --idea <id> --size 4x5 --box x0,y0,x1,y1` (fractions of the picture, for example `0.60,0.12,0.92,0.87`; add `--size 9x16` too). It saves `box-N-<size>.png` with a pink frame: open it and check the frame holds the whole product, cap to base.
9. **Render.** `plan` (step 5) must have run first: it writes the `concept.json` files. `python3 scripts/ads.py render` (add `--check-only` to run every check without saving pictures, `--jobs 4` for how many run at once). Each ad is drawn at 1x1 (1440x1440), 4x5 (1440x1800) and 9x16 (1440x2560). It fails when: text is too long for its box or outside the safe box; any word, logo or button touches the product box; two text blocks overlap; the frame cuts off the product (unless `shot.closeup` is set for a planned close-up); or any text is hard to read. The readability check measures the real pixels behind each block: 4.5 to 1 for small text, 3 to 1 for large text. It darkens the picture a little first (two steps) and only fails if that is not enough. It also refuses an AI picture that was not confirmed. The text-led layouts (checklist, stat, review, compare, problemfix, thread, native, and offer without a photo) are full designs: big type, brand colour blocks, and the real photo used as a region when there is one.
10. **Look at it.** `python3 scripts/ads.py sheet --zones` makes `creative/contact-sheet.png` with the 9x16 safe box drawn. It shows every approved static idea, so render them all in all three sizes first. Open it and read every ad: spelling, prices, a word alone on a line, a logo that cannot be read, words covering the product, its label or a face. The box check covers AI product pictures only, so on your own photos your eyes are the check: move the photo with `photo_focus`, or pick `product-hero`, which leaves space for the words. Fix `concept.json` and render again. Expect two or three rounds.
11. **Launch sheet.** `python3 scripts/ads.py launch --campaign <name>` adds one row per ad (`approved: false`, with an `ai` block). `python3 scripts/ads.py check` checks sizes, headline length (27 characters, Facebook feed), UTM tags and AI confirmations.
12. **Report.** Tell the person which ads were made, where the contact sheet is, which pictures are AI, what was spent, and what is left to approve.

## Settings (`creative/settings.json`, all optional)

```json
{"engines": ["codex", "gemini", "fal"], "spend_cap_usd": 5, "credit_cap": 20, "redos": 2,
 "codex_model": "", "codex_effort": "low", "gemini_model": "", "fal_model": "", "higgsfield_model": ""}
```

The model ids and prices live in one block, `SETTINGS` at the top of `scripts/engines.py`, each with the official page it came from. Models change: open the page, check the id and the price, and edit that one block.

## Layouts

Each layout puts the photo on the canvas and the words in the safe box. In 9:16 the top 14% and bottom 35% show photo only. `references/layouts.md` lists every field.

`photo`, `split`, `offer`, `review`, `checklist`, `compare`, plus `stat`, `thread`, `problemfix`, `native`, `founder`, `beforeafter`. With a generated scene, `photo`, `offer` and `founder` put the words at the top (the scene is composed with the product low in the frame); the others put them at the bottom.

## Tests

From the skill folder: `python3 -m unittest discover -s tests`. The engine, fallback, refusal and URL tests use fake replies and make no network call. The render tests use Chrome (about two minutes). Without Chrome they are skipped, and a skipped test is not a pass.

## Sizes and safe zones

- 4x5: 1440x1800 (Meta's recommended size, minimum 600x750). 9x16: 1440x2560. 1x1: 1440x1440 (Meta publishes no exact 1x1 size, so it keeps the same width).
- On 9x16 keep text and logos out of the top 14%, the bottom 35% and 6% on each side. The script does this for you. On 4x5 and 1x1 it keeps 6% all round.
- Meta's guide changes. Before the first launch, open the ads preview in Ads Manager with the safe zone guide turned on and check one 9x16 ad.

## Customize it

- **Brand:** `brand/brand.json` holds colors (`primary`, `accent`, `ink`, `bg`) and a font name. Put font files in `brand/fonts/`. Put `logo.svg` (or `.png`) and, for dark backgrounds, `logo-white.svg` in `brand/`.
- **Engines, order and caps:** `creative/settings.json`.
- **Model ids and prices:** the `SETTINGS` block at the top of `scripts/engines.py`.
- **Styles and layouts:** `references/styles.json` maps a style to a layout. `scripts/layouts.py` has one function per layout: copy one to make your own look and add its name to `LAYOUTS`.
- **What is refused:** `scripts/rules.py`. Make it stricter, never looser, and keep `references/safety.md` in step.
- **Safe zones and sizes:** the numbers at the top of `scripts/ads.py`.

## Stop and ask when

- `client.json` has rules ("no dollar figures", "no before and after") that an idea breaks.
- The brief has no approved static idea, or an idea has no headline.
- The script says REFUSED. Explain it in plain words and offer the allowed option. Never work around it.
- Three attempts did not match the real photo: use the real photo.
- A check fails and you cannot fix it by changing the copy or layout.
