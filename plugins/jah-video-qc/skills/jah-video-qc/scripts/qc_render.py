#!/usr/bin/env python3
"""qc_render.py -- single-render QC. Deterministic checks, PASS/FAIL/WARN/SKIP, json + markdown
report.

Usage:
  uv run --python 3.12 --with numpy --with pillow python qc_render.py RENDER.mp4 \\
      [--edl cuts.json] [--interrupts finish-plan.json] [--job-dir DIR] [--out-dir DIR] \\
      [--calm-thresh 6] [--spike-thresh 20.6] [--min-static 2.0] \\
      [--dup-thresh 8] [--ydif-thresh 0.08]

Checks (see SKILL.md for the gate table):
  a. duration vs expected EDL sum (tolerance 50ms)
  b. frame-duplication rate via signalstats YDIF (default threshold: FAIL >= 8%)
  c. freeze runs > 3 frames (ffmpeg freezedetect)
  d. black/near-black frames outside intended gaps (ffmpeg blackdetect)
  e. loudness gates: integrated LUFS in [-16,-12] target -14 (hard gate); true peak <= -1
     dBTP after music and -5..-6 dBFS peak on voice-only cuts (both WARN-only, profile unknown)
  f. STATIC-TALKING-HEAD RULE (no still stretch over 2.0s): motion-based, see qc_lib.static_runs.
     Ground-truth interrupts (jah-finish's <render>.finish-plan.json, or --interrupts) take
     priority as known-good breakpoints; motion-spike detection is the fallback for anything
     ground truth doesn't cover.
  g. safe zones: edge-density heuristic in top 200px / bottom 300px bands (WARN only; SKIP on
     non-9:16 renders, not applicable there)
  h. audio-qa.py delegation when the render belongs to a job with transcript/cuts.json (SKIP
     when no job dir resolves)
  i. content-presence delegation to the video repo's framecheck gate: one beat per --edl
     segment, FAILs on a dead panel, letterbox/unfilled canvas, or a frozen run within a beat
     (SKIP when no --edl given, or the video repo is not checked out alongside this one)

Statuses: PASS, WARN, FAIL, or SKIP (a check that legitimately does not apply to this render,
e.g. safe zones on a non-vertical render). SKIP is neutral for the overall verdict -- it never
blocks a PASS the way a WARN does, so a clean render with only inapplicable checks still PASSes.

Exit code: 0 always (report the verdict, do not crash the caller) unless a hard tooling error
(missing ffmpeg, unreadable file) makes the QC itself impossible -- that raises.
"""
import argparse
import json
import datetime
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import qc_lib as L


def check_duration(info, edl_segs, tol=0.05):
    if edl_segs is None:
        return {"id": "duration_vs_edl", "status": "WARN", "detail": "no --edl given, skipped"}
    expected = L.edl_total_s(edl_segs)
    actual = info["duration_s"]
    delta = actual - expected
    status = "PASS" if abs(delta) <= tol else "FAIL"
    return {"id": "duration_vs_edl", "status": status,
            "detail": f"render {actual:.3f}s vs EDL sum {expected:.3f}s ({delta*1000:+.0f}ms, tol {tol*1000:.0f}ms)",
            "actual_s": actual, "expected_s": round(expected, 3), "delta_ms": round(delta * 1000, 1)}


def check_frame_dup(render, dup_thresh, ydif_thresh):
    m = L.frame_dup_rate(render, ydif_thresh=ydif_thresh)
    status = "FAIL" if m["dup_rate_pct"] >= dup_thresh else "PASS"
    return {"id": "frame_duplication", "status": status,
            "detail": f"{m['dup_rate_pct']}% duplicate frames ({m['dup_frames']}/{m['total_frames']}, "
                      f"gate FAIL>={dup_thresh}%)", **m}


# A held motion graphic is not a stalled render. freezedetect at -60dB trips on about a
# quarter of one grey level, and a full-frame graphic between its own beats moves less than
# that: MEASURED 2026-09-02, the already-approved g5-cta card composited over black
# produces 3 freeze runs of its own. The check never caught this before only because these
# cards have always sat over live footage, which moves whether the graphic does or not.
#
# So a run wholly inside a `covered` interval (the same credit the
# static-talking-head check gives) is excused, but ONLY up to a limit. Half a second of a
# genuinely motionless frame is a defect even for a graphic, and a stalled encoder inside a
# graphic window is exactly the thing this check exists to catch, so anything at or over
# COVERED_FREEZE_MAX still FAILs and is labelled as such. The gate can still go red inside
# a covered span; it just no longer goes red for a card holding a pose.
COVERED_FREEZE_MAX = 0.5


