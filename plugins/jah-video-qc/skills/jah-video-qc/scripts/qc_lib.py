#!/usr/bin/env python3
"""Shared helpers for the jah-video-qc harness (qc_render.py, qc_sheet.py, qc_compare.py).

Adapted from an earlier comparison harness and a stdlib rewrite of the cutaway motion-score math (mean abs frame diff, 160x90 gray @6fps;
that repo has no license so this is a from-scratch reimplementation of the described math, not
a copy of motion_score.py). Everything here is PIL + ffmpeg + numpy, run via:
  uv run --python 3.12 --with numpy --with pillow python <script>

House pattern note: this ffmpeg build has no drawtext/libass, so any on-frame text is a PIL PNG
composited with -filter_complex overlay (see label().)
"""
import json
import math
import os
import re
import subprocess
import tempfile
from pathlib import Path

import numpy as np

# ---------------------------------------------------------------------------------- fonts
FONT_DIRS = [
    Path(__file__).resolve().parents[4] / "assets" / "fonts",  # <project>/assets/fonts
]

def find_font(*names):
    for d in FONT_DIRS:
        for name in names:
            p = d / name
            if p.exists():
                return str(p)
    return None

# No retired-font fallback: if canonical Outfit is missing, label() below already falls
# back to ImageFont.load_default() rather than silently rendering in a retired brand font.
FONT_LABEL_BOLD = find_font("Outfit-700.ttf", "Outfit-Bold.ttf")
FONT_LABEL_BLACK = find_font("Outfit-900.ttf") or FONT_LABEL_BOLD
FONT_MONO = find_font("IBMPlexMono-SemiBold.ttf", "IBMPlexMono-Bold.ttf") or FONT_LABEL_BOLD

# ---------------------------------------------------------------------------------- brand tokens
CANVAS = (8, 10, 18)          # #080A12
SURFACE = (15, 20, 25)        # #0F1419
IVORY = (244, 238, 225)       # #F4EEE1
BLUE = (46, 155, 255)         # #2E9BFF  (PASS)
GOLD = (217, 154, 48)         # #D99A30  (WARN)
MUTED = (107, 122, 153)       # #6B7A99  (also used for SKIP)
# FAIL_RED is deliberately NOT a brand token -- it never appears in client-facing output, only in
# this internal QC tooling's own labels/reports, so it is exempt from the brand palette lock.
FAIL_RED = (229, 72, 77)      # #E5484D  internal-tooling-only exception, kept off the brand palette

STATUS_COLOR = {"PASS": BLUE, "WARN": GOLD, "FAIL": FAIL_RED, "SKIP": MUTED}


# ---------------------------------------------------------------------------------- shell
def sh(cmd, check=True):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(f"cmd failed: {' '.join(map(str, cmd))}\n{r.stderr[-2000:]}")
    return r


# ---------------------------------------------------------------------------------- probing
def ffprobe_info(path):
    r = sh(["ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
            "-show_entries", "format=duration",
            "-of", "json", str(path)])
    d = json.loads(r.stdout)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    fps = float(num) / float(den)
    return {
        "duration_s": round(float(d["format"]["duration"]), 3),
        "width": int(st["width"]),
        "height": int(st["height"]),
        "fps": round(fps, 3),
        "nb_frames": int(st.get("nb_frames") or 0),
    }


# ---------------------------------------------------------------------------------- EDL
def load_edl(edl_path):
    """B-schema EDL: {"segments":[{"clip","start","end",...}]} on the SOURCE timeline."""
    segs = json.load(open(edl_path))["segments"]
    return segs

def edl_total_s(segs):
    return sum(s["end"] - s["start"] for s in segs)

def edl_cut_times(segs):
    """Cumulative durations = the joint timestamps on the OUTPUT timeline (matches
    audio-qa.py's joint math: running sum of segment durations, one less than n segments)."""
    t, joints = 0.0, []
    for s in segs[:-1]:
        t += s["end"] - s["start"]
        joints.append(round(t, 4))
    return joints


