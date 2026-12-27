#!/usr/bin/env python3
"""jah-video-ads: turn a finished video the advertiser already has into an ad. Nothing is made, nothing is bought.

  finished start   --file clip.mp4 --music-free --transcript words.txt   save a frame every half second, check the whole length
                                                                        was covered, read the transcript, take the checksum
  finished approve --file clip.mp4 --by NAME --watched                 the owner watched it through; the checksum must not have changed
  finished verify  --file clip.mp4                                     run right before upload: a changed file stops the run

A testimonial clip needs its own yes for ad use: --testimonial "Their Name" --ad-ok their-yes.txt. A yes to a post is not a yes to an ad.
The record is finished/finished.json in the work folder. Standard library plus ffmpeg and ffprobe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from datetime import datetime, timezone
from pathlib import Path

STEP = 0.5          # seconds between saved frames
VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm"}


class Stop(Exception):
    pass


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def checksum(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _tool(name: str) -> str:
    t = shutil.which(name)
    if not t:
        raise Stop(f"{name} is not installed. Install ffmpeg (it includes ffprobe) and run again")
    return t


def duration(path: Path) -> float:
    out = subprocess.run([_tool("ffprobe"), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout.strip()
    return float(out or 0)


def save_frames(path: Path, out_dir: Path) -> int:
    """One frame every STEP seconds into out_dir. Returns how many were saved."""
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("f-*.jpg"):
        old.unlink()
    subprocess.run([_tool("ffmpeg"), "-v", "error", "-y", "-i", str(path), "-vf", f"fps={1 / STEP:g},scale=270:-2", str(out_dir / "f-%04d.jpg")], check=True)
    return len(list(out_dir.glob("f-*.jpg")))


def record_path(folder: Path) -> Path:
    return folder / "finished" / "finished.json"


def _load(folder: Path) -> dict:
    p = record_path(folder)
    return json.loads(p.read_text()) if p.exists() else {"items": []}


def _save(folder: Path, d: dict) -> None:
    p = record_path(folder)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n")


def _item(d: dict, rel: str) -> dict | None:
    return next((x for x in d["items"] if x["file"] == rel), None)


def start(folder: Path, rel: str, music_free: bool, transcript: str, testimonial: str = "", ad_ok: str = "", frames=save_frames) -> dict:
    f = folder / rel
    if not f.is_file() or f.suffix.lower() not in VIDEO_EXT:
        raise Stop(f"{rel} is not a video file in {folder}")
    if not music_free:
        raise Stop("use the export with no music (most apps offer 'save without music'). Music from an app's library is cleared for posts, "
                   "not for paid ads. Then pass --music-free")
    if testimonial and not (ad_ok and (folder / ad_ok).is_file()):
        raise Stop(f"this is a testimonial. Ask {testimonial} for a yes to use this clip in a paid ad, save their answer as a file and pass "
                   "--ad-ok <file>. A yes to a post is not a yes to an ad")
    tp = folder / transcript if transcript else None
    if not tp or not tp.is_file() or not tp.read_text(errors="ignore").strip():
        raise Stop("read what is said first: pass --transcript with a text file of every spoken word (the free transcriber in "
                   "references/voice-and-captions.md makes one)")
    words = len(tp.read_text(errors="ignore").split())
    sha = checksum(f)
    secs = duration(f)
    out_dir = folder / "finished" / f.stem / "frames"
    n = frames(f, out_dir)
    covered = n * STEP
    if secs <= 0 or covered + STEP < secs:
        raise Stop(f"only {covered:g} of {secs:g} seconds were saved as frames. The whole video must be looked at: run again")
    d = _load(folder)
    d["items"] = [x for x in d["items"] if x["file"] != rel]
    it = {"file": rel, "music_free": True, "seconds": round(secs, 2), "frames": n, "frames_dir": str(out_dir.relative_to(folder)),
          "covered_seconds": round(covered, 2), "transcript": transcript, "transcript_words": words, "sha_start": sha,
          "testimonial": testimonial, "ad_ok": ad_ok, "started_at": _now(), "approved_by": "", "sha_approved": ""}
    d["items"].append(it)
    _save(folder, d)
    return it


def approve(folder: Path, rel: str, by: str, watched: bool) -> dict:
    d = _load(folder)
    it = _item(d, rel)
    if not it:
        raise Stop(f"run finished start for {rel} first")
    if not by.strip():
        raise Stop("the owner approves: pass --by with their name")
    if not watched:
        raise Stop("the owner watches the whole video with sound first, then passes --watched")
    sha = checksum(folder / rel)
    if sha != it["sha_start"]:
        raise Stop(f"{rel} changed after the frames were checked. Run finished start again")
    it.update({"approved_by": by.strip(), "sha_approved": sha, "approved_at": _now()})
    _save(folder, d)
    return it


def verify(folder: Path, rel: str) -> dict:
    it = _item(_load(folder), rel)
    if not it or not it.get("sha_approved"):
        raise Stop(f"{rel} is not approved yet: finished approve --file {rel} --by NAME --watched")
    if not (folder / rel).is_file() or checksum(folder / rel) != it["sha_approved"]:
        raise Stop(f"{rel} is not the file that was approved (its checksum changed). Stop: check it and approve again")
    return it


def add_parser(sub) -> None:
    sp = sub.add_parser("finished", help="use a finished video you already have: frames, transcript, checksum, approval. No spend")
    sp.add_argument("action", choices=["start", "approve", "verify"])
    sp.add_argument("--file", required=True, help="the video, relative to the work folder")
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the work folder")
    sp.add_argument("--music-free", action="store_true", help="this is the export with no music")
    sp.add_argument("--transcript", default="", help="a text file with every spoken word")
    sp.add_argument("--testimonial", default="", help="the name of the customer in the clip, when it is a testimonial")
    sp.add_argument("--ad-ok", default="", help="the file with that customer's yes to a paid ad")
    sp.add_argument("--by", default="")
    sp.add_argument("--watched", action="store_true", help="the owner watched it all the way through")


def cmd_finished(a: argparse.Namespace) -> int:
    folder = Path(a.client).resolve()
    if a.action == "start":
        it = start(folder, a.file, a.music_free, a.transcript, a.testimonial, a.ad_ok)
        print(f"{it['frames']} frames, one every {STEP:g}s, cover all {it['seconds']:g}s ({it['frames_dir']}). Transcript: {it['transcript_words']} words.")
        print("Look at every frame and read the transcript. Then the owner watches it through: finished approve --file "
              f"{a.file} --by NAME --watched")
    elif a.action == "approve":
        it = approve(folder, a.file, a.by, a.watched)
        print(f"approved by {it['approved_by']}. Run finished verify --file {a.file} right before upload.")
    else:
        verify(folder, a.file)
        print(f"{a.file} is the approved file. Nothing changed since approval.")
    return 0
