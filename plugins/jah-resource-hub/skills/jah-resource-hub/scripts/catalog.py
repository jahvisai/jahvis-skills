#!/usr/bin/env python3
"""Keep one catalog of everything you own, and build it into a one-file HTML book.

The catalog is catalog.json in the catalog folder. The book is catalog.html next to it.
Python 3.9+, standard library only.

Usage:
  python3 catalog.py [--dir FOLDER] add --title "Invoice bot" --type skill --category "Sales"
        [--summary "..."] [--location PATH_OR_URL] [--audience internal|external|both]
        [--status idea|draft|current|retired] [--stage none|queued|building|built|live] [--price 27]
  python3 catalog.py [--dir FOLDER] set ITEM_ID FIELD VALUE
  python3 catalog.py [--dir FOLDER] list
  python3 catalog.py [--dir FOLDER] audit
  python3 catalog.py [--dir FOLDER] build

FOLDER defaults to $RESOURCE_HUB_DIR, else ~/resource-hub.
Exit codes: 0 ok, 1 audit found gaps, 2 bad input.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import sys
from pathlib import Path

TYPES = ["skill", "product", "guide", "kit", "lesson", "doc", "sop", "plan", "agent", "other"]
AUDIENCES = ["internal", "external", "both"]
STATUSES = ["idea", "draft", "current", "retired"]
STAGES = ["none", "queued", "building", "built", "live"]
FIELDS = {"title", "type", "category", "summary", "location", "audience", "status", "stage", "price"}
STALE_DAYS = 90


def folder(arg: str | None) -> Path:
    raw = arg or os.environ.get("RESOURCE_HUB_DIR") or "~/resource-hub"
    return Path(raw).expanduser()


def load(d: Path) -> dict:
    f = d / "catalog.json"
    if not f.exists():
        return {"items": []}
    return json.loads(f.read_text())


def save(d: Path, data: dict) -> None:
    d.mkdir(parents=True, exist_ok=True)
    data["items"].sort(key=lambda i: (i["category"].lower(), i["title"].lower()))
    (d / "catalog.json").write_text(json.dumps(data, indent=2) + "\n")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48] or "item"


def check_choice(field: str, value: str) -> None:
    choices = {"type": TYPES, "audience": AUDIENCES, "status": STATUSES, "stage": STAGES}.get(field)
    if choices and value not in choices:
        print(f"{field} must be one of: {', '.join(choices)}")
        raise SystemExit(2)


def cmd_add(d: Path, a: argparse.Namespace) -> int:
    data = load(d)
    item_id = slug(a.title)
    if any(i["id"] == item_id for i in data["items"]):
        print(f"Already in the catalog: {item_id}. Use set to change it.")
        return 2
    for f in ("type", "audience", "status", "stage"):
        check_choice(f, getattr(a, f))
    today = dt.date.today().isoformat()
    item = {
        "id": item_id, "title": a.title, "type": a.type, "category": a.category,
        "summary": a.summary or "", "location": a.location or "", "audience": a.audience,
        "status": a.status, "stage": a.stage, "price": a.price, "added": today, "updated": today,
    }
    data["items"].append(item)
    save(d, data)
    print(f"Added {item_id} ({a.status}, stage {a.stage}). Run build to refresh the book.")
    return 0


def cmd_set(d: Path, a: argparse.Namespace) -> int:
    if a.field not in FIELDS:
        print(f"Field must be one of: {', '.join(sorted(FIELDS))}")
        return 2
    check_choice(a.field, a.value)
    data = load(d)
    for i in data["items"]:
        if i["id"] == a.item_id:
            i[a.field] = float(a.value) if a.field == "price" else a.value
            i["updated"] = dt.date.today().isoformat()
            save(d, data)
            print(f"{a.item_id}: {a.field} = {a.value}")
            return 0
    print(f"No item with id {a.item_id}. Run list to see ids.")
    return 2


def cmd_list(d: Path, _a) -> int:
    for i in load(d)["items"]:
        print(f"{i['id']:<40} {i['type']:<8} {i['status']:<8} {i['stage']:<9} {i['title']}")
    return 0


def gaps(data: dict) -> list[str]:
    out = []
    today = dt.date.today()
    for i in data["items"]:
        if not i.get("summary"):
            out.append(f"{i['id']}: no summary")
        if not i.get("location"):
            out.append(f"{i['id']}: no location (path or URL)")
        if i["audience"] != "internal" and i["stage"] == "live" and not i.get("price") and i["type"] == "product":
            out.append(f"{i['id']}: live product with no price")
        age = (today - dt.date.fromisoformat(i["updated"])).days
        if i["status"] == "draft" and age > STALE_DAYS:
            out.append(f"{i['id']}: draft not touched in {age} days")
    return out


def cmd_audit(d: Path, _a) -> int:
    found = gaps(load(d))
    for g in found:
        print(f"GAP {g}")
    print(f"{len(found)} gap(s)")
    return 1 if found else 0


CSS = """
body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;margin:0;background:#f6f7f9;color:#1d2330}
header{background:#1d2330;color:#fff;padding:24px 40px}
header h1{margin:0 0 6px;font-size:24px}header p{margin:0;color:#b7c0d1;font-size:14px}
.stats{display:flex;gap:12px;padding:16px 40px;flex-wrap:wrap}
.stat{background:#fff;border:1px solid #e3e6ec;border-radius:8px;padding:8px 14px;font-size:13px}
.stat b{font-size:18px;display:block}
main{padding:0 40px 40px}h2{font-size:17px;margin:22px 0 10px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:12px}
.card{background:#fff;border:1px solid #e3e6ec;border-radius:8px;padding:12px 14px}
.card h3{margin:0 0 6px;font-size:15px}.card p{margin:0 0 8px;font-size:13px;color:#4a5466}
.tag{display:inline-block;font-size:11px;padding:2px 7px;border-radius:10px;margin-right:4px;background:#eef1f6}
.s-current{background:#dff3e4}.s-draft{background:#fff1d6}.s-idea{background:#e8e6fb}.s-retired{background:#eee}
.loc{font-size:11px;color:#7a8496;word-break:break-all}
"""


def cmd_build(d: Path, _a) -> int:
    data = load(d)
    items = data["items"]
    cats: dict[str, list] = {}
    for i in items:
        cats.setdefault(i["category"], []).append(i)
    count = lambda k, v: sum(1 for i in items if i[k] == v)  # noqa: E731
    stats = [("Items", len(items)), ("Current", count("status", "current")),
             ("Drafts", count("status", "draft")), ("Live", count("stage", "live"))]
    parts = [f"<!doctype html><meta charset='utf-8'><title>Resource catalog</title><style>{CSS}</style>",
             "<header><h1>Resource catalog</h1>",
             f"<p>Built {dt.date.today().isoformat()} from catalog.json</p></header><div class='stats'>"]
    parts += [f"<div class='stat'><b>{n}</b>{html.escape(label)}</div>" for label, n in stats]
    parts.append("</div><main>")
    for cat in sorted(cats, key=str.lower):
        parts.append(f"<h2>{html.escape(cat)} ({len(cats[cat])})</h2><div class='grid'>")
        for i in cats[cat]:
            price = f"<span class='tag'>${i['price']:g}</span>" if i.get("price") else ""
            parts.append(
                f"<div class='card'><h3>{html.escape(i['title'])}</h3><p>{html.escape(i['summary'])}</p>"
                f"<span class='tag s-{i['status']}'>{i['status']}</span><span class='tag'>{i['type']}</span>"
                f"<span class='tag'>stage: {i['stage']}</span>{price}"
                f"<div class='loc'>{html.escape(i['location'])}</div></div>")
        parts.append("</div>")
    parts.append("</main>")
    out = d / "catalog.html"
    d.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(parts) + "\n")
    print(f"Built {out} with {len(items)} item(s) in {len(cats)} categories.")
    return 0


def main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(description="Resource catalog")
    p.add_argument("--dir", help="catalog folder (default $RESOURCE_HUB_DIR or ~/resource-hub)")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("add")
    a.add_argument("--title", required=True)
    a.add_argument("--type", default="doc")
    a.add_argument("--category", default="General")
    a.add_argument("--summary")
    a.add_argument("--location")
    a.add_argument("--audience", default="internal")
    a.add_argument("--status", default="draft")
    a.add_argument("--stage", default="none")
    a.add_argument("--price", type=float)
    s = sub.add_parser("set")
    s.add_argument("item_id")
    s.add_argument("field")
    s.add_argument("value")
    for name in ("list", "audit", "build"):
        sub.add_parser(name)
    args = p.parse_args(argv)
    d = folder(args.dir)
    return {"add": cmd_add, "set": cmd_set, "list": cmd_list, "audit": cmd_audit, "build": cmd_build}[args.cmd](d, args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