# ---------------------------------------------------------------------------------- audio
def audio_metrics(path):
    m = {}
    r = sh(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path),
            "-af", "volumedetect", "-f", "null", "-"], check=False)
    for k, pat in (("mean_dbfs", r"mean_volume: ([\-\d.]+) dB"),
                   ("peak_dbfs", r"max_volume: ([\-\d.]+) dB")):
        mm = re.search(pat, r.stderr)
        m[k] = float(mm.group(1)) if mm else None
    r = sh(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path),
            "-af", "ebur128=peak=true", "-f", "null", "-"], check=False)
    tail = r.stderr[-2500:]
    for k, pat in (("lufs_i", r"I:\s+([\-\d.]+) LUFS"),
                   ("lra", r"LRA:\s+([\-\d.]+) LU"),
                   ("true_peak_dbtp", r"Peak:\s+([\-\d.]+) dBFS")):
        mm = re.search(pat, tail)
        m[k] = float(mm.group(1)) if mm else None
    return m

def lufs_gate(m, lo=-16.0, hi=-12.0, target=-14.0):
    lufs = m.get("lufs_i")
    if lufs is None:
        return "WARN", "could not measure integrated LUFS"
    if lo <= lufs <= hi:
        return "PASS", f"{lufs:.1f} LUFS (target {target:.1f}, band [{lo:.0f},{hi:.0f}])"
    return "FAIL", f"{lufs:.1f} LUFS outside band [{lo:.0f},{hi:.0f}] (target {target:.1f})"

def true_peak_gate(m, ceiling=-1.0):
    tp = m.get("true_peak_dbtp")
    if tp is None:
        return "WARN", "could not measure true peak"
    if tp <= ceiling:
        return "PASS", f"{tp:.2f} dBTP <= {ceiling:.1f} ceiling"
    return "WARN", f"{tp:.2f} dBTP exceeds {ceiling:.1f} ceiling (only a hard gate on music-mixed cuts)"

def voice_peak_gate(m, lo=-6.0, hi=-5.0):
    pk = m.get("peak_dbfs")
    if pk is None:
        return "WARN", "could not measure peak dBFS"
    if lo <= pk <= hi:
        return "PASS", f"{pk:.1f} dBFS in [{lo:.0f},{hi:.0f}] (voice-only norm)"
    return "WARN", f"{pk:.1f} dBFS outside [{lo:.0f},{hi:.0f}] (advisory; only applies to voice-only cuts)"


# ---------------------------------------------------------------------------------- frame duplication (signalstats YDIF)
# Threshold calibrated on the first production reel (2026-08-05, cold-outreach-ai):
# exact duplicated frames (24->29.97 fps conform pairs) measure YDIF 0.00-0.05 after re-encode,
# while REAL consecutive frames of calm talking-head footage measure 0.3+. The old 1.0 threshold
# counted calm motion as duplication (11.86% false rate on a render whose true rate was <0.3%).
def frame_dup_rate(path, ydif_thresh=0.08):
    r = sh(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path),
            "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-",
            "-f", "null", "-"])
    vals = [float(v) for v in re.findall(r"lavfi\.signalstats\.YDIF=([\d.]+)", r.stdout)]
    if len(vals) < 2:
        return {"total_frames": len(vals), "dup_frames": 0, "dup_rate_pct": 0.0}
    vals = vals[1:]  # frame 0 has no predecessor, YDIF=0 trivially -- not a real duplicate
    dups = sum(1 for v in vals if v < ydif_thresh)
    return {"total_frames": len(vals) + 1, "dup_frames": dups,
            "dup_rate_pct": round(100 * dups / len(vals), 2)}


# ---------------------------------------------------------------------------------- freeze / black
def freeze_runs(path, min_frames=3, fps=None, noise_db=-60):
    fps = fps or ffprobe_info(path)["fps"]
    d = round(min_frames / fps, 4)
    r = sh(["ffmpeg", "-nostdin", "-i", str(path),
            "-vf", f"freezedetect=n={noise_db}dB:d={d}", "-f", "null", "-"], check=False)
    starts = [float(x) for x in re.findall(r"freeze_start:\s*([\d.]+)", r.stderr)]
    durs = [float(x) for x in re.findall(r"freeze_duration:\s*([\d.]+)", r.stderr)]
    return [{"start": s, "duration": dd, "end": round(s + dd, 3)} for s, dd in zip(starts, durs)]

