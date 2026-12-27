---
name: jah-video-ads
description: Make a finished Meta video ad for your own business, a student's or a client's, from an approved idea and the video winners you picked. It picks the ad type from those winners, names the tool and the price, plans 6, 15 or 30 seconds with 2 to 5 hooks, makes stills from your photos, adds motion, voice and captions, renders 9:16, 4:5 and 1:1 and runs 14 checks. It can also turn a finished video you already have into an ad. Use it for a video, UGC, Reel or Story ad, or to ask which video ad or AI video tool fits. Not for static image ads.
---

# jah-video-ads

Turns one approved video idea into finished ads: one body, 2 to 5 hook versions, each in 9:16 (Reels, Stories), 4:5 (feed) and 1:1. It works the same for your own business, a student's or a client's: the facts and the choices live in the advertiser's own folder, the method lives here.

## What it needs

- The ads folder with `advertiser.json` (or an old `client.json`), `brief.json` (an idea with `format: video`, `status: "approved"` and a `learns_from` that names a picked winner) and `picked.md` from the research skill (`jah-ads-research`). Pass the folder with `--folder` (or the old `--client`).
- Reference photos: `2-creative/_photos/` in a staged ads folder, or `brand/references/` in an older flat folder (the old `brand/photos/` is still read). The product from 2 to 4 angles, the place, the work, and the people listed in `advertiser.json` who may appear. Clean and evenly lit. The models copy the real thing from them.
- The advertiser's own rules in `rules.md` next to `advertiser.json`, if any. They beat the skill defaults, and the scripts print which set they used.
- Node 22 or newer (HyperFrames runs with `npx hyperframes`), ffmpeg and ffprobe, Python 3.9 or newer.
- Optional: `FAL_KEY` (AI clips and paid stills), `ELEVENLABS_API_KEY` (default AI voice) or `OPENAI_API_KEY` (second AI voice, shuts down 2027-01-06), in a `.env` in the work folder. A free path needs none: Codex for stills (a ChatGPT plan), motion in code, your own voice.
- Voice note: on ElevenLabs' Free plan, Voice Library voices cannot be used through the API. Use your own voice, one you made yourself, a paid plan, or no AI voice.

Script: `scripts/video_ads.py`. Money and models: `scripts/routes.py` and `settings.json`. Who may appear, children and the picked winner: `scripts/policy.py`. Facts and folders: `scripts/advertiser.py` (a shared copy, do not edit). For HyperFrames editing rules use the `hyperframes` skill if it is installed, and `npx hyperframes docs`.

## The advertiser's choices (read them, never assume them)

- **People.** A real person may be on camera or used as a likeness reference when listed in `advertiser.json` under `people` with `may_appear: true`. No permission file for the owner's own face or for anyone listed, unless the advertiser's `rules.md` says "Written OK on file before any real person is shown: yes". On your own business with nobody listed, the script prints the one line that lists you. An AI photoshoot or AI video of a listed person is made from their own reference photos or `identity_asset`, in two steps (`references/stills-and-likeness.md`), approved by that person, and labeled AI.
- **Children.** Off by default. A kids brand switches them on with "- Children: yes" under "## AI pictures" in `rules.md`. The refusal names that line.
- **Defaults.** Headline length and hype words come from the advertiser's defaults (`rules.md` beats `ad_defaults.json`); `validate` and `plan` print which set won.

## Never do this, for any advertiser (refuse and say why)

These are about truth and Meta's policy. No `rules.md` line switches them off.

1. **A made-up customer, testimonial or review.** An AI person never says "I used it". A testimonial is a real person's real words with a proof file and their yes to an ad (a yes to a post is not a yes to an ad).
2. **An invented person posed as the real founder, staff, a customer or a reviewer.** Strangers and public figures are never shown as real people. `validate` refuses it.
3. **An invented result, number, price, award or deadline.** Every number on screen and in the script must be in `advertiser.json` (or an old `client.json`) or `brief.json`.
4. **A product doing what it does not do.** Each AI product scene names its `claim`, one of the product facts. A person compares every AI still with the real product.
5. **An AI-made before and after.** Real pairs only, with permission, and never weight-loss, wrinkle, filler or body side-by-sides.
6. **A competitor's picture or video sent to a model.** Describe the winner's structure in words and use your own photos. A reference from the research folder is refused.
7. **Hiding AI.** AI scenes carry an on-screen label with the word AI and the file's comment tag says AI-generated. Keep the AI tool's original files in `clips/original/`.

## Steps

