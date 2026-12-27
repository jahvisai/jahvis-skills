# Tools, prices and the money gate

All ids and prices are in `settings.json`, read from each provider's own page on 2026-12-20. Prices change: re-read the page before a big spend, update the file and its `checked` date.

## Pick by what you have

| You have | Stills | Motion | Voice |
|---|---|---|---|
| Nothing paid | Your own real photos; text cards | Motion in code (free) | Your own recording, or none |
| A ChatGPT plan with Codex | Codex built-in image tool with reference photos (no extra charge, within plan limits) | Motion in code | Your own recording |
| A fal.ai balance | `still` (Nano Banana 2 edit, $0.12 an image at 2K) | `clip` or `clip_ref` ($0.08 a second) | ElevenLabs voice ($0.08 per 1,000 characters) or your own |
| A Higgsfield or HeyGen plan you already pay for | Their app, then `still add` | Their app, then `clip add --made-with higgsfield` | Their app or yours |

Higgsfield and HeyGen are options for people who already pay for them. Their prices are plan credits, not dollars per second here, so the skill cannot show a dollar price: read the cost in their app first, then write it down with `spend add`. If a reference or character feature there does not work from the command line, use their app.

## The routes (settings.json)

| Role | Model id | Price | Use it for |
|---|---|---|---|
| still (default) | `fal-ai/nano-banana-2/edit` | $0.12 an image at 2K ($0.08 at 1K, $0.16 at 4K) | Product scenes and presenters from your photos |
| still_backup | `fal-ai/nano-banana-pro/edit` | $0.15 an image | When the product drifts in the default |
| still_alt | `openai/gpt-image-2.6/sunburst/edit` | about $0.11 an image (estimate) | A third look |
| clip_draft | `minimax/h3-max/image-to-video`, 480P | $0.05 a second | Testing a movement |
| clip (default) | `minimax/h3-max/image-to-video`, 768P | $0.08 a second, 3 to 15 s | Starts exactly on your approved still |
| clip_ref | `meta/muse-video-2/reference-to-video` | $0.08 a second, 4 to 30 s. Read the price again after January 1, 2027 | Product in hand: takes the still and several product photos |
| clip_final | `bytedance/seedance-2.5/reference-to-video`, 720p | $0.473 a second, 4 to 30 s | High-end product film only |
| clip_backup | `fal-ai/kling-video/v3/pro/image-to-video` | $0.112 a second, 3 to 15 s | When `clip` fails |
| presenter (default) | `minimax/h3-max/lip-sync/image-to-video`, 768P | $0.08 a second. Over 15 s costs 1.2 times as much. The voice must be 5 s or longer | Talking presenter |
| presenter_backup | `heygen/avatar-6/turbo/image-to-video`, 1080p | $0.05 a second | Talking presenter, cheaper |
| presenter_alt | `veed/fabric-1.0`, 720p | $0.15 a second | A third choice |
| voice (default) | ElevenLabs `eleven_multilingual_v2`, `POST /v1/text-to-speech/{voice_id}` | $0.08 per 1,000 characters (list price for v2, v3 and v4) | Every ad with an AI voice |
| voice (second, deprecated) | OpenAI `gpt-4o-mini-tts`, `POST /v1/audio/speech` | billed by tokens; estimate about $0.015 a minute. Shuts down 2027-01-06: the skill refuses it from that date and warns 60 days before | Only if you already use it |

Each model page is at `fal.ai/models/<model id>`.

Why these defaults: each job has its own tool. A clip that must start on your exact picture, a product that must stay the same in a moving hand, a glossy film and a talking mouth are four different jobs, and no one model is the pick for all of them. `choose` names the route for your ad type. All clips are made without the tool's own music or voice, so the sound stays under your control.

## The money gate (every paid command)

1. The command prints the route, the price per unit, the total, what is spent so far and the cap.
2. It stops unless you add `--yes`. Say yes only after you read the price.
3. It stops if the total would pass the cap (`spend cap 5` sets it; the default is $5).
4. A key is read from `.env` by name and sent in a header. It is never printed and never put in a web address.
5. After a success it writes the amount to `spend.json`. After a failure it writes nothing.
6. A fallback is never automatic: see the fallback rules in `SKILL.md`.

`cost video.json` (before you make anything) adds the whole plan: stills, clips by tier (`--tier draft|default|final`), voice, presenter, the expected total, and the worst case if every still is redone up to the limit and every clip twice.

## A typical 15 second ad

