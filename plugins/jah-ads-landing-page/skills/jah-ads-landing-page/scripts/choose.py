"""The choosing step: from the advertiser's own files, say which template and style to use, and what Meta event it reports.

  python3 scripts/build_page.py choose --folder <ads folder> --idea <idea id> [--business-type "what you typed"] [--json]

The advertiser is your own business, a student project or a client. Deterministic: the same files give the same answer.
It never invents a fact. A fact it needs and cannot find is listed as a question.
Reads advertiser.json (or an old client.json), brief.json and (if there) kpis.json, in a flat or a staged folder.
Data lives in library/choose.json and library/index.json.
Optional keys it looks at: business_type (or industry, category), service_area, existing_page {url, converts},
checkout_url, donation_url, registration, use_of_funds, app {ios_url, android_url, launch, what}, event {date}, credentials, disclaimer.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import ads_folder as AF
import ai_look as AL
import brand as B

SKILL = Path(__file__).resolve().parent.parent
LIB = SKILL / "library"
ORDER = ["quote", "visit", "quiz", "trial", "consult", "product", "saas", "event", "voucher", "donate", "app"]


def _hit(word: str, text: str) -> bool:
    return re.search(r"(?<![a-z0-9])" + re.escape(word), text) is not None


def _dig(d, path):
    for k in path.split("."):
        if not isinstance(d, dict):
            return None
        d = d.get(k)
    return d


def _has(client: dict, path: str) -> bool:
    v = _dig(client, path)
    return bool(v) if not isinstance(v, (int, float)) else True


def _templates():
    out = {}
    for tid in ORDER:
        f = SKILL / "templates" / tid / "template.json"
        if f.exists():
            out[tid] = json.loads(f.read_text())
    return out


def _mode_dark(tokens):
    return B.is_dark(tokens["bg"])


def _pick_style(tid, tpl, biz_best, biz_style, brand):
    """Returns (style, reason)."""
    styles = tpl["styles"]
    want = biz_style if tid == biz_best else "a"
    why = f"style {want.upper()} ({styles[want]['name']}) is the usual one for this kind of business" if tid == biz_best else f"style A ({styles['a']['name']})"
    other = "b" if want == "a" else "a"
    if brand:
        p = brand["primary"]
        dark_modes = {k: _mode_dark(v["tokens"]) for k, v in styles.items()}
        if dark_modes["a"] != dark_modes["b"]:
            pale = B.lum(p) > 0.55
            very_dark = B.lum(p) < 0.04
            if pale and not dark_modes[want]:
                return other, f"style {other.upper()} ({styles[other]['name']}): your brand color {p} is pale, so it works best on a dark page"
            if very_dark and dark_modes[want]:
                return other, f"style {other.upper()} ({styles[other]['name']}): your brand color {p} is very dark, so it works best on a light page"
        return want, why + ". Your brand colors will replace its palette"
    if AL.palette_flags(styles[want]["tokens"]) and not AL.palette_flags(styles[other]["tokens"]):
        return other, f"style {other.upper()} ({styles[other]['name']}): style {want.upper()}'s palette is a common machine-made look"
    return want, why


ASK_TYPE = ("What kind of business is this? Say it in your own words (for example: a dental practice, a bakery, an online course, "
            "a software tool, or a creator, community or membership). I will save your words as business_type in advertiser.json.")


def choose(client_dir: Path, idea_id: str, business_type: str = "") -> dict:
    ws, cj = AF.open_folder(client_dir)
    bj = json.loads(ws.file("brief.json").read_text())
    kp = ws.file("kpis.json")
    kj = json.loads(kp.read_text()) if kp.exists() else {}
    idea = next((i for i in bj.get("ideas", []) if i.get("id") == idea_id), None)
    if not idea:
        return {"decision": "stop", "reason": f"idea '{idea_id}' is not in brief.json"}
    if idea.get("status") != "approved":
        return {"decision": "stop", "reason": f"idea '{idea_id}' is '{idea.get('status')}', not approved. Approve it first"}
    data = json.loads((LIB / "choose.json").read_text())
    idx = json.loads((LIB / "index.json").read_text())
    tpls = _templates()
    biz_all = {b["id"]: b for b in idx["businesses"]}

    goal = " ".join(str(x) for x in [(cj.get("goal") or {}).get("result", ""), (idea.get("main_point") or ""), idea.get("hook", ""), idea.get("name", "")])
    industry = (business_type.strip().lower() or AF.business_words(cj))
    name_l = str(cj.get("name", "")).lower()
    offer_l = str((cj.get("offer") or {}).get("what", "")).lower()
    goal_l = goal.lower()

    # 1) when NOT to build a page
    ex = cj.get("existing_page") or {}
    if isinstance(ex, dict) and ex.get("converts") is True:
        return _skip("existing", "improve the page the advertiser already has", f"The advertiser's own page ({ex.get('url', 'on file')}) is marked as converting. Fix what is weak there before building a second page.", cj, kj, idea)
    goal_event = str(kj.get("goal_event", "")).lower()
    sig_text = goal_l + " " + goal_event
    for sig in data["skip_signals"]:
        words = [w for w in sig["words"] if _hit(w, sig_text)]
        if words and not any(_hit(w, goal_l) for w in ("waitlist", "early access")):
            return _skip(sig["id"], sig["instead"], sig["why"] + f" (the files say: \"{words[0]}\")", cj, kj, idea)

    # 2) business type from the advertiser's own words (or what the person typed when asked)
    # words in the industry count 3, in the business name 2, in the offer 1: "Bright Smile Dental" beats a "cleaning" in its offer
    hits, weight = {}, {}
    for bid, kws in data["business_keywords"].items():
        found = []
        w = 0
        for word in kws:
            for text, wt in ((industry, 3), (name_l, 2), (offer_l, 1)):
                if _hit(word, text):
                    w += wt
                    if word not in found:
                        found.append(word)
        if found:
            hits[bid], weight[bid] = found, w
    biz_id = max(hits, key=lambda b: (weight[b], -list(data["business_keywords"]).index(b))) if hits else None
    biz = biz_all.get(biz_id) if biz_id else None

    # 3) what the visitor is asked to do, from the goal
    goal_hits = {t: [w for w in ws if _hit(w, goal_l)] for t, ws in data["goal_words"].items() if t in tpls}
    if not biz and not any(goal_hits.values()):
        return {"decision": "ask", "idea": idea_id,
                "questions": [ASK_TYPE,
                              "What should the visitor do on the page: get a price, book a time, take a quiz, start a free trial, talk to a person, buy one thing, register for an event, claim a voucher, give a gift, or join an app waitlist?"],
                "why": "The files do not say what the business is or what the visitor should do, and a guess would waste an ad budget."}

    score = {}
    for t in tpls:
        s = 3 * min(len(goal_hits.get(t, [])), 2)
        if biz and t == biz["best"]:
            s += 3
        if biz and t == biz["runner_up"]:
            s += 1.5
        score[t] = s
    ranked = sorted(tpls, key=lambda t: (-score[t], ORDER.index(t)))
    first, second = ranked[0], ranked[1]
    brand, where, _ = B.read_brand(ws.ads, cj)

    def why(t):
        bits = []
        if goal_hits.get(t):
            bits.append(f"the goal mentions \"{goal_hits[t][0]}\"")
        if biz and t == biz["best"]:
            bits.append(f"{biz['label'].lower()} usually does best with it ({biz['why'].rstrip('.')})")
        elif biz and t == biz["runner_up"]:
            bits.append(f"it is the usual second choice for {biz['label'].lower()}")
        return f"{tpls[t]['name']}: {tpls[t]['visitor_does'].lower()}. Because " + " and ".join(bits) + "." if bits else f"{tpls[t]['name']}: {tpls[t]['visitor_does'].lower()}."

    biz_best = biz["best"] if biz else None
    biz_style = biz["style"] if biz else "a"
    st1, st1why = _pick_style(first, tpls[first], biz_best, biz_style, brand)
    st2, _ = _pick_style(second, tpls[second], biz_best, biz_style, brand)

    tpl = tpls[first]
    ev = dict(tpl.get("event") or {"name": "Lead"})
    event = {"name": ev["name"], "browser_only": bool(ev.get("browser_only")), "can_also_be": [x for x in ev.get("allowed", []) if x != ev["name"]], "why": ev.get("why", ""),
             "value": "the gift amount, checked on the server against the list on the page" if ev.get("value") == "amount" else "none (set event.value in page.json only if you know a real lead value)"}
    notes = []
    if kj.get("goal_event") and kj["goal_event"] != ev["name"]:
        notes.append(f"kpis.json says the goal event is {kj['goal_event']}, but this page reports {ev['name']}. Make the campaign optimize for {ev['name']}, or change event.name in page.json to one this template allows.")
    if first == "donate":
        notes.append("This page reports InitiateCheckout when the donor picks an amount and goes on to your donation page. That is a gift started, not money received. Report Donate from the donation tool, after the gift is paid.")
    if biz_id == "creator":
        notes.append("A creator, community or membership page asks the visitor to join or buy, never to fill in a quote form. "
                      "Use your join or checkout link, and list each plan (monthly, yearly) as an option.")
    if tpl.get("event", {}).get("browser_only"):
        notes.append("A purchase is true only when the store confirms the sale, so this page never reports Purchase. Report Purchase from the store itself.")

    # 4) facts that are missing
    missing = []
    def need(item):
        if not any(_has(cj, k) or _has(kj, k) for k in item["any_of"]):
            missing.append(item["ask"])
    for item in data["needs"]["all"]:
        need(item)
    if first not in ("product", "saas", "event", "donate", "app"):
        need(data["needs"]["phone"])
    if first not in ("donate", "app"):
        ph = ws.dir("brand/photos")
        if not (ph.exists() and any(ph.iterdir())):
            missing.append(data["needs"]["photo"]["ask"])
    for item in data["needs"].get(first, []):
        if item["any_of"] == ["routing"]:
            continue
        need(item)
    regulated = bool(tpl.get("regulated") or (biz and biz.get("regulated")))
    if regulated:
        need(data["needs"]["regulated"])

    return {"decision": "build", "idea": idea_id, "template": first, "style": st1, "style_reason": st1why,
            "reason": why(first), "runner_up": {"template": second, "style": st2, "reason": why(second)},
            "business_type": ({"id": biz_id, "label": biz["label"], "matched_words": hits[biz_id], "from": "what you typed" if business_type.strip() else "the facts file"} if biz else None),
            "regulated": regulated, "event": event, "notes": notes, "missing": missing,
            "brand_colors": ({"from": where, **brand} if brand else None),
            "next": f"python3 scripts/build_page.py init --folder <ads folder> --template {first} --style {st1}"}


def _skip(sig, instead, why, cj, kj, idea):
    return {"decision": "skip", "idea": idea.get("id"), "signal": sig, "instead": instead, "why": why,
            "note": "If you still want a page, say so and name the template: this check only advises."}


def render_text(r: dict) -> str:
    if r["decision"] == "stop":
        return f"STOP: {r['reason']}"
    if r["decision"] == "ask":
        return "I need two answers first:\n" + "\n".join(f"  {i + 1}. {q}" for i, q in enumerate(r["questions"])) + f"\n{r['why']}"
    if r["decision"] == "skip":
        return f"Do not build a page for this idea. Use {r['instead']}.\nWhy: {r['why']}\n{r['note']}"
    ev = r["event"]
    out = [f"Template: {r['template']}, style {r['style'].upper()}", f"  {r['reason']}", f"  Style: {r['style_reason']}.",
           f"Runner-up: {r['runner_up']['template']}, style {r['runner_up']['style'].upper()}", f"  {r['runner_up']['reason']}",
           f"Meta event: {ev['name']}" + (" (browser only: a click to checkout)" if ev["browser_only"] else ""), f"  {ev['why']}", f"  Value: {ev['value']}."]
    if ev["can_also_be"]:
        out.append(f"  Also allowed here: {', '.join(ev['can_also_be'])}.")
    for n in r["notes"]:
        out.append(f"NOTE: {n}")
    if r["regulated"]:
        out.append("Regulated business: read the warning list in SKILL.md and get the owner's yes before --regulated-ok.")
    if r["missing"]:
        out.append("Facts I still need:")
        out += [f"  - {m}" for m in r["missing"]]
    else:
        out.append("No facts missing in the advertiser's files.")
    out.append("Next: " + r["next"])
    return "\n".join(out)
