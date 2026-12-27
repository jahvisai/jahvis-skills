"""What jah-static-ads refuses to make. Each check raises Refuse with a plain-words reason.

The honesty rules hold for every advertiser and no rules.md line can switch them off (sources are in references/safety.md):
  1. no fake customer, reviewer or testimonial  (an invented person is never shown as a real customer, reviewer, founder or staff)
  2. no generated result and no AI before and after
  3. no invented number, award, rating or quote (review and member-win words are copied from proof word for word)
  4. keep Meta's AI label and the untouched source picture

How careful one advertiser is with AI pictures lives in that advertiser's rules.md (read with advertiser.rules):
  ai_people (default yes)          an AI photoshoot of a real person listed in advertiser.json people, from their reference photos
  consent_required (default no)    a written OK file in the photos folder's consent/ before any real person is shown (on top of the people list, never in place of it)
  product_real_photo_only (no)     the product is never drawn from text, only from a reference photo of it
  ai_children (default no)         a scene that shows a child
"""
from __future__ import annotations

import re
from pathlib import Path

import advertiser
import wsfiles


class Refuse(Exception):
    pass


PEOPLE_WE_CANNOT_FAKE = {"customer", "client", "patient", "reviewer", "student", "member", "owner", "founder", "staff", "team", "employee", "doctor", "dentist", "nurse", "expert",
                         "buyer", "shopper", "user", "subscriber", "guest", "testimonial", "review", "case study", "success story", "graduate", "alumni", "alum",
                         "ceo", "cofounder", "co-founder", "manager", "coach", "trainer", "therapist", "surgeon", "physician", "hygienist", "stylist", "agent", "advisor", "adviser",
                         "purchaser", "patron", "clientele", "consumer", "regular", "donor", "tenant", "attendee", "participant", "follower", "fan",
                         "workforce", "worker", "personnel", "crew", "partner", "associate", "director", "president", "principal", "practitioner", "specialist", "consultant"}
# a role is refused when it holds one of these as a whole word, with or without a plural s: "happy customer", "our members", "a real client of ours"
_FAKE_ROLE = re.compile(r"(?<![a-z])(" + "|".join(sorted((re.escape(w) for w in PEOPLE_WE_CANNOT_FAKE), key=len, reverse=True)) + r")(?:e?s)?(?![a-z])", re.I)


# words that tie the person to the business or call them real, whatever noun follows: "our patrons", "a real fan", "one of your regulars"
_TIED = re.compile(r"(?<![a-z])(our|ours|my|mine|your|yours|real|actual|genuine|verified|satisfied|loyal|returning|paying|long[- ]?time)(?![a-z])", re.I)


def fake_role(role: str, business: str = "") -> str | None:
    """The word in a role that presents a made-up person as tied to the business (a customer, reviewer, member, founder or staff), or None.

    Three checks, because no word list is complete: a listed kind of person, a word that ties the person to the business or calls
    them real, and the business's own name. A role that only describes a look ("hiker", "woman at a desk") passes.
    This is a net under the rule, not the rule: the person writing the brief still may not present an AI person as real."""
    text = str(role or "")
    m = _FAKE_ROLE.search(text) or _TIED.search(text)
    if m:
        return m.group(1).lower()
    name = str(business or "").strip().lower()
    if len(name) >= 3 and re.search(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])", text.lower()):
        return name
    return None


RESULT_WORDS = re.compile(r"\b(before[ -]?(and|&|/)[ -]?after|before/after|transformation|results?|weight[ -]?loss|lost \d+|testimonial|review(er)?|customer|patient|client|satisfied|cured|healed)\b", re.I)
CHILD_WORDS = re.compile(r"\b(child|children|kid|kids|toddler|toddlers|baby|babies|infant|boy|girl|boys|girls|teen|teens|teenager|schoolchild|son|daughter)\b", re.I)
PRAISE = re.compile(r"\b(love|loved|amazing|best|changed my life|life[- ]?changing|5 stars?|five stars?|highly recommend|incredible|perfect|obsessed|worth every)\b", re.I)
RISKY_CATEGORIES = ("weight loss", "weight-loss", "diet", "wrinkle", "botox", "filler", "anti-aging", "anti aging", "fat loss", "cellulite", "hair loss")
LIST_YOURSELF = '"people": [{"name": "Your Name", "role": "founder", "is_owner": true}]'
CHILD_LINE = 'the line "- Children: yes" under "## AI pictures" in your rules.md'


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def ai_rules(client) -> dict:
    """This advertiser's AI picture switches (defaults when there is no rules.md)."""
    try:
        w = wsfiles.ws(client)
        return advertiser.rules(w, wsfiles.load(w, required=False))["ai"]
    except (advertiser.AdvertiserError, OSError):
        return dict(advertiser.AI_DEFAULTS)


