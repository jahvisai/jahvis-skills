---
name: jah-ads-brief
description: Write the Meta ad brief after you have picked the competitor ads you want yours to be like, for your own business, a student project or a client. Scores the offer on 4 parts from your own offer and proof files, names the weak part with 3 fixes, then writes 8 to 10 ideas, each learning from one pick, with full copy in your voice. A script checks picks, claims, fake deadlines and banned words. Use for "write the creative brief", "score my offer", "ad ideas" or "/jah-ads-brief". Not for research or for making the pictures.
---

# jah-ads-brief

A weak offer wastes even a great ad, so score the offer before any idea. Then write ideas that learn from the ads
you picked from the research board. Nothing here is posted or sent.

## Settings

- **Ads folder:** the folder with `advertiser.json` (or an old `client.json`). Work from there, or pass `--folder`.
- **Reads:** the facts file (`offer`, `rules`, `goal`, `brand`, `business_type`), the offer and proof sheets in `reference/` or the brand folder, `rules.md`, `picked.md`, `research.md`, `ads-raw.json`, and `kpis.json` if it exists.
- **Scripts:** `scripts/brief.py` (`start`, `render`, `set-status`, `summary`) and `scripts/validate_brief.py` (the checker). Python 3, standard library only.
- **Writes:** `brief.json` first, then `brief.md` made from it by the script. Never write `brief.md` by hand. In a new folder they go in the newest dated batch under `2-creative/`; in an old folder, next to `client.json`.
- **Needs:** at least one pick in `picked.md`. With no pick, stop and send the user to the research skill: "Pick the ads you want yours to be like first."

## Process

