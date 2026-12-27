"""Reference pack, shot prompts and url-to-photos for jah-static-ads.

Reference-first: you drop your own material in the photos folder (brand/references/ in an old folder, 2-creative/_photos/ in a new one):
photos of the people to show, the product or place, screenshots of the real thing, results, member or customer wins, reviews. This module
  1. lists them in brand/references/pack.json (what each photo shows, and what must stay exact),
  2. builds the picture prompt for each shot from that pack,
  3. can pull the public photos and facts from a web address (written by us), after the student confirms they may use them.
"""
from __future__ import annotations

import hashlib
import html.parser
import ipaddress
import json
import re
import socket
import urllib.parse
import urllib.robotparser
from pathlib import Path

import wsfiles

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
KINDS = ("product", "place", "team", "service", "logo", "person", "screenshot", "result", "social_post", "community", "other")
REAL_ONLY_KINDS = ("screenshot", "result", "social_post", "community")   # shown as they are, never redrawn by AI

# what each kind of shot asks the picture model for (a starting sentence: the student's scene text is added)
SHOT_TYPES = {
    "hero": "A clean hero shot of the product, large and sharp, in a simple setting that fits the brand.",
    "in_use": "The product being used in a real moment, close and natural.",
    "on_location": "The product in the real kind of place where it is used.",
    "hands": "Hands only (no face) using or holding the product, like a casual phone photo.",
    "team_at_work": "A team member from the reference photo at work, same person, same clothes style.",
    "flat_lay": "A flat lay seen from directly above: the product with a few props that fit the story, on a simple surface.",
    "seasonal": "The product in a seasonal scene (the season and mood are in the scene text).",
    "scene": "A scene, place or mood with no product in it.",
}

# where the subject goes in the frame, so the code-drawn words never cover the product (text sits at the top for "low", at the bottom for "high")
COMPOSE = {
    # "right": text column on the left, product in the right third. For 4:5 the bottle sits in the middle 72% of the height, so a square crop keeps all of it.
    "right": {"9:16": "Compose the frame so the whole bottle, cap to base, stands in the right 45% of the width and fills 26% to 80% of the height. The left half and the top of the frame are calm, soft background with nothing in it.",
              "4:5": "Compose the frame so the whole bottle, cap to base, stands in the right third of the width and fills 14% to 86% of the height, so a square crop keeps all of it. The left two thirds are calm, soft background with nothing in it."},
    # "low": text on top, bottle low in the frame under clear sky.
    "low": {"9:16": "Compose the frame so the whole bottle, cap to base, fills 56% to 94% of the height, centred. The whole top half, from 0% to 52%, is clear sky or soft background with nothing in it.",
            "4:5": "Compose the frame so the whole bottle, cap to base, fills the right third of the width, from 14% to 86% of the height. The left two thirds are calm, soft background with nothing in it."},
    # "high": caption under the product.
    "high": {"9:16": "Compose the frame so the whole bottle, cap to base, fills 10% to 50% of the height, centred. The lower 45% is calm ground or background with nothing in it.",
             "4:5": "Compose the frame so the whole bottle, cap to base, fills 6% to 58% of the height, centred. The lower 36% is calm ground or background with nothing in it."},
    # "centre": the picture is cropped by a layout, so keep the product in the middle.
    "centre": {"9:16": "Compose the frame so the whole bottle, cap to base, sits in the exact centre and fills 26% to 78% of the height, no wider than 40% of the width.",
               "4:5": "Compose the frame so the whole bottle, cap to base, sits in the exact centre and fills 14% to 86% of the height, no wider than 34% of the width."},
}
COMPOSE["left"] = {k: (v.replace("right 45%", "left 45%").replace("right third", "left third").replace("The left half", "The right half")
                        .replace("The left two thirds", "The right two thirds")) for k, v in COMPOSE["right"].items()}
