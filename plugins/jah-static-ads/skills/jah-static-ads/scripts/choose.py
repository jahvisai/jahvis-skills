"""Choose how an ad is built: the route (photoshoot, native or card) and the style. The skill chooses, the person confirms.

The order of signals:
  1. The picked ad the idea learns from (picked.md): its look, format and why. This is the first and strongest signal.
  2. The reference pack: what real material is on file (photos of people, product, screenshots, results, wins).
  3. The points table in references/choose.json, only to break a tie.
A style is ruled out only when using it would be dishonest (no real review, no sourced number, no real date, no real win) or when the
advertiser's own rules.md says so. A missing photo or consent file never rules a picture style out: the picture is made with AI.
A text card is the last choice: offered only when the picked ad is itself a text card, or the person asks for one.

Deterministic: the same files give the same answer. No network, no clock, no engine is called.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import advertiser
import engines
import refs
import rules
import wsfiles

HERE = Path(__file__).resolve().parent.parent / "references"


ROUTES = ("photoshoot", "native", "card")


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


# ------------------------------------------------------------------ the picked ad
def _pick_text(pick: dict) -> str:
    return _words(" ".join(str(pick.get(k) or "") for k in ("look", "format", "why")))


def pick_signal(pick: dict, data: dict | None = None) -> dict:
    """Which styles the picked ad points to, in order, and whether it is itself a text card."""
    data = data or load_data()
    text = _pick_text(pick)
    styles, matched, card = [], [], False
    for sig in data["pick_signals"]:
        hit = [w for w in sig["words"] if (" " + w.lower() + " ") in text or (len(w) > 4 and w.lower() in text)]
        if hit:
            matched += hit
            card = card or bool(sig.get("card"))
            for st in sig["styles"]:
                if st not in styles:
                    styles.append(st)
    return {"styles": styles, "words": matched, "card": card}


# What the picture in the picked ad IS, read from its look line only. This is checked before any loose word match, so
# "a text card with no founder photo" is a text card and "a browser window" is a screenshot ad.
PICTURE_KINDS = (
    ("text", ("text only", "text-only", "only text", "all text", "plain text", "text card", "nothing else", "no photo", "no picture", "no image",
              "typography", "quote card", "plain card", "plain black", "plain white", "plain dark")),
    ("offer", ("offer stack", "price stack", "value stack", "stack of offers", "price list", "bundle", "what you get")),
    ("screens", ("row of screens", "floating screens", "several screens", "three screens", "tablet screens", "phone screens", "laptop screens",
                 "screens side by side", "row of screenshots", "three screenshots", "two screenshots", "screens in a row")),
    ("screenshot", ("screenshot", "screen shot", "browser window", "app window", "dashboard", "app screen", "screen recording", "classroom grid",
                    "inbox view", "analytics page", "results page")),
    ("person", ("selfie", "founder", "portrait", "headshot", "talking to camera", "owner standing", "photo of the owner", "photo of a person")),
)
SENTENCE = re.compile(r"\b(one|single|a)\b[a-z ,-]{0,24}\b(sentence|line of text|statement)\b")
KIND_STYLES = {
    "text": ["sentence-card", "bold-type", "offer-card"],
    "offer": ["offer-card", "checklist"],
    "screens": ["screens-row", "labelled-screens", "dashboard"],
    "labelled": ["labelled-screens", "screens-row", "dashboard"],
    "screenshot": ["dashboard", "screens-row"],
    "person": ["founder-post", "founder", "phone-photo"],
}
KIND_NAMES = {"text": "words only, with no picture", "offer": "an offer stack", "screens": "a row of real screens", "labelled": "real screens with a label on each",
              "screenshot": "a real screenshot", "person": "a person"}
CARD_KINDS = ("text", "offer")


def picture_kind(pick: dict) -> str:
    """text, offer, screens, labelled, screenshot or person: what the picked ad's picture is. Empty when the look line does not say.
    The kind named first in the look wins, except that a look which says it is words only is always a text card."""
    look = _words(pick.get("look") or "")
    if not look.strip():
        return ""
    first = {}
    for kind, phrases in PICTURE_KINDS:
        at = [look.find(ph) for ph in phrases if ph in look]
        if at:
            first[kind] = min(at)
    m = SENTENCE.search(look)
    if m:
        first["text"] = min(first.get("text", m.start()), m.start())
    if not first:
        return ""
    if "text" in first and not {"screens", "screenshot"} & set(first):
        return "text"
    kind = min(first, key=first.get)
    if kind == "screens" and re.search(r"\blabel", look):
        return "labelled"
    return kind


def set_in_idea(idea: dict, by_id: dict) -> str:
    """The style id the idea itself already names (static_design.style, or a layout that belongs to one style). Empty when none."""
    d = idea.get("static_design") or {}
    sid = str(d.get("style") or "").strip()
    if sid in by_id:
        return sid
    lay = str(d.get("layout") or "").strip()
    hits = [k for k, v in by_id.items() if v.get("layout") == lay] if lay else []
    return hits[0] if len(hits) == 1 else ""


def pick_is_card(pick: dict) -> bool:
    return pick_signal(pick)["card"]


# ------------------------------------------------------------------ the facts
def find_industry(cj: dict, idea: dict, data: dict) -> dict:
    """The business type: the client's own word first, then the words in the files. Never a guess when words do not match."""
    inds = data["industries"]
    given = str(cj.get("business_type") or cj.get("industry") or "").strip()
    if given:
        low = given.lower()
        for k, v in inds.items():
            if low == k or low == v["name"].lower():
                return {"id": k, "source": "business_type in advertiser.json (or industry in an old client.json)"}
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