def black_runs(path, d=0.1, pic_th=0.98, pix_th=0.10):
    r = sh(["ffmpeg", "-nostdin", "-i", str(path),
            "-vf", f"blackdetect=d={d}:pic_th={pic_th}:pix_th={pix_th}", "-f", "null", "-"],
           check=False)
    out = []
    for m in re.finditer(r"black_start:([\d.]+)\s+black_end:([\d.]+)\s+black_duration:([\d.]+)",
                          r.stderr):
        out.append({"start": float(m.group(1)), "end": float(m.group(2)),
                     "duration": float(m.group(3))})
    return out


# ---------------------------------------------------------------------------------- motion (rewritten from the described cutaway math)
CALM_THRESH_DEFAULT = 6.0   # meanMotion < 6 = calm talking head (cutaway rule of thumb)

# SPIKE_THRESH_DEFAULT: motion score above this = a camera move / cut / zoom interrupt (the
# fallback used only where no ground-truth --interrupts plan is available, see static_runs below).
# CALIBRATED 2026-08-05 against jah-finish's v2 "punch" curve (punch_policy.py: 1.12x -> 1.0x
# over 10 frames), NOT the old 1.3x hook-zoom wave this number used to be tuned against.
# Method: rendered the exact punch curve (piecewise lerp mirroring build_curve_expr's "punch"
# role) onto a test talking-head clip at t=14.0s, deliberately MID-SHOT (not at a real EDL
# cut) so the measured spike is the punch's own contribution, not a cut's. Measured via this
# module's own motion_series(fps=6) (160x90 gray): the punch produced a peak of 25.78 at
# 14.0-14.17s, against an ambient/unpunched baseline peak of 12.11 in the same window on the same
# footage (handheld jitter, no zoom). The punch clears the ambient ceiling with comfortable
# margin, so a 1.12x/10-frame punch is NOT indistinguishable from calm motion on this material.
# Threshold set to 0.8 x the measured spike (25.78 * 0.8 = 20.62), between the ambient ceiling
# (~12) and the measured punch (~26), replacing the old 15.0 (never re-measured after the v2
# policy moved from 1.3x waves to 1.12x punches). Calibration script + raw numbers: see SKILL.md
# "Static talking-head rule" notes. Always prefer a real --interrupts plan when one exists --
# this is the blind fallback for renders that don't have jah-finish's finish-plan.json.
SPIKE_THRESH_DEFAULT = 20.6

def motion_series(path, fps=6, w=160, h=90):
    """Mean abs difference between consecutive fps-sampled 160x90 grayscale frames.
    Returns list of (t_seconds, score) for frame pairs, t = time of the LATER frame."""
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path),
         "-vf", f"fps={fps},scale={w}:{h},format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True)
    if r.returncode != 0 or not r.stdout:
        raise RuntimeError(f"motion_series: ffmpeg produced no frames for {path}\n{r.stderr[-800:].decode(errors='ignore')}")
    buf = np.frombuffer(r.stdout, dtype=np.uint8)
    n = len(buf) // (w * h)
    frames = buf[: n * w * h].reshape(n, h, w).astype(np.float32)
    out = []
    for i in range(1, n):
        score = float(np.mean(np.abs(frames[i] - frames[i - 1])))
        out.append((round(i / fps, 4), score))
    return out

