#!/usr/bin/env python3
"""jah-video-ads: pick the ad type, the tool and the price for one approved idea.

It reads client.json, brief.json and the files in the client folder, scores the 12 ad types in references/ad-types.json and
explains the pick. Same input, same answer. It never makes up a fact: when it does not know something it asks.
Nothing is bought and nothing is sent. Standard library only.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
import routes  # noqa: E402

TYPES_FILE = Path(__file__).resolve().parent.parent / "references" / "ad-types.json"
PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
NO_BEFORE_AFTER = re.compile(r"\bno\b[^.]*\bbefore\b", re.I)
NO_AI_PEOPLE = re.compile(r"\bno\b[^.]*\bai\b[^.]*\b(people|person|face|faces|presenter|avatar)\b", re.I)


class Stop(Exception):
    """A clear message for the person, then exit code 1."""


def load_types(path: Path | None = None) -> dict[str, Any]:
    return json.loads((path or TYPES_FILE).read_text())


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        raise Stop(f"{path.name} not found in {path.parent}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise Stop(f"{path.name} is not valid JSON ({e})")


def offer_of(client: dict[str, Any]) -> dict[str, Any]:
    offer = client.get("offer")
    return offer if isinstance(offer, dict) else {"what": str(offer or "")}


def price_of(client: dict[str, Any]) -> float | None:
    """The first dollar amount in the offer price. None when there is no clear price."""
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(offer_of(client).get("price") or ""))
    return float(m.group(0).replace(",", "")) if m else None


def found(word: str, text: str) -> bool:
    """A whole word or its plural. A star at the end of the word allows any ending: "roof*" finds "roofing"."""
    end = "" if word.endswith("*") else r"s?\b"
    return re.search(r"\b" + re.escape(word.rstrip("*")) + end, text) is not None


def guess_kind(client: dict[str, Any], idea: dict[str, Any], data: dict[str, Any]) -> tuple[str | None, str]:
    """The kind of business from the client's own words. A tie or no match gives None, and the person is asked."""
    stated = str(client.get("business_kind") or "").strip()
    if stated:
        if stated not in data["business_kinds"]:
            raise Stop(f"client.json business_kind '{stated}' must be one of: {', '.join(data['business_kinds'])}")
        return stated, "from client.json business_kind"
    text = " ".join(str(x) for x in (client.get("name"), client.get("product"), client.get("industry"), offer_of(client).get("what"),
                                     " ".join(str(f) for f in client.get("product_facts") or []), idea.get("main_point"))).lower()
    hits = {k: [w.rstrip("*") for w in v["words"] if found(w, text)] for k, v in data["business_kinds"].items()}
    best = sorted(((len(ws), k) for k, ws in hits.items() if ws), reverse=True)
    if not best or (len(best) > 1 and best[0][0] == best[1][0]):
        return None, "not clear from client.json"
    return best[0][1], "guessed from the words: " + ", ".join(hits[best[0][1]])


def found_files(client_dir: Path) -> dict[str, str]:
    """What the client folder already proves we have. Only product photos can be seen from a file name; the rest is asked."""
    photos = [p for p in (client_dir / "brand" / "photos").glob("*") if p.suffix.lower() in PHOTO_EXT] if (client_dir / "brand" / "photos").exists() else []
    return {"product-photos": f"{len(photos)} photos in brand/photos"} if len(photos) >= 2 else {}


def cost_of(t: dict[str, Any], st: dict[str, Any], paid_stills: bool) -> tuple[float, str]:
    r = st["routes"].get(t["route"]) if t["route"] else None
    clip = round(t["ai_seconds"] * r["price"], 2) if r else 0.0
    stills = round(t["stills"] * st["routes"]["still"]["price"], 2) if paid_stills else 0.0
    parts = []
    if r:
        parts.append(f"{t['ai_seconds']}s of {r['model']} at ${r['price']:g} a second")
    if t["stills"]:
        parts.append(f"{t['stills']} stills " + (f"at ${st['routes']['still']['price']:g}" if paid_stills else "with the free Codex route"))
    return round(clip + stills, 2), " + ".join(parts) or "no AI: your own footage or motion in code"