def check_freeze(render, fps, covered=None):
    runs = L.freeze_runs(render, min_frames=3, fps=fps)
    cov = [(c["start"], c["end"]) if isinstance(c, dict) else (c[0], c[1])
           for c in (covered or [])]

    def excused(r):
        return (r["duration"] < COVERED_FREEZE_MAX
                and any(a <= r["start"] and r["end"] <= b for a, b in cov))

    hard = [r for r in runs if not excused(r)]
    soft = [r for r in runs if excused(r)]
    status = "FAIL" if hard else "PASS"
    if not runs:
        detail = "no freeze runs > 3 frames"
    else:
        parts = []
        if hard:
            parts.append("; ".join(f"{r['start']:.2f}-{r['end']:.2f}s ({r['duration']:.2f}s)"
                                   for r in hard))
        if soft:
            parts.append(f"[{len(soft)} short hold(s) inside a covered graphic span "
                         f"excused, longest {max(r['duration'] for r in soft):.2f}s, "
                         f"limit {COVERED_FREEZE_MAX}s]")
        detail = "  ".join(parts) if parts else "no freeze runs > 3 frames"
    return {"id": "freeze_runs", "status": status, "detail": detail,
            "runs": hard, "excused_runs": soft}


def check_black(render):
    runs = L.black_runs(render)
    hard = [r for r in runs if r["duration"] >= 0.2]
    soft = [r for r in runs if r["duration"] < 0.2]
    if hard:
        status = "FAIL"
        detail = "unexplained black >=0.2s: " + "; ".join(
            f"{r['start']:.2f}-{r['end']:.2f}s" for r in hard)
    elif soft:
        status = "WARN"
        detail = "brief black blips (<0.2s), likely a hard-cut frame boundary artifact: " + \
                 "; ".join(f"{r['start']:.2f}-{r['end']:.2f}s" for r in soft)
    else:
        status = "PASS"
        detail = "no black frames detected"
    return {"id": "black_frames", "status": status, "detail": detail, "runs": runs}


def check_loudness(render):
    m = L.audio_metrics(render)
    lufs_status, lufs_detail = L.lufs_gate(m)
    tp_status, tp_detail = L.true_peak_gate(m)
    vp_status, vp_detail = L.voice_peak_gate(m)
    return [
        {"id": "loudness_lufs", "status": lufs_status, "detail": lufs_detail, **m},
        {"id": "loudness_true_peak", "status": tp_status, "detail": tp_detail},
        {"id": "loudness_voice_peak", "status": vp_status, "detail": vp_detail},
    ]


