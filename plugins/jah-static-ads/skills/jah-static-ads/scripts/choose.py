"""Pick the ad style for an idea. The skill chooses, the student confirms.

Reads client.json, brief.json and brand/references (the photo pack and the written OKs), and answers:
  best style, runner-up, one plain sentence of reason each, what is still missing, the picture engine and its price,
  and every style that is ruled out, with the reason and what would unlock it.

Rules of this module:
  - Deterministic: the same files give the same answer. No network, no clock, no random choice, no engine is called.
  - Never invents a fact. A review, a stat, a photo, a written OK or a price counts only if it is in the files.
    A fact that is missing is listed under "ask" and the choice says it did not use it.
  - The points and the words live in references/choose.json. Edit that file, not this one.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import engines
import refs
import rules

HERE = Path(__file__).resolve().parent.parent / "references"


class ChooseError(Exception):
    pass


def load_data() -> dict:
    return json.loads((HERE / "choose.json").read_text())


def load_styles() -> list:
    return json.loads((HERE / "styles.json").read_text())["styles"]


def _read(path: Path, what: str):
    if not path.exists():
        raise ChooseError(f"{what} not found at {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise ChooseError(f"{what} is not valid JSON ({e})")


def _words(text: str) -> str:
    return " " + re.sub(r"[^a-z0-9$%+ -]+", " ", str(text).lower()) + " "


# ------------------------------------------------------------------ the facts
def find_industry(cj: dict, idea: dict, data: dict) -> dict:
    """The business type: the client's own word first, then the words in the files. Never a guess when words do not match."""
    inds = data["industries"]
    given = str(cj.get("industry") or "").strip()
    if given:
        low = given.lower()
        for k, v in inds.items():
            if low == k or low == v["name"].lower():
                return {"id": k, "source": "client.json industry"}
    blob = given or " ".join(str(x) for x in (
        cj.get("name", ""), (cj.get("offer") or {}).get("what", ""), idea.get("name", ""), idea.get("hook", ""),
        idea.get("main_point", ""), (cj.get("goal") or {}).get("result", "")))
    text = _words(blob)
    hits: dict[str, list] = {}
    taken = [False] * len(text)
    pairs = sorted(((w, k) for k, v in inds.items() for w in v["words"]), key=lambda p: (-len(p[0]), p[1], p[0]))
    for w, k in pairs:
        for m in re.finditer(r"(?<![a-z0-9])" + re.escape(w) + r"(?![a-z0-9])", text):
            if not any(taken[m.start():m.end()]):
                for i in range(m.start(), m.end()):
                    taken[i] = True
                hits.setdefault(k, []).append(w)
    if not hits:
        return {"id": "", "source": ""}
    name_text = _words(cj.get("name", ""))      # a word in the business name counts double
    weight = {k: sum(2 if (" " + w + " ") in name_text else 1 for w in set(v)) for k, v in hits.items()}
    best = max(weight.values())
    top = sorted(k for k, v in weight.items() if v == best)
    if len(top) > 1:
        return {"id": "", "source": "", "ambiguous": top}
    return {"id": top[0], "source": "words in your files: " + ", ".join(sorted(set(hits[top[0]])))}


def _awareness(idea: dict, data: dict) -> str:
    raw = str(idea.get("awareness") or (idea.get("static_design") or {}).get("awareness") or "").strip().lower()
    for k, names in data["awareness"].items():
        if raw == k or raw in names:
            return k
    return ""


def _quotes(cj: dict) -> list:
    """Proof lines that are a quote word for word with its source. A rating alone is not a review."""
    return [p for p in ((cj.get("offer") or {}).get("proof") or []) if re.search(r'["\u201c][^"\u201d]{12,}["\u201d]', str(p))]


def _true_items(cj: dict, design: dict) -> list:
    items = list(design.get("items") or [])
    items += [f for f in (cj.get("facts") or [])]
    quotes = set(_quotes(cj))
    items += [p for p in ((cj.get("offer") or {}).get("proof") or []) if p not in quotes]
    return [str(i) for i in items if str(i).strip()]


def _founder_ok(client: Path, pack: dict) -> list:
    out = []
    for e in pack.get("photos", []):
        p = e.get("person") or {}
        if p.get("present") and p.get("name") and rules.consent_file(client, p["name"]):
            out.append(p["name"])
    return out


