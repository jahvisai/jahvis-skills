#!/usr/bin/env python3
"""Go-live tracking check for Meta ads. Send one test lead, order or join down each path, record the evidence, and this grades it.

  qa.py init   --folder DIR [--paths focused_page,website_page]   write tracking/evidence.json to fill in
  qa.py links  --folder DIR                                       print the test link for each path
  qa.py crm    --folder DIR --path NAME (--csv FILE | --row TEXT) --find TEXT   copy the test row from your records export
  qa.py check  --folder DIR                                       grade it, write tracking/proof.json and proof.md

--client DIR works the same as --folder DIR. The facts come from advertiser.json (or an old client.json).
Paths: 4 lead paths (focused_page, website_page, text_signup, instant_form), checkout (a direct purchase) and
community_join (a join on a hosted community or membership platform). With no --paths, init picks from goal.result
and offer.billing. In a staged folder the files live in 3-launches/tracking/.

Exit 0 = PASS (the go-live gate). Exit 1 = FAIL (ads stay paused). Exit 2 = wrong usage.
Missing evidence is a failure, never a skip. 0 paths tested is a failure.
"""
import argparse
import csv
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

FACTS = "advertiser.json (or an old client.json)"

TAGS = {"utm_campaign": "campaign", "utm_term": "ad_set", "utm_content": "ad"}
LEAD_PATHS = ("focused_page", "website_page", "text_signup", "instant_form")
PATHS = LEAD_PATHS + ("checkout", "community_join")
CHECKOUT_STEPS = ("ViewContent", ("AddToCart", "InitiateCheckout"), "Purchase")
CANNOT_TRACK = ("what happens inside the hosted platform (its own join page and payment), unless it offers a conversion hook",
                "a join that happens days after the click, on another device, or without the tagged link")


def paths_for(adv):
    """(paths, why) picked from the facts: a lead path, checkout, or community_join."""
    goal = str((adv.get("goal") or {}).get("result") or "").lower()
    billing = re.sub(r"[\s-]+", "_", str((adv.get("offer") or {}).get("billing") or "").lower())
    price = str((adv.get("offer") or {}).get("price") or "").strip()
    if re.search(r"lead|call|book|form|quote|appointment|consult|trial", goal):
        return ["focused_page"], f"goal.result is {goal!r}: a lead comes first"
    if re.search(r"join|member|communit|subscri", goal) or billing in ("monthly", "subscription", "recurring", "membership"):
        return ["community_join"], "a membership or community join" + (f" (goal.result {goal!r})" if goal else f" (offer.billing {billing!r})")
    if re.search(r"sale|purchase|checkout|order|buy", goal) or (billing == "one_time" and price):
        return ["checkout"], "a direct purchase" + (f" (goal.result {goal!r})" if goal else " (a one-time price)")
    return ["focused_page"], "no sales or join goal found, so the lead path is used"

COLS = {"campaign": ("utm_campaign", "campaign"), "ad_set": ("utm_term", "ad set", "adset", "ad_set", "term"),
        "ad": ("utm_content", "ad name", "ad_name", "content"), "fbclid": ("fbclid",), "fbc": ("_fbc", "fbc"), "fbp": ("_fbp", "fbp"),
        "ref": ("id", "lead id", "lead_id", "row id", "record id")}


def blank_path(name, landing="https://", campaign="", ad_set="", ad="QA-TEST"):
    if name == "checkout":
        return blank_checkout(landing, campaign, ad_set, ad)
    if name == "community_join":
        return blank_join(landing, campaign, ad_set, ad)
    return {"path": name, "landing_url": landing, "event": "Lead",
            "expect": {"campaign": campaign, "ad_set": ad_set, "ad": ad, "fbclid": f"QATEST{name.replace('_', '').upper()}"},
            "form_url_seen": "", "thank_you": {"url": "", "auto_redirect": None},
            "crm": {"ref": "", "campaign": "", "ad_set": "", "ad": "", "fbclid": "", "where": ""},
            "events": [{"name": "Lead", "via": "browser", "seen": None, "event_id": ""}, {"name": "Lead", "via": "server", "seen": None, "event_id": ""}],
            "meta_checker": {"ok": None, "evidence": ""}}


