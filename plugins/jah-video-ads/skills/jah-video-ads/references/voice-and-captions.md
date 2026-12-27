# Voice, sound and captions

## Three voice choices

- **Your own voice:** record all lines in one take, read to the beats. `voice video.json --route own --file mine.wav --words words.json`. `words.json` is `[{"w","s","e"}]`: word times from your transcript tool. With it, captions light up exactly. Without it, timing is an estimate and the file says so. The recording is cleaned (high-pass, loudness).
- **AI voice, default (ElevenLabs):** `voice video.json --route voice --voice <voice id>`. Model `eleven_multilingual_v2`, `POST /v1/text-to-speech/{voice_id}`, price $0.08 per 1,000 characters from ElevenLabs' API pricing page. Use your own voice or one you may use from their library. It shows the price for all lines and waits for `--yes`.
- **AI voice, second route (OpenAI):** `--route voice_alt` (`gpt-4o-mini-tts`). OpenAI shuts this model down on 2027-01-06 and its named replacement runs only on the Realtime API, so the skill refuses the route from that date and warns for 60 days before (see `tools-and-costs.md`).
- **None:** `voice video.json --route none`. Captions carry the ad. Loudness is skipped and reported as skipped.

Say in the ad text or caption that an AI voice is AI: both providers ask for a clear note.

A free local voice (`--route voice_placeholder`, macOS `say`) exists **for timing only**. It is a computer voice: `voice` prints PLACEHOLDER, the timing file says `placeholder: true`, and you replace it before the ad goes anywhere.

**Own-voice cloning is only for the person's own voice.** A cloned voice needs `"voice": {"kind": "clone", "consent": "<file>"}`: a file where the voice's owner agrees in writing. Never clone a customer, a staff member, a public figure or anyone else. `validate` refuses a clone without the consent file.

## Writing lines that fit

- About 2.5 to 3 words a second. A 1.5 second scene holds 2 to 3 words. `voice` measures every line and stops with a clear message if a line is longer than its scene minus 0.3 seconds.
- Short scenes (1.5 to 2.5 seconds) carry the pace. Cut at least every 2.5 seconds in the first 6 seconds.
- The spoken line and the on-screen headline differ (see `hooks.md`).
- Write numbers as words in the spoken line ("sixty four dollars") and as digits on screen ("$64"). The number must be in `advertiser.json` (or an old `client.json`).

## Captions: always, big, timed to words

**Best for a spoken ad:** set `"caption_from": "spoken"` on the scene and write the full line in `spoken`. Every word shows, in groups of 2 to 6 words, in step with the voice. Use it for presenters, founders and customers. Otherwise write a short `caption` yourself.

Every scene has a caption of 6 words or fewer (2 to 4 is best). Big heavy capital letters, a dark stroke and a soft shadow, no box. One active-word color: the word being spoken turns to the brand accent. The caption sits in the safe zone and never covers the headline or the scene's `key` part (the product part you mark with `key: [x, y, w, h]`). The caption and the headline must not say nearly the same thing: `validate` fails it. Timing:

- line start and length: measured from the audio;
- the words inside a line: spread by their letters (an estimate), unless you gave `--words` from your own transcript. `timing.json` says which one it is.

## Sound levels

`render` mixes the voice, then the music under it. The music is lowered (`music_db`, default -20 dB) and ducks further whenever the voice speaks. The mix is set to about -16 LUFS with a true peak limit of -1.5 dBFS. The check accepts -20 to -10 LUFS and a peak under -1 dBFS. That window is our rule of thumb for social video, not a Meta rule.

Music: only a file the advertiser may use in ads. The example uses a bed made in code (no rights issue). A video with no sound at all is fine; the loudness check is skipped and says so.

## Sound design

Cuts land on the beat of the spoken line. This skill does not add sound effects for you: put a file in `video.json` `music`, or add effects in HyperFrames.

## ElevenLabs Free plan and models

On ElevenLabs' Free plan, Voice Library voices cannot be used through the API. Use your own voice, pick a voice you made or cloned yourself, upgrade the plan, or skip the AI voice (record yourself, or use `none`; the Mac `say` placeholder is for timing only). Eleven v4 (`eleven_v4`) costs the same $0.08 per 1,000 characters; the skill defaults to `eleven_multilingual_v2` and you can change `routes.voice.model` in `settings.json`. Source: elevenlabs.io/pricing/api and elevenlabs.io/docs/overview/models, checked 2026-12-20.
