#!/usr/bin/env python3
"""loop_frame_check.py, the loop-close QC gate: does the last frame match the first frame?

Extracts frame 0 and the last frame from a video, compares them with ffmpeg's ssim filter, and
emits a PASS/FAIL gate on whether the visual seam closes cleanly. Used at
jah-loop-shortvideoskit SKILL.md Step 8 gate (iii), run against the PRE-ZOOM silent assembly (a
zoom/blur pass changes first/last frame content and would invalidate the comparison, so it must
run before that optional pass, never after).

Screen-safe: prints only technical metrics (SSIM scores), never a key or a secret.

Usage:
    python3 loop_frame_check.py final_prezoom.mp4
    python3 loop_frame_check.py final_prezoom.mp4 --threshold 0.90
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

DEFAULT_THRESHOLD = 0.90
LAST_FRAME_SEEK_SECONDS = 0.05  # matches ffmpeg -sseof -0.05


def emit(payload: dict) -> None:
    print("RESULT: " + json.dumps(payload), flush=True)


def extract_first_frame(video_path: Path, out_path: Path) -> None:
    """Extract frame 0 of video_path into out_path (PNG).

    Raises FileNotFoundError if ffmpeg is not on PATH, RuntimeError on any other failure.
    """
    cmd = ["ffmpeg", "-y", "-i", str(video_path), "-vframes", "1", str(out_path)]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_path.exists():
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise RuntimeError("failed to extract first frame: " + " ".join(tail))


def extract_last_frame(video_path: Path, out_path: Path) -> None:
    """Extract the last frame of video_path into out_path (PNG), seeking from end of file.

    Raises FileNotFoundError if ffmpeg is not on PATH, RuntimeError on any other failure.
    """
    cmd = [
        "ffmpeg", "-y", "-sseof", f"-{LAST_FRAME_SEEK_SECONDS}",
        "-i", str(video_path), "-vframes", "1", str(out_path),
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not out_path.exists():
        tail = (proc.stderr or "").strip().splitlines()[-5:]
        raise RuntimeError("failed to extract last frame: " + " ".join(tail))


def compare_ssim(image_a: Path, image_b: Path) -> float:
    """Compare two still images with ffmpeg's ssim filter, return the 'All' score.

    Raises FileNotFoundError if ffmpeg is not on PATH, RuntimeError if the SSIM 'All'
    value cannot be parsed from ffmpeg's stderr.
    """
    cmd = [
        "ffmpeg", "-i", str(image_a), "-i", str(image_b),
        "-lavfi", "ssim", "-f", "null", "-",
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    stderr = proc.stderr or ""
    match = re.search(r"All:([0-9.]+)", stderr)
    if not match:
        tail = stderr.strip().splitlines()[-5:]
        raise RuntimeError("could not parse SSIM output: " + " ".join(tail))
    return float(match.group(1))


def run_gate(video_path: Path, threshold: float) -> tuple[dict, int]:
    """Run the full first-frame/last-frame SSIM gate.

    Returns (payload, exit_code): exit_code is 2 for a missing file or missing ffmpeg
    (clean, non-crashing error), 1 for a completed comparison that FAILs the threshold,
    0 for PASS.
    """
    if not video_path.exists():
        return {"status": "failed", "error": f"File not found: {video_path}"}, 2

    with tempfile.TemporaryDirectory(prefix="loop_frame_check_") as tmp:
        first_png = Path(tmp) / "first.png"
        last_png = Path(tmp) / "last.png"
        try:
            extract_first_frame(video_path, first_png)
            extract_last_frame(video_path, last_png)
            ssim_all = compare_ssim(first_png, last_png)
        except FileNotFoundError:
            return {"status": "failed", "error": "ffmpeg not found on PATH"}, 2
        except RuntimeError as exc:
            return {"status": "failed", "error": str(exc)}, 2

    gate = "PASS" if ssim_all >= threshold else "FAIL"
    payload = {
        "ssim": round(ssim_all, 6),
        "threshold": threshold,
        "gate": gate,
        "path": str(video_path),
    }
    return payload, (0 if gate == "PASS" else 1)


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(
        description="Loop-close QC gate: compares frame 0 and the last frame of a video via SSIM."
    )
    ap.add_argument("input", help="path to the video (pre-zoom silent assembly)")
    ap.add_argument(
        "--threshold", type=float, default=DEFAULT_THRESHOLD,
        help=f"minimum SSIM 'All' score to PASS (default {DEFAULT_THRESHOLD})",
    )
    args = ap.parse_args(argv)

    video_path = Path(args.input).expanduser().resolve()
    payload, exit_code = run_gate(video_path, args.threshold)
    emit(payload)
    return exit_code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