def _expect(name, campaign, ad_set, ad):
    return {"campaign": campaign, "ad_set": ad_set, "ad": ad, "fbclid": f"QATEST{name.replace('_', '').upper()}"}


def blank_checkout(landing, campaign, ad_set, ad):
    return {"path": "checkout", "landing_url": landing, "event": "Purchase", "expect": _expect("checkout", campaign, ad_set, ad),
            "form_url_seen": "", "thank_you": {"url": "", "auto_redirect": None},
            "crm": {"ref": "", "campaign": "", "ad_set": "", "ad": "", "fbclid": "", "where": ""},
            "events": [{"name": "ViewContent", "via": "browser", "seen": None, "event_id": ""},
                       {"name": "InitiateCheckout", "via": "browser", "seen": None, "event_id": ""},
                       {"name": "Purchase", "via": "browser", "seen": None, "event_id": "", "value": None, "currency": "", "fbc": ""},
                       {"name": "Purchase", "via": "server", "seen": None, "event_id": "", "value": None, "currency": "", "fbc": ""}],
            "meta_checker": {"ok": None, "evidence": ""}}


def blank_join(landing, campaign, ad_set, ad):
    return {"path": "community_join", "landing_url": landing, "event": "CompleteRegistration", "expect": _expect("community_join", campaign, ad_set, ad),
            "click_out": {"url_seen": "", "event": "", "event_seen": None},
            "welcome_page": {"url": "", "event_seen": None},
            "platform_hook": {"has_one": None, "evidence": ""},
            "hand_count": {"who": "", "how": "", "first_week": ""},
            "crm": {"ref": "", "where": ""},
            "meta_checker": {"ok": None, "evidence": ""},
            "cannot_track": list(CANNOT_TRACK)}


def captured(e) -> bool:
    """An event counts only when the tester watched it arrive: "seen" is true, or its event id was written down.
    A name that is only listed in the test file (as every new test file lists them) proves nothing."""
    return isinstance(e, dict) and (e.get("seen") is True or bool(str(e.get("event_id") or "").strip()))


NOT_SEEN = "listed in the test file but not marked as seen. Watch it arrive in Meta's Test events tab, then set \"seen\": true on it (and write its event id if one shows)"


def grade_checkout(p):
    r, exp = [], p.get("expect") or {}
    form = p.get("form_url_seen") or ""
    q = parse_qs(urlparse(form).query)
    lost = [t for t, k in TAGS.items() if not exp.get(k) or q.get(t, [None])[0] != exp[k]]
    r.append(("tags reach the checkout", bool(form) and not lost,
              "no checkout address recorded" if not form else ("wrong or missing: " + ", ".join(lost) if lost else "all 3 tags on the checkout address")))
    listed = p.get("events") or []
    evs = [e for e in listed if captured(e)]
    names, listed_names = {e.get("name") for e in evs}, {e.get("name") for e in listed if isinstance(e, dict)}
    for step in CHECKOUT_STEPS:
        want = step if isinstance(step, tuple) else (step,)
        ok = any(w in names for w in want)
        r.append(("%s event fires" % " or ".join(want), ok,
                  "seen" if ok else NOT_SEEN if any(w in listed_names for w in want) else "not captured in Test events"))
    buys = [e for e in evs if e.get("name") == "Purchase"]
    priced = bool(buys) and all(isinstance(e.get("value"), (int, float)) and not isinstance(e.get("value"), bool) and e["value"] > 0
                                and re.fullmatch(r"[A-Z]{3}", str(e.get("currency") or "")) for e in buys)
    r.append(("Purchase carries value and currency", priced,
              "value and a 3-letter currency on every Purchase" if priced else "a Purchase is missing its value or currency, so return on ad spend cannot be read"))
    r.append(once(buys, "Purchase"))
    crm = p.get("crm") or {}
    r.append(("test order is in the order records", bool(crm.get("ref")), crm.get("where") or "no order id recorded"))
    wrong = [k for k in TAGS.values() if not exp.get(k) or crm.get(k) != exp[k]]
    r.append(("order shows the right ad name", bool(crm.get("ref")) and not wrong, "wrong or empty: " + ", ".join(wrong) if wrong else exp.get("ad")))
    click = bool(exp.get("fbclid")) and (exp["fbclid"] in (crm.get("fbclid") or "") or any(exp["fbclid"] in str(e.get("fbc") or "") for e in buys))
    r.append(("click id sent with the purchase", click, "test fbclid found" if click else "the test fbclid is not in the order or in the Purchase fbc"))
    ty = p.get("thank_you") or {}
    own = bool(ty.get("url")) and urlparse(ty["url"]).path.rstrip("/") != urlparse(form or p.get("landing_url", "")).path.rstrip("/")
    r.append(("own order confirmation page", own, ty.get("url") or "no confirmation page address recorded"))
    m = p.get("meta_checker") or {}
    r.append(("Meta's Test events tab sees it", m.get("ok") is True and bool(m.get("evidence")), m.get("evidence") or "not checked"))
    return r