# A person is composed by where the head is and which part of the frame stays empty for the words. In 9:16 the words can only sit between
# 14% and 65% of the height (the app covers the rest), so the empty part is named inside that band.
EMPTY = "calm, empty background: no hand, arm or object reaches into it"
COMPOSE_PERSON = {
    "right": {"9:16": f"Compose the frame so the person stands in the right 45% of the width, with the top of the head near 18% of the height. The left half of the frame, from 12% to 66% of the height, is {EMPTY}.",
              "4:5": f"Compose the frame so the person stands in the right 42% of the width, with the top of the head near 12% of the height. The left 55% of the frame is {EMPTY}."},
    "left": {"9:16": f"Compose the frame so the person stands in the left 45% of the width, with the top of the head near 18% of the height. The right half of the frame, from 12% to 66% of the height, is {EMPTY}.",
             "4:5": f"Compose the frame so the person stands in the left 42% of the width, with the top of the head near 12% of the height. The right 55% of the frame is {EMPTY}."},
    "low": {"9:16": f"Compose the frame so the top of the person's head is below 44% of the height, centred. Nothing of the person (no raised hand, no hair) shows above 42% of the height. "
                    f"The band from 12% to 42% of the height, across the whole width, is {EMPTY}.",
            "4:5": f"Compose the frame so the top of the person's head is below 46% of the height, centred. The top 44% of the frame, across the whole width, is {EMPTY}."},
    "high": {"9:16": f"Compose the frame so the whole person (head, shoulders, arms, hands and clothing) sits between 6% and 40% of the height, centred. "
                     f"Nothing of the person shows below 40% of the height. The band from 42% to 66% of the height, across the whole width, is {EMPTY}. "
                     "The app covers everything below 66%, so an empty lower half is not enough: the person has to end by 40%.",
             "4:5": f"Compose the frame so the person's head and shoulders fill 4% to 52% of the height, centred, and the body falls into shadow below. The lower 44% of the frame, across the whole width, is {EMPTY}."},
    "centre": {"9:16": "Compose the frame so the person is centred, no wider than 45% of the width, with the top of the head near 20% of the height.",
               "4:5": "Compose the frame so the person is centred, no wider than 40% of the width, with the top of the head near 12% of the height."},
}
DEFAULT_COMPOSE = {"photo": "low", "offer": "low", "founder": "low", "split": "high", "native": "high", "editorial": "low", "typeled": "centre", "callout": "right"}
WHOLE = "Show the entire product, cap to base, with clear space around it. No edge of the frame cuts it off, and nothing hides it."


def compose_for(shot: dict, layout: str, ratio: str) -> str:
    c = shot.get("compose") or DEFAULT_COMPOSE.get(layout, "centre")
    if isinstance(c, dict):
        c = c.get(ratio.replace(":", "x")) or c.get(ratio) or DEFAULT_COMPOSE.get(layout, "centre")
    if c not in COMPOSE:
        raise ValueError(f"shot.compose '{c}' is not one of {sorted(COMPOSE)}")
    person = shot.get("person") or {}
    if isinstance(person, dict) and str(person.get("type") or "none") not in ("none", "") and not shot.get("needs_product"):
        return COMPOSE_PERSON[c][ratio]         # a person, not a product: say where the head is and which part stays empty for the words
    return COMPOSE[c][ratio]


REFUSE_LIST = ("any words or letters except the ones listed in quotes above", "any logo or brand mark (the real logo is placed later in code)",
               "invented brand marks", "extra logos", "watermarks", "distorted hands, warped hands or extra fingers",
               "a changed face (keep the person's likeness from their reference photos)",
               "a changed product (shape, colour, label or logo different from the reference)")
THIRDS = {"low": "Layout in thirds: the top third is calm, empty background (the words go there later); the middle and bottom thirds hold the subject.",
          "high": "Layout in thirds: the top and middle thirds hold the subject; the bottom third is calm, empty background (the words go there later).",
          "right": "Layout in thirds: the left and middle thirds are calm, empty background (the words go there later); the right third holds the subject.",
          "centre": "Layout in thirds: the middle third holds the subject; the outer thirds are calm background."}


# ------------------------------------------------------------------ reference pack
def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def photos_dir(client: Path) -> Path:
    return wsfiles.at(client, "brand/references")


def scan(client: Path) -> list:
    d = photos_dir(client)
    return sorted(p for p in d.glob("*") if p.is_file() and p.suffix.lower() in IMG_EXT) if d.exists() else []


def pack_path(client: Path) -> Path:
    return wsfiles.at(client, "brand/references/pack.json")


