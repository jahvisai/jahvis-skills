# Sample output: jah-video-qc

What one QC run on a 46 second vertical reel gives you. Reports land in `outputs/qc/`.

## Files it makes

| File | What it is |
|---|---|
| `outputs/qc/qc-reel-04-finished.md` | The report below, for you to read. |
| `outputs/qc/qc-reel-04-finished.json` | The same report as data. |
| `outputs/qc/contact-sheet.png` | One frame every 2 seconds plus one after each cut. Gold border marks a cut. |

## `qc-reel-04-finished.md` (first run)

```markdown
# QC report: outputs/reel-04-finished.mp4

**Verdict: FAIL**

| check | status | detail |
|---|---|---|
| duration_vs_edl | PASS | render 46.012s vs EDL sum 46.000s (+12ms, tol 50ms) |
| frame_duplication | PASS | 0.41% duplicate frames (6/1380, gate FAIL>=8.0%) |
| freeze_runs | PASS | no freeze runs > 3 frames |
| black_frames | PASS | no black frames detected |
| loudness_lufs | FAIL | -17.2 LUFS outside band [-16,-12] (target -14.0) |
| loudness_true_peak | PASS | -4.10 dBTP <= -1.0 ceiling |
| loudness_voice_peak | WARN | -4.1 dBFS outside [-6,-5] (advisory; only applies to voice-only cuts) |
| static_talking_head | PASS | no static stretch > 2.0s (8 known interrupts used) |
| safe_zones | PASS | 23 frames sampled, no overlay content detected in excluded bands |
| safe_zones_reel_canonical | PASS | 23 frames sampled, no overlay content in the extra Reel bottom rows |
| content_presence | SKIP | skipped: framecheck.py not found (optional, not shipped with this skill) |
| overlay_safe_zones | SKIP | skipped: engine/layout.py not found from this checkout |
| audio_qa_delegation | SKIP | skipped: no job dir with transcript/cuts.json resolvable |
```

## What Claude does next

```
FAIL: loudness is -17.2 LUFS. Raising the mix 3 dB and exporting again.
Second run: Verdict PASS (10 PASS, 3 SKIP).
Contact sheet read. One judgment call for you: a blink lands right on the cut at 12.4s.
```

## The contact sheet

This is a real sheet from a test render (color bars, then a solid frame after the cut at 4.04s):

![Contact sheet from a test render](../assets/contact-sheet.png)
