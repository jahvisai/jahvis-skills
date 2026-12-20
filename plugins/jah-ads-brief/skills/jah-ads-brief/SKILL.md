---
name: jah-ads-brief
description: Fix the offer first, then write the creative brief for Meta ads. Scores the client's offer on 4 parts (a clear result, proof, low risk, a true reason to act now), shows the weak part with 3 fixes, then writes 8 to 10 ad ideas from research.md into brief.md and brief.json, each with a format, hook, main point, full copy, the competitor ad it learns from and the rule it must pass. A script checks the shape, duplicates, missing proof, fake deadlines, banned words and headline length. Use when the user says "write the creative brief", "score the offer", "ad ideas" or "/jah-ads-brief".
---

# jah-ads-brief

A weak offer wastes even a great ad, so score the offer before any idea. Then write ideas that learn from ads
that already ran for months. The client votes on the ideas later. Nothing here is posted or sent.

## Settings

- **Client folder:** the folder with `client.json`. Work from there.
- **Reads:** `client.json` (`offer`, `rules`, `goal`, `brand`), `research.md`, `research/ads-raw.json`, and `kpis.json` if it exists.
- **Scripts:** `scripts/validate_brief.py` (the checker) and `scripts/brief.py` (render `brief.md`, set an idea's status, summary). Python 3, standard library only.
- **Writes:** `brief.json` first, then `brief.md` made from it by the script. Never write `brief.md` by hand.
- **Needs:** `research.md` and `research/ads-raw.json`. If they are missing, say so and stop: the ideas must learn from real ads.

## Process

1. **Read.** Read `client.json`, `research.md` and `research/ads-raw.json`. Note exactly what the client has on file: the offer, price, deadline, guarantee, proof and rules. This is the only truth for claims.
2. **Score the offer** with `templates/offer-rubric.md`. Four parts, each 1 to 5 with one line of why from the facts on file: a clear result, proof, low risk, a true reason to act now. Name the weakest part. Write 3 ways to fix it. If a fix needs a fact the client has not given, write it in `needs_from_client`. Never raise a score by inventing proof or a deadline.
3. **Write 8 to 10 ideas** into `brief.json` (shape in `templates/brief-template.json`). Each idea:
   - `format`: `static` or `video`. Mix both.
   - `hook`: the first line the buyer sees or hears. Use buyer words from `research.md`.
   - `main_point`: one point. Two points weaken both.
   - `learns_from`: the competitor and its `ad_archive_id` from `research.md`. Take the structure (hook type, offer shape, proof placement), never the words.
   - `copy`: 3 `primary_texts`, 3 `headlines` (27 characters or fewer, so Facebook's feed does not cut them), 2 `descriptions`, one `cta` (the button), one `on_image_line` (12 words or fewer).
   - `rule` and `rule_source`: one rule the ad must pass before it runs. Use a client rule from `client.json` when one applies (`client`), else ours (`ours`).
   - `proof_used`: the proof lines from `client.json` the copy relies on. Empty if none.
   - `status`: `proposed`. Allowed values: `proposed`, `approved`, `change`, `dropped`.
   Plain words a 12-year-old reads easily. Short sentences. No hype words.
4. **Check.** `python3 scripts/validate_brief.py brief.json --client client.json --require-proposed`. Report its exit code. Fix every ERROR in `brief.json` and run it again. Never loosen the check to pass it.
5. **Render.** `python3 scripts/brief.py render`. This writes `brief.md`.
6. **Tell the user:** the offer score, the weak part and the 3 fixes, how many ideas, and any WARN lines (including client rules the script cannot check: read those by eye).

## What the script checks

- 8 to 10 ideas, unique ids, valid status and format.
- Offer score: four parts, whole numbers 1 to 5, the weakest part is the lowest, exactly 3 fixes.
- Copy counts per idea, headline length, a short on-image line.
- No repeated headline or near-identical hook across ideas.
- Proof: every number in a claim (`$`, `%`, years, reviews, stars, patients) must be in `client.json` `offer`. A "best" or "top-rated" claim needs `proof_used`. A "guarantee" needs `offer.guarantee`.
- Deadlines: words like "ends Friday", "limited time" or "only 5 spots" fail when `offer.deadline` is empty.
- Banned words: rules in `client.json` that start with "Never say", "Do not use", "Avoid" or "No" turn into banned phrases. Other rules are listed as warnings for you to read.
- Copying: 6 words in a row taken from the competitor ad it learns from fail.

The script cannot judge whether copy is true or good. You read every line against the facts on file before you report.

## The client's vote

The client votes on the ideas later, on the plan page. When the votes come in, set each idea: `python3 scripts/brief.py set-status i03 approved`, or `change --note "what they want"`, or `dropped`. It updates `brief.json` and `brief.md`. `python3 scripts/brief.py summary` counts them.

## Rules for you

- No fake proof, no fake deadline, no made-up number. If the client has no deadline, the reason to act now stays weak and you say so.
- Never name a competitor's product, claim or price as ours.
- If a script exits 1, report the error text. Do not edit the script or the data to make it pass.
- No long dashes. Explain each term once.
- If you have no shell, print `No tools available: nothing written.` and stop.