def static_runs(series, calm_thresh=CALM_THRESH_DEFAULT, breakpoints=None, min_run=2.0,
                 spike_thresh=SPIKE_THRESH_DEFAULT, fps=6.0, covered=None):
    """Partitions the timeline at every interrupt -- an explicit EDL cut / ground-truth
    --interrupts time (breakpoints) or an internal motion spike above spike_thresh (a
    zoom/graphic/camera-move event) -- then, for each interrupt-free stretch, tests whether its
    MEAN motion stays under calm_thresh (the rule of thumb: meanMotion < 6 = calm talking head)
    for longer than min_run seconds. A brief noisy frame inside an otherwise-calm stretch does
    not itself break it (real footage jitters around the threshold constantly); only a genuine
    interrupt or a sustained elevation of the stretch's own mean does. Returns
    [{"start","end","duration","mean_motion"}].

    Duration convention: `series` holds one score per CONSECUTIVE FRAME PAIR (see motion_series),
    so a span's first/last timestamps mark the later frame of its first pair and the later frame
    of its last pair -- the real static stretch actually began about one sample interval (1/fps)
    earlier than `start` and may run slightly past `end` (bounded only by the next interrupt or
    clip end), neither of which the sampled series can see directly. Naively using
    `end - start` therefore UNDERSTATES the true stretch by up to a full sample interval (~0.17s
    at the default fps=6), which can let a stretch that is actually > min_run slip under the gate
    (e.g. a real 2.05s stretch measuring as ~1.88-1.98s). We extend the span by half the sample
    interval on each side (net: +1 full interval on the duration) before testing against
    min_run, so measurement error errs toward flagging a marginal stretch, never toward missing
    one, matching the QC harness's own bias in the audit_lib docstring."""
    breakpoints = sorted(breakpoints or [])
    covered = [(c["start"], c["end"]) if isinstance(c, dict) else (c[0], c[1])
               for c in (covered or [])]
    spans, cur = [], []  # cur = list of (t, score) since the last interrupt

    def flush():
        nonlocal cur
        if len(cur) >= 2:
            spans.append(cur)
        cur = []

    def in_covered(t):
        return any(a <= t <= b for a, b in covered)

    bp_i = 0
    for t, score in series:
        while bp_i < len(breakpoints) and breakpoints[bp_i] <= t:
            flush()
            bp_i += 1
        if in_covered(t):
            # A graphic/multicam/B-roll interval COVERS this moment: the overlay itself is the
            # pattern interrupt for its whole span (a covered scene is already an interrupt), so covered time
            # never accumulates as static, however calm the underlying footage is.
            flush()
            continue
        if score > spike_thresh:
            flush()  # the spike itself is the interrupt marker, excluded from both sides
            continue
        cur.append((t, score))
    flush()

    sample_interval = 1.0 / fps if fps else 0.0
    half = sample_interval / 2.0
    runs = []
    for span in spans:
        raw_start, raw_end = span[0][0], span[-1][0]
        start = max(0.0, raw_start - half)
        end = raw_end + half
        duration = end - start
        if duration <= min_run:
            continue
        mean_motion = sum(s for _, s in span) / len(span)
        if mean_motion < calm_thresh:
            runs.append({"start": round(start, 3), "end": round(end, 3),
                         "duration": round(duration, 3), "mean_motion": round(mean_motion, 2)})
    return runs


# ---------------------------------------------------------------------------------- ground-truth interrupts (jah-finish's finish-plan.json)
def discover_interrupts_path(render_path):
    """jah-finish's punch_policy.py writes <out>.finish-plan.json next to its rendered output
    (literal suffix appended to the render's own filename, not a swapped extension). Return that
    path if it exists, else None."""
    p = Path(str(Path(render_path)) + ".finish-plan.json")
    return p if p.exists() else None

def load_interrupts(path):
    """{"interrupts":[{"t":seconds,"kind":...}, ...]} -- ground truth for the static-stretch
    check, sorted by time. Never raises on a missing/malformed file; callers treat a load
    failure as "no ground truth available" and fall back to motion-spike detection alone."""
    try:
        data = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return []
    items = data.get("interrupts", []) if isinstance(data, dict) else []
    return sorted(items, key=lambda i: i.get("t", 0.0))


# ---------------------------------------------------------------------------------- safe zones (edge-density heuristic, WARN-only, approximate)
# SAFE_TOP_FRAC / SAFE_BOT_FRAC are this repo's own LOCKED device-chrome rule (top 200px / bottom 300px of a
# 1920-tall frame are background/filler only). That is a different, generic 9:16 rule, not specific to Instagram's
# own Reel UI, and it is kept as is.
SAFE_TOP_FRAC = 200 / 1920
SAFE_BOT_FRAC = 300 / 1920
EDGE_WARN_THRESH = 20.0  # mean FIND_EDGES intensity above this = "looks like overlay content"

# ------------------------------------------------------------------ Reel cross-check
# Instagram's own Reel UI (captions, the engagement rail) covers more of the bottom than the
# generic 9:16 band above. These fractions are an ADDITIONAL, separately labeled WARN-only
# cross-check over the extra rows. Edit them if the platform's published guidance changes.
CANONICAL_REEL_TOP_FRAC = 0.08
CANONICAL_REEL_BOT_FRAC = 0.25