def check_static_talking_head(render, calm_thresh, spike_thresh, min_static, breakpoints,
                               interrupts, motion_fps=6, covered=None):
    """breakpoints: EDL cut times (output-timeline seconds). interrupts: ground-truth events
    from jah-finish's finish-plan.json ({"t":seconds,"kind":...}), always fed in ON TOP of the
    EDL/motion-spike breakpoints as guaranteed-real interrupts, not a replacement for the
    motion-spike fallback (which stays active for anything the plan doesn't cover, e.g. a render
    with no finish-plan.json at all). Also reports which ground-truth interrupts actually
    "credited" -- fell inside a span that would otherwise have FAILed the gate -- so the report
    shows the ground-truth data is doing real work, not just being loaded unused."""
    series = L.motion_series(render, fps=motion_fps)
    interrupt_times = sorted({round(i["t"], 4) for i in interrupts if "t" in i})

    # Baseline: what would this render score WITHOUT the ground-truth interrupts (EDL +
    # motion-spike fallback only)? Used solely to determine which interrupts were "credited".
    baseline_runs = L.static_runs(series, calm_thresh=calm_thresh, breakpoints=breakpoints,
                                   min_run=min_static, spike_thresh=spike_thresh, fps=motion_fps)

    all_breakpoints = sorted(set(breakpoints) | set(interrupt_times))
    runs = L.static_runs(series, calm_thresh=calm_thresh, breakpoints=all_breakpoints,
                          min_run=min_static, spike_thresh=spike_thresh, fps=motion_fps,
                          covered=covered)

    credited = [i for i in interrupts if "t" in i and
                any(r["start"] <= i["t"] <= r["end"] for r in baseline_runs)]
    credited_covered = [c for c in (covered or []) if
                        any(not (c["end"] < r["start"] or c["start"] > r["end"])
                            for r in baseline_runs)]

    if runs:
        # The EDL cuts are this check's PRIMARY breakpoints; the interrupts file only adds
        # to them. Run without --edl and every joint in the cut disappears, so ordinary
        # dialogue reads as one long static stretch and the check invents FAILs that a
        # complete invocation does not produce. Measured 2026-09-01 on a render that
        # scores PASS with --edl and three FAILs without it, same file, same interrupts.
        # Degrade honestly rather than accusing the render of a defect in the command.
        if not breakpoints:
            status = "WARN"
            detail = (f"inconclusive: no --edl given, so this check had no cut breakpoints and "
                      f"read {len(runs)} stretch(es) as static. Re-run with --edl <cuts.json> "
                      f"before believing this: " +
                      "; ".join(f"{r['start']:.2f}-{r['end']:.2f}s" for r in runs))
            runs = []
        else:
            status = "FAIL"
            detail = f"{len(runs)} static stretch(es) > {min_static}s with no cut/zoom interrupt: " + \
                     "; ".join(f"{r['start']:.2f}-{r['end']:.2f}s (mean {r['mean_motion']:.1f})" for r in runs)
    else:
        status = "PASS"
        detail = f"no static talking-head stretch exceeds {min_static}s uninterrupted (calm<{calm_thresh})"
    if credited:
        detail += f" [{len(credited)} ground-truth interrupt(s) credited: " + \
                  "; ".join(f"{i['t']:.2f}s {i.get('kind', '?')}" for i in credited) + "]"
    if credited_covered:
        detail += f" [{len(credited_covered)} covered interval(s) credited: " + \
                  "; ".join(f"{c['start']:.2f}-{c['end']:.2f}s {c.get('kind', '?')}"
                            for c in credited_covered) + "]"
    mean_all = round(sum(s for _, s in series) / len(series), 2) if series else 0.0
    max_all = round(max((s for _, s in series), default=0.0), 2)
    return {"id": "static_talking_head", "status": status, "detail": detail,
            "runs": runs, "mean_motion": mean_all, "max_motion": max_all,
            "interrupts_used": interrupt_times, "credited_interrupts": credited}, runs


def _load_layout():
    """An optional placement module (engine/layout.py) found by walking up from this script."""
    import sys as _sys
    from pathlib import Path as _P
    here = _P(__file__).resolve()
    cands = [p / "engine" for p in here.parents]
    for c in cands:
        if (c / "layout.py").exists():
            if str(c) not in _sys.path:
                _sys.path.insert(0, str(c))
            import layout                                            # noqa: PLC0415
            return layout
    return None


def check_overlay_safe_zones(job_dir, info):
    """The safe-zone check that can actually FAIL, because it measures BUILT elements.

    The other two safe-zone checks in this file read raw pixels of the finished render and
    guess from edge density, so they fire on a bookshelf and are WARN-only. This one reads
    the geometry the job actually built: the alpha bounding box of every rendered graphic,
    and the caption block's own placement manifest. Geometry cannot be a false positive.

    It is stricter than "inside the safe box" on purpose: a logo 9px inside the Reel right
    exclusion still reads as touching. The bar is layout.key_visual_box(), the safe box minus a
    clearance, and everything the pipeline places is placed against that same rectangle.
    """
    layout = _load_layout()
    if layout is None:
        return {"id": "overlay_safe_zones", "status": "SKIP",
                "detail": "skipped: engine/layout.py not found from this checkout"}
    if job_dir is None:
        return {"id": "overlay_safe_zones", "status": "SKIP",
                "detail": "skipped: no job dir, so no built overlay assets to measure "
                          "(pass --job-dir)"}
    W, H = info["width"], info["height"]
    job = Path(job_dir)
    elements, unmeasured = {}, []

    for asset in sorted(job.glob("graphics/render/*.mov")) + \
            sorted(job.glob("graphics/render/*.png")):
        box = L.overlay_alpha_box(str(asset))
        if box is None:
            unmeasured.append(asset.name)
        else:
            elements[asset.stem] = layout.Box(*box)

    # jah-captions writes the manifest beside its OUTPUT, which is work/ mid-chain and
    # outputs/ on a direct render. Look in both rather than silently measuring no captions.
    man = next((m for m in (job / "outputs" / "captions-placement.json",
                            job / "work" / "captions-placement.json") if m.exists()),
               job / "outputs" / "captions-placement.json")
    if man.exists():
        u = json.load(open(man))["union"]
        elements["captions"] = layout.Box(u["x0"], u["y0"], u["x1"], u["y1"])

    if not elements:
        return {"id": "overlay_safe_zones", "status": "SKIP",
                "detail": f"skipped: no built overlay assets found under {job}/graphics/render "
                          "and no captions-placement.json"}

    key = layout.key_visual_box(W, H, "reel")
    bad = layout.violations(W, H, elements, "reel")
    if bad:
        detail = (f"{len(bad)} of {len(elements)} built element(s) break the key-visual box "
                  f"{key.as_tuple()} at {W}x{H} (Reel exclusions from the shared safezone "
                  f"module, plus a {layout.KEY_CLEARANCE_FRAC:.1%} clearance): " +
                  "; ".join(f"{n} {b.as_tuple()} {', '.join(e)}" for n, b, e in bad))
        status = "FAIL"
    else:
        worst = min(((min(b.x0 - key.x0, key.x1 - b.x1, b.y0 - key.y0, key.y1 - b.y1), n)
                     for n, b in elements.items()), default=(0, "?"))
        detail = (f"all {len(elements)} built element(s) inside the key-visual box "
                  f"{key.as_tuple()}; tightest is {worst[1]} with {worst[0]}px to spare")
        status = "PASS"
    if unmeasured:
        detail += f" [no key visual measured in: {', '.join(unmeasured)}]"
    return {"id": "overlay_safe_zones", "status": status, "detail": detail}

