#!/usr/bin/env python3
"""Check that no general ad skill carries one business's story.

A skill holds the method. One advertiser's lessons, names and niche belong in that advertiser's own folder,
or in a skill's examples/ folder as one labelled example. This scans every ad skill and fails on a hit
outside examples/.

Usage:
  python3 tools/leak_check.py                              # the built-in word list
  python3 tools/leak_check.py --clients-dir DIR            # also every folder name inside DIR
  python3 tools/leak_check.py --names name-one,name-two    # also these names

Exit 0 clean, 1 hits found, 2 nothing was scanned (which is not a pass).
"""
from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AD_SKILLS = ["jah-meta", "jah-meta-client-intake", "jah-meta-plan-page", "jah-ads-audit", "jah-ads-kpis", "jah-ads-optimizer",
             "jah-ads-report", "jah-ads-database", "jah-funnel-tracking-qa", "jah-landing-page-audit", "jah-ads-research",
             "jah-ads-brief", "jah-static-ads", "jah-video-ads", "jah-ad-builder", "jah-ads-landing-page"]
# Word stems. A stem matches at the start of a word, so "roof" finds roofer and roofing but not "proof".
STEMS = ["roof", "storm", "hurricane", "costume"]
# More stems, kept as hashes so this public file never spells out a name it guards against.
# Each is the first 16 hex characters of sha256(stem). Add one with: python3 tools/leak_check.py --hash WORD
HASHED_STEMS = {"091e606752615c91", "47cd6ebe6a4c88c0", "cd879f74c6ffe6e4"}
HASHED_LENGTHS = (4, 7)
EXAMPLE_DIRS = {"examples", "example"}
TEXT = {".md", ".json", ".py", ".sh", ".txt", ".yml", ".yaml", ".js", ".mjs", ".html", ".css", ".svg", ".csv"}
SKIP_DIRS = {"node_modules", ".git", "__pycache__"}
BLOB = re.compile(r"[A-Za-z0-9+/=_-]{120,}")   # embedded fonts and pictures: letters with no meaning


WORD = re.compile(r"[A-Za-z][A-Za-z0-9_]*")
_seen: dict[str, bool] = {}


def _digest(stem: str) -> str:
    return hashlib.sha256(stem.lower().encode()).hexdigest()[:16]


def hashed_hits(line: str) -> list[str]:
    """Words in the line that start with one of the hashed stems."""
    out = []
    for m in WORD.finditer(line):
        w = m.group(0).lower()
        if w not in _seen:
            _seen[w] = any(len(w) >= n and _digest(w[:n]) in HASHED_STEMS for n in HASHED_LENGTHS)
        if _seen[w]:
            out.append(m.group(0))
    return out


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--hash", default="", help="print the hash to add to HASHED_STEMS for this word, then stop")
    ap.add_argument("--clients-dir", default="")
    ap.add_argument("--names", default="")
    ap.add_argument("--also-shared", action="store_true", help="also scan shared/ and tools/")
    a = ap.parse_args(argv)
    if a.hash:
        print(f"{_digest(a.hash)}  (length {len(a.hash)}: make sure HASHED_LENGTHS holds it)")
        return 0
    names = [n.strip().lower() for n in a.names.split(",") if n.strip()]
    if a.clients_dir:
        d = Path(a.clients_dir).expanduser()
        if not d.is_dir():
            print(f"leak check: {a.clients_dir} is not a folder")
            return 2
        names += [p.name.lower().lstrip("_") for p in sorted(d.iterdir()) if p.is_dir() and not p.name.startswith(".")]
    names = sorted({n for n in names if len(n) >= 4})
    parts = [r"\b(?:%s)\w*" % "|".join(STEMS)]
    if names:
        parts.append(r"(?<![a-z0-9])(?:%s)(?![a-z0-9])" % "|".join(re.escape(n) for n in names))
    rx = re.compile("|".join(parts), re.I)
    roots = [ROOT / "plugins" / s for s in AD_SKILLS]
    if a.also_shared:
        roots += [ROOT / "shared"]
    scanned, hits = 0, []
    for base in roots:
        if not base.is_dir():
            print(f"leak check: missing skill folder {base.relative_to(ROOT)}")
            return 2
        for f in sorted(base.rglob("*")):
            if not f.is_file() or f.suffix.lower() not in TEXT:
                continue
            rel = f.relative_to(ROOT)
            if SKIP_DIRS & set(rel.parts) or EXAMPLE_DIRS & set(rel.parts):
                continue
            scanned += 1
            text = BLOB.sub(" ", f.read_text(errors="ignore"))
            for i, line in enumerate(text.splitlines(), 1):
                for m in rx.finditer(line):
                    hits.append(f"{rel}:{i}: {m.group(0)}")
                for w in hashed_hits(line):
                    hits.append(f"{rel}:{i}: {w}")
            name_line = re.sub(r"[/_.-]", " ", str(rel))
            m = rx.search(str(rel).replace("/", " / "))
            for w in ([m.group(0)] if m else []) + hashed_hits(name_line):
                hits.append(f"{rel}: file or folder name has {w}")
    for h in hits:
        print("HIT", h)
    print(f"leak check: {scanned} file(s) scanned in {len(roots)} skill folder(s), {len(names)} extra name(s), {len(hits)} hit(s) outside examples/")
    if scanned == 0:
        return 2
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