def grade_join(p):
    """A join on a platform you do not fully control: what can be tracked, and the honest fallback for the rest."""
    r, exp = [], p.get("expect") or {}
    co = p.get("click_out") or {}
    r.append(("click out to the platform is recorded", co.get("event_seen") is True and bool(co.get("event")),
              ("%s event seen on the click" % co["event"]) if co.get("event_seen") is True and co.get("event") else "no click-out event recorded on your own page"))
    wp, hook, hand = p.get("welcome_page") or {}, p.get("platform_hook") or {}, p.get("hand_count") or {}
    ways = []
    if wp.get("url") and wp.get("event_seen") is True:
        ways.append("welcome page %s fires the join event" % wp["url"])
    if hook.get("has_one") is True and hook.get("evidence"):
        ways.append("the platform's own conversion hook: %s" % hook["evidence"])
    if hand.get("who") and hand.get("how"):
        ways.append("joins counted by hand against ad clicks by date (%s, %s)" % (hand["who"], hand["how"]))
    r.append(("joins are counted one way or another", bool(ways),
              "; ".join(ways) if ways else "no welcome page event, no platform hook and no hand count. Set up the hand count at least"))
    crm = p.get("crm") or {}
    r.append(("test join shows in the member list", bool(crm.get("ref")), crm.get("where") or "no member row recorded (use a free test seat or a refunded join)"))
    m = p.get("meta_checker") or {}
    r.append(("Meta's Test events tab sees it", m.get("ok") is True and bool(m.get("evidence")), m.get("evidence") or "not checked"))
    return r


def once(ev, name):
    b, s = [e for e in ev if e.get("via") == "browser"], [e for e in ev if e.get("via") == "server"]
    if not ev:
        return ("Meta counts the %s once" % name, False, f"no {name} event captured")
    if len(b) > 1 or len(s) > 1:
        return ("Meta counts the %s once" % name, False, f"{len(b)} browser and {len(s)} server events: fired more than once")
    if b and s:
        same = bool(b[0].get("event_id")) and b[0].get("event_id") == s[0].get("event_id")
        return ("Meta counts the %s once" % name, same, "browser and server copy share 1 event id" if same else "browser and server copies have different or empty event ids, so Meta counts 2")
    if s:
        return ("Meta counts the %s once" % name, bool(s[0].get("event_id")), "1 server event")
    return ("Meta counts the %s once" % name, True, "1 event, browser")


