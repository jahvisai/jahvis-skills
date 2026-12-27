#!/usr/bin/env python3
"""Work with brief.json. Standard library only.

  start       The first step. Stops when there are no picked ads. Lists the facts, the picks, the fact sheets
              to read before scoring the offer, the defaults in force and who approves.
  render      Write brief.md from brief.json (so the two never disagree).
  set-status  Change one idea to proposed, approved, change or dropped. Re-renders brief.md.
  summary     Count ideas by status and list the approved ones.

Run inside the advertiser's ads folder (or pass --folder; old --dir and --client still work).
Old flat folders (client.json, brief.json next to it) and new staged folders both work.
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

STATUSES = ("proposed", "approved", "change", "dropped")
PART_NAMES = {"clear_result": "A clear result", "proof": "Proof", "low_risk": "Low risk", "reason_to_act_now": "A true reason to act now"}
MEANING = {
    "clear_result": "the buyer can say in one line what they get",
    "proof": "something real shows it works: reviews, numbers, results, members, years in business",
    "low_risk": "a guarantee or an easy first step, so saying yes is not scary",
    "reason_to_act_now": "a true reason to act now: proof, curiosity, a free resource, or a real event or date. None is invented",
}
STOP_NO_PICKS = ("STOP: no picked ads yet. Pick the ads you want yours to be like first: run the research skill (jah-ads-research), "
                 "build the board (adlib.py board), choose from it, and save each choice with adlib.py pick. Then run this again.")
GENERAL_REASONS = "proof (a result, a count, a review), curiosity (a question or a surprising fact), a free resource, or a real event or date"
# Kinds of business and the true reasons to act that usually fit. An unknown kind is used as written, never replaced.
BUSINESS_TYPES = {
    "local service": "a real opening this week, a seasonal need the buyer already has, proof from nearby customers",
    "store or product": "a real sale date, a restock, a gift date, reviews",
    "restaurant or food": "a real menu date or event, a daily special, photos of the real food",
    "professional service": "a free first call, proof from past clients, a real filing or booking date",
    "online course or coaching": "a free lesson or guide, student results, a real enrollment date",
    "creator, community or membership": "a free resource or a look inside, member count or results, a real live event or launch date, curiosity",
    "software tool": "a free trial or demo, user counts, a real price change date",
    "event": "the real event date, seats that really run out",
}


class Fail(Exception):
    pass


def wspace(a) -> advertiser.Workspace:
    return advertiser.locate(a.dir)


def load(ws: advertiser.Workspace) -> dict:
    p = ws.file("brief.json")
    if not p.exists():
        raise Fail(f"{p} not found")
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"brief.json is not valid JSON: {e}")


def reasons_for(business_type: str) -> tuple[str, str]:
    """(the type as written, the reasons to act that fit it). Unknown types keep their own words."""
    t = (business_type or "").strip()
    low = t.lower()
    if not low:
        return t, GENERAL_REASONS
    if low in BUSINESS_TYPES:
        return t, BUSINESS_TYPES[low]
    for k, v in BUSINESS_TYPES.items():
        keys = [w for w in re.findall(r"[a-z]+", k) if w not in ("or", "and", "service")]
        if any(w in low for w in keys):
            return t, v
    return t, GENERAL_REASONS


def _learns(lf, ws: advertiser.Workspace | None) -> str:
    if not isinstance(lf, dict):
        return "not set"
    p = advertiser.find_pick(ws, lf) if ws else None
    if p:
        who = p.get("advertiser") or "picked ad"
        ad = f", ad {p['ad_id']}" if p.get("ad_id") else ""
        link = f" ({p['link']})" if p.get("link") else ""
        return f"{p['id']}: {who}{ad}{link}"
    name = lf.get("competitor") or lf.get("pick") or "?"
    ad = lf.get("ad_archive_id") or lf.get("ad_id")
    return f"{name}" + (f", ad {ad}" if ad else "") + (f" ({lf['link']})" if lf.get("link") else "")


def render(b: dict, name: str, ws: advertiser.Workspace | None = None) -> str:
    L = []
    a = L.append
    a(f"# Creative brief: {name}\n")
    a(f"Built {b.get('built', date.today().isoformat())}. Status of each idea: proposed (waiting), approved, change (edits wanted) or dropped.\n")
    sc = b["offer_score"]
    a("## Offer score\n")
    a("An offer is what the buyer gets and what it takes to say yes. Each part is scored 1 (weak) to 5 (strong).\n")
    for k, label in PART_NAMES.items():
        e = sc["parts"][k]
        a(f"- **{label}: {e['score']} of 5.** {e['why']} ({MEANING[k]})")
    a(f"\n**Total: {sc['total']} of 20. Weakest part: {PART_NAMES[sc['weakest']]}.**\n")
    a("Three ways to fix it:\n")
    for i, f in enumerate(sc["fixes"], 1):
        need = f.get("needs_from_advertiser") or f.get("needs_from_client")
        a(f"{i}. {f['fix']}" + (f" Needs: {need}" if need else ""))
    a("\nNo fake proof and no fake deadline. A fix that needs a fact nobody has given stays a question until it is answered.\n")
    a(f"## Ideas ({len(b['ideas'])})\n")
    for i in b["ideas"]:
        c = i["copy"]
        a(f"### {i['id']}. {i['name']} [{i['status']}]\n")
        a(f"- **Format:** {i['format']}" + (f" (route: {i['route_hint']})" if i.get("route_hint") else ""))
        a(f"- **Hook:** {i['hook']}")
        a(f"- **Main point:** {i['main_point']}")
        a(f"- **Learns from:** {_learns(i.get('learns_from'), ws)}. We borrow the structure, not the words or the picture.")
        st = i.get("structure") or {}
        if st:
            a("- **Structure (in words):** " + "; ".join(f"{k.replace('_', ' ')}: {v}" for k, v in st.items() if v))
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
            a(f"- **Note:** {i['note']}")
        a("")
    a("The build uses only the advertiser's own colors, words, offer and photos. A competitor's picture is never sent to an image tool.\n")
    return "\n".join(L) + "\n"


def advertiser_name(ws: advertiser.Workspace) -> str:
    try:
        return advertiser.load(ws, required=False).get("name") or "this advertiser"
    except advertiser.AdvertiserError:
        return "this advertiser"


def cmd_start(a) -> int:
    ws = wspace(a)
    try:
        adv = advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        raise Fail(str(e))
    picks = advertiser.picks(ws)
    if not picks:
        print(STOP_NO_PICKS)
        return 1
    kind, reasons = reasons_for(adv.get("business_type", ""))
    o = adv.get("offer") or {}
    print(f"Advertiser: {adv.get('name') or '(no name)'} ({'your own business' if advertiser.is_own(adv) else 'a client'}). Facts: {ws.facts_kind}.")
    print(f"Kind of business: {kind or 'not written yet: ask the user in plain words and use their words'}")
    print(f"True reasons to act that usually fit: {reasons}. Only a real one; none is invented.")
    print(f"Offer on file: what: {o.get('what') or '-'} | price: {o.get('price') or '-'} | guarantee: {o.get('guarantee') or '-'} | "
          f"deadline: {o.get('deadline') or 'none'} | reason to act: {o.get('reason_to_act') or 'none'} | proof lines: {len(o.get('proof') or [])}")
    sheets = advertiser.reference_texts(ws)
    places = []
    if ws.reference:
        places.append(str(ws.reference))
    if ws.brand_folder:
        places.append(str(ws.brand_folder))
    print("Read these before you score the offer (claims may come from them): " + (
        ", ".join(sorted(sheets)) + " in " + " and ".join(places) if sheets else "no offer or proof sheets found, only the facts file"))
    print(f"Picks ({len(picks)}): open each picture and write what makes it work.")
    for p in picks:
        print(f"  {p['id']}: {p.get('advertiser', '?')} | ad {p.get('ad_id', '(own)')} | picture: {p.get('picture') or 'none saved'} | why: {p.get('why', '')}")
    d = advertiser.defaults(ws, adv)
    print(f"Defaults: {d['_used']}. Headline note over {d['headline_warn_chars']}, fail over {d['headline_max_chars']} characters.")
    if advertiser.is_own(adv):
        print("Approval: you approve the ideas right here in the chat. Set each one with: brief.py set-status <id> approved")
    else:
        print(f"Approval: {advertiser.approver(adv)} approves on the plan page (the jah-meta-plan-page skill).")
    return 0


def cmd_render(a) -> int:
    ws = wspace(a)
    b = load(ws)
    try:
        text = render(b, advertiser_name(ws), ws)
    except (KeyError, TypeError) as e:
        raise Fail(f"brief.json is missing {e}. Run validate_brief.py to see what")
    out = ws.file("brief.md", create_parent=True)
    out.write_text(text)
    print(f"Wrote {out} ({len(b['ideas'])} ideas)")
    return 0


def cmd_set(a) -> int:
    ws = wspace(a)
    b = load(ws)
    hit = [i for i in b.get("ideas", []) if i.get("id") == a.idea]
    if not hit:
        raise Fail(f"no idea with id {a.idea}. Ids: {', '.join(i.get('id', '?') for i in b.get('ideas', []))}")
    if a.status == "change" and not a.note:
        raise Fail("status change needs --note: what should change")
    hit[0]["status"] = a.status
    if a.note:
        hit[0]["note"] = a.note
    ws.file("brief.json").write_text(json.dumps(b, indent=2, ensure_ascii=False) + "\n")
    cmd_render(a)
    print(f"{a.idea} is now {a.status}")
    return 0


def cmd_summary(a) -> int:
    b = load(wspace(a))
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

    def folder(p):
        p.add_argument("--dir", "--folder", "--client", dest="dir", default=".", help="the advertiser's ads folder")

    for n in ("start", "render", "summary"):
        folder(sub.add_parser(n))
    s = sub.add_parser("set-status")
    s.add_argument("idea")
    s.add_argument("status", choices=STATUSES)
    s.add_argument("--note", default="")
    folder(s)
    a = ap.parse_args(argv)
    try:
        return {"start": cmd_start, "render": cmd_render, "set-status": cmd_set, "summary": cmd_summary}[a.cmd](a)
    except Fail as e:
        print(f"ERROR {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
