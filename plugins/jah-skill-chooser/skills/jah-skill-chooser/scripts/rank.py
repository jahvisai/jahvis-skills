#!/usr/bin/env python3
"""rank.py - rank the Skills & MCPs course tools for one student's profile.

Rules, in order of weight:
  goals     +4 for each of the student's goals the tool serves
  business  +2 when the tool fits their business type, +1 when it fits any business
  comfort   beginner: +2 beginner tools, -4 advanced tools; intermediate: -1 advanced tools;
            advanced: +1 advanced tools
  cost      Free +2, Free tier +1, Paid plan or Credits -1 for a beginner (0 otherwise);
            +3 instead when the student already uses the tool, or pays for the vendor it needs
  spread    each of the student's goals first gets its best tool, then the rest fill by score;
            at most two tools from one chapter in the shortlist
A tool that serves none of the student's goals is never recommended.
Ties go to the lower lesson number (chapter overviews list tools in teaching order).

Usage: python3 rank.py --profile profile.json [--top 5] [--json]
Profile: {"business": "...", "goals": [...], "pays_for": [...], "comfort": "beginner|intermediate|advanced"}
Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "tools.json"
COMFORT = {"beginner", "intermediate", "advanced"}
# Words that say nothing about WHICH tool a student owns ("Gmail account", "Claude Max").
GENERIC = {"account", "accounts", "plan", "plans", "claude", "code", "api", "key", "keys", "pro", "max",
           "app", "apps", "the", "and", "free", "paid", "subscription", "tier", "team", "business", "workspace"}


def lesson_key(lid: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", lid))


def words(s: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", s.lower()) if len(w) > 2}


def owned_names(prof: dict) -> list[str]:
    """The tool or vendor names the student already uses, generic words removed."""
    out = []
    for p in prof.get("pays_for", []):
        core = " ".join(w for w in re.findall(r"[a-z0-9]+", p.lower()) if w not in GENERIC)
        if len(core) > 1:
            out.append(core)
    return out


def owns(tool: dict, names: list[str]) -> list[str]:
    """Names the student owns that this tool IS or NEEDS, matched as whole names."""
    name = " ".join(re.findall(r"[a-z0-9]+", tool["name"].lower()))
    needs = " ".join(" ".join(re.findall(r"[a-z0-9]+", n.lower())) for n in tool.get("needs", []) + [tool.get("cost_note", "")])
    return [n for n in names if n == name or re.search(rf"(?<![a-z0-9]){re.escape(n)}(?![a-z0-9])", f"{name} | {needs}")]


def score(tool: dict, prof: dict) -> tuple[int, list[str]]:
    why: list[str] = []
    hits = [g for g in prof["goals"] if g in tool.get("goals", [])]
    if not hits:
        return -999, why
    s = 4 * len(hits)
    why.append("helps with " + ", ".join(hits))
    biz = tool.get("business", [])
    if prof["business"] in biz:
        s += 2
        why.append(f"fits a {prof['business']} business")
    elif "any" in biz:
        s += 1
    lvl, mine = tool.get("comfort", "intermediate"), prof["comfort"]
    if mine == "beginner":
        s += 2 if lvl == "beginner" else (-4 if lvl == "advanced" else 0)
    elif mine == "intermediate":
        s += -1 if lvl == "advanced" else 0
    elif lvl == "advanced":
        s += 1
    owned = owns(tool, owned_names(prof))
    cost = tool.get("cost", "Free")
    if owned:
        s += 3
        why.append("uses " + ", ".join(owned) + ", which you already have")
    elif cost == "Free":
        s += 2
    elif cost == "Free tier":
        s += 1
    elif mine == "beginner":
        s -= 1
    return s, why


def rank(tools: list[dict], prof: dict, top: int) -> list[dict]:
    scored = []
    for t in tools:
        s, why = score(t, prof)
        if s > -999:
            scored.append((-s, lesson_key(t["lesson_id"]), t, why, s))
    scored.sort(key=lambda x: (x[0], x[1]))
    out, per_chapter, taken = [], {}, set()

    def take(t: dict, why: list[str], s: int) -> bool:
        if t["name"] in taken or per_chapter.get(t["chapter"], 0) >= 2 or len(out) >= top:
            return False
        per_chapter[t["chapter"]] = per_chapter.get(t["chapter"], 0) + 1
        taken.add(t["name"])
        out.append({**t, "score": s, "why": "; ".join(why)})
        return True

    for goal in prof["goals"]:                      # every goal gets its best tool first
        for _, _, t, why, s in scored:
            if goal in t.get("goals", []) and take(t, why, s):
                break
    for _, _, t, why, s in scored:                  # then fill by score
        take(t, why, s)
    return sorted(out, key=lambda t: (-t["score"], lesson_key(t["lesson_id"])))


def load_profile(p: Path) -> dict:
    prof = json.loads(p.read_text())
    prof["goals"] = [g.strip().lower() for g in prof.get("goals", []) if g.strip()]
    prof["business"] = (prof.get("business") or "other").strip().lower()
    prof["comfort"] = (prof.get("comfort") or "beginner").strip().lower()
    if prof["comfort"] not in COMFORT:
        raise SystemExit(f"comfort must be one of {sorted(COMFORT)}")
    if not prof["goals"]:
        raise SystemExit("profile needs at least one goal")
    return prof


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--profile", required=True, type=Path)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--json", action="store_true", help="print JSON instead of a list")
    a = ap.parse_args()
    tools = json.loads(DATA.read_text())["tools"]
    picks = rank(tools, load_profile(a.profile), a.top)
    if a.json:
        print(json.dumps(picks, indent=1))
        return 0
    if not picks:
        print("No tool in the course matches those goals. Try a broader goal.")
        return 0
    for i, t in enumerate(picks, 1):
        needs = ", ".join(t.get("needs") or []) or "nothing extra"
        print(f"{i}. {t['name']} ({t['kind']}): {t['what']}")
        print(f"   Why: {t['why']}. Cost: {t['cost']}. Needs: {needs}.")
        print(f"   Install: {t['install']}")
        print(f"   Lesson: {t['lesson_id']}, {t['lesson_title']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