def check_safe_zones(render, info):
    """Returns a list of one or two check dicts: this repo's own local device-chrome check,
    plus (when the two rules disagree) an additional cross-check against the canonical Reel
    exclusion carried by the shared safezone module. See qc_lib.py's module-level note next to
    canonical_reel_delta_samples() for why these are separate checks rather than one merged rule."""
    w, h = info["width"], info["height"]
    if abs(w / h - 9 / 16) > 0.05:
        return [{"id": "safe_zones", "status": "SKIP",
                 "detail": f"skipped: {w}x{h} is not ~9:16, safe-zone bands are short-form-vertical only"}]
    samples = L.safe_zone_samples(render, w, h, every_s=2.0)
    hits = [(t, top, bot) for t, top, bot in samples
            if top > L.EDGE_WARN_THRESH or bot > L.EDGE_WARN_THRESH]
    if hits:
        status = "WARN"
        detail = f"{len(hits)}/{len(samples)} sampled frames show edge content in the excluded " \
                 f"top-200px/bottom-300px bands (approximate heuristic): " + \
                 "; ".join(f"{t:.1f}s" for t, _, _ in hits[:10])
    else:
        status = "PASS"
        detail = f"{len(samples)} frames sampled, no overlay content detected in excluded bands"
    checks = [{"id": "safe_zones", "status": status, "detail": detail}]

    delta = L.canonical_reel_delta_samples(render, w, h, every_s=2.0)
    if delta:
        delta_hits = [(t, edge) for t, edge in delta if edge > L.EDGE_WARN_THRESH]
        if delta_hits:
            extra_status = "WARN"
            extra_detail = (
                f"{len(delta_hits)}/{len(delta)} sampled frames show edge content between this "
                f"skill's local bottom band and the canonical Reel bottom exclusion "
                f"({L.CANONICAL_REEL_BOT_FRAC:.0%} of the canvas): " + "; ".join(f"{t:.1f}s" for t, _ in delta_hits[:10]) +
                ". This content clears the local rule but Instagram's own Reel UI can still "
                "cover it."
            )
        else:
            extra_status = "PASS"
            extra_detail = (
                f"{len(delta)} frames sampled, no overlay content in the rows between this "
                "skill's local bottom band and the canonical Reel bottom exclusion"
            )
        checks.append({"id": "safe_zones_reel_canonical", "status": extra_status,
                       "detail": extra_detail})
    return checks