def consent_dir(client) -> Path:
    return wsfiles.at(client, "brand/references/consent")


def consent_file(client, name: str) -> Path | None:
    """A written OK from the person, saved in the photos folder's consent/<name>.(md|txt|pdf|png|jpg). Returns the file or None."""
    d = consent_dir(client)
    if not d.exists() or not name:
        return None
    for p in sorted(d.glob(f"{slug(name)}*")):
        if p.is_file() and p.stat().st_size >= 30:
            if p.suffix.lower() in (".md", ".txt"):
                text = p.read_text(errors="ignore")
                if len(text.strip()) < 30:
                    continue
            return p
    return None


def _covers_ai(cf: Path, person: dict) -> bool:
    covers = bool(person.get("consent_covers_ai"))
    if cf.suffix.lower() in (".md", ".txt"):
        covers = covers or bool(re.search(r"\bAI\b|artificial intelligence|ai[- ]generated", cf.read_text(errors="ignore"), re.I))
    return covers


def check_person(client, person: dict | None, photo_is_ai: bool, adv: dict | None = None, ai: dict | None = None):
    """Who may be in a picture. Every check runs on its own: none is skipped because another one passed.

    A made-up person can never play a customer, reviewer, member, founder or staff.
    A real person must be listed in advertiser.json people, and a written OK file does not stand in for the list.
    When rules.md asks for a written OK, the file must also be there, and say AI for an AI picture.
    When rules.md switches off AI pictures of people, or the person's entry says ai_ok false, an AI picture is refused."""
    person = person or {"type": "none"}
    t = person.get("type", "none")
    if t not in ("none", "ai", "real"):
        raise Refuse(f"person.type '{t}' is not none, ai or real")
    if t == "ai":
        word = fake_role(person.get("role", ""), (adv or {}).get("name", ""))
        if word:
            raise Refuse(f"REFUSED: an invented AI person cannot be shown as tied to the business (the role \"{person.get('role', '')}\" says '{word}'). That would show a stranger as a real customer, reviewer, member or member of your team. "
                         "To show the real founder, owner or staff, list them in advertiser.json people and use person type real: "
                         "the picture is an AI photoshoot made from their own reference photos. Or show the product, a place or hands with no face.")
        return
    if t != "real":
        return
    who = person.get("name", "")
    if not who:
        raise Refuse("REFUSED: a real person is in this ad but person.name is empty. Add the name of a person listed in advertiser.json people.")
    if adv is None:
        adv = wsfiles.load(client, required=False)
    ai = ai or ai_rules(client)
    entry = advertiser.may_appear(adv, who)
    cf = consent_file(client, who)
    if not entry:
        if advertiser.is_own(adv):
            raise Refuse(f"REFUSED: {who} is not listed in advertiser.json people, so the skill will not show them. To show yourself, list yourself: {LIST_YOURSELF}")
        extra = " A written OK file was found, but it does not stand in for the list: add them to people too." if cf else ""
        raise Refuse(f"REFUSED: {who} is not listed in people in {wsfiles.FACTS_NAME}." + extra +
                     " Only people the advertiser put forward are shown: add them to people, never a stranger or a public figure.")
    if ai.get("consent_required"):
        if not cf:
            raise Refuse(f"REFUSED: your rules.md asks for a written OK before a real person is shown, and none was found for {who}. "
                         f"Save it as consent/{slug(who)}.md in your photos folder (who they are, what the ad is, where it runs, how long, their yes, and the date).")
        if photo_is_ai and not _covers_ai(cf, person):
            raise Refuse(f"REFUSED: {who}'s written OK does not say they agree to AI-made pictures of them. "
                         "Add that line to their OK (or set person.consent_covers_ai only if the signed paper says it).")
    if photo_is_ai and not ai.get("ai_people", True):
        raise Refuse("REFUSED: your rules.md switches off AI pictures of people (\"People made from their reference photos: no\"). Use a real photo of them.")
    if photo_is_ai and not entry.get("ai_ok", True):
        raise Refuse(f"REFUSED: advertiser.json people says {who} does not want AI pictures of them (ai_ok false). Use a real photo of them.")