def _people_ok(client: Path, adv: dict, pack: dict) -> list:
    """Real people who may be shown: the ones listed in people. A written OK file alone does not add anyone (rules.check_person refuses them)."""
    return [p["name"] for p in adv.get("people") or [] if p.get("may_appear")]


def gather(client: Path, adv: dict, idea: dict, data: dict) -> dict:
    design = idea.get("static_design") or {}
    offer = adv.get("offer") or {}
    pack = refs.load_pack(client)
    photos = list(pack.get("photos", []))
    loose = refs.scan(client)
    ai = rules.ai_rules(client)
    ind = find_industry(adv, idea, data)
    flags = list(data["industries"][ind["id"]]["flags"]) if ind["id"] else []
    ba = design.get("before_after") or {}
    ba_ok = bool(ba and all(ba.get(k) for k in ("before", "after", "who", "date", "consent")) and rules.consent_file(client, str(ba.get("consent", ""))))
    rule_text = " ".join(str(r) for r in (adv.get("rules") or []))
    has_stat = bool(design.get("stat") and design.get("source") and str(design.get("source_url", "")).startswith("https://"))
    questions = bool(design.get("thread")) or any(isinstance(q, dict) and q.get("q") and q.get("a") for q in (adv.get("faq") or []))
    kinds = [e.get("kind") for e in photos]
    return {
        "industry": ind["id"], "industry_source": ind["source"], "industry_ambiguous": ind.get("ambiguous", []),
        "kind": data["industries"][ind["id"]]["kind"] if ind["id"] else "",
        "flags": flags, "ai": ai,
        "awareness": _awareness(idea, data),
        "audience": str(idea.get("audience") or design.get("audience") or adv.get("audience") or "").strip(),
        "offer_what": str(offer.get("what") or "").strip(),
        "goal": str((adv.get("goal") or {}).get("result") or "").strip(),
        "product_photo": [e["file"] for e in photos if e.get("kind") == "product"],
        "kinds": kinds,
        "photo_count": len(photos) or len(loose),
        "unlabeled_photos": bool(loose) and not photos,
        "real_review": _quotes(adv),
        "people_ok": _people_ok(client, adv, pack),
        "own": advertiser.is_own(adv),
        "sourced_stat": has_stat,
        "offer_basis": [k for k in ("price", "deadline", "guarantee") if str(offer.get(k) or "").strip()],
        "real_date": bool(str(offer.get("deadline") or "").strip() or re.search(r"\d", str(offer.get("reason_to_act") or ""))),
        "real_question": questions,
        "items": _true_items(adv, design),
        "differences": bool(design.get("compare")) or len(adv.get("facts") or []) >= 3,
        "screenshot": any(k in ("screenshot", "result") for k in kinds),
        "ba_allowed": not flags,
        "ba_rule": bool(re.search(r"no before[ -]?(and|&)?[ -]?after", rule_text, re.I)),
        "ba_photos": ba_ok,
        "design": design, "copy": idea.get("copy") or {}, "hook": idea.get("hook", ""),
    }


