---
name: jah-loop-shortvideoskit
description: Build a seamless loop short-form video, from a two-character clone-cut skit through script, Higgsfield generation, ElevenLabs voice and ffmpeg assembly, so the last line flows straight back into the first. Use when the user says "seamless loop reel", "viral loop skit", "comma trick video", "loop edit", or "make a loop video".
---

# jah-loop-shortvideoskit

Turns a skit idea (free text, or a jah-hook-engine idea file) into a finished, looping short-form video: a
two-hander clone-cut skit where character A appears to talk to a second version of themselves, cut so the last
line of the video bridges straight back into the first line.

## Inputs

- A **free-text skit idea** ("two versions of me arguing about whether AI replaces my job"), OR
- An **idea file** the user names (for example `content/ideas/<file>.md` from jah-hook-engine). Reuse its hook,
  script and loop plan if present instead of writing new ones.

## Tools it needs

| Tool | Used for | Check |
|---|---|---|
| Higgsfield CLI (`higgsfield`) | Video generation (Seedance) | `higgsfield account` |
| ElevenLabs API | Voice | key named `ELEVENLABS_API_KEY`, voice id named `ELEVENLABS_VOICE_ID` in `.env` |
| ffmpeg and ffprobe | Assembly and checks | `ffmpeg -version` |
| Python 3 | `references/scripts/loop_frame_check.py` | `python3 --version` |

Never print a key or voice id value. Refer to them by name. If something is missing, stop and say which one.

## Mandatory reads before generating

1. `references/loop-mechanic.md`: what a loop is, the comma trick, the editor checklist, zoom options.
2. `references/skit-script-template.md`: the `[LOOP SPLIT]` convention, the 3 loop methods, the clone-cut
   skeleton, the 8-cut arc, the CTA rule. Read before drafting any script.
3. `brand/VOICE.md` and `brand/BANNED-PHRASES.md` in the project, if present. Every skit line clears both.

## Flow

### Step 1: Load the idea, choose the loop method
- **1a extraction:** a loop line already exists in an approved script. Reuse it.
- **1b comma-bridge:** one speaker, one sentence split at the comma, first half moved to the end.
- **1c dialogue-bridge (skit default):** two-hander clone-cut banter, Step 2.

### Step 2: Skit script
Use `references/skit-script-template.md`. Character A (black shirt) and Character B (white shirt, the clone-cut of
the same performer), one location. Arc: setup, escalation, wide-shot title reveal, loop bridge. Put the literal
`[LOOP SPLIT]` marker at the exact split point. 1c bridge example:

```
B: "wait, what was the first thing you said?"
A: "I said" [LOOP SPLIT] {opening line}
```

**Loop CTA rule:** no generic CTAs. A comment-keyword trigger may live in the caption only, never spoken.

**GATE 1 (the credit firewall):** show the script and the `[LOOP SPLIT]` placement. Wait for the user's
approval BEFORE any generation credits are spent. Never skip this unless the user passed `--yolo-credits`.

### Step 3: Shot breakdown
Write `SHOTS.md` in the run folder. Cuts are not generations: a ~14 second skit can have 8 cuts from 3 clips.
Default 3 generations:

1. **The loop-point shot:** ONE continuous clip of Character A saying "...I said" flowing straight into the
   opening line. Never shared with another cut.
2. **One B clone-cut body shot:** Character B's lines.
3. **One wide title-reveal shot.**

Write each shot prompt as: subject and wardrobe, action and line, camera (framing, move), lighting, mood. Under
about 60 words.

### Step 4: Generation
Seedance 2.0 on Higgsfield, 9:16, 1080p. Find the exact model id with `higgsfield model list --video`. Check flag
names with `higgsfield generate create --help` before the first run. Shape:

```bash
higgsfield generate cost   <seedance id> --prompt "..."
higgsfield generate create <seedance id> --prompt "..." \
  --image-references <your reference id> \
  --end-image ./assets/stills/open_frame.png \
  --duration 12 --resolution 1080p --wait --wait-timeout 20m
```

- **Identity:** use the user's own Higgsfield reference (a reference element or Soul-ID of a person who agreed to
  it). Ask the user which one. Never invent a person's likeness.
