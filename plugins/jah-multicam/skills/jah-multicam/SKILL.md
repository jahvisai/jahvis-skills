---
name: jah-multicam
description: "Optional video edit step. Writes a virtual multi-camera prompt for Gemini Omni Flash (Higgsfield model id `gemini_omni`) from a short span (8.5s or less) of an ALREADY-TRIMMED talking-head rough cut, so one camera take looks like a multi-camera shoot with hard cuts on the speech beats. Never runs unasked. Triggers: multicam, virtual camera, multi-angle edit, camera angle change, Omni prompt, Gemini Omni, gemini_omni, add camera cuts to this reel, /jah-multicam."
---

# jah-multicam: one take to a virtual multi-camera clip

## Overview

Turns a short span of ONE real talking-head take into a fixed Omni prompt that re-frames it from several virtual
cameras, with hard cuts on the speech beats. The prompt **preserves the source video**: face, room, audio and lip
sync stay frozen; only the virtual camera changes. It does NOT describe or regenerate the scene.

Core principle: **the template is frozen; only two zones ever change**: the four `[Xs]` timestamps (always) and the
four angle descriptions (only if the user asks).

## Name the engine correctly

**The engine is `gemini_omni`, "Gemini Omni Flash", and it runs on Higgsfield.** Confirm it any time with
`higgsfield model get gemini_omni`.

- There is no product called "Google Omni". If the user says "Google Omni", "Google Flow" or "Omni", this skill is
  what they mean. No Google account or Flow access is needed.
- Higgsfield's catalog has two "omni" models. `gemini_omni` (video) is this one. `kling_omni_image` (image) is
  unrelated. Match the model id, never the word "omni".

## Status: optional, opt-in only

This step sits between the rough cut and captions or graphics. It NEVER runs automatically. Start it only when the
user explicitly asks for a multi-camera or virtual-camera treatment on a specific video.

## Input rules (measured, not taste)

**Always the trimmed rough cut, or a span inside it. Never raw footage.** Generating from raw footage lets the model
squeeze long pauses to fit its output length, so timing after a pause drifts by up to about 1 second. Trimming first
kept drift near 36ms mean in testing. Trim, then generate.

**Input duration must be 8.5s or less.** The engine's output caps at 9s and 720p24; a 9.44s span lost its final
word. Pick a span of 8.5s or less before generating.

**Never apply it to the first 5 seconds of a video.** Use it now and then as a pattern interrupt after that, not
wall to wall. It is most useful on videos over 30 seconds.

## Transcript format

The beats script reads an existing word-level transcript. It never transcribes on its own. Default location:
`transcript/words.json` next to the video (the user can point at any path). Accepted shapes:

```json
{ "clips": [ { "clip": "take.mp4", "duration": 5.8,
  "words": [ { "w": "Never", "start": 0.10, "end": 0.35 } ] } ] }
```

or a flat list `{ "words": [ { "w": "Never", "start": 0.10, "end": 0.35 } ] }`. Any word-level tool works
(WhisperX, whisper.cpp with word timestamps, or a paid transcription API), as long as it is saved in this shape.

## Step 1: Beats

```bash
python3 "<this skill's base directory>/scripts/beats_from_transcript.py" "<path to words.json, or a segment of it>" --video "<the trimmed rough-cut mp4, or the chosen span>"
```

