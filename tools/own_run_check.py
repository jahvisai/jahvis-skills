#!/usr/bin/env python3
"""Own-business run, end to end, in an empty folder. No network, no paid call, no client step.

It runs each skill's real command the way a person would: set up your own business, build the board from saved
competitor ads, pick one, start the brief, write it, check it and render it. Then it proves what must NOT be there:
no client.json, no intake form, no plan page and no agency ID.

  python3 tools/own_run_check.py            exit 0 when the run reaches a finished brief, 1 when a step fails
  python3 tools/own_run_check.py --keep     keep the folder and print where it is
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
TODAY = "2026-12-23"
BLOCKED = ("client.json", "form.config.json", "plan.config.json")
BLOCKED_DIRS = ("intake", "site")
STRUCTURE = {"shape": "4:5 photo", "hook_position": "top third, large", "subject_position": "writer at a desk, right side",
             "text_share": "about a fifth of the frame", "background": "a plain room in evening light"}
HOOKS = ["A first draft takes 90 quiet evenings", "Write beside people who also show up", "Your book needs a Tuesday habit",
         "The page count we post every Sunday", "What members do at 7pm", "One hour, one page, every weeknight",
         "Finish the chapter you keep restarting", "Stuck at chapter three? Read this"]
TOPICS = ["habit", "company", "tuesday", "count", "members", "hour", "chapter", "stuck"]


def script(skill: str, name: str) -> str:
    return str(REPO / "plugins" / skill / "skills" / skill / "scripts" / name)


def run(step: str, cmd: list[str], want: int = 0) -> str:
    p = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
    ok = p.returncode == want
    print(f"{'ok  ' if ok else 'FAIL'} {step} (exit {p.returncode})")
    if not ok:
        print((p.stdout + p.stderr)[-1500:])
        raise SystemExit(1)
    return p.stdout + p.stderr


def raw_ad(i: int, competitor: str, start: str, copies: int) -> dict:
    """One saved competitor ad with no picture address, so the board never goes to the network."""
    return {"ad_archive_id": str(i), "competitor": competitor, "tier": "direct", "page_id": "1", "format": "static",
            "start_date": start, "primary_text": f"Words from ad {i} by {competitor} about writing every week",
            "headline": f"Headline {i}", "copies": copies, "ad_library_url": f"https://www.facebook.com/ads/library/?id={i}",
            "media": []}


def idea(n: int) -> dict:
    t = TOPICS[n]
    return {"id": f"i{n + 1:02d}", "name": f"Idea {t}", "status": "proposed", "format": "static" if n % 2 == 0 else "video",
            "hook": HOOKS[n], "main_point": f"The club makes the {t} easy to keep",
            "learns_from": {"pick": "pick-1"}, "structure": dict(STRUCTURE),
            "rule": "No made-up proof and no made-up deadline.", "rule_source": "ours", "proof_used": [],
            "copy": {"primary_texts": [f"The {t} is the hard part of a book. The club meets online each weeknight.",
                                       f"Writers lose the {t} alone. Sit in a quiet room with others who write.",
                                       f"Keep the {t} going with a room that starts on time."],
                     "headlines": [f"Keep the {t}", f"A room for the {t}", f"The {t}, kept"],
                     "descriptions": [f"About the {t}", f"More on the {t}"], "cta": "Learn More", "on_image_line": f"Keep the {t}"}}


def brief() -> dict:
    parts = {k: {"score": s, "why": w} for k, s, w in (
        ("clear_result", 4, "A finished first draft."), ("proof", 3, "A member count."),
        ("low_risk", 3, "Cancel any month."), ("reason_to_act_now", 1, "No true deadline, so none is used."))}
    return {"offer_score": {"parts": parts, "weakest": "reason_to_act_now", "total": 11,
                            "fixes": [{"fix": "Show a member's finished page count."}, {"fix": "Name the weeknight hour."},
                                      {"fix": "Say that a member can cancel any month."}]},
            "ideas": [idea(n) for n in range(8)]}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--keep", action="store_true", help="keep the folder and print where it is")
    a = ap.parse_args(argv)
    root = Path(tempfile.mkdtemp(prefix="own-run-")).resolve()
    t = root / "my-business"
    t.mkdir()
    try:
        print(f"Empty folder: {len(list(t.iterdir()))} files in it before the run")
        run("1 set up your own business (5 answers, no form)", [
            script("jah-meta-client-intake", "intake.py"), "setup", "--folder", str(t), "--type", "own",
            "--name", "Evening Writers Club", "--owner", "Jordan Ellis", "--result", "sales", "--max-cost", "45",
            "--competitors", "Example Novel Lab, Example Story Circle", "--reason-to-act", "none"])
        run("2 the facts pass the check", [script("jah-meta-client-intake", "intake.py"), "check", str(t)])
        sys.path.insert(0, str(REPO / "shared"))
        import advertiser  # noqa: E402  (the shared loader, the same file every skill carries)
        ws = advertiser.locate(t)
        adv = advertiser.load(ws)
        if not advertiser.is_own(adv):
            print("FAIL the facts file is not type own")
            return 1
        raw = ws.file("research/ads-raw.json", create_parent=True)
        raw.write_text(json.dumps({"ads": [raw_ad(701, "Example Novel Lab", "2026-04-01", 4),
                                           raw_ad(702, "Example Novel Lab", "2026-12-18", 1),
                                           raw_ad(801, "Example Story Circle", "2026-06-10", 2)]}))
        out = run("3 build the board of winning image ads", [script("jah-ads-research", "adlib.py"), "board", "--folder", str(t), "--today", TODAY])
        if "image ads only" not in out:
            print("FAIL the board did not say it reads image ads only")
            return 1
        run("4 the brief refuses to start before a pick", [script("jah-ads-brief", "brief.py"), "start", "--folder", str(t)], want=1)
        shot = ws.file("research/shot-701.png", create_parent=True)
        shot.write_bytes(b"\x89PNG\r\n\x1a\n")
        run("5 pick the ad you want yours to be like", [
            script("jah-ads-research", "adlib.py"), "pick", "--folder", str(t), "--ad", "701",
            "--why", "Her own story first, then the offer", "--look", "4:5, a writer at a desk, headline across the top third",
            "--picture", str(shot)])
        picked = advertiser.picks(ws)
        if len(picked) != 1 or "do_not_copy" not in picked[0]:
            print("FAIL picked.md does not hold one pick with a do_not_copy line")
            return 1
        out = run("6 start the brief (after the pick)", [script("jah-ads-brief", "brief.py"), "start", "--folder", str(t)])
        if "pick-1" not in out:
            print("FAIL the brief start did not list the pick")
            return 1
        ws.file("brief.json", create_parent=True).write_text(json.dumps(brief(), indent=2))
        run("7 the brief passes its check", [script("jah-ads-brief", "validate_brief.py"), "--folder", str(t), "--require-proposed"])
        run("8 render the finished brief", [script("jah-ads-brief", "brief.py"), "render", "--folder", str(t)])
        brief_md = ws.file("brief.md")
        if not brief_md.is_file() or brief_md.stat().st_size < 200:
            print("FAIL brief.md was not written")
            return 1
        files = [p for p in t.rglob("*") if p.is_file()]
        bad = [str(p.relative_to(t)) for p in files if p.name in BLOCKED or any(part in BLOCKED_DIRS for part in p.relative_to(t).parts)]
        agency = [str(p.relative_to(t)) for p in files if p.suffix in (".json", ".md") and "agency" in p.read_text(errors="ignore").lower()]
        print(f"Checked {len(files)} files made by the run")
        if not files or bad or agency:
            print(f"FAIL client-only files: {bad or 'none'}; files that mention an agency ID: {agency or 'none'}")
            return 1
        print("ok   no client.json, no intake form, no plan page, no agency ID")
        print(f"PASS own-business run reached a finished brief: {brief_md.relative_to(t)}")
        return 0
    finally:
        if a.keep:
            print(f"Kept: {t}")
        else:
            shutil.rmtree(root, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
