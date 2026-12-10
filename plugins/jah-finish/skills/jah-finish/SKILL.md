---
name: jah-finish
description: "Finishing layer for a locked talking-head video cut. Runs AFTER graphics, B-roll and multicam, BEFORE captions. Adds a slight opening zoom in, sparing zoom cuts so no still talking-head stretch passes 2.0s, a zoom-out bookend on the final scene, and sound design mixed under the voice (hook riser, a paired sound per motion graphic, literal sounds), plus a reverb-throw tool for standalone voice clips. Triggers: finish this cut, apply zoom policy, add the hook punch, polish the cut before captions, jah-finish, add SFX to the rough cut, pattern-interrupt pass."
---

# jah-finish, the zoom and sound polish layer

**Runs after graphics, B-roll and multicam are placed. Runs before captions.** By the time this skill sees the
video, the cut is locked and every other visual interrupt is already burned in. This skill's only job is the last
polish layer: camera-feel zoom moves plus sound design. It never re-cuts, never re-times a joint, and never
re-processes the master voice track.

The exact numbers live in `references/zoom-policy.md`. If this file and that one disagree, fix this file.

## Before you place anything on screen

Every graphic, caption, title and overlay must sit inside the platform's safe area.

- If the project has a safe-zone file (default `video/safe-zones.md`), read it and use its boxes.
- If not, use the platform's current published guidance, and these rules of thumb for 9:16 Reels and Shorts: keep
  text out of the top and bottom bands where the app draws its own labels and captions, and remember the right side
  (about 15%) is covered by the like, comment and share buttons. That makes the safe area **asymmetric**: center
  readable items on the middle of the safe box, not on the middle of the frame.
- Where inside the box depends on where the speaker is in that shot. On macOS you can measure that with
  `scripts/subject_matte.py` (Apple Vision person segmentation).

---

## The zoom policy

Everything below shares ONE pattern-interrupt budget with multicam, B-roll and graphics: **one interrupt at a time,
never stacked.** A scene already covered by a graphic, a B-roll cutaway or a multicam angle change counts as
interrupted. It gets NO zoom, and it resets the still-stretch clock just as a punch would.

**(a) Hook move, first ~1 second only. Default is a slight zoom in.**
Shot 1 eases from **1.0x up to 1.08x** across the opening ~1 second, then HOLDS for the rest of the shot, so the push
never snaps back mid-shot. The hard cut to shot 2 hides the step. This is `--hook-style zoom-in`, the default.

Older option, `--hook-style pull-back`: shot 1 opens at **1.3x** and settles to **1.0x** across the first ~1 second.
Center locked at 0.5/0.5. This is the ONLY place a punch that large is allowed.

**(b) Sparing zoom cuts: 1.12x max, ~10-frame settle, only when needed.**
After the hook, a shot boundary gets a small punch **only when needed**: no stretch of still, front-facing talking
head may run longer than **~2.0 seconds** without an interrupt. When a still stretch would pass that budget, place a
small punch (peak **1.12x**, settling to 1.0x over **~10 frames**, center 0.5/0.5, zoom never below 1.0) at the
**nearest cut edge** to the 2.0s mark. If one shot has no inner cut edge and is longer than 2.0s, the punch lands at
its boundary anyway and the overrun is logged, never hidden. **Never a zoom wave on every shot**: one small settle-in
punch per chosen edge.

