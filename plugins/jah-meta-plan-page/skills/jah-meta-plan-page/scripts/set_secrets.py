#!/usr/bin/env python3
"""Make the plan's password and signing secret, keep them in the client's .env, and set them on Vercel. Prints names only.

  set_secrets.py --client DIR                                     make PLAN_PASSWORD and PLAN_SECRET if missing, then set both
  set_secrets.py --client DIR --notice                            also set the notice settings that are in .env
  set_secrets.py --client DIR --local-only                        make them in .env, set nothing on Vercel

Run it after `vercel link` in plan/site. Each value goes to the Vercel command through its input, never in the command
line and never on the screen. Exit 0 = done. Exit 1 = stopped, with the reason.
"""
import argparse
import os
import re
import secrets
import shlex
import subprocess
import sys
from pathlib import Path

MAKE = {"PLAN_PASSWORD": lambda: secrets.token_urlsafe(9), "PLAN_SECRET": lambda: secrets.token_urlsafe(32)}
NOTICE = ["NOTICE_SLACK_WEBHOOK", "RESEND_API_KEY", "NOTICE_EMAIL_FROM", "NOTICE_EMAIL_TO"]


def read_env(path):
    out = {}
    for line in path.read_text().splitlines() if path.exists() else []:
        m = re.match(r"^\s*(?:export\s+)?([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$", line)
        if m:
            out[m.group(1)] = m.group(2).strip("'\"")
    return out


def add_missing(path, have):
    made = [k for k in MAKE if not have.get(k)]
    if made:
        old = [ln for ln in (path.read_text().splitlines() if path.exists() else []) if not any(re.match(rf"^\s*{k}\s*=\s*$", ln) for k in made)]
        for k in made:
            have[k] = MAKE[k]()
            old.append(f"{k}={have[k]}")
        fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w") as f:
            f.write("\n".join(old) + "\n")
        os.chmod(path, 0o600)
    return made


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client", required=True)
    ap.add_argument("--notice", action="store_true", help="also set " + ", ".join(NOTICE) + " when they are in .env")
    ap.add_argument("--local-only", action="store_true")
    ap.add_argument("--vercel", default="npx vercel@latest", help="the Vercel command (default: npx vercel@latest)")
    a = ap.parse_args(argv)
    client = Path(a.client).expanduser().resolve()
    env, site = client / ".env", client / "plan" / "site"
    ignore = client / ".gitignore"
    if ".env" not in (ignore.read_text().split() if ignore.exists() else []):
        print(f"STOPPED: {ignore} must have a line that says .env, so the password never reaches GitHub.", file=sys.stderr)
        return 1
    have = read_env(env)
    made = add_missing(env, have)
    if len(have["PLAN_SECRET"]) < 16:
        print("STOPPED: PLAN_SECRET in .env is shorter than 16 characters. Delete that line and run this again.", file=sys.stderr)
        return 1
    print(f"In {env}: " + ", ".join(f"{k} ({'made now' if k in made else 'already there'})" for k in MAKE))
    if a.local_only:
        return 0
    if not (site / ".vercel" / "project.json").exists():
        print(f"STOPPED: {site} is not linked to a Vercel project. Run the link step first.", file=sys.stderr)
        return 1
    names = list(MAKE) + ([k for k in NOTICE if have.get(k)] if a.notice else [])
    if a.notice and len(names) == len(MAKE):
        print("STOPPED: --notice needs NOTICE_SLACK_WEBHOOK, or all 3 email settings, in .env.", file=sys.stderr)
        return 1
    for k in names:
        r = subprocess.run([*shlex.split(a.vercel), "env", "add", k, "production", "--force", "--yes"], cwd=site, input=have[k], capture_output=True, text=True)
        if r.returncode != 0:
            why = (r.stderr or r.stdout).strip()[-300:]
            for v in have.values():
                why = why.replace(v, "***") if v else why
            print(f"STOPPED: Vercel did not accept {k}: {why}", file=sys.stderr)
            return 1
        print(f"Set on Vercel (production): {k}")
    print("Deploy again now. A change to these settings reaches the page only with a new deploy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