def load_pack(client: Path) -> dict:
    p = pack_path(client)
    if p.exists():
        try:
            return json.loads(p.read_text())
        except json.JSONDecodeError as e:
            raise ValueError(f"brand/references/pack.json is not valid JSON ({e})")
    return {"photos": []}


def update_pack(client: Path) -> dict:
    """Add new photos to pack.json (empty fields to fill), keep what is filled, drop photos that are gone."""
    old = {e["file"]: e for e in load_pack(client).get("photos", [])}
    out = []
    for p in scan(client):
        rel = f"brand/references/{p.name}"
        e = old.get(rel) or {"file": rel, "kind": "", "shows": "", "must_stay_exact": [], "person": {"present": False, "name": ""}}
        e["sha"] = sha(p)
        out.append(e)
    pack = {"photos": out}
    if out:
        pack_path(client).parent.mkdir(parents=True, exist_ok=True)
        pack_path(client).write_text(json.dumps(pack, indent=2) + "\n")
    return pack


def pack_problems(pack: dict) -> list:
    bad = []
    for e in pack.get("photos", []):
        if e.get("kind") not in KINDS:
            bad.append(f"{e['file']}: set kind to one of {', '.join(KINDS)}")
        if not str(e.get("shows", "")).strip():
            bad.append(f"{e['file']}: write what the photo shows (open it and look)")
        if e.get("kind") in ("product", "logo") and not e.get("must_stay_exact"):
            bad.append(f"{e['file']}: list what must stay exact (shape, label text, logo, colour)")
        if (e.get("person") or {}).get("present") and not (e["person"].get("name")):
            bad.append(f"{e['file']}: a person is in this photo: add person.name (and list them in advertiser.json people so they may be shown)")
    return bad


# ------------------------------------------------------------------ prompts
def compose_name(shot: dict, layout: str, ratio: str) -> str:
    c = shot.get("compose") or DEFAULT_COMPOSE.get(layout, "centre")
    if isinstance(c, dict):
        c = c.get(ratio.replace(":", "x")) or c.get(ratio) or DEFAULT_COMPOSE.get(layout, "centre")
    return c


def check_own_material(client: Path, path: Path):
    """Reference pictures are the advertiser's own material only. A competitor's ad (anything in the research folder) is never sent."""
    if wsfiles.is_research(client, path):
        raise ValueError(f"{path.name} sits in the research folder. A competitor's picture is never sent to an image model: "
                         "write the winner's structure in words (static_design.spec) and use your own photos as references.")