def check_scene_text(shot: dict, ai: dict | None = None):
    """Scene text for a picture must not ask for a result, a customer or a before and after, nor a child unless rules.md allows it."""
    scene = f"{shot.get('scene', '')} {shot.get('type', '')}"
    kid = CHILD_WORDS.search(scene)
    if kid and not (ai or {}).get("ai_children"):
        raise Refuse(f"REFUSED: the scene shows a child ('{kid.group(0)}'). AI pictures of children are off by default. "
                     f"If this advertiser sells to families and wants it, add {CHILD_LINE}.")
    m = RESULT_WORDS.search(scene)
    if m:
        raise Refuse(f"REFUSED: the scene asks for '{m.group(0)}'. AI pictures never show results, customers or before and after. "
                     "Use a real client photo (with their OK) or a different style.")
    low = scene.lower()
    for c in RISKY_CATEGORIES:
        if c in low:
            raise Refuse(f"REFUSED: '{c}' pictures are restricted by Meta's health and wellness policy. Read the live policy first, then use only real photos you were given.")


def check_product(shot: dict, pack: dict, real_only: bool = False):
    """With "Product only from a real photo of it: yes" in rules.md, the product appears only when a reference photo of it is attached."""
    if shot.get("needs_product") and real_only:
        refs = set(shot.get("refs") or [])
        prod = [e for e in pack.get("photos", []) if e.get("kind") == "product" and e["file"] in refs]
        if not prod:
            raise Refuse("REFUSED: this picture shows your product but no product reference photo is attached. "
                         "Your rules.md says the product only comes from a real photo of it. Add one to your photos folder and list it in the shot's refs.")


def check_claims(copy: dict, client_json: dict):
    """A stat needs a named source and an https link (claims.py traces every other number to the offer and proof)."""
    if copy.get("stat") or copy.get("stat_label"):
        if not (copy.get("source") and copy.get("source_url")):
            raise Refuse("REFUSED: a stat needs copy.source (who said it, which year) and copy.source_url. An unsourced number is an invented number.")
        if not str(copy["source_url"]).startswith("https://"):
            raise Refuse("REFUSED: copy.source_url must be an https:// link to the original source")


def check_thread(copy: dict):
    """A drawn text thread is an illustration. A customer in it can ask a question, never praise you."""
    for b in copy.get("thread") or []:
        who = b.get("from")
        if who not in ("them", "us"):
            raise Refuse("thread bubble 'from' must be 'them' or 'us'")
        if who == "them" and PRAISE.search(str(b.get("text", ""))):
            raise Refuse("REFUSED: a customer praising you in a drawn chat is a fake testimonial. Let 'them' ask a question or book, and let 'us' answer. "
                         "For praise, use a real review (review style) with its proof line.")
    if not copy.get("thread"):
        raise Refuse("the thread style needs copy.thread (a list of {from, text})")


def check_before_after(client: Path, concept: dict, client_json: dict):
    c = concept
    if c.get("photo_source") == "ai" or c.get("photo2_source") == "ai":
        raise Refuse("REFUSED: a before and after is never made with AI. Only two real photos from a real client, with their written OK.")
    ba = c.get("before_after") or {}
    for k in ("before", "after", "who", "date", "consent"):
        if not ba.get(k):
            raise Refuse(f"REFUSED: before_after.{k} is missing. A before and after needs both real photos, who it is, the date and their written consent.")
    if not ba.get("policy_checked"):
        raise Refuse("REFUSED: set before_after.policy_checked to true only after you read Meta's live Health and Wellness policy for your category. "
                     "Weight loss and wrinkle or filler before and afters are not allowed. Teeth whitening, dental, food, fitness and non-permanent beauty are listed as exempt.")
    for rule in (client_json.get("rules") or []):
        if re.search(r"no before[ -]?(and|&)?[ -]?after", str(rule), re.I):
            raise Refuse(f"REFUSED: the advertiser's rules say '{rule}'")
    if not consent_file(client, ba["consent"]):
        raise Refuse(f"REFUSED: no written OK found for {ba['consent']} in the photos folder's consent/. A before and after always needs the person's written OK.")
    for k in ("before", "after"):
        if not wsfiles.at(client, ba[k]).exists():
            raise Refuse(f"before_after.{k} file {ba[k]} not found")