def grade(p):
    """[(check, ok, what was seen)] for one path."""
    if p.get("path") == "checkout":
        return grade_checkout(p)
    if p.get("path") == "community_join":
        return grade_join(p)
    r, exp = [], p.get("expect") or {}
    instant = p.get("path") == "instant_form"
    form = p.get("form_url_seen") or ""
    q = parse_qs(urlparse(form).query)
    if instant:
        r.append(("tags reach the form", True, "not needed: Meta's own form records the ad"))
    else:
        lost = [t for t, k in TAGS.items() if not exp.get(k) or q.get(t, [None])[0] != exp[k]]
        r.append(("tags reach the form", bool(form) and not lost,
                  "no form address recorded" if not form else ("wrong or missing: " + ", ".join(lost) if lost else "all 3 tags on the form address")))
    crm = p.get("crm") or {}
    r.append(("test lead is in the CRM", bool(crm.get("ref")), crm.get("where") or "no CRM row id recorded"))
    wrong = [k for k in TAGS.values() if not exp.get(k) or crm.get(k) != exp[k]]
    r.append(("CRM row shows the right ad name", bool(crm.get("ref")) and not wrong, "wrong or empty: " + ", ".join(wrong) if wrong else exp["ad"]))
    if instant:
        r.append(("click id saved with the lead", True, "not needed: Meta's own form records the click"))
    else:
        ok = bool(exp.get("fbclid")) and exp["fbclid"] in (crm.get("fbclid") or "")
        r.append(("click id saved with the lead", ok, "fbclid found in the CRM row" if ok else "the test fbclid is not in the CRM row"))
    ty = p.get("thank_you") or {}
    if instant:
        r.append(("own thank-you page, no auto-redirect", True, "not needed: Meta's own form"))
    else:
        own = bool(ty.get("url")) and urlparse(ty["url"]).path.rstrip("/") != urlparse(p.get("landing_url", "")).path.rstrip("/")
        r.append(("own thank-you page, no auto-redirect", own and ty.get("auto_redirect") is False,
                  "its own address, no auto-redirect" if own and ty.get("auto_redirect") is False else
                  "no thank-you address recorded" if not ty.get("url") else "same address as the form page" if not own else "auto_redirect must be recorded as false"))
    listed = [e for e in (p.get("events") or []) if isinstance(e, dict) and e.get("name") == p.get("event")]
    ev = [e for e in listed if captured(e)]
    b, s = [e for e in ev if e.get("via") == "browser"], [e for e in ev if e.get("via") == "server"]
    if not ev:
        ok, seen = False, (f"{p.get('event')} is " + NOT_SEEN) if listed else f"no {p.get('event')} event captured"
    elif len(b) > 1 or len(s) > 1:
        ok, seen = False, f"{len(b)} browser and {len(s)} server events: fired more than once"
    elif b and s:
        same = bool(b[0].get("event_id")) and b[0].get("event_id") == s[0].get("event_id")
        ok, seen = same, "browser and server copy share 1 event id" if same else "browser and server copies have different or empty event ids, so Meta counts 2"
    elif s and not b:
        ok, seen = bool(s[0].get("event_id")), "1 server event (form inside another site's box: no browser copy)"
    else:
        ok, seen = True, "1 event, " + ev[0].get("via", "?")
    r.append(("Meta counts the event once", ok, seen))
    m = p.get("meta_checker") or {}
    r.append(("Meta's Test events tab sees it", m.get("ok") is True and bool(m.get("evidence")), m.get("evidence") or "not checked"))
    return r