def build_prompt(client: Path, shot: dict, pack: dict, fixes: list | None = None, style_hint: str = "", ratio: str = "9:16", layout: str = "photo",
                 drop_words: bool = False) -> tuple[str, list]:
    """Returns (prompt, [reference file paths]). The words of the ad are never drawn by the model: code draws them.

    The prompt recipe, every time: the shape named first and last, a constraints block (render only what is described), every word
    that may appear in the picture in quotes, the layout given in thirds, one corner kept empty for the real logo, and symbols named
    as symbols, never as words."""
    by_file = {e["file"]: e for e in pack.get("photos", [])}
    refs, lines = [], []
    for rel in shot.get("refs") or []:
        e = by_file.get(rel)
        p = wsfiles.at(client, rel)
        check_own_material(client, p)
        if not e:
            raise ValueError(f"shot ref {rel} is not in the photos folder's pack.json. Run: ads.py refs")
        if not p.exists():
            raise ValueError(f"shot ref {rel} not found")
        refs.append(p)
        n = len(refs)
        keep = "; ".join(e.get("must_stay_exact") or []) or "the whole look"
        if e.get("kind") in ("person", "team") and (e.get("person") or {}).get("present"):
            lines.append(f"Image {n} shows {e.get('shows')}. Keep this person's face, hair and build exactly the same. Also keep: {keep}.")
        else:
            lines.append(f"Image {n} is the real reference: {e.get('shows')}. Keep exactly the same: {keep}.")
    base = SHOT_TYPES.get(shot.get("type", "scene"), SHOT_TYPES["scene"])
    scene = str(shot.get("scene") or "").strip()
    person = shot.get("person") or {"type": "none"}
    ptxt = {"none": "No people in the picture.",
            "ai": "If a person appears, they are a made-up adult, not a real or famous person.",
            "real": "The person is the real person in the reference photo, same face."}[person.get("type", "none")]
    if person.get("type") == "real" and person.get("stand_in"):
        ptxt = f"The person is a described stand-in for the layout only: {person['stand_in']}. Not a real or famous person."
    if shot.get("type") == "hands":
        ptxt = "Show hands and forearms only. No face in the frame."
    words = [] if drop_words else [str(w) for w in shot.get("words") or [] if str(w).strip()]
    wtxt = ("Words that may appear in the picture, exactly as written: " + ", ".join(f'"{w}"' for w in words) + ". No other words."
            if words else 'Words in the picture: none (""). The ad\'s words are set later in code.')
    symbols = [str(x) for x in shot.get("symbols") or [] if str(x).strip()]
    stxt = " ".join(f"A symbol: {x}, drawn as a shape, never as a word." for x in symbols)
    corner = shot.get("logo_corner") or "top-left"
    shape = f"{'Tall 9:16' if ratio == '9:16' else '4:5 portrait' if ratio == '4:5' else ratio} frame"
    comp = compose_name(shot, layout, ratio)
    parts = [f"Shape: {ratio}.",
             "Constraints: render only what is described here and nothing else.",
             f"{base} {scene}".strip(), " ".join(lines),
             (style_hint or "Real photograph, natural light, true colours, sharp focus on the subject, shallow depth of field."),
             f"{shape}. The subject is large and sharp. " + THIRDS.get(comp, "") + " "
             + compose_for(shot, layout, ratio) + ("" if shot.get("closeup") or not shot.get("needs_product", True) else " " + WHOLE)
             + (" Same scene, same product and same light as the tall version, only re-composed for this frame." if ratio == "4:5" else ""),
             f"Keep the {corner} corner empty: the real logo is placed there in code.",
             wtxt, stxt, ptxt, "Never include: " + "; ".join(REFUSE_LIST) + "."]
    if fixes:
        parts.append("The last attempt failed these checks, so fix them: " + "; ".join(fixes) + ".")
    parts.append(f"Shape again: {ratio}.")
    return " ".join(x for x in parts if x), refs


def person_pass_prompt(ratio: str, name: str) -> str:
    """Step two of a real person: the approved design first, the person's real photo second, match the photo exactly."""
    return (f"Shape: {ratio}. Constraints: change only the person. Image 1 is the approved design: keep its pose, framing, light, clothes, "
            f"background and every empty area exactly. Image 2 is a real photo of {name}: make the person in image 1 match image 2 exactly "
            "(face, hair, skin, build). No words, no logo, no extra fingers or warped hands. "
            f"Shape again: {ratio}.")


def edit_prompt(ratio: str, keep: list, change: str) -> str:
    """A hook test edit: one reference (version 1), an explicit keep-list, one change."""
    return (f"Shape: {ratio}. Constraints: this is an edit of image 1, not a new picture. Keep exactly: " + "; ".join(keep) + ". "
            f"Change only: {change}. No words, no logo. Shape again: {ratio}.")


