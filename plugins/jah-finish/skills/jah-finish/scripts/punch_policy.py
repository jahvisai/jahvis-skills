#!/usr/bin/env python3
"""jah-finish v2 zoom policy: hook punch, sparing static-stretch punches, bookend.

Policy: ../SKILL.md and ../references/zoom-policy.md (exact numbers).

Usage:
    python3 punch_policy.py BASE.mp4 CUTS.json OUT.mp4 [--occupied OCCUPIED.json] [--dry-run]

CUTS.json is the rough-cut EDL, schema B: {"segments":[{"clip","start","end","transcript"}, ...]}.
Segment durations give the nominal shot boundaries in the OUTPUT (spliced) timeline: the cumulative
sum of segment durations, in order, is where each cut lands in BASE.mp4.

OCCUPIED.json (optional): {"intervals":[{"start":s,"end":e}, ...]} in output-timeline seconds,
spans already covered by graphics/B-roll/multicam. Those boundaries get no zoom and reset the
static-stretch clock, since a graphic is already an interrupt.

Anchoring: nominal cut times drift slightly from the actual rendered joints (encoder rounding).
This script runs ffmpeg's scdet filter over BASE.mp4 to find measured scene-cut times and snaps
each nominal boundary to its nearest measured hit within tolerance, printing the drift. A nominal
boundary with no scdet match within tolerance (common between two visually similar talking-head
shots) keeps its nominal time and is flagged as such, not silently guessed at.

Render technique: adapted from the bake-off's zoom_wave.py piecewise-lerp zoompan approach
(an earlier zoom-wave test script), which was proven frame-count-identical to BASE in
the original test run. This script keeps that per-shot cut/zoompan/concat/mux mechanism but
replaces the wave curves with the v2 policy's sparing, rule-driven curves (see build_curve below).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile

FPS = 30000 / 1001

HOOK_SCALE = 1.3        # pull-back peak (opt-in)
HOOK_IN_SCALE = 1.08    # zoom-IN target (the default)
PUNCH_SCALE = 1.12
BOOKEND_SCALE = 1.06
DEFAULT_HOOK_SEC = 1.0
DEFAULT_BUDGET_SEC = 2.0
DEFAULT_PUNCH_FRAMES = 10
DEFAULT_BOOKEND_CAP_SEC = 2.0
DEFAULT_SCDET_THRESHOLD = 3.0
DEFAULT_SCDET_TOLERANCE = 0.35


def sh(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode != 0:
        raise SystemExit(f"cmd failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


def duration(path):
    r = sh(["ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "csv=p=0", path])
    return float(r.stdout.strip())


def count_frames(path):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
            "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", path])
    return int(r.stdout.strip())


def probe_dimensions(path):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", path])
    w_s, h_s = r.stdout.strip().split("x")
    w, h = int(w_s), int(h_s)
    if w % 2 or h % 2:
        raise SystemExit(f"input {path} has odd dimensions {w}x{h}; zoompan/yuv420p require even "
                          f"width and height, refusing to guess a fix")
    return w, h


def load_cuts(cuts_path):
    data = json.load(open(cuts_path))
    segs = data["segments"]
    durs = [seg["end"] - seg["start"] for seg in segs]
    cum = []
    total = 0.0
    for d in durs:
        total += d
        cum.append(total)
    # cum[-1] is the nominal video total; interior edges are cum[:-1]
    return durs, cum


def load_occupied(path):
    if not path or not os.path.exists(path):
        return []
    data = json.load(open(path))
    ivs = data.get("intervals", [])
    return sorted(ivs, key=lambda x: x["start"])


def detect_scene_changes(base_path, threshold=DEFAULT_SCDET_THRESHOLD):
    """Run ffmpeg scdet over BASE.mp4, return sorted list of measured cut times (seconds).

    If the ffmpeg run itself fails (nonzero returncode), scdet produced no reliable data at all;
    warn loudly and return an empty list so every boundary falls back to its nominal time rather
    than anchoring against a partial/garbage stderr scrape.
    """
    r = subprocess.run(
        ["ffmpeg", "-i", base_path, "-vf",
         f"scdet=threshold={threshold}:sc_pass=1,metadata=print", "-an", "-f", "null", "-"],
        capture_output=True, text=True)
    if r.returncode != 0:
        print(f"WARN: ffmpeg scdet run failed (exit {r.returncode}); anchoring falls back to "
              f"NOMINAL cut times for every boundary. stderr tail:\n{r.stderr[-1000:]}")
        return []
    times = []
    for line in r.stderr.splitlines():
        if "lavfi.scd.time" in line and "=" in line:
            try:
                times.append(float(line.split("lavfi.scd.time=")[1].strip()))
            except (IndexError, ValueError):
                pass
    return sorted(set(times))


def anchor_boundaries(nominal_edges, measured, tolerance=DEFAULT_SCDET_TOLERANCE):
    """Snap each nominal interior edge to its nearest measured scdet hit within tolerance.

    Returns (anchored_edges, report) where report is a list of dicts with nominal/anchored/drift/
    matched, printed by the caller. Decision: anchor to MEASURED time when a match exists, not
    nominal; unmatched edges keep nominal and are flagged.
    """
    used = set()
    anchored = []
    report = []
    for nom in nominal_edges:
        best = None
        best_d = tolerance
        for m in measured:
            if m in used:
                continue
            d = abs(m - nom)
            if d <= best_d:
                best = m
                best_d = d
        if best is not None:
            used.add(best)
            anchored.append(best)
            report.append({"nominal": nom, "anchored": best, "drift": best - nom, "matched": True})
        else:
            anchored.append(nom)
            report.append({"nominal": nom, "anchored": nom, "drift": 0.0, "matched": False})
    return anchored, report


def occupied_covering(t, occupied):
    for iv in occupied:
        if iv["start"] <= t <= iv["end"]:
            return iv
    return None


def build_punch_plan(edges, hook_end, budget, occupied):
    """Greedy 'latest safe edge' scan: never let a static stretch exceed `budget` when an edge
    inside the budget exists; when none exists (a single shot longer than budget with no interior
    cut), punch at the first available edge and log the overrun rather than hide it.

    The LAST edge in `edges` is the interior boundary going into the final (bookend) shot. By
    doctrine the final shot never gets a budget-triggered punch, its bookend ease is its interrupt,
    so this function never assigns punch=True to that edge and never resets the static-stretch
    clock off of it: plan and render must agree by construction, not by render silently discarding
    a punch the plan claimed.

    Returns a list of dicts, one per interior edge, each with: edge (float), punch (bool),
    reason (str).
    """
    plan = []
    last_interrupt = hook_end
    pending_safe = None  # latest edge seen so far that is still within budget of last_interrupt

    i = 0
    n = len(edges)
    while i < n:
        e = edges[i]
        is_last_edge = (i == n - 1)
        occ = occupied_covering(e, occupied)
        if occ:
            if pending_safe is not None:
                plan.append({"edge": pending_safe, "punch": False,
                             "reason": f"within budget ({pending_safe - last_interrupt:.3f}s "
                                       f"since {last_interrupt:.3f}s), no interrupt needed"})
                pending_safe = None
            plan.append({"edge": e, "punch": False,
                         "reason": f"boundary falls inside occupied interval "
                                   f"[{occ['start']:.3f}-{occ['end']:.3f}] (graphics/B-roll/"
                                   f"multicam); already the interrupt, no zoom"})
            last_interrupt = max(occ["end"], e)
            i += 1
            continue

        gap = e - last_interrupt
        if gap <= budget:
            if pending_safe is not None:
                plan.append({"edge": pending_safe, "punch": False,
                             "reason": f"within budget ({pending_safe - last_interrupt:.3f}s "
                                       f"since {last_interrupt:.3f}s), no interrupt needed"})
            pending_safe = e
            i += 1
            continue

        # gap > budget: this edge alone would exceed the budget. Punch at the latest safe edge
        # if one exists (keeps every stretch within budget); otherwise this edge is the only
        # option and the overrun is unavoidable and logged.
        if pending_safe is not None:
            plan.append({"edge": pending_safe, "punch": True,
                         "reason": f"static stretch since {last_interrupt:.3f}s would exceed "
                                   f"{budget:.1f}s; placed at the latest edge still inside budget "
                                   f"({pending_safe - last_interrupt:.3f}s)"})
            last_interrupt = pending_safe
            pending_safe = None
            # re-evaluate the SAME edge against the new last_interrupt before advancing
            continue
        else:
            overrun = gap - budget
            if is_last_edge:
                plan.append({"edge": e, "punch": False,
                             "reason": f"final interior edge before the bookend shot; static "
                                       f"stretch since {last_interrupt:.3f}s would exceed "
                                       f"{budget:.1f}s (overrun +{overrun:.3f}s), but the final "
                                       f"shot never gets a budget-triggered punch by doctrine "
                                       f"(its own bookend ease is the interrupt); overrun logged, "
                                       f"not punched, clock not reset off this edge"})
                i += 1
                continue
            plan.append({"edge": e, "punch": True,
                         "reason": f"no cut edge available within the {budget:.1f}s budget since "
                                   f"{last_interrupt:.3f}s (single shot spans {gap:.3f}s with no "
                                   f"interior cut); punched here, overrun +{overrun:.3f}s"})
            last_interrupt = e
            i += 1
            continue

    if pending_safe is not None:
        plan.append({"edge": pending_safe, "punch": False,
                     "reason": f"within budget ({pending_safe - last_interrupt:.3f}s since "
                               f"{last_interrupt:.3f}s), no interrupt needed"})

    return plan


def piecewise(points, var):
    """Nested lerp if-chain over a frame variable. points = [(frame, z), ...] ascending.
    Adapted from bake-off harness/zoom_wave.py.
    Degenerate pairs (span < 0.001 frames) are dropped: the old 1e-6 guard rendered as
    the literal "0.000" through the :.3f format, a division-by-zero in ffmpeg's
    expression evaluator on sub-0.2s shots."""
    pts = [points[0]]
    for f, z in points[1:]:
        if f - pts[-1][0] >= 0.001:
            pts.append((f, z))
    if len(pts) < 2:
        return f"{points[-1][1]}"
    expr = f"{pts[-1][1]}"
    for (f0, z0), (f1, z1) in reversed(list(zip(pts, pts[1:]))):
        span = f1 - f0
        expr = f"if(lt({var},{f1:.3f}),lerp({z0},{z1},({var}-{f0:.3f})/{span:.3f}),{expr})"
    return expr


def build_curve_expr(F, role, hook_frames, punch_frames, bookend_cap_frames,
                     hook_style="zoom-in"):
    """z(on) expression for a shot of F frames, given its role.
    role in {"hook", "punch", "bookend", "flat"}. Center is always locked 0.5/0.5 by the caller's
    zoompan x/y expressions; z never goes below 1.0 anywhere.
    """
    if role == "hook":
        n = min(hook_frames, F - 1) if F > 1 else 0
        if hook_style == "zoom-in":
            # Default opening: a slight zoom in at the
            # beginning of the video. Ease UP from 1.0 to HOOK_IN_SCALE across the hook
            # window, then HOLD for the rest of shot 1, so the push never snaps back
            # mid-shot. The next shot begins at its own scale across a hard cut, which
            # absorbs the step.
            pts = [(0, 1.0), (round(n * 0.35), 1.03), (round(n * 0.7), 1.06),
                   (n, HOOK_IN_SCALE)]
            pts = sorted(set(pts))
            rise = piecewise(pts, "on")
            return f"if(lt(on,{n}),{rise},{HOOK_IN_SCALE})"
        # pull-back, the older opening. Kept reachable, no longer the default.
        pts = [(0, HOOK_SCALE), (round(n * 0.15), 1.13), (round(n * 0.35), 1.05),
               (round(n * 0.65), 1.01), (n, 1.0)]
        pts = sorted(set(pts))
        settle = piecewise(pts, "on")
        return f"if(lt(on,{n}),{settle},1.0)"
    if role == "punch":
        n = min(punch_frames, F - 1) if F > 1 else 0
        pts = [(0, PUNCH_SCALE), (round(n * 0.4), 1.04), (n, 1.0)]
        pts = sorted(set(pts))
        settle = piecewise(pts, "on")
        return f"if(lt(on,{n}),{settle},1.0)"
    if role == "bookend":
        # Bookend: the final shot HOLDS at 1.06x, then eases DOWN to 1.0x
        # over its LAST min(20, floor(F/2)) frames, landing exactly on 1.0x at the final frame
        # (mirrors the hook's opening framing). --bookend-cap-sec is an additional ceiling on that
        # ease window (in frames); at its default (2.0s) it never binds tighter than the 20-frame
        # doctrine cap. z never < 1.0, center locked by the caller's x/y exprs.
        if F <= 1:
            return f"{BOOKEND_SCALE}"
        n = max(1, min(bookend_cap_frames, 20, F // 2))
        ease_start = F - n
        pts = [(0, BOOKEND_SCALE), (ease_start, BOOKEND_SCALE), (F - 1, 1.0)]
        pts = sorted(set(pts))
        return piecewise(pts, "on")
    return "1.0"


def render(base, out, boundaries, roles, hook_sec, punch_frames, bookend_cap_sec,
           hook_style="zoom-in"):
    """boundaries: list of shot start/end pairs [(a0,b0), (a1,b1), ...] covering the whole video.
    roles: parallel list of role strings per shot.
    """
    total = duration(base)
    width, height = probe_dimensions(base)
    hook_frames = max(1, round(hook_sec * FPS))
    bookend_cap_frames = max(1, round(bookend_cap_sec * FPS))

    d = tempfile.mkdtemp()
    lst = os.path.join(d, "c.txt")
    with open(lst, "w") as L:
        for i, ((a, b), role) in enumerate(zip(boundaries, roles)):
            F = max(int(round((b - a) * FPS)), 2)
            expr = build_curve_expr(F, role, hook_frames, punch_frames, bookend_cap_frames,
                                    hook_style)
            p = os.path.join(d, f"{i:03d}.mp4")
            vf = (f"zoompan=z='{expr}':d=1:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
                  f":s={width}x{height}:fps=30000/1001,format=yuv420p")
            cmd = ["ffmpeg", "-y", "-nostdin", "-loglevel", "error",
                   "-ss", f"{a:.6f}", "-i", base]
            is_last = (i == len(boundaries) - 1)
            if not is_last:
                cmd += ["-t", f"{b - a:.6f}"]
            cmd += ["-vf", vf, "-an", "-c:v", "libx264", "-preset", "veryfast",
                    "-crf", "19", p]
            sh(cmd)
            L.write(f"file '{p}'\n")
    vid = os.path.join(d, "video.mp4")
    sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-f", "concat", "-safe", "0",
        "-i", lst, "-c", "copy", vid])
    # No -shortest: the video's summed segment durations can round to a few ms shorter than
    # BASE's reported duration (sub-frame container metadata noise, frame count still matches
    # exactly, see the count_frames check in main()). -shortest would trim the LAST audio frame
    # to match that noise and silently alter the master's tail. Keep audio bit-for-bit instead.
    sh(["ffmpeg", "-y", "-nostdin", "-loglevel", "error", "-i", vid, "-i", base,
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", out])
    return total


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                  formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("base")
    ap.add_argument("cuts")
    ap.add_argument("out")
    ap.add_argument("--occupied", default=None)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--hook-sec", type=float, default=DEFAULT_HOOK_SEC)
    ap.add_argument("--hook-style", choices=("zoom-in", "pull-back"),
                    default="zoom-in",
                    help="opening move. zoom-in (default) eases 1.0 -> "
                         "%.2fx and holds; pull-back is the older "
                         "%.1fx-settling-to-1.0 curve." % (HOOK_IN_SCALE, HOOK_SCALE))
    ap.add_argument("--budget-sec", type=float, default=DEFAULT_BUDGET_SEC)
    ap.add_argument("--punch-frames", type=int, default=DEFAULT_PUNCH_FRAMES)
    ap.add_argument("--bookend-cap-sec", type=float, default=DEFAULT_BOOKEND_CAP_SEC)
    ap.add_argument("--scdet-threshold", type=float, default=DEFAULT_SCDET_THRESHOLD)
    ap.add_argument("--scdet-tolerance", type=float, default=DEFAULT_SCDET_TOLERANCE)
    ap.add_argument("--plan-out", default=None,
                     help="where to write the final zoom plan JSON (cross-unit contract for the "
                          "QC harness: {\"interrupts\":[{\"t\",\"kind\",\"scale\"}],\"hook_sec\"}. "
                          "Defaults to <out>.finish-plan.json next to the output video. Written "
                          "even under --dry-run, since the plan is the ground truth regardless of "
                          "whether a render happened.")
    args = ap.parse_args()

    durs, nominal_cum = load_cuts(args.cuts)
    nominal_edges = nominal_cum[:-1]
    n_shots = len(durs)
    print(f"jah-finish punch_policy: {n_shots} shots, {len(nominal_edges)} interior cut edges "
          f"(nominal EDL total {nominal_cum[-1]:.4f}s)")

    measured = detect_scene_changes(args.base, args.scdet_threshold)
    print(f"scdet (threshold={args.scdet_threshold}): {len(measured)} measured scene-change "
          f"times: {[round(m, 4) for m in measured]}")

    anchored_edges, anchor_report = anchor_boundaries(nominal_edges, measured, args.scdet_tolerance)
    print("\nAnchoring (measured overrides nominal within "
          f"{args.scdet_tolerance:.2f}s tolerance):")
    for r in anchor_report:
        if r["matched"]:
            print(f"  nominal {r['nominal']:.4f}s -> measured {r['anchored']:.4f}s "
                  f"(drift {r['drift']:+.4f}s)")
        else:
            print(f"  nominal {r['nominal']:.4f}s -> NO scdet match within tolerance, "
                  f"using nominal")

    real_total = duration(args.base)
    print(f"\nBASE.mp4 measured duration: {real_total:.4f}s (nominal EDL total "
          f"{nominal_cum[-1]:.4f}s, diff {real_total - nominal_cum[-1]:+.4f}s)")

    occupied = load_occupied(args.occupied)
    if occupied:
        print(f"\nOccupied intervals loaded: {occupied}")
    else:
        print("\nNo occupied intervals (graphics/B-roll/multicam) supplied; treating the whole "
              "cut as talking-head for this run.")

    # Single-sourced effective hook seconds: this is the ONE value that both the punch-budget
    # clock (build_punch_plan's start point) and the render's actual hook zoom curve use. Two
    # separate computations here previously drifted (plan used this clamp, render used the raw
    # --hook-sec), so plan and render could disagree about where the hook settles.
    hook_end = min(args.hook_sec, anchored_edges[0] * 0.9) if anchored_edges else args.hook_sec
    plan = build_punch_plan(anchored_edges, hook_end, args.budget_sec, occupied)

    print(f"\nPunch plan (hook_end={hook_end:.3f}s, budget={args.budget_sec:.1f}s):")
    print(f"  shot 0 [0.000-{anchored_edges[0] if anchored_edges else real_total:.4f}s]: HOOK "
          f"(" + (f"1.0x -> {HOOK_IN_SCALE}x zoom IN over first {hook_end:.3f}s, then holds"
                  if args.hook_style == "zoom-in"
                  else f"{HOOK_SCALE}x -> 1.0x pull-back over first {hook_end:.3f}s") + ")")
    shot_bounds = [0.0] + anchored_edges + [real_total]
    for idx, item in enumerate(plan):
        tag = "PUNCH" if item["punch"] else "SKIP "
        print(f"  edge {item['edge']:.4f}s: {tag}  {item['reason']}")

    print(f"\n  shot {n_shots - 1} [{shot_bounds[-2]:.4f}-{shot_bounds[-1]:.4f}s]: BOOKEND "
          f"({BOOKEND_SCALE}x -> 1.0x, zoom-out mirroring the hook)")

    # shot-duration sanity table
    print("\nShot durations vs 2.0s budget (for spot-checking 'no punch under 2s'):")
    for i in range(len(shot_bounds) - 1):
        a, b = shot_bounds[i], shot_bounds[i + 1]
        print(f"  shot {i}: {a:.4f}-{b:.4f}s ({b - a:.3f}s)")

    punched_edges = {round(item["edge"], 4) for item in plan if item["punch"]}
    roles = []
    for i in range(n_shots):
        if i == 0:
            roles.append("hook")
        elif i == n_shots - 1:
            roles.append("bookend")
        elif round(shot_bounds[i], 4) in punched_edges:
            roles.append("punch")
        else:
            roles.append("flat")
    print(f"\nRoles per shot: {roles}")

    # Cross-unit contract: write the final zoom plan as JSON, ground truth for the QC harness.
    # Built from the SAME `plan`/`roles`/`hook_end` used for both the printed report above and
    # (unless --dry-run) the render below, so this file matches the rendered punch set exactly.
    interrupts = [{"t": 0.0, "kind": "hook",
                   "scale": HOOK_IN_SCALE if args.hook_style == "zoom-in" else HOOK_SCALE}]
    for item in plan:
        if item["punch"]:
            interrupts.append({"t": item["edge"], "kind": "punch", "scale": PUNCH_SCALE})
    interrupts.append({"t": shot_bounds[-2], "kind": "bookend", "scale": BOOKEND_SCALE})
    plan_out_path = args.plan_out or (args.out + ".finish-plan.json")
    with open(plan_out_path, "w") as f:
        # `covered` carries the occupied intervals THROUGH to QC: jah-video-qc's
        # static-talking-head check reads it, so a scene covered by a full-frame graphic
        # is not flagged as a still stretch. Additive key, no consumer breaks.
        json.dump({"interrupts": interrupts, "hook_sec": hook_end,
                   "covered": [{k: iv[k] for k in ("start", "end", "kind") if k in iv}
                               for iv in occupied]}, f, indent=2)
    print(f"\nZoom plan written: {plan_out_path}")

    if args.dry_run:
        print("\n--dry-run: no render performed.")
        return

    boundaries = list(zip(shot_bounds[:-1], shot_bounds[1:]))
    render(args.base, args.out, boundaries, roles, hook_end, args.punch_frames,
           args.bookend_cap_sec, hook_style=args.hook_style)

    in_frames = count_frames(args.base)
    out_frames = count_frames(args.out)
    frames_ok = in_frames == out_frames
    print(f"\nRendered {args.out}")
    print(f"Frame count check: in={in_frames} out={out_frames} "
          f"{'PASS' if frames_ok else 'FAIL'}")
    if not frames_ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