**(c) Bookend: the final scene zooms OUT, mirroring the opening.**
A zoom below 1.0 would show black edges, so the final shot **holds at 1.06x, then eases DOWN to 1.0x over its LAST
`min(20, floor(F/2))` frames** (F = the shot's frame count), landing on 1.0x on the last frame. The final shot never
gets a (b) punch; the bookend ease IS its interrupt.

**(d) Scenes covered by graphics, B-roll or multicam get no zoom, ever.** Feed their spans to `punch_policy.py` as
`occupied.json` so it skips them and treats them as budget resets.

**(e) One interrupt at a time.** A shot never gets a graphic AND a punch, or a punch AND a multicam angle change.

---

## Sound design rules

For talking promo videos these are always on: the hook riser fires on the hook, every motion graphic gets a paired
sound, anything with a natural sound gets that sound (money, a cash register), and every sound sits UNDER the voice.

- **Many sounds at once:** use `scripts/sfx_bed.py` (one pass, a real true-peak ceiling). Do not chain a dozen
  `sfx_peak_align.py` calls: its 0.5dB per-call growth cap can push a sound down until it is silent on a loud master
  and still print PASS.
- **Hook riser:** the user's riser file, default `assets/sfx/hook-rise.mp3` in the project (or `--sfx <path>`). It is
  trimmed to its rising part, its **peak lands on the first word**, mixed at **-12dB** under the master, video stream
  untouched (codec copy). See `scripts/hook_rise.py`.
- **One sound on one beat:** `scripts/sfx_peak_align.py` finds the sound's peak, centers it on the timestamp, mixes
  under the master (default -12dB). Pick a whoosh about as long as the zoom it rides (a 10-frame punch wants a short
  snappy whoosh, not a 2-second riser).
- **Reverb throw** (`scripts/reverb_throw.sh`): clean voice through the body, a wet tail on the last moment. For a
  **standalone voice clip only** (a VO line, a stinger), NEVER the master. Needs `sox`; if it is missing, the script
  prints the install command and exits without installing anything.

**Never touch the master voice level.** Every mixer here feeds the master in as input `[0:a]` at its own level and
only ADDS sounds under it. None of them re-limit or re-normalize the dialogue. A final loudness pass belongs to the
user's edit step, not this skill.

---

## Where it sits in the edit

```
rough cut (cut points and master audio locked)
  -> graphics and B-roll                [spans go into occupied.json]
  -> multicam (optional)                [more spans into occupied.json]
  -> jah-finish (THIS SKILL)            <- zooms and sound, reads occupied.json
  -> captions
  -> jah-video-qc
```

If graphics or multicam have not run yet, `punch_policy.py` still works: pass no `occupied.json` and it treats the
whole cut as talking head. Run it again after they land to get the real, shorter punch list.

## Project files it uses (defaults, all changeable)

| File | What it is |
|---|---|
| `transcript/cuts.json` | The cut list: `{"segments":[{"clip","start","end","transcript"}]}`. Segment lengths give the shot boundaries. |
| `transcript/words.json` | Word times: `{"clips":[{"words":[{"w","start","end"}]}]}`, in RAW clip time. |
| `occupied.json` | `{"intervals":[{"start":s,"end":e}]}` in output seconds: spans already covered by graphics, B-roll or multicam. |
| `assets/sfx/` | The user's sound files (hook riser, whooshes, clicks, literal sounds). |
| `video/safe-zones.md` | Optional safe-area boxes for the platforms the user posts to. |

---

## Scripts

### `scripts/punch_policy.py`

```
python3 punch_policy.py BASE.mp4 CUTS.json OUT.mp4 [--occupied OCCUPIED.json] [--dry-run]
    [--hook-style zoom-in|pull-back] [--hook-sec 1.0] [--budget-sec 2.0] [--punch-frames 10]
    [--bookend-cap-sec 2.0] [--scdet-threshold 3.0] [--scdet-tolerance 0.35] [--plan-out OUT.finish-plan.json]
```

- Runs ffmpeg `scdet` on `BASE.mp4` to find the real scene cuts and snaps each planned boundary to its nearest
  detected cut (prints the drift per boundary). Falls back to the planned time with a flag if no match is within
  tolerance, or for every boundary (with a WARN) if `scdet` fails.
- Prints, per boundary, PUNCH or SKIP and why. The last inner edge can never be PUNCH.
- Renders `OUT.mp4`: hook curve on shot 1, small punches at the chosen edges, bookend on the final shot, audio
  passed through unchanged. Frame size is read from `BASE.mp4`; an odd width or height is a hard error.
- `--dry-run` prints the plan, writes the plan JSON, and does not render.
- **Frame count in equals frame count out** is checked with `ffprobe -count_frames` after every render; the script
  **exits 1 if it fails**.
- Writes the zoom plan to `--plan-out` (default `<out>.finish-plan.json`). `jah-video-qc` reads it:

  ```json
  {"interrupts": [{"t": 0.0, "kind": "hook", "scale": 1.08},
                  {"t": 12.34, "kind": "punch", "scale": 1.12},
                  {"t": 45.6, "kind": "bookend", "scale": 1.06}],
   "hook_sec": 1.0, "covered": [{"start": 20.0, "end": 24.5}]}
  ```

### `scripts/hook_rise.py`

```
python3 hook_rise.py MASTER.mp4 WORDS.json OUT.mp4 --cuts CUTS.json [--sfx PATH] [--db -12]
    [--tail-pad 0.2] [--audio-codec pcm_s16le]
```

Finds the first word of the cut, trims the riser to its rising part, lines its peak up with that word, mixes it under
the master, and writes `OUT.mp4` with the video copied untouched.

**Always pass `--cuts` when the master was spliced from several segments** (a normal trimmed cut). Word times are in
RAW clip time; without `--cuts` they are treated as master time, which silently puts the sound in the wrong place.
`--sfx` defaults to the first `assets/sfx/hook-rise.mp3` found walking up from the script's folder.

### `scripts/sfx_peak_align.py`

```
python3 sfx_peak_align.py MASTER.mp4 SFX.(mp3|wav) TIMESTAMP_SEC OUT.mp4 [--db -12]
    [--peak-growth-cap-db 0.5] [--audio-codec pcm_s16le] [--max-attempts 15]
```

Places ONE sound so its peak lands on `TIMESTAMP_SEC`, mixed under the master, video copied. Lowers the sound (never
raises it) to keep the mix peak within the growth cap.

### `scripts/sfx_bed.py`

```
python3 sfx_bed.py MASTER.mp4 CUES.json OUT.mp4 [--ceiling-dbtp -1.0] [--audio-codec pcm_s16le]
```

`CUES.json`: `{"cues": [{"sfx": "assets/sfx/whoosh.mp3", "t": 23.45, "db": -18, "label": "price card"}]}`. `t` is
where the sound's PEAK lands. Builds one bed of all cues, then mixes it under the untouched master with a measured
true-peak ceiling.

### `scripts/reverb_throw.sh`

```
bash reverb_throw.sh IN.wav OUT.wav [THROW_SEC=0.7] [REVERB=78] [TAIL_PAD=4] [WET=1.0]
```

Standalone clips only, never the master. Checks for `sox` first.

### `scripts/subject_matte.py` (macOS only)

```
python3 subject_matte.py IN.mp4 OUT_MATTE.mp4 [--start 0] [--end 2.8] [--quality accurate|balanced|fast]
```

Makes a black and white matte of the speaker with Apple Vision, for placing a title behind their head. Needs
`numpy`, `Pillow` and `pyobjc-framework-Vision` / `pyobjc-framework-Quartz`. Use `accurate` for a face at 1080p.

---

## Verification (run before calling any output done)

1. `punch_policy.py` exits 0 (it checks frame count in vs out itself). Read the exit code, not just the printed PASS.
2. Read the printed punch plan: every punch has a reason tied to a real still stretch, short shots next to no
   overrun got no punch, and the last inner edge is never PUNCH. The plan JSON must match the printed plan.
3. `hook_rise.py` and `sfx_peak_align.py` exit 0 (output duration equals input; mix peak grows 0.5dB or less).
   Confirm `--cuts` was passed for a spliced master.
4. `reverb_throw.sh`: if `sox` is present, run it on a short clip and confirm the output exists; if `sox` is absent,
   report SKIPPED, not a failure.
5. Then hand the render to `jah-video-qc` for a full check.