(The skill's base directory is announced when this skill loads.)

It reports `DURATION`, `LANGUAGE`, `WORDS`, `GAPS` and `NAIVE_CUTS`. `--video` gives it the real duration through
`ffprobe`; without it, it uses the last word's end plus 0.5s.

Report the `DURATION` to the user and confirm it is 8.5s or less. The script checks this itself: if an
`OVER_CAP: true` line appears, narrow the span and rerun. `--language <code>` lets you report a language code; it
prints `unknown` by default.

## Step 2: Refine the 4 cuts (judgment; the script only reports facts)

`NAIVE_CUTS` is a first guess. **Never deliver it unrefined.** Group `WORDS` into spoken phrases and re-derive:

- The opening shot (original camera) holds at least 0.8s before cut 1.
- Cuts land at phrase starts, never mid-word. The script already merges hyphen-split tokens (`"multi"` + `"-angle"`)
  into one word, so never cut between them.
- When a `GAPS` entry (breath or silence) sits next to a phrase boundary, place the cut at the START of the
  silence: round the previous word's end up to one decimal (word ends 3.98, cut at 4.0). Never at the end of the gap.
- The key-message phrase gets the longest hold.
- Holds run about 1 to 2.5s. If a shot would pass 2.5s while a clean phrase boundary sits inside it, cut there, and
  spread the 4 cuts across the whole span.
- Cut 4 always returns to the original camera before the final phrase.
- Minimum spacing about 0.7s; last cut at most duration minus 1s; timestamps ascending, one decimal.
- Always exactly 4 cuts (5 shots) by default. If `LONG_VIDEO` appears, the span was too long: narrow it. Span under
  4s: warn that 4 cuts do not fit the spacing rules and offer fewer cuts or a fast 4-cut version at the checkpoint;
  the user's choice there wins. `NO_SPEECH`: warn and offer evenly spaced cuts or stop.

## Step 3: Present, then MANDATORY checkpoint

Show the user, in this order:

1. Two lines on how it works: the prompt freezes identity, room, audio and lip sync, and only the virtual camera
   changes, in instant hard cuts.
2. A phrase table with time windows.
3. The 4 suggested timestamps, each with its reason (which phrase the shot covers, which cuts land in breaths).
4. The template below, still with `[Xs]`.
5. The cost. Run `higgsfield model get gemini_omni` and state the credit cost per generation it shows. It is a
   real spend, not a free preview.

Then ask (AskUserQuestion, or plain chat questions) **before filling or generating anything**:

- Accept the suggested timestamps, or adjust which ones?
- Keep the 4 default angles, or swap any (offer the presets table)?
- Go ahead with the paid generation?

Never skip this checkpoint, even if the user seems in a hurry.

## Step 4: Fill the template

Change ONLY:

- the four `[Xs]` timestamps: replace just the `X`, so `[Xs]` becomes `[0.9s]`. The square brackets STAY;
- any angle description the user asked to swap (presets below);
- the subject words in the angle descriptions: "The man" and "his" become "The woman" and "her", or "The subject"
  and "their", to match who is on screen (pull one frame with ffmpeg and look, if unsure).

## Step 5: Generate (Higgsfield, gemini_omni)

Once the checkpoint is answered yes, generate through the Higgsfield CLI or MCP:

- Model: `gemini_omni`.
- Role: `video_references`, pointing at the trimmed input span, never raw footage.
- Prompt: the filled template from Step 4, word for word.
- Aspect: `9:16` (or the user's video aspect).
- **Literal generation:** decline any preset suggestions the tool offers. This is a fixed prompt.
- Do not regenerate without a fresh checkpoint, since each run costs credits.

## Step 6: Conform and check before splicing back

The output is **720p24**. ALWAYS upscale and conform it to the project's spec (for example 1080x1920 at the source
frame rate) with ffmpeg before splicing it into the video. Never splice a 720p24 clip next to full-resolution footage.

Then check word timing drift: transcribe the render with the same tool that made `words.json`, match each word to the
input span's words, and average the start-time differences. **Mean drift must be 120ms or less** (a good render
measured 36ms mean, a bad one 331ms). If it fails, do not deliver it: report the numbers and offer to regenerate or
skip the multi-camera treatment for this video.

## The canonical template (FROZEN)

Reproduce byte for byte, line breaks included. Two quirks are intentional and tested: **"a extreme high angle"** (do
NOT correct to "an") and the short line **"Hard cut to a close-up of his face. Preserve"**. If it reads odd, it stays.