def rule_out(tid: str, t: dict[str, Any], kind: str, client: dict[str, Any], have: dict[str, str], lack: set[str], data: dict[str, Any]) -> str:
    """A reason this type cannot be used, or an empty string."""
    rules = " | ".join(str(r) for r in client.get("rules") or [])
    if tid == "before-after" and NO_BEFORE_AFTER.search(rules):
        return "the client's own rules say no before and after"
    if tid == "before-after" and kind in data["careful_kinds"] and kind != "housing":
        return f"before and after is not safe for a {data['careful_kinds'][kind]} business"
    if t["ai_person"] and NO_AI_PEOPLE.search(rules):
        return "the client's own rules say no AI people"
    if t["ai_person"] and kind in data["careful_kinds"]:
        return f"an AI person could be taken for a real {data['careful_kinds'][kind]} expert"
    if t["ai_person"] and kind == "nonprofit":
        return "an AI person in a charity ad could be taken for someone you help"
    if not t["fit"][kind]:
        return "not a fit for this kind of business"
    price = price_of(client)
    if tid == "product-film" and (price is None or price < data["film_price_floor"]):
        return f"the product costs {'an unknown amount' if price is None else f'${price:g}'}, and this shot pays off from about ${data['film_price_floor']}"
    missing = [data["needs"][n]["label"] for n in t["needs"] if n in lack]
    if missing:
        return "you do not have " + " or ".join(missing)
    return ""


def score(tid: str, t: dict[str, Any], kind: str, audience: str, idea: dict[str, Any], client: dict[str, Any], data: dict[str, Any]) -> tuple[int, list[str]]:
    pts, why = t["fit"][kind], []
    pts += t["audience"].get(audience, 0)
    if tid == "problem-fix" and "?" in str(idea.get("hook") or ""):
        pts += 1
        why.append("the approved hook is already a question about the problem")
    if tid == "motion-graphics" and str(offer_of(client).get("deadline") or "").strip():
        pts += 2
        why.append("the offer has a real deadline")
    price = price_of(client)
    if tid == "product-film" and price is not None and price >= data["film_price_floor"]:
        pts += 6 if price >= data["film_price_floor"] * 2 else 4
        why.append(f"the product sells for ${price:g}")
    return pts, why


def choose(client_dir: Path, idea_id: str, have: list[str], lack: list[str], kind: str | None, audience: str | None,
           paid_stills: bool = True) -> dict[str, Any]:
    data, st = load_types(), routes.settings()
    client = read_json(client_dir / "client.json")
    idea = next((i for i in read_json(client_dir / "brief.json").get("ideas", []) if i.get("id") == idea_id), None)
    if not idea:
        raise Stop(f"idea '{idea_id}' is not in brief.json")
    if idea.get("status") != "approved" or str(idea.get("format", "")).lower() != "video":
        raise Stop('the idea must have status "approved" and format "video"')
    for n in [*have, *lack]:
        if n not in data["needs"]:
            raise Stop(f"unknown item '{n}'. Use: {', '.join(data['needs'])}")
    if set(have) & set(lack):
        raise Stop("the same item is in --have and --no: " + ", ".join(sorted(set(have) & set(lack))))
    kind_why = "you said so"
    if kind is None:
        kind, kind_why = guess_kind(client, idea, data)
    if kind is None:
        return {"idea": idea_id, "pick": None, "questions": ["What kind of business is it? Pass --business with one of: "
                + "; ".join(f"{k} ({v['label']})" for k, v in data["business_kinds"].items())]}
    if kind not in data["business_kinds"]:
        raise Stop(f"--business must be one of: {', '.join(data['business_kinds'])}")
    has = {**{n: "you said so" for n in have}, **{k: v for k, v in found_files(client_dir).items() if k not in lack}}
    out_no, ready, maybe = {}, [], []
    for tid, t in data["types"].items():
        reason = rule_out(tid, t, kind, client, has, set(lack), data)
        if reason:
            out_no[tid] = reason
            continue
        pts, why = score(tid, t, kind, audience or "new", idea, client, data)
        open_needs = [n for n in t["needs"] if n not in has]
        row = {"type": tid, "points": pts, "why": why, "open": open_needs}
        (maybe if open_needs else ready).append(row)
    order = list(data["types"])
    key = lambda r: (-r["points"], order.index(r["type"]))
    ready.sort(key=key)
    maybe.sort(key=key)
    if not ready:
        return {"idea": idea_id, "pick": None, "business": kind, "ruled_out": out_no,
                "questions": [data["needs"][n]["ask"] for r in maybe[:2] for n in r["open"]]}

    def card(r: dict[str, Any]) -> dict[str, Any]:
        t = data["types"][r["type"]]
        dollars, parts = cost_of(t, st, paid_stills)
        fmt = t.get("format_with_deadline") if t.get("format_with_deadline") and str(offer_of(client).get("deadline") or "").strip() else t["format"]
        return {"type": r["type"], "name": t["name"], "format": fmt, "route": t["route"] or "none", "dollars": dollars, "cost_parts": parts,
                "reason": t["why"] + (" Also: " + "; ".join(r["why"]) + "." if r["why"] else ""), "backup": t["backup"],
                "recipe": f"references/recipes/{r['type']}.md", "points": r["points"]}

    better = [r for r in maybe if r["points"] > ready[0]["points"]][:2]
    asks: list[str] = []
    for r in better:
        for n in r["open"]:
            q = f"{data['needs'][n]['ask']} (yes would make '{data['types'][r['type']]['name']}' the better pick: --have {n}, or --no {n})"
            if not any(x.startswith(data["needs"][n]["ask"]) for x in asks):
                asks.append(q)
    warnings = []
    if kind in data["careful_kinds"]:
        warnings.append(f"This is a {data['careful_kinds'][kind]} business. No promised result, and read Meta's live rules for it before launch.")
    picked = card(ready[0])
    if data["types"][picked["type"]]["ai_person"]:
        warnings.append("An AI person stays labeled on screen for the whole ad. The label cannot be turned off.")
    return {"idea": idea_id, "business": kind, "business_from": kind_why, "audience": audience or "new",
            "audience_from": "you said so" if audience else "assumed: people who do not know the business yet. Pass --audience knows-us for past visitors",
            "have": has, "pick": picked, "runner_up": card(ready[1]) if len(ready) > 1 else None, "questions": asks, "ruled_out": out_no,
            "warnings": warnings, "prices_checked": st["checked"]}