# ------------------------------------------------------------------ url to ad: public photos and facts from an address
class _Page(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta, self.imgs, self.ld, self._ld, self.title, self._t = {}, [], [], False, "", False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "meta":
            k = a.get("property") or a.get("name")
            if k and a.get("content"):
                self.meta.setdefault(k.lower(), a["content"])
        elif tag == "img":
            src = a.get("src") or a.get("data-src")
            if src:
                self.imgs.append({"src": src, "alt": a.get("alt", "")})
        elif tag == "title":
            self._t = True
        elif tag == "script" and a.get("type") == "application/ld+json":
            self._ld = True
            self.ld.append("")
        elif tag == "link" and a.get("rel") == "image_src" and a.get("href"):
            self.meta.setdefault("image_src", a["href"])

    def handle_endtag(self, tag):
        if tag == "title":
            self._t = False
        if tag == "script":
            self._ld = False

    def handle_data(self, d):
        if self._t:
            self.title += d
        if self._ld and self.ld:
            self.ld[-1] += d


def public_host(url: str, resolver=socket.getaddrinfo) -> bool:
    """Only https or http, and only a host that is on the public internet (never localhost or a home network address)."""
    u = urllib.parse.urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    try:
        infos = resolver(u.hostname, None)
    except OSError:
        return False
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved or ip.is_multicast:
            return False
    return True


def magic_ext(data: bytes):
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return None


def facts_from_page(page: _Page, base: str) -> dict:
    facts = {"title": (page.meta.get("og:title") or page.title or "").strip(),
             "description": (page.meta.get("og:description") or page.meta.get("description") or "").strip(),
             "site_name": page.meta.get("og:site_name", ""), "price": "", "currency": "", "product_name": "", "ld_images": []}
    for raw in page.ld:
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            continue
        for node in (data if isinstance(data, list) else data.get("@graph", [data]) if isinstance(data, dict) else []):
            if not isinstance(node, dict) or "Product" not in str(node.get("@type", "")):
                continue
            facts["product_name"] = facts["product_name"] or str(node.get("name", ""))
            img = node.get("image")
            for i in (img if isinstance(img, list) else [img] if img else []):
                if isinstance(i, str):
                    facts["ld_images"].append(urllib.parse.urljoin(base, i))
            off = node.get("offers")
            off = off[0] if isinstance(off, list) and off else off
            if isinstance(off, dict) and off.get("price") and not facts["price"]:
                facts["price"], facts["currency"] = str(off["price"]), str(off.get("priceCurrency", ""))
    return facts


def from_url(client: Path, url: str, io, confirm_rights: str = "", max_images: int = 8, resolver=socket.getaddrinfo) -> dict:
    """Read ONE public page: title, description, price and photos. Photos are saved only when the person confirms they may use them.
    No login pages, no cookies, no scrolling through a whole site. Respects robots.txt."""
    if not public_host(url, resolver):
        raise ValueError("that address is not a public web page (use an http or https address on the open internet)")
    u = urllib.parse.urlparse(url)
    rp = urllib.robotparser.RobotFileParser()
    try:
        rp.parse(io.get(f"{u.scheme}://{u.netloc}/robots.txt", {"User-Agent": "jah-static-ads"}).decode("utf-8", "ignore").splitlines())
        if not rp.can_fetch("jah-static-ads", url):
            raise ValueError("the site's robots.txt asks robots not to read this page. Download the photos yourself instead")
    except ValueError:
        raise
    except Exception:
        pass  # no robots.txt is fine
    raw = io.get(url, {"User-Agent": "jah-static-ads"}).decode("utf-8", "ignore")
    if re.search(r"<input[^>]+type=[\"']?password", raw, re.I):
        raise ValueError("this looks like a login page. The skill never reads pages behind a login")
    page = _Page()
    page.feed(raw)
    facts = facts_from_page(page, url)
    cands = []
    for s in [page.meta.get("og:image"), page.meta.get("image_src")] + facts["ld_images"] + [i["src"] for i in page.imgs]:
        if not s or s.startswith("data:"):
            continue
        full = urllib.parse.urljoin(url, s)
        if re.search(r"\.(svg|gif|ico)(\?|$)|sprite|pixel|tracking|spacer|badge|payment|flag", full, re.I):
            continue
        if full not in cands:
            cands.append(full)
    cands = cands[:max_images]
    src = {"url": url, "facts": facts, "images": [], "rights_confirmed_by": confirm_rights or "", "note": "Facts come from the page. A claim on an ad must match one of these or your own files."}
    if not cands:
        raise ValueError("no photos found on that page")
    if not confirm_rights:
        src["images"] = [{"url": c, "file": ""} for c in cands]
        return {"saved": 0, "found": len(cands), "source": src}
    d = photos_dir(client)
    d.mkdir(parents=True, exist_ok=True)
    n = 0
    for c in cands:
        if not public_host(c, resolver):
            continue
        try:
            data = io.get(c, {"User-Agent": "jah-static-ads"})
        except Exception:
            continue
        ext = magic_ext(data)
        if not ext or len(data) < 8000 or len(data) > 12_000_000:
            continue
        n += 1
        f = d / f"url-{n:02d}{ext}"
        f.write_bytes(data)
        src["images"].append({"url": c, "file": f"brand/references/{f.name}", "sha": hashlib.sha256(data).hexdigest()[:16]})
    if not n:
        raise ValueError("found photo links but none could be saved (too small, not a picture, or blocked)")
    (d / "source.json").write_text(json.dumps(src, indent=2) + "\n")
    update_pack(client)
    return {"saved": n, "found": len(cands), "source": src}