def check(d):
    failures, results = [], []
    paths = d.get("paths") or []
    if not paths:
        failures.append("0 paths were tested. That is not a pass.")
    if not d.get("expected_paths"):
        failures.append("expected_paths is empty: list every way a lead can come in")
    tested = [p.get("path") for p in paths]
    for need in d.get("expected_paths") or []:
        if need not in tested:
            failures.append(f"{need}: planned but no test lead was sent")
    for p in paths:
        if p.get("path") not in PATHS:
            failures.append(f"{p.get('path')}: path must be one of {', '.join(PATHS)}")
        rows = []
        for name, ok, seen in grade(p):
            rows.append({"check": name, "ok": ok, "seen": seen})
            if not ok:
                failures.append(f"{p.get('path')}: {name} ({seen})")
        results.append({"path": p.get("path"), "landing_url": p.get("landing_url"), "checks": rows})
    c = d.get("cleanup") or {}
    cl = [("the person who deletes the test rows is named", bool(c.get("test_rows_deleted_by")), c.get("test_rows_deleted_by") or "not recorded"),
          ("the test event code is out of the live sign-up", c.get("test_code_removed") is True, "removed" if c.get("test_code_removed") is True else "not confirmed")]
    for name, ok, seen in cl:
        if not ok:
            failures.append(f"cleanup: {name} ({seen})")
    return failures, results, [{"check": n, "ok": o, "seen": s} for n, o, s in cl]


def proof(d, failures, results, cleanup):
    name = d.get("advertiser") or d.get("client")
    out = {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "advertiser": name, "client": name, "result": "FAIL" if failures else "PASS",
           "paths_tested": len(results), "failures": failures, "paths": results, "cleanup": cleanup, "approver": d.get("approver") or "the advertiser"}
    blind = [x for p in d.get("paths") or [] for x in (p.get("cannot_track") or [])]
    if blind:
        out["cannot_track"] = list(dict.fromkeys(blind))
    return out