1. **Pick the idea.** Read `brief.json`, show the approved video ideas, confirm one. Nothing here sends anything to Meta.
2. **Check the winner it learns from.** The idea's `learns_from` must name a picked VIDEO ad in `picked.md`. None, or no match: stop and pick winners with the research skill first. There is no way around this. Read the pick's `look` and `why`: they steer everything after.
3. **Choose the ad type.** Ask what the person has: product photos, phone clips of the work, someone listed in `people` who will talk on camera, a customer who said yes to an ad, a real before and after pair, a screen recording, or a finished video. Then run:

   `python3 scripts/video_ads.py choose --idea ID --folder . --have talking-clip --no before-after-pair`

   Items for `--have` and `--no`: `product-photos`, `work-clips`, `talking-clip`, `before-after-pair`, `customer-proof`, `customer-permission`, `screen-recording`, `finished-video`. Add `--business` if the files do not say the kind of business (one kind is "creator, community or membership": founder talking to camera, a screen recording of the real thing, a member's story in their real words).

   It prints the pick it learned from, the best type, a runner-up, the tool, the price, why, and what it ruled out. The pick's look comes first, the material on file second, the points in `references/ad-types.json` only break a tie. If it asks a question, ask the person and run it again. Show the pick and the runner-up and let the person choose (anything not ruled out for honesty or policy).
4. **A finished video they already have:** follow `references/recipes/finished-video.md` (`finished start`, `finished approve`, `finished verify`). No generation, no spend. Use the export with no music. Then skip to step 13.
5. **Open that type's recipe only:** `references/recipes/<type>.md`. `references/scripts.md` is for the words, `references/prompts.md` for the prompts.
6. **Plan.** `python3 scripts/video_ads.py plan brief.json --idea ID --format <format> --length 15 --hooks 3 --folder .`. It writes `video.json` (in a staged folder: `2-creative/<batch>/video/video.json`) with beats, still prompts, the pick it learns from and `<<fill: ...>>` markers, and prints the advertiser's rules and the defaults used. Fill every marker in plain words (`references/hooks.md`). Placeholders block `validate` on purpose.
7. **Cost, before anything is made.** `python3 scripts/video_ads.py cost video.json`. Show the expected cost and the worst case. Set the cap: `spend cap 5`.
8. **Stills first.** For each still: make it (free: Codex; paid: `still make`), register it, check it, a person approves it (`references/stills-and-likeness.md`). A real person: `--person-ref --person "Name"`, two tries, only that person approves, `--send-photo-ok` after you asked them once. No still, no clip.
9. **Motion.** Motion in code first (free). An AI clip only where the recipe needs real movement (`clip make`), the person says yes to each price, then watches and approves it (`clip approve`).
10. **Voice.** Your own recording, an AI voice, or none (`references/voice-and-captions.md`). Captions are always on. A talking presenter comes after the voice: `presenter video.json --still ID --hook h1`.
11. **Validate.** `python3 scripts/video_ads.py validate video.json`. Fix every line. Read the LOOK AT THIS notes.
12. **Render, then look.** `render video.json` renders every hook in 3 sizes and runs the 14 checks (`references/edit-and-checks.md`). Then `sheet creative/<folder>/9x16.mp4` and read every frame. A check pass is not a judgement.
13. **Launch rows.** `python3 scripts/video_ads.py launch video.json --folder .`. One row per hook, `approved: false`. The ad-builder skill drafts them PAUSED.
14. **Report:** files, checks passed and skipped, which scenes are AI, the voice kind, the pick it learned from, what was spent.

## Fallback rules

A paid route that fails records nothing and prints the next route and its price. Never switch on your own: the person says yes again. A route with a `shutdown` date in `settings.json` is refused on that date and warned about 60 days before. If two stills in a row drift from the reference, stop and ask for better reference photos.

## Tests

From the skill folder: `python3 -m pytest -q -p no:cacheprovider tests`. Every paid route is tested against a fake local server, so no money is spent. The real render test runs only with `RUN_RENDER=1`; a skipped test is not a pass.

## Customize it

- **Models and prices:** `settings.json`. Change an id or a price, set `checked` to the date you read the provider's page.
- **Who may appear, children, written OKs, defaults:** the advertiser's own `advertiser.json` `people` and `rules.md`, never this skill.
- **Tie-breaker points and look words:** `references/ad-types.json`.
- **Formats and hook patterns:** `references/formats.json` and `references/hooks.json`.
- **Music:** `"music": "audio/bed.m4a"` in `video.json`, only a file you may use in ads.
- **Check limits:** the numbers at the top of `scripts/video_ads.py`. **Spend cap and redo limits:** `settings.json`.

## Stop and ask when

- `choose` has a question, or the idea has no picked video winner.
- The idea needs the product shown and there are no reference photos.
- A claim on screen is not in the facts files.
- A person on screen is not listed in `people` (or the advertiser's rules ask for a written OK that is missing).
- A check fails and editing `video.json` does not fix it.
- The estimate is over the cap.