def canonical_reel_delta_samples(path, w, h, every_s=2.0):
    """Edge-density in the rows the canonical Reel bottom exclusion covers that this skill's
    own local SAFE_BOT_FRAC band does not. Empty when the local band is already at least as
    strict as the canonical one (true for the top edge here; not true for the bottom, see the
    module-level note above)."""
    from PIL import Image, ImageFilter
    fps_expr = f"1/{every_s}"
    sw = 270
    sh_ = round(sw * h / w)
    if sh_ % 2:
        sh_ += 1
    local_bot_px = max(1, round(sh_ * SAFE_BOT_FRAC))
    canon_bot_px = max(1, round(sh_ * CANONICAL_REEL_BOT_FRAC))
    if canon_bot_px <= local_bot_px:
        return []  # the local band already covers at least as much as the canonical one
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path),
         "-vf", f"fps={fps_expr},scale={sw}:{sh_},format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return []
    frame_bytes = sw * sh_
    n = len(r.stdout) // frame_bytes
    delta_top = sh_ - canon_bot_px
    delta_bot = sh_ - local_bot_px
    out = []
    for i in range(n):
        raw = r.stdout[i * frame_bytes:(i + 1) * frame_bytes]
        im = Image.frombytes("L", (sw, sh_), raw)
        band = im.crop((0, delta_top, sw, delta_bot)).filter(ImageFilter.FIND_EDGES)
        t = round(i * every_s, 2)
        out.append((t, float(np.mean(np.asarray(band)))))
    return out