def gather(client: Path, cj: dict, idea: dict, data: dict) -> dict:
    design = idea.get("static_design") or {}
    offer = cj.get("offer") or {}
    pack = refs.load_pack(client)
    photos = [e for e in pack.get("photos", [])]
    loose = refs.scan(client)
    ind = find_industry(cj, idea, data)
    flags = list(data["industries"][ind["id"]]["flags"]) if ind["id"] else []
    ba = design.get("before_after") or {}
    ba_ok = bool(ba and all(ba.get(k) for k in ("before", "after", "who", "date", "consent")) and rules.consent_file(client, str(ba.get("consent", ""))))
    rule_text = " ".join(str(r) for r in (cj.get("rules") or []))
    has_stat = bool(design.get("stat") and design.get("source") and str(design.get("source_url", "")).startswith("https://"))
    questions = bool(design.get("thread")) or any(isinstance(q, dict) and q.get("q") and q.get("a") for q in (cj.get("faq") or []))
    return {
        "industry": ind["id"], "industry_source": ind["source"], "industry_ambiguous": ind.get("ambiguous", []),
        "kind": data["industries"][ind["id"]]["kind"] if ind["id"] else "",
        "flags": flags,
        "awareness": _awareness(idea, data),
        "audience": str(idea.get("audience") or design.get("audience") or "").strip(),
        "offer_what": str(offer.get("what") or "").strip(),
        "goal": str((cj.get("goal") or {}).get("result") or "").strip(),
        "product_photo": [e["file"] for e in photos if e.get("kind") == "product"],
        "photo_count": len(photos) or len(loose),
        "unlabeled_photos": bool(loose) and not photos,
        "real_review": _quotes(cj),
        "founder_ok": _founder_ok(client, pack),
        "sourced_stat": has_stat,
        "offer_basis": [k for k in ("price", "deadline", "guarantee") if str(offer.get(k) or "").strip()],
        "real_question": questions,
        "items": _true_items(cj, design),
        "differences": bool(design.get("compare")) or len(cj.get("facts") or []) >= 3,
        "ba_allowed": not flags,
        "ba_rule": bool(re.search(r"no before[ -]?(and|&)?[ -]?after", rule_text, re.I)),
        "ba_photos": ba_ok,
        "design": design, "copy": idea.get("copy") or {}, "hook": idea.get("hook", ""),
    }


def _holds(req: str, f: dict) -> bool:
    """True when the requirement is met."""
    if req == "product_photo":
        return bool(f["product_photo"])
    if req == "real_review":
        return bool(f["real_review"])
    if req == "founder_ok":
        return bool(f["founder_ok"])
    if req == "sourced_stat":
        return f["sourced_stat"]
    if req == "offer_basis":
        return bool(f["offer_basis"])
    if req == "real_question":
        return f["real_question"]
    if req == "three_items":
        return len(f["items"]) >= 3
    if req == "differences":
        return f["differences"]
    if req == "ba_allowed":
        return f["ba_allowed"]
    if req == "ba_rule":
        return not f["ba_rule"]
    if req == "ba_photos":
        return f["ba_photos"]
    raise ChooseError(f"unknown requirement {req}")


def _soft_missing(style: str, f: dict, data: dict) -> list:
    d, cp = f["design"], f["copy"]
    out = []
    if not (d.get("headline") or cp.get("on_image_line") or f["hook"]):
        out.append("the words on the image (copy.on_image_line or hook)")
    for key in data["styles"][style]["soft"]:
        ok = {"scene": bool((d.get("shot") or {}).get("scene")), "short_fact": bool(d.get("kicker") or d.get("sub")),
              "callouts": len(d.get("callouts") or []) >= 3 or len(f["items"]) >= 3,
              "problem_fix": bool(d.get("problem") and d.get("fix"))}[key]
        if not ok:
            out.append(data["soft_needs"][key])
    return out


# ------------------------------------------------------------------ the points
def _cond(cond: dict, f: dict) -> bool:
    if "industry" in cond:
        return f["industry"] in cond["industry"]
    if "awareness" in cond:
        return f["awareness"] in cond["awareness"]
    if "goal_words" in cond:
        g = _words(f["goal"] + " " + f["offer_what"])
        return any((" " + w) in g for w in cond["goal_words"])
    if "fact" in cond:
        k = cond["fact"]
        return {"real_review": bool(f["real_review"]), "sourced_stat": f["sourced_stat"], "founder_ok": bool(f["founder_ok"]),
                "strong_offer": "price" in f["offer_basis"] and ("deadline" in f["offer_basis"] or "guarantee" in f["offer_basis"]),
                "ba_photos": f["ba_photos"]}[k]
    raise ChooseError(f"unknown condition {cond}")


def score(f: dict, ids: list, data: dict) -> tuple:
    pts = {i: 0 for i in ids}
    why: dict = {i: [] for i in ids}
    for rule in data["rules"]:
        if _cond(rule["if"], f):
            for s, n in rule["add"].items():
                if s in pts:
                    pts[s] += n
                    why[s].append((n, rule["because"]))
    return pts, why