def show(r: dict[str, Any]) -> str:
    ls = []
    if r["pick"]:
        p = r["pick"]
        ls += [f"BEST AD TYPE: {p['name']}", f"  Why: {p['reason']}", f"  Tool: {p['cost_parts']}", f"  Price: about ${p['dollars']:.2f} for one version, before redos, extra hooks and voice",
               f"  Next: open {p['recipe']}, then plan with --format {p['format']}"]
        if r["runner_up"]:
            u = r["runner_up"]
            ls += [f"RUNNER-UP: {u['name']}, about ${u['dollars']:.2f}", f"  Why: {u['reason']}"]
        ls.append(f"Business: {r['business']} ({r['business_from']}). Audience: {r['audience']} ({r['audience_from']}).")
    else:
        ls.append("NO PICK YET. Answer this first:")
    ls += (["ASK BEFORE YOU START:"] if r["pick"] and r["questions"] else []) + [f"  - {q}" for q in r["questions"]]
    ls += [f"CAREFUL: {w}" for w in r.get("warnings", [])]
    if r.get("ruled_out"):
        ls.append("Ruled out: " + "; ".join(f"{k} ({v})" for k, v in r["ruled_out"].items()))
    if r["pick"]:
        ls.append(f"Prices checked {r['prices_checked']}. Nothing was bought.")
    return "\n".join(ls)


def add_arguments(sp: argparse.ArgumentParser) -> None:
    data = load_types()
    sp.add_argument("--idea", required=True)
    sp.add_argument("--client", default=".")
    sp.add_argument("--business", choices=list(data["business_kinds"]), help="what kind of business, when client.json does not make it clear")
    sp.add_argument("--audience", choices=["new", "knows-us"], help="new people, or people who already visited or bought")
    sp.add_argument("--have", action="append", default=[], help="something you have: " + ", ".join(data["needs"]))
    sp.add_argument("--no", action="append", default=[], help="something you do not have and cannot get")
    sp.add_argument("--free-stills", action="store_true", help="count stills as free (Codex route)")
    sp.add_argument("--json", action="store_true")


def cmd_choose(a: argparse.Namespace) -> int:
    """Exit 0 with a pick. Exit 2 when a question must be answered first."""
    r = choose(Path(a.client).resolve(), a.idea, a.have, a.no, a.business, a.audience, not a.free_stills)
    print(json.dumps(r, indent=2) if a.json else show(r))
    return 0 if r["pick"] else 2
