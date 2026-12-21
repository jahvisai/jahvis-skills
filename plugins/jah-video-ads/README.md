# jah-video-ads

Turn an approved video idea into finished Meta video ads, from reference photos to a checked file. It picks the ad type that fits your offer, names the tool and the price, plans 2 to 5 hooks, makes anchor stills from your photos, adds motion in code or with an AI clip, adds a voice and word-timed captions, and renders 9:16, 4:5 and 1:1 with checks. Every paid step shows its price first.

![Example session: making a 15 second video ad](assets/demo.svg)

## What it produces

- `video.json`: the script, shot list, hooks and look in one file.
- `stills/`: anchor stills, each checked against your real product by a person.
- `creative/<idea>-<hook>/9x16.mp4`, `4x5.mp4` and `1x1.mp4`, one folder per hook, with a check result for each.
- `estimate.json` and `spend.json`: what the plan costs and what you spent.
- Paused rows in `launch-sheet.json`, one per hook, with a hook test note. Nothing is sent to Meta.

![Frames from the example video (9:16, made-up kettle brand)](assets/example-video.png)

Small preview videos (music and captions, no voice, made-up product): the product ad [examples/oto-kettle-h1-9x16-preview.mp4](examples/oto-kettle-h1-9x16-preview.mp4) and a people-led presenter ad [examples/oto-presenter-9x16-preview.mp4](examples/oto-presenter-9x16-preview.mp4). Full sample run: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have an approved video idea in `brief.json`.
- You have photos of the real product, place or work. They are references: the AI copies the real thing from them.
- You want a Reel, Story or feed video with captions, a few hook versions to test, and no editing app.
- You do not know which kind of video ad to make, or which AI video tool to use for it.

Skip it for static images (static ads skill) and for putting ads into Meta (ad-builder skill).

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-video-ads/` | You make video ads for more than one client. |
| Project | `<your-client-folder>/.claude/skills/jah-video-ads/` | One client, and you want the skill saved with it. |

## Install

**Option A: copy it in (best if you will customize it)**

```
Install the jah-video-ads skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-video-ads/skills/jah-video-ads) into ~/.claude/skills/
```

**Option B: install as a plugin (best if you want updates and no edits)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-video-ads@jahvis-skills
```

Run it with `/jah-video-ads`. Check it worked: type `/skills` and look for `jah-video-ads`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- [Node.js](https://nodejs.org) 22 or newer (HyperFrames runs with `npx hyperframes`), [FFmpeg](https://ffmpeg.org/download.html) with ffprobe (`brew install ffmpeg` on a Mac), and Python 3.9 or newer.
- A client folder with `client.json` and `brief.json`, and photos in `brand/photos/`.

Pick the tools you already have (all optional, details in `skills/jah-video-ads/references/tools-and-costs.md`):

- **Nothing paid:** use your own photos, text cards and motion in code. Free.
- **ChatGPT plan with Codex:** free stills from your reference photos. If Codex says its default model is not supported on your account, add `-m <a model your account lists>`.
- **A fal.ai balance:** `FAL_KEY` in the client's `.env` for paid stills and AI clips.
- **ElevenLabs key (default AI voice) or OpenAI key (deprecated, ends 2027-01-06):** `ELEVENLABS_API_KEY` or `OPENAI_API_KEY` in `.env`.
- **Higgsfield or HeyGen plan:** make clips in their app, then register them with `clip add`.

To try it with no client, run it on the example folder `skills/jah-video-ads/example/oto-kettle/` (a made-up kettle brand, free to run).

## How to use it

```
/jah-video-ads Make the approved video idea for this client. 15 seconds, 3 hooks. Tell me which type of video ad fits best and why, with the price. I have product photos. Nobody here wants to be on camera. Show me the cost before anything is bought.
```

1. It picks the best of 12 ad types for your offer, with a runner-up, the tool, the price and what it ruled out. You choose.
2. It plans the beats and hooks into `video.json` and shows you the cost.
3. It makes the stills, you compare each one with the real product, and you approve or reject it. Each still has 3 tries.
4. It adds motion or an AI clip, a voice (your own, AI or none) and captions.
5. It validates, renders every hook in 3 sizes and runs 14 checks.
6. It shows you frames. You read them, ask for fixes and approve.
7. It writes paused launch rows.

Commands you can run yourself: `python3 scripts/video_ads.py choose | plan | cost | spend | still | clip | presenter | voice | cutout | validate | render | sheet | launch`. Add `--help` to any.

It refuses a fake customer or testimonial, an invented result or number, a real person's face or voice without written permission, a before and after made by AI, and a product doing what it does not do. AI scenes carry an on-screen label and a file tag.

## Customize it

- **Models and prices:** `skills/jah-video-ads/settings.json`. Change an id or price, then set its `checked` date.
- **Look and motion:** brand colors, font and logo in `video.json`; layout and motion in `build_one` in `scripts/video_ads.py`.
- **Which ad type wins:** `references/ad-types.json`.
- **Recipes, scripts and prompts:** `references/recipes/`, `references/scripts.md` and `references/prompts.md`.
- **Formats and hook patterns:** `references/formats.json` and `references/hooks.json`.
- **Music:** `"music": "audio/bed.m4a"` in `video.json`, a file you may use in ads.
- **Spend cap and redo limits:** `spend_cap_default` and `redo_limit` in `settings.json`.
- **Check limits:** the numbers at the top of `scripts/video_ads.py`.
- **Which HyperFrames to run:** set `HYPERFRAMES_CMD`, for example `npx --yes hyperframes@0.10.52`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `STOP: ffmpeg not found` | Install ffmpeg, then run again. |
| `HyperFrames render failed` | Run `npx hyperframes doctor` in `video/<idea>-<hook>/hf-9x16` and read the message. |
| `unfilled placeholder <<fill: ...>>` | Write that field in `video.json` in plain words, then validate again. |
| `still ... is not approved` | Run `still check`, open the sheet, compare with the real product, then `still approve --by "Your Name" --all-pass`. |
| `clip ... has not been approved` | Watch the whole clip, then `clip approve --file clips/x.mp4 --by "Your Name"`. |
| `lips no longer match` | The voice changed after the talking clip was made. Make the clip again for that hook. |
| `NO PICK YET` | Answer the question it prints, then run `choose` again. |
| `redo limit` | Three tries is the cap. Use better reference photos or change the scene. |
| `would pass the spend cap` | Read the estimate. Raise the cap with `spend cap <dollars>` only if you want that spend. |
| `no key in .env` | Add the key named in the message to the client's `.env`, or use a free route. |
| `line is longer than its scene` | Shorten the spoken line or lengthen the scene. |
| `FAIL frozen frames` / `FAIL glitch frames` | Add motion, shorten the scene or remake the clip. |
| `SKIP loudness` | The video has no sound. Fine for a captioned ad, but it is not a pass. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE). Credits for ideas adapted from MIT-licensed work: `skills/jah-video-ads/references/credits.md`.
