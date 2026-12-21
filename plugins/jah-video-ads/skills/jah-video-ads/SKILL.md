---
name: jah-video-ads
description: Make a finished Meta video ad from an approved idea in brief.json. First it picks the ad type that fits the offer, product, business and audience (talking presenter, product in hand, product demo, product film, problem then fix, founder or team, service walkthrough, real customer, before and after, app demo, how it works, motion graphics), with the tool, the price and the reason. Then it plans 6, 15 or 30 seconds with 2 to 5 hooks, writes the script, makes stills from the client's photos, adds AI clips or motion in code, a voice and captions, renders 9:16, 4:5 and 1:1 and runs 14 checks. Use it whenever someone wants a video ad, a UGC ad, a Reel or Story ad, asks which kind of video ad to make, or which AI video tool to use for one. Shows every price and waits for a yes. Refuses fake customers, invented results and a real person's face or voice without written permission.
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
7. **Hiding AI.** AI scenes carry an on-screen label with the word AI in it and the file's comment tag says AI-generated. Keep the original files from the AI tool in `clips/original/`: re-encoding can drop provenance data.

## Steps

1. **Pick the idea.** Read `brief.json`, show the approved video ideas, confirm one. Nothing here sends anything to Meta.
2. **Choose the ad type.** No one kind of video fits every offer, so let the script pick. First ask what the person has: product photos, phone clips of the work, someone who will talk on camera, a customer who said yes in writing, a real before and after pair, a screen recording. Then run:

   `python3 scripts/video_ads.py choose --idea ID --client . --have talking-clip --no before-after-pair`

   The things you can name after `--have` or `--no`: `product-photos`, `work-clips` (phone clips of the job), `talking-clip` (a real person from the business on camera), `before-after-pair`, `customer-proof`, `customer-permission`, `screen-recording`. If the files do not say what kind of business it is, add `--business`.

   It prints the best type, a runner-up, the tool, the price, why, and what it ruled out. If it asks a question, ask the person and run it again. Never guess an answer. Show the pick and the runner-up, say why the runner-up came second, and let the person choose. A person who wants another type gets it, unless it was ruled out for honesty or policy.
3. **Open that type's recipe only:** `references/recipes/<type>.md`. It has the steps, the commands and the backup for that type. `references/scripts.md` is for the words and `references/prompts.md` for the prompts. Skip the other recipes: they are for other ads.
4. **Plan.** `python3 scripts/video_ads.py plan brief.json --idea ID --format <format from the choose step> --length 15 --hooks 3`. It writes `video.json` with beats, durations, still prompts and `<<fill: ...>>` markers. Use 2 or more hooks. Fill every marker in plain words (`references/hooks.md` for the hooks). Placeholders block `validate` on purpose.
5. **Cost, before anything is made.** `python3 scripts/video_ads.py cost video.json`. It lists every paid step, the expected cost and the worst case with redos, and writes `estimate.json`. Show it. Set the cap: `spend cap 5`. Prices live in `settings.json`; `references/tools-and-costs.md` explains each route.
6. **Stills first.** For each still: make it (free: Codex; paid: `still make`), register it, check it, a person approves it. `references/stills-and-likeness.md` has the prompt pattern, the likeness check and the redo limit (3 attempts a still). No still, no clip.
7. **Motion.** Try motion in code first (free): `motion` on each scene (`push_slow`, `pull_back`, `pan_left`, `pan_right`, `parallax`), a product `cutout` made from a clean studio photo with `cutout`, big moving type. If the recipe asks for real movement, make an AI clip from an approved still with the route it names (`clip make`). The person says yes to each price. A person then watches the whole clip and approves it with `clip approve --file clips/x.mp4 --by "Name"`. A clip that nobody approved stops `validate`.
8. **Voice.** Your own recording, an AI voice, or none (`references/voice-and-captions.md`). `voice video.json --route ...` measures each line, times the words and writes `voice/<hook>/timing.json`. Captions are always on. The free `say` voice is a placeholder for timing and is labeled as one. Set `caption_from: "spoken"` on a scene to show every spoken word in short groups. **A talking presenter comes after the voice:** `presenter video.json --still ID --hook h1` makes the mouth move from the finished voice. Change the voice and the clip must be made again.
9. **Validate.** `python3 scripts/video_ads.py validate video.json`. Fix every line it prints. It also prints LOOK AT THIS when the script sounds like a list of parts: rewrite it with `references/scripts.md`.
10. **Render and check.** `python3 scripts/video_ads.py render video.json`. It renders every hook in 9:16, 4:5 and 1:1 to `creative/<idea>-<hook>/<size>.mp4`, mixes the sound, and runs the 14 checks (`references/edit-and-checks.md`).
11. **Look at it.** `python3 scripts/video_ads.py sheet creative/<folder>/9x16.mp4`, then open the sheet picture and read every frame: words, spelling, faces, the product against the reference, caption on the picture, glitches. Open 4:5 and 1:1 too. Fix weak frames in `video.json` and render again. A check pass is not a judgement.
12. **Launch rows.** `python3 scripts/video_ads.py launch video.json --client .`. One row per hook, `approved: false`, with a hook-test note. The ad-builder skill drafts them PAUSED; the hooks go in one ad set as one test (`references/hooks.md`). It refuses a video whose checks failed.
13. **Report:** files, checks passed, checks skipped, which scenes are AI, the voice kind, what was spent.

## Fallback rules

A paid route that fails records nothing and prints the next route and its price. Never switch on your own: the person says yes again. Order: still (paid) to the backup still to the free Codex route; clip to the backup clip; presenter to `presenter_backup`; voice to a second voice to the free placeholder (timing only). A route with a `shutdown` date in `settings.json` is refused on that date and warned about 60 days before. If two stills in a row drift from the reference, stop and ask for better reference photos instead of rolling again.

## Tests

From the skill folder: `python3 -m unittest discover -s tests`. Every paid route is tested against a fake local server, so no money is spent. The real render test runs only with `RUN_RENDER=1`; a skipped test is not a pass.

## Customize it

- **Models and prices:** `settings.json`. Change an id or a price there, set `checked` to the date you read the provider's page.
- **Look and motion:** brand colors and font in `video.json`; layout and motion in `build_one` in `scripts/video_ads.py`.
- **Which ad type wins:** the scores in `references/ad-types.json`. Raise a number to make a type win more often for a kind of business.
- **Formats and hook patterns:** `references/formats.json` and `references/hooks.json`.
- **Music:** `"music": "audio/bed.m4a"` in `video.json`, only a file the client may use in ads; `music_db` sets how far under the voice.
- **Check limits:** the numbers at the top of `scripts/video_ads.py`.
- **Spend cap and redo limits:** `spend_cap_default` and `redo_limit` in `settings.json`.

## Stop and ask when

- `choose` has a question. It asks only when the answer could change the pick.
- The client has no reference photos of the product and the idea needs to show it.
- A claim on screen is not in the brief.
- A person on screen has no written permission.
- A check fails and editing `video.json` does not fix it.
- The estimate is over the cap.