def proof_md(pr):
    out = [f"# Tracking proof: {pr.get('advertiser') or pr.get('client') or 'your ads'}", "", f"Result: **{pr['result']}**. Checked {pr['checked_at']}. Paths tested: {pr['paths_tested']}.", ""]
    for p in pr["paths"]:
        out += [f"## {p['path']}", ""] + [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']} ({c['seen']})" for c in p["checks"]] + [""]
    if pr.get("cannot_track"):
        out += ["## What cannot be tracked", ""] + [f"- {x}" for x in pr["cannot_track"]] + [
            "", "The honest fallback: count joins by hand each day and set them beside the ad clicks for the same dates.", ""]
    out += ["## Clean-up", ""] + [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']} ({c['seen']})" for c in pr["cleanup"]] + [""]
    if pr["failures"]:
        out += ["## Fix before launch", ""] + [f"- {f}" for f in pr["failures"]] + ["", "Ads stay paused until this passes."]
    else:
        who = pr.get("approver") or "the advertiser"
        out += [f"Tracking passed. This is one of the two go-ahead checks. The yes from {who} is the other." if who != "you" else
                "Tracking passed. This is one of the two go-ahead checks. Your own yes to the ads is the other."]
    return "\n".join(out) + "\n"


def link(p):
    u = p.get("landing_url") or "https://"
    tags = {t: p["expect"][k] for t, k in TAGS.items()}
    tags["fbclid"] = p["expect"]["fbclid"]
    return u + ("&" if urlparse(u).query else "?") + urlencode(tags)


def pick(row, names):
    low = {k.strip().lower(): v for k, v in row.items()}
    for n in names:
        if n in low and str(low[n]).strip():
            return str(low[n]).strip()
    return ""


def parse_row_text(text):
    """Turns 'Name: TEST DELETE ME; utm_campaign: x' (or one pair per line, or key=value) into a row."""
    row = {}
    for line in text.replace(";", "\n").splitlines():
        cut = min([i for i in (line.find(":"), line.find("=")) if i > -1], default=-1)
        if cut > -1:
            row[line[:cut].strip()] = line[cut + 1:].strip()
    return row


def find_row(args):
    if args.csv:
        with open(args.csv, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                if any(args.find.lower() in str(v).lower() for v in row.values()):
                    return row, f"{Path(args.csv).name}"
        return None, ""
    row = parse_row_text(args.row)
    return (row, "pasted row") if any(args.find.lower() in str(v).lower() for v in row.values()) else (None, "")


def load_evidence(client):
    f = advertiser.locate(client).file("tracking/evidence.json")
    if not f.exists():
        sys.exit(f"no {f}. Run init first")
    return f, json.loads(f.read_text())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--folder", "--client", dest="client", required=True, help="the advertiser's folder")
    i.add_argument("--paths", default="", help="comma list. Default: picked from goal.result and offer.billing")
    for n in ("links", "check"):
        sub.add_parser(n).add_argument("--folder", "--client", dest="client", required=True, help="the advertiser's folder")
    c = sub.add_parser("crm")
    c.add_argument("--folder", "--client", dest="client", required=True, help="the advertiser's folder")
    c.add_argument("--path", required=True)
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--csv")
    g.add_argument("--row")
    c.add_argument("--find", required=True, help="text in the test row, for example the test name")
    a = ap.parse_args(argv)
    client = Path(a.client)
    if a.cmd == "init":
        ws = advertiser.locate(client)
        f = ws.file("tracking/evidence.json")
        if f.exists():
            print(f"{f} already exists, not overwriting it", file=sys.stderr)
            return 2
        try:
            cj = advertiser.load(ws, required=False)
        except advertiser.AdvertiserError as e:
            print(f"{FACTS} could not be read: {e}", file=sys.stderr)
            return 2
        names = [x.strip() for x in a.paths.split(",") if x.strip()]
        if not names:
            names, why = paths_for(cj)
            print(f"paths picked from the facts: {', '.join(names)} ({why}). Pass --paths to change them")
        bad = [x for x in names if x not in PATHS]
        if bad:
            print(f"unknown path: {', '.join(bad)}. Use: {', '.join(PATHS)}", file=sys.stderr)
            return 2
        sheet_file = ws.file("launch-sheet.json")
        sheet = json.loads(sheet_file.read_text()) if sheet_file.exists() else []
        rows = sheet if isinstance(sheet, list) else sheet.get("rows", [])
        utm = (rows[0].get("utm") if rows else {}) or {}
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps({"advertiser": cj.get("name", ""), "client": cj.get("name", ""), "approver": advertiser.approver(cj),
                                 "expected_paths": names,
                                 "paths": [blank_path(n, (cj.get("website") or "https://"), utm.get("campaign", ""), utm.get("term", ""), "QA-TEST") for n in names],
                                 "cleanup": {"test_rows_deleted_by": "", "test_code_removed": None}}, indent=2) + "\n")
        print(f"wrote {f}")
        return 0
    f, d = load_evidence(client)
    if a.cmd == "links":
        for p in d["paths"]:
            print(f"{p['path']}: {link(p)}")
        return 0
    if a.cmd == "crm":
        p = next((x for x in d["paths"] if x["path"] == a.path), None)
        if not p:
            print(f"no path {a.path} in evidence.json", file=sys.stderr)
            return 2
        row, where = find_row(a)
        if not row:
            print(f"no row containing {a.find!r} found. The test lead is not in the export, which is a failure to report", file=sys.stderr)
            return 1
        p["crm"] = {k: pick(row, names) for k, names in COLS.items()}
        p["crm"]["where"] = f"found in {where}"
        f.write_text(json.dumps(d, indent=2) + "\n")
        print("copied from the CRM row: " + json.dumps({k: v for k, v in p["crm"].items() if v}))
        return 0
    failures, results, cleanup = check(d)
    pr = proof(d, failures, results, cleanup)
    (f.parent / "proof.json").write_text(json.dumps(pr, indent=2) + "\n")
    (f.parent / "proof.md").write_text(proof_md(pr))
    for p in results:
        print(f"\n{p['path']}")
        for x in p["checks"]:
            print(f"  {'PASS' if x['ok'] else 'FAIL'}  {x['check']}  ({x['seen']})")
    if failures:
        print(f"\nTRACKING CHECK: FAIL. Ads stay paused. {len(failures)} to fix:")
        for x in failures:
            print(" - " + x)
        return 1
    print("\nTRACKING CHECK: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