def safe_zone_samples(path, w, h, every_s=2.0):
    """Yields (t, edge_top, edge_bottom) for frames sampled ~every_s seconds. Only meaningful
    for ~9:16 vertical short-form; caller should skip the check otherwise."""
    from PIL import Image, ImageFilter
    fps_expr = f"1/{every_s}"
    sw = 270
    # Compute the scaled height OURSELVES and pass it explicitly to ffmpeg (never "-2"/auto),
    # so the numpy reshape below always agrees with what ffmpeg actually emitted. Letting each
    # side compute height independently (ffmpeg's own -2 rounding vs this function's `round()`)
    # can disagree by a pixel on odd source dimensions, which desyncs frame_bytes from the real
    # per-frame byte count and silently misaligns every sampled frame in the buffer.
    sh_ = round(sw * h / w)
    if sh_ % 2:
        sh_ += 1  # ffmpeg's yuv/gray pipeline requires an even height
    r = subprocess.run(
        ["ffmpeg", "-nostdin", "-loglevel", "error", "-i", str(path),
         "-vf", f"fps={fps_expr},scale={sw}:{sh_},format=gray", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
        capture_output=True)
    if r.returncode != 0 or not r.stdout:
        return []
    frame_bytes = sw * sh_
    n = len(r.stdout) // frame_bytes
    top_px = max(1, round(sh_ * SAFE_TOP_FRAC))
    bot_px = max(1, round(sh_ * SAFE_BOT_FRAC))
    out = []
    for i in range(n):
        raw = r.stdout[i * frame_bytes:(i + 1) * frame_bytes]
        im = Image.frombytes("L", (sw, sh_), raw)
        top = im.crop((0, 0, sw, top_px)).filter(ImageFilter.FIND_EDGES)
        bot = im.crop((0, sh_ - bot_px, sw, sh_)).filter(ImageFilter.FIND_EDGES)
        t = round(i * every_s, 2)
        out.append((t, float(np.mean(np.asarray(top))), float(np.mean(np.asarray(bot)))))
    return out


# ---------------------------------------------------------------------------------- audio-qa delegation
# Resolved relative to THIS repo (editor root), same pattern as FONT_DIRS above, not a hardcoded
# path into a sibling checkout that may not exist on every machine/worktree.
AUDIO_QA_SCRIPT = (Path(__file__).resolve().parents[4]
                    / ".claude" / "skills" / "rough-cut" / "scripts" / "audio-qa.py")

def detect_job_dir(render_path):
    """render_path matching .../<job>/outputs/<job>.mp4 with a sibling transcript/cuts.json."""
    p = Path(render_path).resolve()
    if p.parent.name != "outputs":
        return None
    job_dir = p.parent.parent
    if p.stem != job_dir.name:
        return None
    if (job_dir / "transcript" / "cuts.json").exists():
        return job_dir
    return None

def run_audio_qa(job_dir):
    if not AUDIO_QA_SCRIPT.exists():
        return {"status": "SKIP", "lines": [f"audio-qa.py not found at {AUDIO_QA_SCRIPT} (optional)"]}
    r = subprocess.run(["python3", str(AUDIO_QA_SCRIPT), str(job_dir)],
                        capture_output=True, text=True)
    lines = [ln for ln in (r.stdout + r.stderr).splitlines() if ln.strip()]
    status = "FAIL" if any("\u26a0" in ln and "TIMELINE" in ln for ln in lines) else \
             ("WARN" if any("\u26a0" in ln for ln in lines) else "PASS")
    return {"status": status, "lines": lines}


# ---------------------------------------------------------------------------------- content-presence delegation
# Optional. A separate frame-content checker ("is this segment an empty panel?") can be wired in
# by placing it at <project>/tools/framecheck/framecheck.py. It is not shipped with this skill;
# when it is absent, this check reports SKIP, never a false FAIL.
FRAMECHECK_SCRIPT = (Path(__file__).resolve().parents[4]
                      / "tools" / "framecheck" / "framecheck.py")


def beats_from_edl(segs):
    """One beat per EDL segment, on the OUTPUT timeline (cumulative durations -- same math as
    edl_cut_times() above, kept per-segment instead of collapsed to joint timestamps, since
    framecheck needs a start/end range per segment, not just the cut points between them)."""
    t, beats = 0.0, []
    for i, s in enumerate(segs):
        dur = s["end"] - s["start"]
        beats.append({"name": s.get("clip", f"seg-{i:03d}"), "start": round(t, 4), "end": round(t + dur, 4)})
        t += dur
    return beats


MIN_UNCOVERED_BEAT = 0.40


def subtract_covered(beats, covered):
    """Cut `covered` spans out of each beat, splitting a beat that is covered in its middle.

    framecheck answers ONE question: did this EDL segment's source actually composite, or is
    the panel dead? A span deliberately replaced by a full-frame motion graphic is not
    evidence either way, and on a dark canvas it looks exactly like a dead panel to
    a heuristic tuned for footage: MEASURED on a full-frame graphic scene,
    grey_stddev 13.1 against a floor of 15 and a 0.40/0.48 letterbox-bar reading, on a
    segment that had composited perfectly and was verified frame-exact.

    So the covered span is removed from the RANGE rather than the check being relaxed: every
    frame the source is actually responsible for is still sampled at full strength, and a
    beat left with less than MIN_UNCOVERED_BEAT of its own footage is reported as covered
    instead of being judged on frames it does not own. This narrows what the check LOOKS at.
    It does not soften what the check DECIDES.
    """
    # ONLY a full-frame replacement is subtracted, and the tag has to be explicit.
    # `covered` mixes two different things, because it exists for the zoom policy: a
    # multicam ANGLE CHANGE is covered (do not stack a punch on it) and so is a full-frame
    # graphic. For framecheck they are opposites. An angle change is real footage that must
    # still be judged; a full-frame graphic is not the source's frame at all. Subtracting
    # both cost 8 of 28 real-footage segments their check the first time this ran.
    # Untagged intervals are NOT subtracted: a gate defaults to strict, and a job that has
    # not tagged its spans should get a false FAIL it can fix, never a silent pass.
    FULLFRAME = {"fullframe", "full-frame", "scene"}
    cov = sorted((c["start"], c["end"]) for c in (covered or [])
                 if isinstance(c, dict) and str(c.get("kind", "")).lower() in FULLFRAME)
    if not cov:
        return list(beats), 0
    out, dropped = [], 0
    for b in beats:
        pieces = [(b["start"], b["end"])]
        for a, z in cov:
            nxt = []
            for x, y in pieces:
                if z <= x or a >= y:
                    nxt.append((x, y)); continue
                if x < a:
                    nxt.append((x, min(a, y)))
                if y > z:
                    nxt.append((max(z, x), y))
            pieces = nxt
        pieces = [(x, y) for x, y in pieces if y - x >= MIN_UNCOVERED_BEAT]
        if not pieces:
            dropped += 1
            continue
        for i, (x, y) in enumerate(pieces):
            out.append({"name": b["name"] + ("" if i == 0 else f" (part {i + 1})"),
                        "start": round(x, 4), "end": round(y, 4)})
    return out, dropped


def run_framecheck(render, edl_segs, sample_every=0.5, covered=None):
    if not FRAMECHECK_SCRIPT.exists():
        return {"status": "SKIP",
                "detail": f"skipped: framecheck.py not found at {FRAMECHECK_SCRIPT} "
                          "(optional, not shipped with this skill)"}
    if not edl_segs:
        return {"status": "SKIP",
                "detail": "skipped: no --edl given, framecheck needs beat/cut time ranges"}
    beats = beats_from_edl(edl_segs)
    if not beats:
        return {"status": "SKIP", "detail": "skipped: EDL had no usable segments"}
    beats, covered_out = subtract_covered(beats, covered)
    if not beats:
        return {"status": "SKIP",
                "detail": "skipped: every EDL segment is covered by a graphic span"}
    cov_note = (f" ({covered_out} segment(s) fully covered by a graphic and not judged)"
                if covered_out else "")

    fd, beats_path = tempfile.mkstemp(suffix=".json")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump({"beats": beats}, f)
        r = subprocess.run(
            ["python3", str(FRAMECHECK_SCRIPT), str(render),
             "--beats", beats_path, "--sample-every", str(sample_every)],
            capture_output=True, text=True)
    finally:
        os.unlink(beats_path)

    result_line = next((ln for ln in r.stdout.splitlines() if ln.startswith("RESULT: ")), None)
    if result_line is None:
        return {"status": "WARN",
                "detail": f"framecheck produced no result (rc={r.returncode}): "
                          f"{(r.stderr or r.stdout).strip()[-300:]}"}
    data = json.loads(result_line[len("RESULT: "):])
    beat_results = data.get("beats", [])
    failed = [b for b in beat_results if b["status"] == "FAIL"]
    if failed:
        names = "; ".join(f"{b['label']}: {'; '.join(b['reasons'])}" for b in failed[:5])
        return {"status": "FAIL",
                "detail": f"{len(failed)}/{len(beat_results)} segment(s) show no real content{cov_note}: {names}",
                "beats": beat_results}
    return {"status": "PASS",
            "detail": f"{len(beat_results)} EDL segment range(s) checked, all show real content{cov_note}",
            "beats": beat_results}


# ---------------------------------------------------------------------------------- labels (PIL; no drawtext in this ffmpeg build)
def label_chip(out_png, title, sub="", status=None):
    from PIL import Image, ImageDraw, ImageFont
    f_big = ImageFont.truetype(FONT_LABEL_BOLD, 44) if FONT_LABEL_BOLD else ImageFont.load_default()
    f_small = ImageFont.truetype(FONT_MONO, 24) if FONT_MONO else ImageFont.load_default()
    pad = 18
    probe = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    tb = probe.textbbox((0, 0), title, font=f_big)
    sb = probe.textbbox((0, 0), sub, font=f_small) if sub else (0, 0, 0, 0)
    w = max(tb[2] - tb[0], sb[2] - sb[0]) + pad * 2 + 14
    h = (tb[3] - tb[1]) + ((sb[3] - sb[1]) + 10 if sub else 0) + pad * 2
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], radius=14, fill=(*SURFACE, 225))
    col = STATUS_COLOR.get(status, IVORY)
    d.rounded_rectangle([0, 0, 6, h - 1], radius=3, fill=(*col, 255))
    d.text((pad + 10, pad - tb[1]), title, font=f_big, fill=(*IVORY, 255))
    if sub:
        d.text((pad + 10, pad - tb[1] + (tb[3] - tb[1]) + 10 - sb[1]), sub, font=f_small,
               fill=(*MUTED, 255))
    img.save(out_png)
    return out_png


