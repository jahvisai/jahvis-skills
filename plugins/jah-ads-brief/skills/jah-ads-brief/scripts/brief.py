#!/usr/bin/env python3
"""Work with brief.json. Standard library only.

  render      Write brief.md from brief.json (so the two never disagree).
  set-status  Change one idea to proposed, approved, change or dropped. Re-renders brief.md.
  summary     Count ideas by status and list the approved ones.

Run inside the client folder (or pass --dir).
"""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path

STATUSES = ("proposed", "approved", "change", "dropped")
PART_NAMES = {"clear_result": "A clear result", "proof": "Proof", "low_risk": "Low risk", "reason_to_act_now": "A true reason to act now"}
MEANING = {
    "clear_result": "the buyer can say in one line what they get",
    "proof": "something real shows it works: reviews, numbers, photos, years in business",
    "low_risk": "a guarantee or an easy first step, so saying yes is not scary",
    "reason_to_act_now": "a real deadline or limit. If there is no real one, this part stays low and we do not invent one",
}


class Fail(Exception):
    pass


def load(d: Path) -> dict:
    p = d / "brief.json"
    if not p.exists():
        raise Fail(f"{p} not found")
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"brief.json is not valid JSON: {e}")


def render(b: dict, name: str) -> str:
    L = []
    a = L.append
    a(f"# Creative brief: {name}\n")
    a(f"Built {b.get('built', date.today().isoformat())}. Status of each idea: proposed (waiting), approved, change (client wants edits) or dropped.\n")
    sc = b["offer_score"]
    a("## Offer score\n")
    a("An offer is what the buyer gets and what it takes to say yes. Each part is scored 1 (weak) to 5 (strong).\n")
    for k, label in PART_NAMES.items():
        e = sc["parts"][k]
        a(f"- **{label}: {e['score']} of 5.** {e['why']} ({MEANING[k]})")
    a(f"\n**Total: {sc['total']} of 20. Weakest part: {PART_NAMES[sc['weakest']]}.**\n")
    a("Three ways to fix it:\n")
    for i, f in enumerate(sc["fixes"], 1):
        need = f" Needs from the client: {f['needs_from_client']}" if f.get("needs_from_client") else ""
        a(f"{i}. {f['fix']}{need}")
    a("\nNo fake proof and no fake deadline. A fix that needs a fact the client has not given stays a question until they answer.\n")
    a(f"## Ideas ({len(b['ideas'])})\n")
    for i in b["ideas"]:
        c = i["copy"]
        lf = i["learns_from"]
        a(f"### {i['id']}. {i['name']} [{i['status']}]\n")
        a(f"- **Format:** {i['format']}")
        a(f"- **Hook:** {i['hook']}")
        a(f"- **Main point:** {i['main_point']}")
        a(f"- **Learns from:** {lf['competitor']}, ad {lf['ad_archive_id']}" + (f" ({lf['link']})" if lf.get("link") else "") + ". We borrow the structure, not the words.")
        a(f"- **Rule it must pass ({i['rule_source']}):** {i['rule']}")
        if i.get("proof_used"):
            a("- **Proof used:** " + "; ".join(i["proof_used"]))
        a("- **Primary texts:**")
        for t in c["primary_texts"]:
            a(f"  - {t}")
        a("- **Headlines:**")
        for t in c["headlines"]:
            a(f"  - {t} ({len(t)} characters)")
        a("- **Descriptions:**")
        for t in c["descriptions"]:
            a(f"  - {t}")
        a(f"- **Button:** {c['cta']}")
        a(f"- **Line on the image:** {c['on_image_line']}")
        if i.get("note"):
            a(f"- **Client note:** {i['note']}")
        a("")
    return "\n".join(L) + "\n"


def client_name(d: Path) -> str:
    p = d / "client.json"
    try:
        return json.loads(p.read_text()).get("name", "this client")
    except (OSError, json.JSONDecodeError):
        return "this client"


def cmd_render(a) -> int:
    d = Path(a.dir)
    b = load(d)
    try:
        text = render(b, client_name(d))
    except (KeyError, TypeError) as e:
        raise Fail(f"brief.json is missing {e}. Run validate_brief.py to see what")
    (d / "brief.md").write_text(text)
    print(f"Wrote {d / 'brief.md'} ({len(b['ideas'])} ideas)")
    return 0


def cmd_set(a) -> int:
    d = Path(a.dir)
    b = load(d)
    hit = [i for i in b.get("ideas", []) if i.get("id") == a.idea]
    if not hit:
        raise Fail(f"no idea with id {a.idea}. Ids: {', '.join(i.get('id', '?') for i in b.get('ideas', []))}")
    if a.status == "change" and not a.note:
        raise Fail("status change needs --note: what the client wants changed")
    hit[0]["status"] = a.status
    if a.note:
        hit[0]["note"] = a.note
    (d / "brief.json").write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n")
    cmd_render(a)
    print(f"{a.idea} is now {a.status}")
    return 0


def cmd_summary(a) -> int:
    b = load(Path(a.dir))
    ideas = b.get("ideas") or []
    if not ideas:
        print("0 ideas. That is a failure, not a pass.")
        return 1
    count = {s: 0 for s in STATUSES}
    for i in ideas:
        count[i.get("status", "?")] = count.get(i.get("status", "?"), 0) + 1
    print("  ".join(f"{s}: {n}" for s, n in count.items()))
    for i in ideas:
        if i.get("status") == "approved":
            print(f"  approved {i['id']}: {i['name']} ({i['format']})")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for n in ("render", "summary"):
        sub.add_parser(n).add_argument("--dir", default=".")
    s = sub.add_parser("set-status")
    s.add_argument("idea")
    s.add_argument("status", choices=STATUSES)
    s.add_argument("--note", default="")
    s.add_argument("--dir", default=".")
    a = ap.parse_args(argv)
    try:
        return {"render": cmd_render, "set-status": cmd_set, "summary": cmd_summary}[a.cmd](a)
    except Fail as e:
        print(f"ERROR {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