def _reason(why: list, name: str) -> str:
    if not why:
        return f"{name} is allowed for this client, but nothing in the files points to it strongly."
    best = sorted(why, key=lambda p: -p[0])[0][1]
    return f"{name} fits because {best}."


# ------------------------------------------------------------------ picture engine and price
def engine_plan(client: Path, style: dict, rule: dict, f: dict) -> dict:
    """Which picture engine runs and what it costs. Nothing is called: the order comes from settings, the prices from SETTINGS."""
    pic = rule["picture"]
    if pic == "none":
        return {"engine": "none", "pictures": 0, "usd": 0.0, "text": "No picture engine. Every word and shape is drawn by code. $0."}
    if pic == "real":
        return {"engine": "none", "pictures": 0, "usd": 0.0, "text": "Real photos only, never AI. $0."}
    cfg = engines.load_cfg(client)
    n = len(cfg.get("gen_aspects") or ["9:16", "4:5"])
    nrefs = 1 if f["product_photo"] or f["photo_count"] else 0
    first, paid = None, None
    for name in cfg["engines"]:
        if name == "higgsfield":
            continue          # its price depends on your plan: ask it with "higgsfield generate cost"
        q = engines.quote(name, cfg, {"refs": ["x"] * nrefs, "aspect": "9:16"}, None)
        if first is None:
            first = (name, q)
        if paid is None and not q["free"]:
            paid = (name, q)
    if first is None:
        return {"engine": "unknown", "pictures": n, "usd": None, "text": "No picture engine in creative/settings.json. Run: python3 scripts/ads.py doctor"}
    name, q = first
    usd = round((q["usd"] or 0.0) * n, 4) if q["usd"] is not None else None
    text = f"{name} first, {n} pictures per ad. " + (f"${usd:.2f} in total." if usd else "Free inside your plan.")
    out = {"engine": name, "pictures": n, "usd": usd, "text": text, "optional": pic == "optional", "order": list(cfg["engines"])}
    if paid and paid[0] != name:
        pu = round(paid[1]["usd"] * n, 4)
        out["backup"] = {"engine": paid[0], "usd": pu, "text": f"If {name} fails, {paid[0]} costs ${pu:.2f} for {n} pictures and waits for your yes."}
    if pic == "optional":
        out["text"] = "The picture is optional here. Without it: no engine, $0. With a scene: " + text
    return out


# ------------------------------------------------------------------ the answer
def choose_for(client: Path, cj: dict, idea: dict, data: dict = None, styles: list = None) -> dict:
    data = data or load_data()
    styles = styles or load_styles()
    by_id = {s["id"]: s for s in styles}
    f = gather(client, cj, idea, data)
    ids = [s["id"] for s in styles]
    ruled, ok = [], []
    for s in styles:
        rule = data["styles"][s["id"]]
        bad = [r for r in rule["requires"] if not _holds(r, f)]
        if bad:
            req = data["requirements"][bad[0]]
            extra = [data["requirements"][b]["reason"] for b in bad[1:]]
            ruled.append({"id": s["id"], "name": s["name"], "reason": req["reason"] + ("; also " + "; ".join(extra) if extra else ""),
                          "unlock": req["unlock"], "reasons": [data["requirements"][b]["reason"] for b in bad]})
        else:
            ok.append(s["id"])
    if not ok:
        raise ChooseError("every style is ruled out for this client. Read the reasons: python3 scripts/ads.py choose --json")
    pts, why = score(f, ok, data)
    order = sorted(ok, key=lambda i: (-pts[i], ids.index(i)))
    win, run = order[0], (order[1] if len(order) > 1 else None)

    def card(i):
        return {"id": i, "name": by_id[i]["name"], "layout": by_id[i]["layout"], "points": pts[i],
                "reason": _reason(why[i], by_id[i]["name"]) if i == win else f"Pick {by_id[i]['name']} instead when {data['styles'][i]['pick_if']}.", "section": f"references/styles.md, section '{i}'"}

    ask = []
    if idea.get("status") != "approved":
        ask.append(f"Is this idea approved? Its status in brief.json is \"{idea.get('status') or 'empty'}\", and only approved ideas get made.")
    if not f["industry"]:
        amb = f["industry_ambiguous"]
        ask.append(data["ask"]["industry"] + (f" The words in your files fit more than one type ({', '.join(amb)})." if amb else ""))
    if not f["awareness"]:
        ask.append(data["ask"]["awareness"])
    if not f["audience"]:
        ask.append(data["ask"]["audience"])
    if not f["offer_what"]:
        ask.append(data["ask"]["offer"])
    if f["unlabeled_photos"]:
        ask.append("There are photos in brand/references/ that are not labelled yet. Run python3 scripts/ads.py refs and fill kind and shows, so product styles can be considered.")
    result = {
        "idea": idea.get("id", ""), "style": card(win), "runner_up": card(run) if run else None,
        "missing": _soft_missing(win, f, data), "ask": ask,
        "engine": engine_plan(client, by_id[win], data["styles"][win], f),
        "ruled_out": ruled,
        "careful": [data["flag_notes"][k] for k in f["flags"]],
        "facts_used": {
            "industry": f["industry"] or "unknown", "industry_from": f["industry_source"] or "not found",
            "awareness": f["awareness"] or "not given", "audience": f["audience"] or "not given",
            "real_review": bool(f["real_review"]), "product_photo": bool(f["product_photo"]), "photos_on_file": f["photo_count"],
            "founder_written_ok": bool(f["founder_ok"]), "sourced_stat": f["sourced_stat"], "offer_parts": f["offer_basis"],
        },
        "scores": {i: pts[i] for i in order},
    }
    if f["awareness"]:
        result["facts_used"]["awareness_means"] = data["awareness_text"][f["awareness"]]
    return result


