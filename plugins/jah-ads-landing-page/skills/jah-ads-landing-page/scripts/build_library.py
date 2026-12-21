#!/usr/bin/env python3
"""Build every sample page in library/samples/<template>-<style>/ from library/page-json/. Run before opening library/gallery.html.

  python3 scripts/build_library.py            build all 22 samples
  python3 scripts/build_library.py quote      build one template (both styles)
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import build_page as B  # noqa: E402

LIB = HERE.parent / "library"


def main(argv):
    only = argv[1] if len(argv) > 1 else None
    ids = sorted(p.parent.name for p in (HERE.parent / "templates").glob("*/template.json"))
    bad = 0
    for tid in ids:
        if only and tid != only:
            continue
        for style in ("a", "b"):
            out = LIB / "samples" / f"{tid}-{style}"
            if B.main(["sample", "--template", tid, "--style", style, "--out", str(out)]):
                bad += 1
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
