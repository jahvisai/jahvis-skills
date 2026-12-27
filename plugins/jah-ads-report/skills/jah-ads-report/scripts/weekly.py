#!/usr/bin/env python3
"""The job the schedule runs: make the report, then hand it to deliver.py.

  python3 weekly.py --folder .   (--client . works the same)

If the report fails, nothing is delivered. With "draft first" (the default) deliver.py only shows what it would send.
With no delivery.json, the report is written as files and that is all.
Exit codes: 0 all done, otherwise the code of the step that failed.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deliver  # noqa: E402
import folders  # noqa: E402
import report  # noqa: E402


def main(argv=None, make=report.main, hand_over=deliver.main) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    a = p.parse_args(argv)
    print("== %s" % datetime.now().isoformat(timespec="minutes"))
    code = make(["--client", a.client])
    if code:
        print("The report failed, so nothing was delivered.", file=sys.stderr)
        return code
    if not folders.place(a.client, "delivery.json").exists():
        print("No delivery.json, so the report is only in the reports folder.")
        return 0
    return hand_over(["--client", a.client])


if __name__ == "__main__":
    sys.exit(main())