```
Maintain the original room, environment, lighting, and the person's identity
exactly as they are. Do not alter the face, facial features, hairstyle,
clothing, body proportions, room layout, background objects, or overall
appearance. The room and the person must remain perfectly consistent
throughout the entire video.

Do not modify the dialogue, voice, speech timing, pacing, lip sync, facial
performance, or audio in any way. The spoken content must remain identical to
the source. The only changes should be the virtual camera framing and angle.

Use fast, clean hard cuts between camera angles. Do not morph, blend,
interpolate, zoom, or animate the transition. Every camera change should feel
like an instant cut to another camera while maintaining perfect continuity.

Shot sequence:

* At [Xs]:
  Cut to a left-side profile B-roll style framing. Keep the subject naturally speaking
  to the original conversation while viewed from the left.

* At [Xs]:
  Hard cut to a extreme high angle. The man briefly looks upward toward the
  camera while continuing to speak naturally. Do not change the speech or
  expression beyond the required eye direction.

* At [Xs]:
  Hard cut to a close-up of his face. Preserve
  facial proportions and identity exactly.

* At [Xs]:
  Hard cut back to the original camera position and framing, matching the
  opening shot perfectly.

Critical requirements:

* Preserve the person's face exactly.
* Preserve the room exactly.
* No changes to audio.
* No changes to speech pacing or timing.
* No changes to lip sync.
* No changes to facial identity or room layout.
* Only the camera position changes through hard cuts.
* Every shot should appear as if captured simultaneously by multiple
  professional cameras in the same room.
```

A correctly filled line looks like `* At [4.0s]:`. `* At 4.0s:` (brackets removed) is WRONG.

## Angle presets (offered at the checkpoint)

Static camera positions only. The template forbids zooms, pans, morphs and animated moves, so never write movement
into an angle.

| Preset | Template-ready wording |
|---|---|
| Right-side profile | `Cut to a right-side profile B-roll style framing. Keep the subject naturally speaking to the original conversation while viewed from the right.` |
| Low angle | `Hard cut to a low angle looking slightly up at the subject, who continues speaking naturally.` |
| Top-down / overhead | `Hard cut to a top-down overhead angle looking down at the subject. Preserve identity and room exactly.` |
| Over-the-shoulder | `Hard cut to an over-the-shoulder framing from behind the subject, revealing what they are facing.` |
| Extreme close-up (eyes) | `Hard cut to an extreme close-up focused on the eyes and upper face. Preserve facial proportions and identity exactly.` |
| Close-up (lips) | `Hard cut to an extreme close-up focused on the lips and bottom face. Preserve facial proportions and identity exactly.` |
| Wide (room reveal) | `Hard cut to a wide shot revealing the full room, with the subject centered and still speaking naturally.` |

## Do NOT

- Do NOT write a scene-description prompt (character sheet, setting paragraph, dialogue, "CAM A/B/C/D" lists). That
  rebuilds the scene from text and causes identity drift. The source video carries the scene.
- Do NOT restructure, reorder, paraphrase, translate or grammar-fix the template.
- Do NOT cut mid-word, and do NOT hand over `NAIVE_CUTS` without Step 2.
- Do NOT change the shot count: 4 cuts, and cut 4 returns to the opening framing (unless the user chose otherwise at
  the checkpoint).
- Do NOT strip the square brackets from the timestamps. Check all four lines before saving.
- Do NOT skip the checkpoint or generate before the user answers it.
- Do NOT feed raw footage or a span over 8.5s into Step 5.
- Do NOT run this skill unasked.
- Do NOT skip Step 6. A render over the 120ms mean drift gate is regenerated or dropped, never spliced in.
- Do NOT accept a render without checking small details: the model has been seen to subtly change small worn items
  (a pendant necklace) across shots. Check jewelry, glasses and accessories in all 5 shots.

## Attribution

Adapted from the `multicam` skill (MIT licensed) from The Creator Stack by pauloshimas; see `LICENSE`. The frozen
template, angle presets and cut rules are reproduced from that skill. `scripts/beats_from_transcript.py` is adapted
from its `scripts/beats.py` to read an existing transcript instead of running its own transcription.
