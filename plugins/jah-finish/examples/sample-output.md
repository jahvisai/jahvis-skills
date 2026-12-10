# Sample output: jah-finish

What one run on a 46 second talking-head reel gives you.

## Files it makes

| File | What it is |
|---|---|
| `outputs/reel-04-zoom.mp4` | The cut with the hook zoom, punches and bookend. Same frame count as the input. |
| `outputs/reel-04-zoom.mp4.finish-plan.json` | The zoom plan. jah-video-qc reads it. |
| `cues.json` | Every sound cue, its time and level. |
| `outputs/reel-04-finished.mp4` | The final render with zooms and sounds, ready for captions. |

## The printed punch plan

```
  shot 0 [0.000-2.710s]: HOOK (1.0x -> 1.08x zoom IN over first 1.000s, then holds)
  edge 2.710s: PUNCH  static stretch since 1.000s would exceed 2.0s; placed at the latest edge still inside budget (1.710s)
  edge 3.420s: SKIP   within budget (0.710s since 2.710s), no interrupt needed
  edge 4.650s: PUNCH  static stretch since 2.710s would exceed 2.0s; placed at the latest edge still inside budget (1.940s)
  edge 21.300s: SKIP   boundary falls inside occupied interval [20.000-24.500] (graphics/B-roll/multicam); already the interrupt, no zoom
  ...
  shot 14 [42.100-46.000s]: BOOKEND (1.06x -> 1.0x, zoom-out mirroring the hook)

Frame count check: in=1380 out=1380 PASS
```

## The zoom plan file

```json
{
  "interrupts": [
    {"t": 0.0, "kind": "hook", "scale": 1.08},
    {"t": 2.71, "kind": "punch", "scale": 1.12},
    {"t": 4.65, "kind": "punch", "scale": 1.12},
    {"t": 42.1, "kind": "bookend", "scale": 1.06}
  ],
  "hook_sec": 1.0,
  "covered": [{"start": 20.0, "end": 24.5}]
}
```

## The sound cue list

```json
{"cues": [
  {"sfx": "assets/sfx/whoosh-short.mp3", "t": 2.71, "db": -18, "label": "punch 1"},
  {"sfx": "assets/sfx/whoosh-short.mp3", "t": 4.65, "db": -18, "label": "punch 2"},
  {"sfx": "assets/sfx/pop.mp3", "t": 20.0, "db": -16, "label": "price card in"},
  {"sfx": "assets/sfx/cash-register.mp3", "t": 22.6, "db": -14, "label": "says 'paid'"}
]}
```

## Final report

```
Zooms: hook zoom in, 6 punches, bookend. 1 edge skipped (graphic).
Sounds: riser on the first word (0.42s), 8 cues under the voice, true peak -1.4 dBTP.
Voice track level: unchanged.
Cut points: unchanged.
Next: add captions, then run /jah-video-qc.
```