def _holds(req: str, f: dict) -> bool:
    """True when the requirement is met."""
    table = {
        "product_photo_if_rules": lambda: bool(f["product_photo"]) or not f["ai"].get("product_real_photo_only"),
        "real_review": lambda: bool(f["real_review"]),
        "listed_person": lambda: bool(f["people_ok"]),
        "sourced_stat": lambda: f["sourced_stat"],
        "offer_basis": lambda: bool(f["offer_basis"]),
        "real_question": lambda: f["real_question"],
        "three_items": lambda: len(f["items"]) >= 3,
        "differences": lambda: f["differences"],
        "screenshot": lambda: f["screenshot"],
        "member_proof": lambda: bool(f["real_review"]),
        "real_date": lambda: f["real_date"],
        "ba_allowed": lambda: f["ba_allowed"],
        "ba_rule": lambda: not f["ba_rule"],
        "ba_photos": lambda: f["ba_photos"],
    }
    if req not in table:
        raise ChooseError(f"unknown requirement {req}")
    return table[req]()


def _soft_missing(style: str, f: dict, data: dict) -> list:
    d, cp = f["design"], f["copy"]
    out = []
    if not (d.get("headline") or cp.get("on_image_line") or f["hook"]):
        out.append("the words on the image (copy.on_image_line or hook)")
    for key in data["styles"][style]["soft"]:
        ok = {"scene": bool((d.get("shot") or {}).get("scene") or (d.get("spec") or {}).get("subject")), "short_fact": bool(d.get("kicker") or d.get("sub")),
              "callouts": len(d.get("callouts") or []) >= 3 or len(f["items"]) >= 3,
              "problem_fix": bool(d.get("problem") and d.get("fix"))}[key]
        if not ok:
            out.append(data["soft_needs"][key])
    route = data["styles"][style].get("route")
    if route == "photoshoot" and not f["product_photo"] and style in ("product-hero", "bold-type", "feature-callout", "phone-photo"):
        out.append("a product photo (optional): without one the product is drawn from the scene text. Add one for the exact label and shape.")
    if route == "photoshoot" and not (d.get("spec") or d.get("shot") or d.get("photo")):
        out.append("static_design.spec: the picked ad's structure in words (subject, framing, light, where the words sit, what makes it work)")
    if style in ("founder", "founder-post") and not f["people_ok"] and f["own"]:
        out.append('list yourself in advertiser.json: "people": [{"name": "Your Name", "role": "founder", "is_owner": true}]')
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
        return {"real_review": bool(f["real_review"]), "sourced_stat": f["sourced_stat"], "founder_ok": bool(f["people_ok"]),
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
        return f"{name} is allowed, but nothing in the files points to it strongly."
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
def choose_for(client: Path, adv: dict, idea: dict, data: dict = None, styles: list = None) -> dict:
    data = data or load_data()
    styles = styles or load_styles()
    by_id = {s["id"]: s for s in styles}
    ws = wsfiles.ws(client)
    pick = advertiser.find_pick(ws, idea.get("learns_from"))
    if not pick:
        raise ChooseError(f"{idea.get('id', '?')}: learns_from is empty or matches no pick in picked.md. Every ad starts from a picked ad: "
                          "run python3 scripts/ads.py winners. No competitor? Pick one of your own past winners, or any ad from the Ad Library.")
    sig = pick_signal(pick, data)
    kind = picture_kind(pick)
    kind_styles = KIND_STYLES.get(kind, [])
    is_card = (kind in CARD_KINDS) if kind else sig["card"]       # what the picture is decides this; loose words only when the look does not say
    f = gather(client, adv, idea, data)
    ids = [s["id"] for s in styles]
    design = idea.get("static_design") or {}
    asked = str(design.get("route") or idea.get("route_hint") or "").lower().strip()
    own = set_in_idea(idea, by_id)                                # the style the idea already names
    ruled, ok, held = [], [], []
    for s in styles:
        rule = data["styles"][s["id"]]
        bad = [r for r in rule["requires"] if not _holds(r, f)]
        if bad:
            req = data["requirements"][bad[0]]
            extra = [data["requirements"][b]["reason"] for b in bad[1:]]
            ruled.append({"id": s["id"], "name": s["name"], "reason": req["reason"] + ("; also " + "; ".join(extra) if extra else ""),
                          "unlock": req["unlock"], "reasons": [data["requirements"][b]["reason"] for b in bad]})
        elif rule.get("route") == "card" and not is_card and asked != "card" and s["id"] != own:
            held.append({"id": s["id"], "name": s["name"], "reason": f"a text card is the last choice, and the picked ad '{pick['id']}' is not a text card"})
        else:
            ok.append(s["id"])
    if not ok:
        raise ChooseError("every style is ruled out for this idea. Read the reasons: python3 scripts/ads.py choose --json")
    pts, why = score(f, ok, data)
    in_route = [i for i in ok if data["styles"][i].get("route") == asked] if asked in ROUTES else []
    for i in ok:
        if i == own:
            pts[i] += 2000
            why[i].append((3000, "the idea in brief.json already names this style"))
        if i in in_route:
            pts[i] += 600
            why[i].append((20, f"the idea asks for the {asked} route"))
        if i in kind_styles:
            pts[i] += 300 + 60 * (len(kind_styles) - kind_styles.index(i))
            why[i].append((2000, f"the picture in your picked ad '{pick['id']}' is {KIND_NAMES[kind]}"))
        if i in sig["styles"] and not kind:
            pts[i] += 100 + 10 * (len(sig["styles"]) - sig["styles"].index(i))
            why[i].append((1000, f"your picked ad '{pick['id']}' is {pick.get('look') or pick.get('format') or 'this kind of ad'}"))
        elif i in sig["styles"]:
            pts[i] += 10          # the look already says what the picture is: a loose word match only breaks a tie
        kinds = set(f["kinds"])
        if i in ("founder", "founder-post") and f["people_ok"]:
            pts[i] += 20
            why[i].append((50, f"{f['people_ok'][0]} is listed and may appear"))
        if i == "dashboard" and kinds & {"screenshot", "result"}:
            pts[i] += 20
            why[i].append((50, "a real screenshot is on file"))
        if i == "member-win" and kinds & {"community", "social_post", "result"}:
            pts[i] += 15
        if i in ("product-hero", "feature-callout", "bold-type", "phone-photo") and f["product_photo"]:
            pts[i] += 15
            why[i].append((40, "a real product photo is on file"))
    order = sorted(ok, key=lambda i: (-pts[i], ids.index(i)))
    win, run = order[0], (order[1] if len(order) > 1 else None)
    route = data["styles"][win].get("route", "photoshoot")

    def card(i):
        return {"id": i, "name": by_id[i]["name"], "layout": by_id[i]["layout"], "route": data["styles"][i].get("route"), "points": pts[i],
                "reason": _reason(why[i], by_id[i]["name"]) if i == win else f"Pick {by_id[i]['name']} instead when {data['styles'][i]['pick_if']}.",
                "section": f"references/styles.md, section '{i}'"}

    reason = (f"The idea in brief.json already names the style {by_id[win]['name']}, so that is the one to make."
              if win == own else
              f"The picture in your picked ad '{pick['id']}' is {KIND_NAMES[kind]} ({pick.get('look')}), so the closest look is {by_id[win]['name']}."
              if win in kind_styles else
              f"Because your picked ad '{pick['id']}' is {pick.get('look') or pick.get('format')}, the closest look is {by_id[win]['name']}."
              if win in sig["styles"] else
              f"Your picked ad '{pick['id']}' ({pick.get('look') or pick.get('format') or 'no look written'}) matched no style directly, so the reference pack and points chose {by_id[win]['name']}.")
    ask = []
    gone = next((r for r in ruled if r["id"] == own), None)
    if gone:
        ask.append(f"The idea names the style {gone['name']}, but it cannot be made yet: {gone['reason']}. {gone['unlock']} Until then the closest look is {by_id[win]['name']}.")
    if asked in ROUTES and not in_route:
        ask.append(f"The idea asks for the {asked} route, but no {asked} style can be made from what is on file. The closest look is {by_id[win]['name']}.")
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
    if not pick.get("look"):
        ask.append(f"What is the picture in your picked ad '{pick['id']}'? Write it in picked.md as look: (for example: founder selfie, notes app list, product on a table).")
    if f["unlabeled_photos"]:
        ask.append("There is material in the photos folder that is not labelled yet. Run python3 scripts/ads.py refs and fill kind and shows.")
    result = {
        "idea": idea.get("id", ""), "route": route, "route_reason": (f"the picked ad '{pick['id']}' is itself a text card" if route == "card" and is_card
                                                                       else ("you asked for a text card" if route == "card" else "")),
        "reason": reason, "pick": {k: pick.get(k, "") for k in ("id", "look", "format", "why", "picture")},
        "style": card(win), "runner_up": card(run) if run else None,
        "missing": _soft_missing(win, f, data), "ask": ask,
        "engine": engine_plan(client, by_id[win], data["styles"][win], f),
        "ruled_out": ruled, "held_back": held,
        "careful": [data["flag_notes"][k] for k in f["flags"]],
        "facts_used": {
            "industry": f["industry"] or "unknown", "industry_from": f["industry_source"] or "not found",
            "awareness": f["awareness"] or "not given", "audience": f["audience"] or "not given",
            "real_review": bool(f["real_review"]), "product_photo": bool(f["product_photo"]), "photos_on_file": f["photo_count"],
            "people_who_may_appear": f["people_ok"], "sourced_stat": f["sourced_stat"], "offer_parts": f["offer_basis"],
            "pick_matched": sig["words"], "pick_picture": kind or "not clear from the look line",
            "style_set_in_idea": own or "none", "route_asked": asked or "none",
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
    try:
        adv = wsfiles.load(client)
    except advertiser.AdvertiserError as e:
        raise ChooseError(str(e))
    brief = _read(wsfiles.at(client, "brief.json"), "brief.json")
    data, styles = load_data(), load_styles()
    return [choose_for(client, adv, i, data, styles) for i in pick_ideas(brief, idea_id)]


def apply_style(client: Path, results: list) -> list:
    """Write the chosen route and style into static_design, only where the idea has none. Never overwrites what a person set."""
    p = wsfiles.at(client, "brief.json")
    brief = json.loads(p.read_text())
    done = []
    for r in results:
        for i in brief["ideas"]:
            if i.get("id") == r["idea"]:
                d = i.setdefault("static_design", {})
                if not d.get("style") and not d.get("layout"):
                    d["style"] = r["style"]["id"]
                    d.setdefault("route", r["route"])
                    if r.get("route_reason"):
                        d.setdefault("route_reason", r["route_reason"])
                    done.append(r["idea"])
    if done:
        p.write_text(json.dumps(brief, indent=2) + "\n")
    return done


def render(r: dict) -> str:
    pk = r["pick"]
    L = [f"Idea: {r['idea']}", f"Learns from: {pk['id']}  (look: {pk.get('look') or '-'}; format: {pk.get('format') or '-'})", "",
         f"ROUTE:     {r['route']}" + (f"  (why a card: {r['route_reason']})" if r["route"] == "card" else ""),
         f"BEST:      {r['style']['name']}  ({r['style']['id']}, layout {r['style']['layout']})",
         f"  {r['reason']}"]
    if r["runner_up"]:
        L += [f"RUNNER-UP: {r['runner_up']['name']}  ({r['runner_up']['id']}, {r['runner_up']['route']})", f"  {r['runner_up']['reason']}"]
    L += ["", f"Picture: {r['engine']['text']}"]
    if r["engine"].get("backup"):
        L.append("  " + r["engine"]["backup"]["text"])
    fu = r["facts_used"]
    L += ["", "Read from your files: business type " + fu["industry"] + f" ({fu['industry_from']}), awareness {fu['awareness']}, audience {fu['audience']}.",
          f"  real review: {'yes' if fu['real_review'] else 'no'}, product photo: {'yes' if fu['product_photo'] else 'no'}, "
          f"people who may appear: {', '.join(fu['people_who_may_appear']) or 'none listed'}, sourced stat: {'yes' if fu['sourced_stat'] else 'no'}."]
    if r["careful"]:
        L += ["", "Be careful with claims:"] + [f"  - {c}" for c in r["careful"]]
    if r["missing"]:
        L += ["", f"Still needed for {r['style']['name']}:"] + [f"  - {m}" for m in r["missing"]]
    if r["ask"]:
        L += ["", "Please answer (nothing was guessed):"] + [f"  - {a}" for a in r["ask"]]
    L += ["", "Ruled out (honesty or your own rules):"]
    for x in r["ruled_out"]:
        L.append(f"  - {x['name']} ({x['id']}): {x['reason']}." + (f" To unlock: {x['unlock']}." if x["unlock"] else " Not allowed here."))
    if not r["ruled_out"]:
        L.append("  - none")
    if r.get("held_back"):
        L.append("Text cards held back: " + ", ".join(x["id"] for x in r["held_back"]) + " (the last choice; set static_design.route to card to ask for one).")
    L += ["", f"Next: open only references/styles.md, section '{r['style']['id']}', and references/routes.md for the {r['route']} route. "
          "Then set static_design.style and route in brief.json (or run choose with --apply)."]
    return "\n".join(L)