| Plan | Cost |
|---|---|
| Your own phone clips, or motion in code with free Codex stills, your voice | $0 |
| Problem then fix: 4 stills and 8 seconds of `clip` | $0.48 + $0.64 = $1.12 |
| Product in hand: 3 stills and 8 seconds of `clip_ref` | $0.36 + $0.64 = $1.00 |
| Talking presenter: 1 still and 12 seconds of `presenter` | $0.12 + $0.96 = $1.08 for each hook |
| Product film: 3 stills and 8 seconds of `clip_final` | $0.36 + $3.78 = $4.14 |

These are for one version with nothing made twice. Plan for redos: `cost` prints the worst case too.

## Official pages checked

fal.ai model pages and its queue docs (`queue.fal.run`, header `Authorization: Key ...`), OpenAI pricing and text-to-speech guide, ElevenLabs text-to-speech reference, OpenAI Codex image generation notes. Re-check them yourself before spending real money.

## One real paid proof per route (run each only after you read the price)

Every paid route here was tested against a fake server, never against the real service. Before you trust a route on a real ad, run one small real call on a practice folder (the example folder works). Each command prints its price first and stops. Add `--yes` only to buy it. Set the ceiling once: `python3 scripts/video_ads.py spend cap 5`.

- **Stills:** `still make --id proof --ref brand/photos/kettle-ref.jpg --prompt "<prompt>" --yes`. Cost $0.12. With `--route still_backup` $0.15.
- **Clip draft, 3 seconds:** `clip make --route clip_draft --still hero --seconds 3 --prompt "<movement>" --out clips/proof.mp4 --yes`. Cost $0.15.
- **Clip default, 5 seconds:** the same with `--route clip --seconds 5`. Cost $0.40.
- **Clip from several photos, 4 seconds:** `--route clip_ref --seconds 4`. Cost $0.32.
- **Film clip, 4 seconds:** `--route clip_final --seconds 4`. Cost about $1.89.
- **Clip backup, 5 seconds:** `--route clip_backup --seconds 5`. Cost $0.56.
- **Talking presenter, 6 seconds:** `presenter video.json --still <id> --hook h1 --yes`, after the voice is made. Cost $0.48. With `--route presenter_backup` $0.30.
- **AI voice (ElevenLabs, default):** `voice video.json --route voice --voice <voice id you may use> --hook h1 --yes --cap 5`. 8 short lines (about 130 characters) cost about $0.01.
- **AI voice (OpenAI, deprecated):** `voice video.json --route voice_alt --hook h1 --yes --cap 5`. About $0.01 (estimate). It prints a shutdown warning now and refuses from 2027-01-06.
- **Higgsfield and HeyGen:** no dollar price. Read the credit cost in their app, make one clip there, then `clip add --made-with higgsfield --file clips/x.mp4 --label "<what it shows>" --approved-by "<name>"` and `spend add`.

Each command is separate: skip any you will not use.

## OpenAI voice: the deprecation and what replaces it

OpenAI's deprecations page lists `gpt-4o-mini-tts`, `tts-1` and `tts-1-hd` as shutting down on 2027-01-06 and names `gpt-realtime-2.1-mini` as the replacement. Its text-to-speech guide says that model is not supported on `/v1/audio/speech`: it runs on the Realtime API (a WebSocket session), and the guide gives no replacement for the speech endpoint. The skill does not call the Realtime API, so there is no drop-in swap. That is why ElevenLabs is now the default voice and the OpenAI route is kept only as a deprecated second route [OpenAI deprecations, OpenAI speech guide, checked 2026-12-20].

## Dated-model guard

Any route in `settings.json` may carry `"shutdown": "YYYY-MM-DD"`. On or after that date every command that uses the route stops before it sends anything. Within 60 days it prints a warning. Set `VIDEO_ADS_TODAY=YYYY-MM-DD` to test it.

## ElevenLabs Free plan and models

On ElevenLabs' Free plan, Voice Library voices cannot be used through the API. Use your own voice, pick a voice you made or cloned yourself, upgrade the plan, or skip the AI voice (record yourself, or use `none`; the Mac `say` placeholder is for timing only). Eleven v4 (`eleven_v4`) costs the same $0.08 per 1,000 characters; the skill defaults to `eleven_multilingual_v2` and you can change `routes.voice.model` in `settings.json`. Source: elevenlabs.io/pricing/api and elevenlabs.io/docs/overview/models, checked 2026-12-20.
