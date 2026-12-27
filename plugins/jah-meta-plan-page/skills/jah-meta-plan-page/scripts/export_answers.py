#!/usr/bin/env python3
"""Export the client's answers to plan/answers.json and update each idea's status in brief.json.

  export_answers.py --client DIR --from-blob          read the private store (run `npm install` and
                                                      `npx vercel@latest env pull .env.local --yes` in plan/site first)
  export_answers.py --client DIR --from-blob --test   check that a test answer from the review copy arrived. Writes nothing
  export_answers.py --client DIR --from-file F [F..]  read downloaded answer files (offline demo, or a saved export)

Answers sent from a review copy are tests. They are never written to brief.json.
Status written to brief.json: yes -> approved, change -> change, no -> dropped.
Exit 0 = exported. Exit 1 = nothing to export or bad input. A run that finds 0 answers is a failure, not a pass.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import advertiser  # noqa: E402
from build_plan import MONEY_QUESTION  # noqa: E402

STATUS = {"yes": "approved", "change": "change", "no": "dropped"}


def flat(records):
    """One Send from the page is 1 saved record with many items. Turn it into 1 record per item."""
    for r in records:
        if r.get("type") == "batch":
            for i in r.get("items") or []:
                yield {**i, "by": r.get("by", ""), "at": r.get("at", ""), "test": r.get("test", False)}
        else:
            yield r


def merge(records, words=None):
    """Latest record wins for each comment section, each question and each idea."""
    out = {"approved": None, "ideas": {}, "questions": {}, "comments": {}}

    def who(r):
        return {"by": r["by"]} if r.get("by") else {}
    for r in sorted(flat(records), key=lambda x: x.get("at", "")):
        t = r.get("type")
        if t == "idea" and r.get("id") and r.get("choice") in STATUS:
            out["ideas"][r["id"]] = {"choice": r["choice"], "note": r.get("note", ""), **who(r), "at": r.get("at", "")}
        elif t == "question" and r.get("id"):
            out["questions"][r["id"]] = {"question": (words or {}).get(r["id"], ""), "text": r.get("text", ""), **who(r), "at": r.get("at", "")}
        elif t == "comment" and r.get("section"):
            out["comments"][r["section"]] = {"text": r.get("text", ""), **who(r), "at": r.get("at", "")}
        elif t == "approve" and r.get("name"):
            out["approved"] = {"name": r["name"], "at": r.get("at", "")}
    return out


def question_words(client):
    """The questions on the page have an id made from their words. Map it back."""
    try:
        items = advertiser.load(client, required=False).get("open_items") or []  # advertiser.json or an old client.json
    except advertiser.AdvertiserError:
        items = []
    out = {"q-" + hashlib.sha1(str(i.get("question") or "").strip().encode()).hexdigest()[:8]: str(i.get("question") or "").strip() for i in items}
    out["q-economics"] = MONEY_QUESTION
    return out


def read_files(paths):
    recs = []
    for p in paths:
        data = json.loads(Path(p).read_text())
        recs += data.get("records", []) if isinstance(data, dict) else data
    return recs


def read_env_value(env_file, name):
    if not env_file.exists():
        return ""
    for line in env_file.read_text().splitlines():
        if line.startswith(name + "="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


STORE_KEYS = ["BLOB_READ_WRITE_TOKEN", "BLOB_STORE_ID", "VERCEL_OIDC_TOKEN"]


def read_blob(client):
    site = client / "plan" / "site"
    env = {k: read_env_value(site / ".env.local", k) or read_env_value(client / ".env", k) or os.environ.get(k, "") for k in STORE_KEYS}
    if not (env["BLOB_READ_WRITE_TOKEN"] or (env["BLOB_STORE_ID"] and env["VERCEL_OIDC_TOKEN"])):
        sys.exit(f"No sign-in for the answers store. In {site} run: npx vercel@latest env pull .env.local --yes\n"
                 "It brings BLOB_STORE_ID and VERCEL_OIDC_TOKEN (good for 12 hours) or BLOB_READ_WRITE_TOKEN. Never print them.")
    if not (site / "node_modules").exists():
        sys.exit(f"Run `npm install` in {site} first.")
    secrets, env = [v for v in env.values() if v], {**os.environ, **{k: v for k, v in env.items() if v}}
    res = subprocess.run(["node", str(HERE / "blob_pull.mjs")], cwd=site, env=env, capture_output=True, text=True)
    if res.returncode != 0:
        why = res.stderr.strip()[-400:]
        for v in secrets:
            why = why.replace(v, "***")
        sys.exit("Could not read the answers store: " + why + "\nIf the sign-in is over 12 hours old, run the env pull step again.")
    return json.loads(res.stdout)["records"]


def apply(client, merged):
    brief_path = advertiser.locate(client).file("brief.json")
    brief = json.loads(brief_path.read_text())
    ids = {i["id"] for i in brief.get("ideas", [])}
    unknown = [k for k in merged["ideas"] if k not in ids]
    for idea in brief.get("ideas", []):
        a = merged["ideas"].get(idea["id"])
        if a:
            idea["status"] = STATUS[a["choice"]]
            if a["note"]:
                idea["client_note"] = a["note"]
            idea["answered_at"] = a["at"]
    tmp = brief_path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(brief, indent=2) + "\n")
    tmp.replace(brief_path)
    return unknown


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--from-blob", action="store_true")
    g.add_argument("--from-file", nargs="+")
    ap.add_argument("--test", action="store_true", help="only check that a test answer arrived. Writes nothing")
    a = ap.parse_args(argv)
    client = Path(a.client).expanduser().resolve()
    records = read_blob(client) if a.from_blob else read_files(a.from_file)
    tests = [r for r in records if r.get("test")]
    if a.test:
        if not tests:
            print("TEST FAILED: no test answer found. Send one from the review copy, then check the store is connected.", file=sys.stderr)
            return 1
        print(f"TEST OK: {len(tests)} test answers arrived. Nothing was written.")
        return 0
    merged = merge([r for r in records if not r.get("test")], question_words(client))
    if tests:
        print(f"Skipped {len(tests)} test answers from the review copy.")
    if not (merged["ideas"] or merged["questions"] or merged["comments"] or merged["approved"]):
        print("0 answers found. Nothing exported.", file=sys.stderr)
        return 1
    unknown = apply(client, merged)
    merged["exported_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    advertiser.locate(client).file("plan/answers.json", create_parent=True).write_text(json.dumps(merged, indent=2) + "\n")
    print(f"Exported: {len(merged['ideas'])} idea answers, {len(merged['questions'])} questions, {len(merged['comments'])} comments, approved: {bool(merged['approved'])}")
    if unknown:
        print("Answers for ideas that are not in brief.json (ignored): " + ", ".join(unknown), file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