# ---------------------------------------------------------------------------------- report I/O
def overall_verdict(checks):
    """SKIP is deliberately not tested for here: a check that legitimately doesn't apply to this
    render (safe zones on non-9:16, audio-qa with no job dir) reports SKIP, and SKIP falls
    straight through to the PASS branch below just like any other non-FAIL/non-WARN status would
    -- it never holds an otherwise-clean render at WARN the way the old "WARN, skipped" convention
    used to."""
    statuses = [c["status"] for c in checks]
    if "FAIL" in statuses:
        return "FAIL"
    if "WARN" in statuses:
        return "WARN"
    return "PASS"

def write_report(out_dir, stem, report):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = out_dir / f"qc-{stem}.json"
    md_path = out_dir / f"qc-{stem}.md"
    json_path.write_text(json.dumps(report, indent=2))
    md_path.write_text(render_markdown(report))
    return json_path, md_path

def render_markdown(report):
    lines = [f"# QC report: {report['render']}", "",
             f"**Verdict: {report['verdict']}**  ({report.get('generated_at', '')})", ""]
    lines.append("| check | status | detail |")
    lines.append("|---|---|---|")
    for c in report["checks"]:
        detail = str(c.get("detail", "")).replace("|", "\\|").replace("\n", "<br>")
        lines.append(f"| {c['id']} | {c['status']} | {detail} |")
    if report.get("static_runs"):
        lines.append("")
        lines.append("## Static talking-head stretches (>2.0s, no interrupt)")
        for s in report["static_runs"]:
            lines.append(f"- {s['start']:.2f}s - {s['end']:.2f}s "
                          f"({s['duration']:.2f}s, mean motion {s['mean_motion']:.1f})")
    if report.get("audio_qa"):
        lines.append("")
        lines.append("## audio-qa.py")
        for ln in report["audio_qa"]["lines"]:
            lines.append(f"- {ln}")
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------- built-element safe zones
#
# The two checks above (safe_zone_samples, canonical_reel_delta_samples) read RAW PIXELS of
# the finished render and ask "does this look busy". They fire on a bookshelf, a shoulder,
# or film grain, so they are WARN-only heuristics by design and can never fail a render.
#
# This one is different. It measures the BUILT OVERLAY ASSETS: the alpha bounding box of
# every graphic the job rendered, plus the caption block's own placement manifest. Those are
# geometry, not guesses, so this check CAN and DOES fail. It is the gate that was missing
# when logos were found sitting on the edge of the Reel exclusion.
#
# KEY_ALPHA is why the check is not tripped by the scrim. Measured on real
# assets: a promo hook card reads full-width (0..1079) at alpha 128 because its
# background wash lives there, and reads (197..885) at alpha 200, which is the actual type.
# So 200 is the line between a KEY VISUAL, which must obey the safe box, and ATMOSPHERE,
# which may bleed to the edge. Do not lower it without re-measuring on real assets.
KEY_ALPHA = 200