def pick_ideas(brief: dict, idea_id: str = "") -> list:
    ideas = brief.get("ideas") if isinstance(brief, dict) else None
    if not ideas:
        raise ChooseError("brief.json has no 'ideas' list. Run the brief skill first.")
    if idea_id:
        hit = [i for i in ideas if i.get("id") == idea_id]
        if not hit:
            raise ChooseError(f"no idea with id '{idea_id}' in brief.json. Ids: {', '.join(str(i.get('id')) for i in ideas)}")
        return hit
    hit = [i for i in ideas if i.get("status") == "approved" and str(i.get("format", "")).lower() == "static"]
    if not hit:
        raise ChooseError('no approved static ideas in brief.json (an idea needs status "approved" and format "static")')
    return hit


def run(client: Path, idea_id: str = "") -> list:
    cj = _read(client / "client.json", "client.json")
    brief = _read(client / "brief.json", "brief.json")
    data, styles = load_data(), load_styles()
    return [choose_for(client, cj, i, data, styles) for i in pick_ideas(brief, idea_id)]


def apply_style(client: Path, results: list) -> list:
    """Write the chosen style into static_design.style, only where the idea has none. Never overwrites a style a person set."""
    p = client / "brief.json"
    brief = json.loads(p.read_text())
    done = []
    for r in results:
        for i in brief["ideas"]:
            if i.get("id") == r["idea"]:
                d = i.setdefault("static_design", {})
                if not d.get("style") and not d.get("layout"):
                    d["style"] = r["style"]["id"]
                    done.append(r["idea"])
    if done:
        p.write_text(json.dumps(brief, indent=2) + "\n")
    return done


def render(r: dict) -> str:
    L = [f"Idea: {r['idea']}", "",
         f"BEST:      {r['style']['name']}  ({r['style']['id']}, layout {r['style']['layout']})",
         f"  {r['style']['reason']}"]
    if r["runner_up"]:
        L += [f"RUNNER-UP: {r['runner_up']['name']}  ({r['runner_up']['id']})", f"  {r['runner_up']['reason']}"]
    L += ["", f"Picture: {r['engine']['text']}"]
    if r["engine"].get("backup"):
        L.append("  " + r["engine"]["backup"]["text"])
    fu = r["facts_used"]
    L += ["", "Read from your files: industry " + fu["industry"] + f" ({fu['industry_from']}), awareness {fu['awareness']}, audience {fu['audience']}.",
          f"  real review: {'yes' if fu['real_review'] else 'no'}, product photo: {'yes' if fu['product_photo'] else 'no'}, "
          f"written OK for a person: {'yes' if fu['founder_written_ok'] else 'no'}, sourced stat: {'yes' if fu['sourced_stat'] else 'no'}."]
    if r["careful"]:
        L += ["", "Be careful with claims:"] + [f"  - {c}" for c in r["careful"]]
    if r["missing"]:
        L += ["", f"Still needed for {r['style']['name']}:"] + [f"  - {m}" for m in r["missing"]]
    if r["ask"]:
        L += ["", "Please answer (nothing was guessed):"] + [f"  - {a}" for a in r["ask"]]
    L += ["", "Ruled out:"]
    for x in r["ruled_out"]:
        L.append(f"  - {x['name']} ({x['id']}): {x['reason']}." + (f" To unlock: {x['unlock']}." if x["unlock"] else " Not allowed for this client."))
    if not r["ruled_out"]:
        L.append("  - none")
    L += ["", f"Next: open only references/styles.md, section '{r['style']['id']}', then set static_design.style in brief.json (or run choose with --apply)."]
    return "\n".join(L)
