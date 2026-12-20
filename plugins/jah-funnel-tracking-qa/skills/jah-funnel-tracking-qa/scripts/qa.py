#!/usr/bin/env python3
"""Go-live tracking check for Meta ads. Send one test lead down each path, record the evidence, and this grades it.

  qa.py init   --client DIR [--paths focused_page,website_page]   write tracking/evidence.json to fill in
  qa.py links  --client DIR                                       print the test link for each path
  qa.py crm    --client DIR --path NAME (--csv FILE | --row TEXT) --find TEXT   copy the test row from your CRM export
  qa.py check  --client DIR                                       grade it, write tracking/proof.json and proof.md

Exit 0 = PASS (the go-live gate). Exit 1 = FAIL (ads stay paused). Exit 2 = wrong usage.
Missing evidence is a failure, never a skip. 0 paths tested is a failure.
"""
import argparse
import csv
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

TAGS = {"utm_campaign": "campaign", "utm_term": "ad_set", "utm_content": "ad"}
PATHS = ("focused_page", "website_page", "text_signup", "instant_form")
COLS = {"campaign": ("utm_campaign", "campaign"), "ad_set": ("utm_term", "ad set", "adset", "ad_set", "term"),
        "ad": ("utm_content", "ad name", "ad_name", "content"), "fbclid": ("fbclid",), "fbc": ("_fbc", "fbc"), "fbp": ("_fbp", "fbp"),
        "ref": ("id", "lead id", "lead_id", "row id", "record id")}


def blank_path(name, landing="https://", campaign="", ad_set="", ad="QA-TEST"):
    return {"path": name, "landing_url": landing, "event": "Lead",
            "expect": {"campaign": campaign, "ad_set": ad_set, "ad": ad, "fbclid": f"QATEST{name.replace('_', '').upper()}"},
            "form_url_seen": "", "thank_you": {"url": "", "auto_redirect": None},
            "crm": {"ref": "", "campaign": "", "ad_set": "", "ad": "", "fbclid": "", "where": ""},
            "events": [{"name": "Lead", "via": "browser", "event_id": ""}, {"name": "Lead", "via": "server", "event_id": ""}],
            "meta_checker": {"ok": None, "evidence": ""}}


def grade(p):
    """[(check, ok, what was seen)] for one path."""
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
    ev = [e for e in (p.get("events") or []) if e.get("name") == p.get("event")]
    b, s = [e for e in ev if e.get("via") == "browser"], [e for e in ev if e.get("via") == "server"]
    if not ev:
        ok, seen = False, f"no {p.get('event')} event captured"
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
    return {"checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "client": d.get("client"), "result": "FAIL" if failures else "PASS",
            "paths_tested": len(results), "failures": failures, "paths": results, "cleanup": cleanup}


def proof_md(pr):
    out = [f"# Tracking proof: {pr.get('client') or 'client'}", "", f"Result: **{pr['result']}**. Checked {pr['checked_at']}. Paths tested: {pr['paths_tested']}.", ""]
    for p in pr["paths"]:
        out += [f"## {p['path']}", ""] + [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']} ({c['seen']})" for c in p["checks"]] + [""]
    out += ["## Clean-up", ""] + [f"- {'PASS' if c['ok'] else 'FAIL'}: {c['check']} ({c['seen']})" for c in pr["cleanup"]] + [""]
    if pr["failures"]:
        out += ["## Fix before launch", ""] + [f"- {f}" for f in pr["failures"]] + ["", "Ads stay paused until this passes."]
    else:
        out += ["Tracking passed. This is one of the two go-ahead checks. The client's yes is the other."]
    return "\n".join(out) + "\n"


def link(p):
    u = p["landing_url"]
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
    f = Path(client) / "tracking" / "evidence.json"
    if not f.exists():
        sys.exit(f"no {f}. Run init first")
    return f, json.loads(f.read_text())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    i = sub.add_parser("init")
    i.add_argument("--client", required=True)
    i.add_argument("--paths", default="focused_page")
    for n in ("links", "check"):
        sub.add_parser(n).add_argument("--client", required=True)
    c = sub.add_parser("crm")
    c.add_argument("--client", required=True)
    c.add_argument("--path", required=True)
    g = c.add_mutually_exclusive_group(required=True)
    g.add_argument("--csv")
    g.add_argument("--row")
    c.add_argument("--find", required=True, help="text in the test row, for example the test name")
    a = ap.parse_args(argv)
    client = Path(a.client)
    if a.cmd == "init":
        f = client / "tracking" / "evidence.json"
        if f.exists():
            print(f"{f} already exists, not overwriting it", file=sys.stderr)
            return 2
        names = [x.strip() for x in a.paths.split(",") if x.strip()]
        bad = [x for x in names if x not in PATHS]
        if bad:
            print(f"unknown path: {', '.join(bad)}. Use: {', '.join(PATHS)}", file=sys.stderr)
            return 2
        cj = json.loads((client / "client.json").read_text()) if (client / "client.json").exists() else {}
        sheet = json.loads((client / "launch-sheet.json").read_text()) if (client / "launch-sheet.json").exists() else []
        rows = sheet if isinstance(sheet, list) else sheet.get("rows", [])
        utm = (rows[0].get("utm") if rows else {}) or {}
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps({"client": cj.get("name", ""), "expected_paths": names,
                                 "paths": [blank_path(n, cj.get("website", "https://"), utm.get("campaign", ""), utm.get("term", ""), "QA-TEST") for n in names],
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
