---
name: jah-video-ads
description: Make a finished Meta video ad from an approved video idea in brief.json. Picks a format (UGC-style presenter, product demo, problem and fix, founder or team talking, how it works, offer, unboxing, before and after, text-led motion) and a length of 6, 15 or 30 seconds. Plans 3 to 5 hooks (picture, spoken line, on-screen line) over one body. Makes anchor stills from the client's reference photos, checks each against the real product with a person, then adds motion in code or an AI clip from an approved still. Adds a voice and captions timed to the words, renders 9:16, 4:5 and 1:1, and checks size, length, captions, first second, loudness, black, frozen and glitch frames, end card, spelling and the AI label. Shows every price first, keeps a spend cap and waits for a yes. Adds paused launch-sheet.json rows. Refuses fake customers, invented results, a real person's face or voice without written permission, and a product doing what it does not do.
---

# jah-video-ads

Turns one approved video idea into finished ads: one body, 3 to 5 hook versions, each in 9:16 (Reels, Stories), 4:5 (feed) and 1:1.

## What it needs

- A client folder with `client.json` and `brief.json` (an idea with `format: video` and `status: "approved"`).
- Reference photos in `brand/photos/`: the product from 2 to 4 angles, the place, the work. Clean and evenly lit. These are REFERENCE images: the models copy the real thing from them. Ask for them first.
- Node 22 or newer (HyperFrames runs with `npx hyperframes`), ffmpeg and ffprobe, Python 3.9 or newer.
- Optional: `FAL_KEY` (AI clips and paid stills), `ELEVENLABS_API_KEY` (default AI voice) or `OPENAI_API_KEY` (second AI voice, shuts down 2027-01-06), in the client's `.env`. A free path needs none: Codex for stills (a ChatGPT plan), motion in code, your own voice.
- Voice note: on ElevenLabs' Free plan, Voice Library voices cannot be used through the API. Use your own voice, one you made yourself, a paid plan, or no AI voice (own recording, `none`, or the `say` placeholder for timing).
- For your own footage: 3 upright phone clips.

Script: `scripts/video_ads.py`. Money and models: `scripts/routes.py` and `settings.json` (one place for model ids and prices). For HyperFrames editing rules use the `hyperframes` skill if it is installed, and `npx hyperframes docs`.

## Never do this (refuse and say why)

1. **A fake customer or testimonial.** An AI person never says "I used it". A testimonial is a real person's real words with a proof file. `validate` fails it.
2. **An invented result, number, price, award or scarcity.** Every number on screen and in the script must be in `client.json` or `brief.json`.
3. **A real person's face or voice without written permission.** An owner may supply their own photo and voice. Staff, customers, public figures: a written permission file, or no video.
4. **A product doing what it does not do.** Each AI product scene names its `claim`, and the claim must be one of the product facts. A person compares every AI still with the real product.
5. **A before and after that is not real.** AI never makes a before or an after. Real pairs from the client only, with permission, and never weight-loss, wrinkle or filler side-by-sides. Read Meta's live Health and Wellness policy first.
6. **A child or minor** in a prompt.
7. **Hiding AI.** AI scenes carry an on-screen label and the file's comment tag says AI-generated. Keep the original files from the AI tool in `clips/original/`: re-encoding can drop provenance data.

## Steps

1. **Pick the idea.** Read `brief.json`, show the approved video ideas, confirm one. Ask for reference photos and any phone clips. Read `references/formats.md` and pick the format and length (6, 15 or 30 seconds). Nothing here sends anything to Meta.
2. **Plan.** `python3 scripts/video_ads.py plan brief.json --idea ID --format product-demo --length 15 --hooks 3`. It writes `video.json` with beats, durations, still prompts and `<<fill: ...>>` markers. Fill every marker in plain words (`references/hooks.md` for the hooks). Placeholders block `validate` on purpose.
3. **Cost, before anything is made.** `python3 scripts/video_ads.py cost video.json`. It lists every paid step, the expected cost and the worst case with redos, and writes `estimate.json`. Show it. Set the cap: `spend cap 5`. Prices live in `settings.json`; `references/tools-and-costs.md` explains each route.
4. **Stills first.** For each still: make it (free: Codex; paid: `still make`), register it, check it, a person approves it. `references/stills-and-likeness.md` has the prompt pattern, the likeness check and the redo limit (3 attempts a still). No still, no clip.
5. **Motion.** Try motion in code first (free): `motion` on each scene (`push_slow`, `pull_back`, `pan_left`, `pan_right`, `parallax`), a product `cutout` made from a clean studio photo with `cutout`, big moving type. Only if a scene needs real movement, make an AI clip from an approved still (`clip make`, draft first). Say yes to the price each time.
6. **Voice.** Your own recording, an AI voice, or none (`references/voice-and-captions.md`). `voice video.json --route ...` measures each line, times the words and writes `voice/<hook>/timing.json`. Captions are always on. The free `say` voice is a placeholder for timing and is labeled as one.
7. **Validate.** `python3 scripts/video_ads.py validate video.json`. Fix every line it prints.
8. **Render and check.** `python3 scripts/video_ads.py render video.json`. It renders every hook in 9:16, 4:5 and 1:1 to `creative/<idea>-<hook>/<size>.mp4`, mixes the sound, and runs the 14 checks (`references/edit-and-checks.md`).
9. **Look at it.** `python3 scripts/video_ads.py sheet creative/<folder>/9x16.mp4`, then open the sheet picture and read every frame: words, spelling, faces, the product against the reference, caption on the picture, glitches. Open 4:5 and 1:1 too. Fix weak frames in `video.json` and render again. A check pass is not a judgement.
10. **Launch rows.** `python3 scripts/video_ads.py launch video.json --client .`. One row per hook, `approved: false`, with a hook-test note. The ad-builder skill drafts them PAUSED; the hooks go in one ad set as one test (`references/hooks.md`). It refuses a video whose checks failed.
11. **Report:** files, checks passed, checks skipped, which scenes are AI, the voice kind, what was spent.

## Fallback rules

A paid route that fails records nothing and prints the next route and its price. Never switch on your own: the person says yes again. Order: still (paid) to the backup still to the free Codex route; clip to the backup clip; voice to a second voice to the free placeholder (timing only). A route with a `shutdown` date in `settings.json` is refused on that date and warned about 60 days before. If two stills in a row drift from the reference, stop and ask for better reference photos instead of rolling again.

## Tests

From the skill folder: `python3 -m unittest discover -s tests`. Every paid route is tested against a fake local server, so no money is spent. The real render test runs only with `RUN_RENDER=1`; a skipped test is not a pass.

## Customize it

- **Models and prices:** `settings.json`. Change an id or a price there, set `checked` to the date you read the provider's page.
- **Look and motion:** brand colors and font in `video.json`; layout and motion in `build_one` in `scripts/video_ads.py`.
- **Formats and hook patterns:** `references/formats.json` and `references/hooks.json`.
- **Music:** `"music": "audio/bed.m4a"` in `video.json`, only a file the client may use in ads; `music_db` sets how far under the voice.
- **Check limits:** the numbers at the top of `scripts/video_ads.py`.
- **Spend cap and redo limits:** `spend_cap_default` and `redo_limit` in `settings.json`.

## Stop and ask when

- The client has no reference photos of the product and the idea needs to show it.
- A claim on screen is not in the brief.
- A person on screen has no written permission.
- A check fails and editing `video.json` does not fix it.
- The estimate is over the cap.
