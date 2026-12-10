# Contract: `loop_script.json`

Every run saves `loop_script.json` in the run folder (`videos/loops/<YYYY-MM-DD>-<slug>/`). It records how the
loop works so the video can be re-cut later, and so a jah-hook-engine idea file can point to it.

## Shape

Pretty-printed JSON, UTF-8:

```json
{
  "method": "1c",
  "loop_hook": "the final spoken loop line, post-LOOP SPLIT half",
  "open_line": "what plays first in the assembled video",
  "end_line": "what plays last in the assembled video (the relocated fragment)",
  "how_it_loops": "one-line description of the mechanic used (dialogue-bridge, comma-bridge, or extraction)",
  "clip_names": {
    "perfect_loop": "filename of the loop-point Seedance clip (SKILL.md Step 3, generation 1)",
    "body": "filename of the B clone-cut body clip (generation 2)",
    "cover": "filename of the wide title-reveal clip (generation 3)"
  },
  "skit": {
    "characters": {"a": "black shirt, setup + loop line", "b": "white shirt, clone-cut, escalation + bridge line"},
    "split_marker": "[LOOP SPLIT]",
    "loop_point_clip": "filename of the single continuous clip containing the split (must equal clip_names.perfect_loop)",
    "split_seconds": 4.2,
    "cuts": 8,
    "generations": 3,
    "voice_b": "pitch-shift" 
  }
}
```

## Rules

1. **The six canonical keys are mandatory and never renamed:** `method`, `loop_hook`,
   `open_line`, `end_line`, `how_it_loops`, `clip_names` (with its three sub-keys
   `perfect_loop`, `body`, `cover`). Any future loop method (1a, 1b, or a new one) writes these
   same six keys; only their values change.
2. **`method` is always `"1c"` for this skill's default flow.** If Step 1 chose 1a or 1b instead
   of the skit default, `method` is `"1a"` or `"1b"` and the additive `skit` object is omitted
   entirely (it only applies to the two-hander dialogue-bridge case).
3. **The `skit` object is additive, never replacing the six canonical keys.** It carries
   two-hander-specific metadata: `characters`, `split_marker` (always the literal string
   `"[LOOP SPLIT]"`), `loop_point_clip` (must match `clip_names.perfect_loop`), `split_seconds`
   (the numeric split point used in `references/loop-recipes.md` step 1), `cuts` (integer, the
   8-cut arc count or the actual count if it deviates), `generations` (integer, normally 3), and
   `voice_b` (either `"pitch-shift"` for the default clone or the ElevenLabs voice id name when
   `--voice-b` was used, never the id value itself, refer to it by name only).
4. **Local file only.** This skill writes nothing to any database or outside service.
5. **Existing work is never clobbered.** If the run folder already has a `loop_script.json` from a
   prior run (for example a 1a extraction reusing an earlier skit), overwrite only after the new
   run supersedes it; do not merge two different runs' JSON into one malformed blob.

## Example: writing the file

```python
import json
loop = {
        "method": "1c",
        "loop_hook": "AI isn't coming for your job, it's coming for your to-do list.",
        "open_line": "AI isn't coming for your job, it's coming for your to-do list.",
        "end_line": "I said",
        "how_it_loops": "dialogue-bridge: B asks A to repeat themselves, A's answer is the loop line",
        "clip_names": {
            "perfect_loop": "gen1_loop_point.mp4",
            "body": "gen2_b_bodyshot.mp4",
            "cover": "gen3_wide_title.mp4",
        },
        "skit": {
            "characters": {"a": "black shirt, setup + loop line", "b": "white shirt, clone-cut, escalation + bridge line"},
            "split_marker": "[LOOP SPLIT]",
            "loop_point_clip": "gen1_loop_point.mp4",
            "split_seconds": 4.2,
            "cuts": 8,
            "generations": 3,
            "voice_b": "pitch-shift",
        },
}
with open("loop_script.json", "w") as f:
    json.dump(loop, f, indent=2)
```
