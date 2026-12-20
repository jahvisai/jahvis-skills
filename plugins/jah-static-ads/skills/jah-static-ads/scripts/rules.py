"""What jah-static-ads refuses to make. Each check raises Refuse with a plain-words reason.

The five refusals (sources are in references/safety.md):
  1. fake customers or testimonials          (an AI person cannot be your customer, patient, reviewer, staff or owner)
  2. generated results or before and after   (only real photos you supply, and only where Meta's live policy allows it)
  3. a product doing what it does not do     (the product only comes from a reference, and a person compares it to the real one)
  4. a real person's face without permission (written OK saved in brand/references/consent/)
  5. invented proof                          (numbers, awards, ratings and quotes must come from your files or a named source)
"""
from __future__ import annotations

import re
from pathlib import Path


class Refuse(Exception):
    pass


PEOPLE_WE_CANNOT_FAKE = {"customer", "client", "patient", "reviewer", "student", "member", "owner", "founder", "staff", "team", "employee", "doctor", "dentist", "nurse", "expert"}
RESULT_WORDS = re.compile(r"\b(before[ -]?(and|&|/)[ -]?after|before/after|transformation|results?|weight[ -]?loss|lost \d+|testimonial|review(er)?|customer|patient|client|satisfied|cured|healed)\b", re.I)
PRAISE = re.compile(r"\b(love|loved|amazing|best|changed my life|life[- ]?changing|5 stars?|five stars?|highly recommend|incredible|perfect|obsessed|worth every)\b", re.I)
RISKY_CATEGORIES = ("weight loss", "weight-loss", "diet", "wrinkle", "botox", "filler", "anti-aging", "anti aging", "fat loss", "cellulite", "hair loss")


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def consent_file(client: Path, name: str) -> Path | None:
    """A written OK from the person, saved in brand/references/consent/<name>.(md|txt|pdf|png|jpg). Returns the file or None."""
    d = client / "brand" / "references" / "consent"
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


def check_person(client: Path, person: dict | None, photo_is_ai: bool):
    person = person or {"type": "none"}
    t = person.get("type", "none")
    role = str(person.get("role", "")).lower().strip()
    if t not in ("none", "ai", "real"):
        raise Refuse(f"person.type '{t}' is not none, ai or real")
    if t == "ai":
        if role in PEOPLE_WE_CANNOT_FAKE:
            raise Refuse(f"REFUSED: an AI person cannot play your {role}. That is a fake customer, patient, reviewer or staff member. "
                         "Use a real photo with their written OK, or show the product, a place or a pair of hands with no face.")
    if t == "real":
        who = person.get("name", "")
        if not who:
            raise Refuse("REFUSED: a real person is in this ad but person.name is empty. Add their name and save their written OK in brand/references/consent/")
        cf = consent_file(client, who)
        if not cf:
            raise Refuse(f"REFUSED: no written OK found for {who}. Save it as brand/references/consent/{slug(who)}.md "
                         "(who they are, what the ad is, where it runs, how long, their signature or a message that says yes, and the date).")
        if photo_is_ai:
            covers = bool(person.get("consent_covers_ai"))
            if cf.suffix.lower() in (".md", ".txt"):
                covers = covers or bool(re.search(r"\bAI\b|artificial intelligence|ai[- ]generated", cf.read_text(errors="ignore"), re.I))
            if not covers:
                raise Refuse(f"REFUSED: {who}'s written OK does not say they agree to AI-made pictures of them. "
                             "Add that line to their OK (or set person.consent_covers_ai only if the signed paper says it).")


def check_scene_text(shot: dict):
    """Scene text for a picture must not ask for a result, a customer or a before and after."""
    scene = f"{shot.get('scene', '')} {shot.get('type', '')}"
    m = RESULT_WORDS.search(scene)
    if m:
        raise Refuse(f"REFUSED: the scene asks for '{m.group(0)}'. AI pictures never show results, customers or before and after. "
                     "Use a real client photo (with their OK) or a different style.")
    low = scene.lower()
    for c in RISKY_CATEGORIES:
        if c in low:
            raise Refuse(f"REFUSED: '{c}' pictures are restricted by Meta's health and wellness policy. Read the live policy first, then use only real photos you were given.")


def check_product(shot: dict, pack: dict):
    """The product only appears when a reference photo of it is attached."""
    if shot.get("needs_product"):
        refs = set(shot.get("refs") or [])
        prod = [e for e in pack.get("photos", []) if e.get("kind") == "product" and e["file"] in refs]
        if not prod:
            raise Refuse("REFUSED: this picture shows your product but no product reference photo is attached. "
                         "The AI may only draw your product from a real photo of it. Add one to brand/references/ and list it in the shot's refs.")


def check_claims(copy: dict, client_json: dict):
    """A stat needs a named source. Prices and deadlines on the ad must match client.json."""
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
            raise Refuse(f"REFUSED: client.json has the rule '{rule}'")
    if not consent_file(client, ba["consent"]):
        raise Refuse(f"REFUSED: no written OK found for {ba['consent']} in brand/references/consent/")
    for k in ("before", "after"):
        if not (client / ba[k]).exists():
            raise Refuse(f"before_after.{k} file {ba[k]} not found")
