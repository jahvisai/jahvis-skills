# Zoom policy, the exact numbers

This is the numbers table behind `SKILL.md`. If you change a number here, change the matching flag default in
`scripts/punch_policy.py` too.

## The constraints

- Zoom is sparing and rule-driven. A zoom wave on every shot looks bad; it was tested and dropped.
- The opening move runs in the first ~1 second only.
- No stretch of still, front-facing talking head runs longer than ~2 seconds.
- The final scene gets a slight zoom out that mirrors the opening framing.
- Zooms, multicam angles, graphics and B-roll share one pattern-interrupt budget: one interrupt at a time, never
  stacked.

## Numbers table

| Moment | Scale start | Scale end | Window | Center | Notes |
|---|---|---|---|---|---|
| Hook, default (`--hook-style zoom-in`) | 1.00x | 1.08x (held) | first ~1.0s | 0.5/0.5 hard lock | Eases in, then holds for the rest of shot 1. The hard cut to shot 2 hides the step. |
| Hook, older option (`--hook-style pull-back`) | 1.30x | 1.00x | first ~1.0s | 0.5/0.5 hard lock | The only place a punch this large is allowed. |
| Sparing zoom cut (budget-triggered) | 1.12x | 1.00x | ~10 frames | 0.5/0.5 hard lock | Placed at the nearest cut edge to the 2.0s mark. One punch per chosen edge, not a wave. |
| Bookend (final shot) | 1.06x (held) | 1.00x | last `min(20, floor(F/2))` frames (F = the shot's frame count) | 0.5/0.5 hard lock | Reads as a zoom out while never showing black edges (zoom never below 1.0). Never gets a budget punch. |
| Scene covered by graphics, B-roll or multicam | no zoom | no zoom | whole covered span | n/a | Already the interrupt. Resets the still-stretch clock. |

## The 2.0s still-talking-head budget, step by step

1. Start the clock at the end of the hook window (~1.0s into shot 1).
2. Walk the cut edges (shot boundaries) in order.
3. If an edge falls inside an occupied interval (graphics, B-roll, multicam), no punch there; reset the clock to the
   end of that interval.
4. Otherwise, if the time since the last interrupt would pass 2.0s by the NEXT edge, place a punch at the edge
   nearest the 2.0s mark. A single shot longer than 2.0s with no inner cut cannot be split; its overrun is measured
   and printed, not hidden.
5. Reset the clock to the punch's edge and continue.
6. The final shot never gets a budget punch. Its bookend ease is its interrupt.

## Shared budget with multicam, B-roll and graphics

`punch_policy.py` takes `occupied.json` so the shared budget is enforced by the script: feed it every graphics,
B-roll and multicam span before you compute the plan. A shot that already has a graphic never also gets a zoom, and
the clock resets at the occupied span's edges.

## Read the plan before you ship

`punch_policy.py` prints which edges got a punch, why, and any overrun. Claude reads and judges that plan before the
render goes to the user, instead of rendering blind. `jah-video-qc` reads the same plan file afterward.
