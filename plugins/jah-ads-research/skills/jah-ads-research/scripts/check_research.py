#!/usr/bin/env python3
"""Check research.md against its rules. Exit 0 = pass, 1 = at least one error.

Usage:
  python3 check_research.py research.md
  python3 check_research.py research.md --ads research/ads-raw.json --today 2026-12-19 [--folder .]
With --ads, every ranked line's "ID <ad id>" and "<n> days" is compared with the pulled data.
Research is not done until picked.md holds at least one pick (the ads the user wants theirs to be like).
The folder is found from research.md (or --folder); old flat folders and new staged folders both work.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

LABEL = re.compile(r"\[(VERIFIED|ESTIMATE)\]")
URL = re.compile(r"https?://\S+\.\S+")
PROOF = re.compile(r"\b(proves?|proven|proof of profit|is profitable|are profitable|makes money|must be profitable|winning ad|winner)\b", re.I)
LONG_DASH = chr(0x2014)
MIN_BREAKDOWNS, MAX_BREAKDOWNS = 5, 8
MIN_BUYER_QUOTES = 3


def sections(text: str) -> dict[str, list[str]]:
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*)$", line)
        if m:
            cur = m.group(1).strip().lower()
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def check(text: str, ads: list[dict] | None, today: date) -> tuple[list[str], list[str]]:
    errs, warns = [], []
    if not text.strip():
        return ["research.md is empty"], []
    if LONG_DASH in text:
        errs.append("a long dash is in the text. Use a comma, period or colon")
    secs = sections(text)
    ranked_key = next((k for k in secs if k.startswith("ranked")), None)
    break_key = next((k for k in secs if k.startswith("breakdown")), None)
    buyer_key = next((k for k in secs if k.startswith("buyer")), None)
    for need, key in (("Ranked ads", ranked_key), ("Breakdowns", break_key), ("Buyer words", buyer_key)):
        if not key:
            errs.append(f"missing section: ## {need}")
    by_id = {str(a.get("ad_archive_id")): a for a in (ads or [])}
    if ranked_key:
        subs = [l[4:].strip().lower() for l in secs[ranked_key] if l.startswith("### ")]
        if not any("image" in t for t in subs):
            errs.append("Ranked ads has no '### Image ads' list. Rank image ads and video ads apart so an image winner is never buried")
        if not any("video" in t for t in subs):
            warns.append("Ranked ads has no '### Video ads' list. Add one (write 'none found' when there are none)")
        lines = [l for l in secs[ranked_key] if re.match(r"^\d+\.\s", l)]
        if not lines:
            errs.append("Ranked ads has no numbered lines")
        for l in lines:
            n = l.split(".")[0]
            if not LABEL.search(l):
                errs.append(f"ranked line {n}: no [VERIFIED] or [ESTIMATE] label")
            if not URL.search(l):
                errs.append(f"ranked line {n}: no link to the ad")
            m_days = re.search(r"(\d+)\s*days", l)
            m_id = re.search(r"\bID\s+([\w-]+)", l)
            if not m_days:
                errs.append(f"ranked line {n}: no days running")
            if ads is not None and m_id:
                a = by_id.get(m_id.group(1))
                if not a:
                    errs.append(f"ranked line {n}: ID {m_id.group(1)} is not in ads-raw.json")
                elif a.get("start_date") and m_days:
                    real = (today - date.fromisoformat(a["start_date"])).days
                    if abs(real - int(m_days.group(1))) > 1:
                        errs.append(f"ranked line {n}: says {m_days.group(1)} days but ads-raw.json gives {real}")
            elif ads is not None and not m_id:
                errs.append(f"ranked line {n}: no 'ID <ad id>' to check against the data")
    if break_key:
        blocks, cur = [], None
        for l in secs[break_key]:
            if l.startswith("### "):
                cur = {"title": l[4:].strip(), "lines": []}
                blocks.append(cur)
            elif cur is not None and l.strip().startswith("- "):
                cur["lines"].append(l.strip())
        if not (MIN_BREAKDOWNS <= len(blocks) <= MAX_BREAKDOWNS):
            errs.append(f"{len(blocks)} breakdowns. Write {MIN_BREAKDOWNS} to {MAX_BREAKDOWNS}")
        if not any("outside" in b["title"].lower() for b in blocks):
            errs.append("no breakdown is marked (outside industry). One must come from outside the client's industry")
        for b in blocks:
            if not any(l.lower().startswith("- link:") and URL.search(l) for l in b["lines"]):
                errs.append(f"{b['title']}: no '- Link:' line with the ad link")
            for l in b["lines"]:
                if l.lower().startswith("- link:"):
                    continue
                if not LABEL.search(l):
                    errs.append(f"{b['title']}: line has no [VERIFIED] or [ESTIMATE] label: {l[:50]}")
            for q in re.findall(r"[\"“]([^\"”]+)[\"”]", " ".join(b["lines"])):
                if len(q.split()) > 25:
                    warns.append(f"{b['title']}: a quote of {len(q.split())} words. Learn the structure, do not copy the ad")
    if buyer_key:
        quotes = [l for l in secs[buyer_key] if l.strip().startswith("- ")]
        if len(quotes) < MIN_BUYER_QUOTES:
            errs.append(f"{len(quotes)} buyer quotes. Write at least {MIN_BUYER_QUOTES}")
        for l in quotes:
            if not re.search(r"[\"“][^\"”]+[\"”]", l):
                errs.append(f"buyer line has no quoted words: {l[:50]}")
            if not URL.search(l):
                errs.append(f"buyer quote has no link: {l[:50]}")
            if not LABEL.search(l):
                errs.append(f"buyer quote has no label: {l[:50]}")
    for i, l in enumerate(text.splitlines(), 1):
        if PROOF.search(l) and not re.search(r"\b(not|never|no)\b|ESTIMATE", l, re.I):
            errs.append(f"line {i}: days running is not proof of profit. Reword or label it [ESTIMATE]: {l.strip()[:60]}")
    return errs, warns


def check_picks(folder) -> list[str]:
    """An error when picked.md has no pick. Research ends with the user's picks."""
    ws = advertiser.locate(folder)
    if advertiser.picks(ws):
        return []
    return [f"no picks in {ws.picked_file}. Research is not done: build the board (adlib.py board), show it to the user, "
            "ask which ads they want theirs to be like and why, then save each with adlib.py pick"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check research.md against its rules.")
    ap.add_argument("research")
    ap.add_argument("--ads", help="research/ads-raw.json, to verify ids and days")
    ap.add_argument("--today", help="YYYY-MM-DD, for tests")
    ap.add_argument("--folder", "--dir", "--client", dest="folder", help="the ads folder (default: found from research.md)")
    a = ap.parse_args(argv)
    p = Path(a.research)
    if not p.exists():
        print(f"ERROR no file at {p}")
        return 1
    ads = None
    if a.ads:
        try:
            ads = json.loads(Path(a.ads).read_text()).get("ads") or []
        except (OSError, json.JSONDecodeError) as e:
            print(f"ERROR cannot read {a.ads}: {e}")
            return 1
        if not ads:
            print("ERROR ads-raw.json has 0 ads. A check on 0 items is not a pass")
            return 1
    errs, warns = check(p.read_text(), ads, date.fromisoformat(a.today) if a.today else date.today())
    errs += check_picks(a.folder or p.resolve().parent)
    for w in warns:
        print("WARN  " + w)
    for e in errs:
        print("ERROR " + e)
    print(f"{len(errs)} errors, {len(warns)} warnings")
    return 1 if errs else 0


if __name__ == "__main__":
    sys.exit(main())