def overlay_alpha_box(path, thresh=KEY_ALPHA, samples=7):
    """Union alpha bounding box of a built overlay asset (.mov with alpha, or .png).

    Returns (x0, y0, x1, y1) in frame pixels, or None when the asset carries no key visual.
    Samples several frames across a clip because an entrance animation grows the box.
    """
    import glob as _glob
    import shutil as _shutil
    import tempfile as _tempfile

    from PIL import Image as _Image

    if str(path).lower().endswith(".png"):
        a = np.asarray(_Image.open(path).convert("RGBA"))[:, :, 3]
        ys, xs = np.nonzero(a >= thresh)
        return None if not len(ys) else (int(xs.min()), int(ys.min()),
                                         int(xs.max()) + 1, int(ys.max()) + 1)

    tmp = _tempfile.mkdtemp(prefix="qc-alpha-")
    try:
        # Sample evenly across the clip. thumbnail=N was tried first and is WRONG here: it
        # picks the most "representative" frame of each batch, which on a graphic that fades
        # in returned only near-empty frames and reported a card as absent.
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path),
                        "-vf", f"fps={max(2, samples)}", "-pix_fmt", "rgba",
                        os.path.join(tmp, "f_%03d.png")], check=False)
        got = sorted(_glob.glob(os.path.join(tmp, "f_*.png")))
        if not got:
            subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(path),
                            "-frames:v", "1", "-pix_fmt", "rgba",
                            os.path.join(tmp, "f_001.png")], check=False)
            got = sorted(_glob.glob(os.path.join(tmp, "f_*.png")))
        box = None
        for g in got:
            a = np.asarray(_Image.open(g).convert("RGBA"))[:, :, 3]
            ys, xs = np.nonzero(a >= thresh)
            if not len(ys):
                continue
            b = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]),
                                         max(box[2], b[2]), max(box[3], b[3]))
        return box
    finally:
        _shutil.rmtree(tmp, ignore_errors=True)