- `--end-image` goes on the loop-point shot only. It is the opening-frame still, so the last frame lands close
  to the first.
- **Every generation:** run `higgsfield generate cost` first, show it, and wait for the user's yes. Log each paid
  call in `PRODUCTION-LOG.md` (shot, model, cost, job id, approved yes/no).

### Step 5: Voice (ElevenLabs)
Default is two-line synth: the pre-split fragment and the opening hook as two separate files, joined with a
0.35 second gap. That gap is the split point.

```bash
set -a; . ./.env; set +a
curl -s -X POST "https://api.elevenlabs.io/v1/text-to-speech/$ELEVENLABS_VOICE_ID" \
  -H "xi-api-key: $ELEVENLABS_API_KEY" -H "Content-Type: application/json" \
  -d '{"text": "I said", "model_id": "eleven_multilingual_v2"}' -o vo_01.mp3
```

Repeat per line, then join with `ffmpeg` (`anullsrc` for the 0.35 second gaps).

- **`--one-breath` (opt-in):** fragment and hook in one line, then find the comma pause with
  `ffmpeg -af silencedetect=n=-30dB:d=0.12`. If no gap of 120 ms or more is found, fall back to two-line synth.
- **Character B (default):** a pitch-shifted copy of the same voice:
  ```bash
  ffmpeg -i b_raw.wav -af "asetrate=48000*0.92,aresample=48000,atempo=1/0.92" b_voice.wav
  ```
- **`--voice-b <name>` (opt-in):** a second ElevenLabs voice the user names. Store its id in `.env` by name.

### Step 6: Music
One continuous music bed under the whole video. Use a track the user has rights to (their own, or a CC0 or
licensed track). Duck it under the voice with `sidechaincompress`.

### Step 7: Assembly (ffmpeg)
Target: 1080x1920 at 30 fps, yuv420p, `libx264 -crf 18 -g 30 -keyint_min 30`. Full commands in
`references/loop-recipes.md`:

1. Split the loop-point clip at second `$c` into `loop_front.mp4` (`[c..end]`) and `loop_tail.mp4` (`[0..c]`).
2. Join `[loop_front][body...][loop_tail]`, each normalized with `scale=1080:1920,setsar=1,fps=30`.
3. Mix: bed trimmed to length, `volume=0.28`, `sidechaincompress` keyed by the voice, `amix`, 0.01 s fades at
   head and tail, `loudnorm=I=-14:TP=-1.5:LRA=11`.
4. **Optional** zoom/blur pass, only with `--zoom-sell` (`--zoom-dir seam|mirror|reverse`, default `seam`).
   Runs AFTER the frame check in Step 8, never before.

### Step 8: QC (all three must pass)

1. **Spec check:** ffprobe shows 1080x1920 at 30 fps with an audio stream, and loudness is about -14 LUFS
   (commands in `references/loop-recipes.md`, section 5).
2. **Editor checklist** in `references/loop-mechanic.md`: clean loop line, first and last frame match, no audio
   pop, survives 3 watches.
3. **Frame check:** `python3 references/scripts/loop_frame_check.py final_prezoom.mp4 --threshold 0.90`. PASS when
   SSIM All is 0.90 or higher.

### Step 9: Save
Save `loop_script.json` in the run folder (shape in `references/loop-script-contract.md`). If the input was an
idea file, add one line to it pointing at the run folder.

## Run folder

`videos/loops/<YYYY-MM-DD>-<slug>/` in the current project:

```
script.md  SHOTS.md  PRODUCTION-LOG.md  loop_script.json  assets/  final.mp4
```

Scratch files go in `videos/loops/<YYYY-MM-DD>-<slug>/.tmp/` and can be deleted after QC passes.

## Modes

- **Interactive (default):** pauses at GATE 1, and again to approve the generated clips before assembly.
- **`--auto`:** still pauses at GATE 1. Runs everything after it without stopping.
- **`--yolo-credits`:** the only mode that skips GATE 1. Spends credits with no stop. Never a default.
- **`--one-breath`**, **`--voice-b <name>`**, **`--zoom-sell` / `--zoom-dir`:** see Steps 5 and 7.

## Out of scope

No publishing. No captions burned in. No second voice by default.
