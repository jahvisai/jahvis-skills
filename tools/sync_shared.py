#!/usr/bin/env python3
"""Keep one source for the code the ad skills share.

Every skill is installed on its own, so each needs its own copy of the shared files. The source is the
shared/ folder. This tool copies it into the skills listed below and checks the copies are byte-identical.
Edit shared/<file>, never a copy.

Usage:
  python3 tools/sync_shared.py           # copy shared/ into the skills
  python3 tools/sync_shared.py --check   # exit 1 if any copy differs or is missing
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHARED = ROOT / "shared"
FACTS = ["jah-meta-client-intake", "jah-meta-plan-page", "jah-ads-audit", "jah-ads-kpis", "jah-ads-optimizer", "jah-ads-report",
         "jah-funnel-tracking-qa", "jah-ads-research", "jah-ads-brief", "jah-static-ads", "jah-video-ads", "jah-ad-builder",
         "jah-ads-landing-page"]
# source file -> [(skill, folder inside the skill)]
COPIES: dict[str, list[tuple[str, str]]] = {
    "advertiser.py": [(s, "scripts") for s in FACTS],
    "ad_defaults.json": [(s, "scripts") for s in FACTS],
    "advertiser.mjs": [("jah-ads-database", "scripts")],
    "ad_rules.py": [(s, "scripts") for s in ("jah-ads-audit", "jah-ads-optimizer", "jah-ads-report")],
    "test_ad_rules.py": [(s, "tests") for s in ("jah-ads-audit", "jah-ads-optimizer", "jah-ads-report")],
    "metaapi.py": [(s, "scripts") for s in ("jah-ads-audit", "jah-ads-report")],
    "advertiser-json.md": [("jah-meta-client-intake", "references")],
    "test_advertiser.py": [("jah-meta-client-intake", "scripts")],
}


def targets() -> list[tuple[Path, Path]]:
    out = []
    for name, places in COPIES.items():
        for skill, sub in places:
            out.append((SHARED / name, ROOT / "plugins" / skill / "skills" / skill / sub / name))
    return out


def main(argv: list[str]) -> int:
    check = "--check" in argv
    bad = 0
    pairs = targets()
    for src, dst in pairs:
        if not src.is_file():
            print(f"FAIL no source {src.relative_to(ROOT)}")
            bad += 1
            continue
        same = dst.is_file() and dst.read_bytes() == src.read_bytes()
        if same:
            continue
        if check:
            print(f"FAIL {dst.relative_to(ROOT)} differs from shared/{src.name} (run tools/sync_shared.py)")
            bad += 1
        else:
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
            print(f"copied shared/{src.name} -> {dst.relative_to(ROOT)}")
    print(f"{len(pairs)} shared copies checked, {bad} problem(s)")
    if not pairs:
        return 2
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