def check_content_presence(render, edl_segs, covered=None):
    result = L.run_framecheck(render, edl_segs, covered=covered)
    return {"id": "content_presence", "status": result["status"], "detail": result["detail"]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("render")
    ap.add_argument("--edl")
    ap.add_argument("--interrupts", help="ground-truth interrupts json ({'interrupts':[{'t':s,"
                     "'kind':...}]}), e.g. jah-finish's finish-plan.json. Auto-discovered as "
                     "<render>.finish-plan.json when omitted.")
    ap.add_argument("--job-dir")
    ap.add_argument("--out-dir")
    ap.add_argument("--calm-thresh", type=float, default=L.CALM_THRESH_DEFAULT)
    ap.add_argument("--spike-thresh", type=float, default=L.SPIKE_THRESH_DEFAULT)
    ap.add_argument("--min-static", type=float, default=2.0)
    ap.add_argument("--dup-thresh", type=float, default=8.0)
    ap.add_argument("--ydif-thresh", type=float, default=0.08)
    ap.add_argument("--profile", choices=["default", "screencast"], default="default",
                    help="screencast: skip the three checks that fail by construction on a "
                         "screen recording and run the N1..N10 silence-engine gates instead")
    ap.add_argument("--plan", help="screencast profile: plan.json (probe.json is read alongside)")
    a = ap.parse_args()

    render = Path(a.render).resolve()
    assert render.exists(), f"render not found: {render}"
    stem = render.stem
    out_dir = Path(a.out_dir) if a.out_dir else render.parent / "qc"

    info = L.ffprobe_info(render)
    edl_segs = L.load_edl(a.edl) if a.edl else None
    breakpoints = L.edl_cut_times(edl_segs) if edl_segs else []

    interrupts_path = Path(a.interrupts) if a.interrupts else L.discover_interrupts_path(render)
    interrupts = L.load_interrupts(interrupts_path) if interrupts_path and interrupts_path.exists() else []
    covered = []
    if interrupts_path and interrupts_path.exists():
        try:
            covered = json.load(open(interrupts_path)).get("covered", [])
        except Exception:
            covered = []
    if a.interrupts and not interrupts:
        print(f"[qc_render] WARNING: --interrupts {a.interrupts} given but produced no interrupts "
              f"(missing/malformed?), falling back to motion-spike detection only")
    elif interrupts:
        print(f"[qc_render] ground-truth interrupts: {interrupts_path} "
              f"({len(interrupts)} interrupt(s), {len(covered)} covered interval(s))")

    screencast = a.profile == "screencast"
    checks = []
    checks.append(check_duration(info, edl_segs))
    static_runs = []
    if screencast:
        raise SystemExit("--profile screencast is not included in this version of jah-video-qc")
        import qc_screencast as SC  # noqa: F401 (not shipped)
        for cid, why in SC.SKIPPED_BY_CONSTRUCTION.items():
            checks.append({"id": cid, "status": "SKIP",
                           "detail": f"skipped by --profile screencast: {why}"})
        checks.append(check_black(render))
        checks.extend(check_loudness(render))
        if not a.plan:
            raise SystemExit("--profile screencast requires --plan <plan.json>")
        plan = json.load(open(a.plan))
        probe = json.load(open(Path(a.plan).parent / "probe.json"))
        if edl_segs is None:
            raise SystemExit("--profile screencast requires --edl <cuts.json>")
        checks.extend(SC.run_all(render, plan, probe, edl_segs, info["fps"]))
    else:
        checks.append(check_frame_dup(render, a.dup_thresh, a.ydif_thresh))
        checks.append(check_freeze(render, info["fps"], covered=covered))
        checks.append(check_black(render))
        checks.extend(check_loudness(render))
        static_check, static_runs = check_static_talking_head(
            render, a.calm_thresh, a.spike_thresh, a.min_static, breakpoints, interrupts,
            covered=covered)
        checks.append(static_check)
    checks.extend(check_safe_zones(render, info))
    checks.append(check_content_presence(render, edl_segs, covered=covered))

    audio_qa = None
    job_dir = Path(a.job_dir) if a.job_dir else L.detect_job_dir(render)
    # Built-element safe zones. Needs the job dir, so it runs after that resolves. This is
    # the one safe-zone check that can FAIL; the two above are raw-pixel heuristics.
    checks.append(check_overlay_safe_zones(job_dir, info))
    if job_dir:
        audio_qa = L.run_audio_qa(job_dir)
        checks.append({"id": "audio_qa_delegation", "status": audio_qa["status"],
                       "detail": f"delegated to audio-qa.py for job {job_dir.name} "
                                 f"({len(audio_qa['lines'])} lines, see audio_qa section below)"})
    else:
        checks.append({"id": "audio_qa_delegation", "status": "SKIP",
                       "detail": "skipped: no job dir with transcript/cuts.json resolvable "
                                 "(pass --job-dir to force it)"})

    report = {
        "render": str(render),
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "info": info,
        "edl": a.edl,
        "profile": a.profile,
        "plan": a.plan,
        "interrupts": str(interrupts_path) if interrupts else None,
        "verdict": L.overall_verdict(checks),
        "checks": checks,
        "static_runs": static_runs,
        "audio_qa": audio_qa,
    }
    json_path, md_path = L.write_report(out_dir, stem, report)

    print(f"[qc_render] verdict: {report['verdict']}")
    for c in checks:
        print(f"  [{c['status']:4}] {c['id']}: {c['detail']}")
    print(f"[qc_render] json:     {json_path}")
    print(f"[qc_render] markdown: {md_path}")


if __name__ == "__main__":
    main()