1. **Start.** `python3 scripts/brief.py start`. Exit 1 means no picks: tell the user to pick the ads they want theirs to be like first (`jah-ads-research`: `board`, then `pick`), and stop. Otherwise it lists the facts, the picks, the fact sheets to read, the defaults in force and who approves.
2. **Read the facts.** Read the facts file and every sheet `start` lists (`reference/offer.md`, `customer.md`, `voice.md`, a brand folder's `OFFER.md`, `PROOF.md`, `VOICE.md`). The truth for claims is all of them together: the offer and proof in the facts file plus the offer and proof sheets. Find the price, the proof, the guarantee and any true reason to act before you score. A fact in none of them is not on file.
3. **Read the picks.** Open each pick's picture (the path in `picked.md`) and write, for yourself, what makes it work: the shape, where the hook sits, where the person or product sits, how much of the frame is text, the kind of background, and how long the post text is. Read the pick's `why` and `do_not_copy` lines. Never send a competitor's picture to an image tool as a reference.
4. **Score the offer** with `templates/offer-rubric.md`. Four parts, each 1 to 5 with one line of why from the facts: a clear result, proof, low risk, a true reason to act now. Name the weakest part and write 3 ways to fix it. If a fix needs a fact nobody has given, write it in `needs_from_advertiser`. Never raise a score by inventing proof or a deadline. A low reason-to-act score with no true reason is reported as a fact.
5. **Write 8 to 10 ideas** into `brief.json` (shape in `templates/brief-template.json`). Each idea:
   - `format`: `static` or `video`. Mix both. Optional `route_hint` for the static ads skill: `photoshoot`, `native` or `card`.
   - `learns_from`: the pick it learns from, `{"pick": "pick-1"}`. Required, and it must match a pick in `picked.md`. Take the structure, never the words, the picture, the logo or the people.
   - `structure`: the pick's structure in your own words: `shape`, `hook_position`, `subject_position`, `text_share`, `background`. The picture is then built from the advertiser's own colors, words, offer and photos only.
   - `hook`: the first line the buyer sees or hears. Use buyer words from `research.md`.
   - `main_point`: one point. Two points weaken both.
   - `copy`: 3 `primary_texts`, 3 `headlines`, 2 `descriptions`, one `cta` (the button), one `on_image_line`. Write the post text in the advertiser's own voice (first person, "I", for a personal brand) at about the length the picked winners use: long is fine, with the point in the first 125 characters. Headlines: about 27 characters shows in full on a phone feed; over 40 fails by default.
   - `rule` and `rule_source`: one rule the ad must pass. Use the advertiser's own rule from the facts file or `rules.md` when one applies (`advertiser`), else ours (`ours`).
   - `proof_used`: the proof lines the copy relies on, from the facts file or the proof sheet. Empty if none.
   - `status`: `proposed`.
   Write `key` (and the old `client_key`) at the top.
6. **Check.** `python3 scripts/validate_brief.py --folder .` (an old folder: `validate_brief.py brief.json --client client.json`). Add `--require-proposed` for a new brief. Report the exit code and the `Defaults:` line. Fix every ERROR and run it again. NOTE lines are defaults this advertiser can change in `rules.md`: fix them or say why not. Never loosen the check to pass it.
7. **Render.** `python3 scripts/brief.py render`. This writes `brief.md`.
8. **Approve.**
   - **Your own business** (`type: own`): show the ideas in the chat and ask which to keep. Set each with `python3 scripts/brief.py set-status i03 approved` (or `change --note "what to change"`, or `dropped`). `brief.py summary` counts them.
   - **A client:** the approval step is the plan page skill (`jah-meta-plan-page`). Set statuses with `set-status` when the answers come in.
9. **Tell the user:** the offer score, the weak part and the 3 fixes, how many ideas and which pick each learns from, and any WARN and NOTE lines (including rules the script cannot check: read those by eye).

## A true reason to act, by kind of business

The fourth offer part is "a true reason to act now". Choose it from what is true for this kind of business:
proof (a result, a count, a review), curiosity (a question or a surprising fact), a free resource (a guide, a lesson, a look inside),
or a REAL event or date. `brief.py start` names the kinds that usually fit: a local service, a store or product, a restaurant,
a professional service, an online course or coaching, a creator, community or membership, a software tool, an event.
Any other kind is used exactly as the user wrote it. When `offer.deadline` and `offer.reason_to_act` are blank and the sheets name
none, there is none: nothing is invented, the idea leads with proof or the result, and the low score is reported as a fact.

## What the script checks

- Fails: no picks; a picked competitor ad whose words cannot be compared, because `ads-raw.json` is missing, holds 0 ads, does not hold that ad or holds it with no words, or the pick has no `ad_id` and is not marked `advertiser: ours` (`--skip-copy-check` turns this into a warning when the file is gone for good and you compared the words yourself); an idea whose `learns_from` is empty or matches no pick (the old `{"competitor", "ad_archive_id"}` shape passes when that ad is picked); a missing `structure`; 8 to 10 ideas, unique ids, valid status, format and `route_hint`; the offer score shape; copy counts; a headline over the max (40 by default); repeated headlines or near-identical hooks; copying 6 words in a row or the headline of the picked ad.
- Honesty, never switched off: every number in a claim (`$`, `%`, years, reviews, stars, members, customers) must be in the claim pool (the facts file's offer and proof plus the offer and proof sheets). A "best" or "top-rated" claim needs `proof_used`. A "guarantee" needs one on file. Every deadline or limit phrase ("limited time", "only 20 seats") is checked. With no deadline on file, one passes only when the whole phrase is written in `offer.reason_to_act` (a true limit). Words tied to the day the ad is seen ("today", "tomorrow", "3 days left", "ends in 2 days", "ends Friday") fail in every case: an ad runs for many days, so name the date. A date in the same sentence as a deadline word ("ends", "closes", "until", "by", "before") must be the deadline date on file; a date with no deadline word near it (a proof line's date) must be in the facts. A deadline already past fails. A deadline written as words (not a date) is noted as not checkable by date. Words the advertiser banned ("Never say ...", "Do not use ...", "Avoid ...") fail.
- Notes, from the defaults with this advertiser's `rules.md` on top: a headline over 27 characters, post text over 125 characters (fine, but make the point first), post text much shorter than the picked winners, more than 12 words on the image, hype words, dashes, a price when `rules.md` says no price in ideas.

The script cannot judge whether copy is true or good. You read every line against the facts before you report.

## Rules for you

- No fake proof, no fake deadline, no made-up number, no made-up review or quote, no AI-made before and after. These hold for every advertiser.
- Never name a competitor's product, claim or price as ours. Never reuse a competitor's picture, logo, people or words.
- If a script exits 1, report the error text. Do not edit the script or the data to make it pass.
- Plain words. Explain each term once. Follow the advertiser's own voice and `rules.md`; with no rule there, use the defaults.
- If you have no shell, print `No tools available: nothing written.` and stop.
