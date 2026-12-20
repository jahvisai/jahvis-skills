# Tools, prices and the money gate

All ids and prices are in `settings.json`, read from each provider's own page on 2026-12-19. Prices change: re-read the page before a big spend, update the file and its `checked` date.

## Pick by what you have

| You have | Stills | Motion | Voice |
|---|---|---|---|
| Nothing paid | Your own real photos; text cards | Motion in code (free) | Your own recording, or none |
| A ChatGPT plan with Codex | Codex built-in image tool with reference photos (no extra charge, within plan limits) | Motion in code | Your own recording |
| A fal.ai balance | `still` (Nano Banana Pro edit, $0.15 an image) | `clip_draft` / `clip` (Kling, $0.112 a second, silent) | ElevenLabs voice ($0.08 per 1,000 characters) or your own |
| A Higgsfield or HeyGen plan you already pay for | Their app, then `still add` | Their app, then `clip add --made-with higgsfield` | Their app or yours |

Higgsfield and HeyGen are options for people who already pay for them. Their prices are plan credits, not dollars per second here, so the skill cannot show a dollar price: read the cost in their app first, then write it down with `spend add`. If a reference or character feature there does not work from the command line, use their app.

## The routes (settings.json)

| Role | Model id | Price | Source |
|---|---|---|---|
| still (default) | `fal-ai/nano-banana-pro/edit` | $0.15 an image (4K is double); up to 14 reference images | fal.ai/models/fal-ai/nano-banana-pro/edit |
| still (backup) | `openai/gpt-image-2.6/sunburst/edit` | about $0.107 a 2048 square at high quality (estimate); up to 16 references | fal.ai/models/openai/gpt-image-2.6/sunburst/edit |
| clip draft / default | `fal-ai/kling-video/v3/pro/image-to-video` | $0.112 a second without audio; 3 to 15 s | fal.ai/models/fal-ai/kling-video/v3/pro/image-to-video |
| clip final | `bytedance/seedance-2.0/fast/image-to-video` | $0.2419 a second at 720p; 4 to 15 s | fal.ai/models/bytedance/seedance-2.0/fast/image-to-video |
| clip backup | `fal-ai/veo3.1/image-to-video` | $0.20 a second without audio ($0.40 with); 4, 6 or 8 s | fal.ai/models/fal-ai/veo3.1/image-to-video |
| talking presenter | `veed/fabric-1.0` | $0.15 a second at 720p ($0.08 at 480p) | fal.ai/models/veed/fabric-1.0 |
| voice (default) | ElevenLabs `eleven_multilingual_v2`, `POST /v1/text-to-speech/{voice_id}` | $0.08 per 1,000 characters (list price for v2, v3 and v4) | elevenlabs.io/pricing/api |
| voice (second, deprecated) | OpenAI `gpt-4o-mini-tts`, `POST /v1/audio/speech` | billed by tokens; estimate about $0.015 a minute. Shuts down 2027-01-06: the skill refuses it from that date and warns 60 days before | developers.openai.com/api/docs/deprecations |

Why these defaults: the draft and default clip is the cheapest per second of the models checked, and it makes a silent clip so the voice stays under your control. The final model is dearer: try it only when the default clip is not good enough. Billing for the final model is by tokens, so check the first clip on your dashboard.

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
| Free path: Codex stills, motion in code, your voice | $0 |
| 4 paid stills (default) + a 5 second Kling clip for 1 scene + AI voice for 3 hooks | 4 x $0.15 + 5 x $0.112 + about $0.20 = about $1.36 expected |
| The same with every still made 3 times and the clip made 3 times | about $3.68 worst case |

## Official pages checked

fal.ai model pages and its queue docs (`queue.fal.run`, header `Authorization: Key ...`), OpenAI pricing and text-to-speech guide, ElevenLabs text-to-speech reference, OpenAI Codex image generation notes. Re-check them yourself before spending real money.

## One real paid proof per route (run each only after you read the price)

Every paid route here was tested against a fake server, never against the real service. Before you trust a route on a client, run one small real call on a practice folder (the example folder works). Each command prints its price first and stops. Add `--yes` only to buy it. Set the ceiling once: `python3 scripts/video_ads.py spend cap 5`.

- **still (default):** 1 image. `still make --id proof --ref brand/photos/kettle-ref.jpg --prompt "<prompt>" --yes --cap 5`. Cost $0.15.
- **still (backup):** 1 image. Same with `--route still_backup`. Cost about $0.11 (estimate).
- **clip draft:** 3 seconds, silent. `clip make --route clip_draft --still hero --seconds 3 --prompt "<motion prompt>" --out clips/proof-draft.mp4 --yes --cap 5`. Cost $0.34.
- **clip default:** 5 seconds. Same with `--route clip --seconds 5`. Cost $0.56.
- **clip final:** 5 seconds at 720p. Same with `--route clip_final --seconds 5`. Cost about $1.21. It is billed by tokens, so compare with your dashboard.
- **clip backup:** 4 seconds, silent. Same with `--route clip_backup --seconds 4`. Cost $0.80.
- **presenter:** 5 seconds at 720p, from an approved presenter still and a voice file. `presenter --still presenter --audio voice/proof.wav --seconds 5 --out clips/proof-presenter.mp4 --yes --cap 5`. Cost $0.75.
- **AI voice (ElevenLabs, default):** `voice video.json --route voice --voice <voice id you may use> --hook h1 --yes --cap 5`. 8 short lines (about 130 characters) cost about $0.01.
- **AI voice (OpenAI, deprecated):** `voice video.json --route voice_alt --hook h1 --yes --cap 5`. About $0.01 (estimate). It prints a shutdown warning now and refuses from 2027-01-06.
- **Higgsfield and HeyGen:** no dollar price. Read the credit cost in their app, make one clip there, then `clip add --made-with higgsfield --file clips/x.mp4 --label "<what it shows>" --approved-by "<name>"` and `spend add`.

Total for every route above except the two apps: about $3.92. Each command is separate: skip any you will not use.

## OpenAI voice: the deprecation and what replaces it

OpenAI's deprecations page lists `gpt-4o-mini-tts`, `tts-1` and `tts-1-hd` as shutting down on 2027-01-06 and names `gpt-realtime-2.1-mini` as the replacement. Its text-to-speech guide says that model is not supported on `/v1/audio/speech`: it runs on the Realtime API (a WebSocket session), and the guide gives no replacement for the speech endpoint. The skill does not call the Realtime API, so there is no drop-in swap. That is why ElevenLabs is now the default voice and the OpenAI route is kept only as a deprecated second route [OpenAI deprecations, OpenAI speech guide, checked 2026-12-20].

## Dated-model guard

Any route in `settings.json` may carry `"shutdown": "YYYY-MM-DD"`. On or after that date every command that uses the route stops before it sends anything. Within 60 days it prints a warning. Set `VIDEO_ADS_TODAY=YYYY-MM-DD` to test it.

## ElevenLabs Free plan and models

On ElevenLabs' Free plan, Voice Library voices cannot be used through the API. Use your own voice, pick a voice you made or cloned yourself, upgrade the plan, or skip the AI voice (record yourself, or use `none`; the Mac `say` placeholder is for timing only). Eleven v4 (`eleven_v4`) costs the same $0.08 per 1,000 characters; the skill defaults to `eleven_multilingual_v2` and you can change `routes.voice.model` in `settings.json`. Source: elevenlabs.io/pricing/api and elevenlabs.io/docs/overview/models, checked 2026-12-20.
