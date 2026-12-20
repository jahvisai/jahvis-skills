"""Reference pack, shot prompts and url-to-photos for jah-static-ads.

Reference-first: the student drops photos of the product, place, team, service or logo in brand/references/. This module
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

IMG_EXT = {".jpg", ".jpeg", ".png", ".webp"}
KINDS = ("product", "place", "team", "service", "logo", "person", "other")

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
DEFAULT_COMPOSE = {"photo": "low", "offer": "low", "founder": "low", "split": "high", "native": "high", "editorial": "low", "typeled": "centre", "callout": "right"}
WHOLE = "Show the entire product, cap to base, with clear space around it. No edge of the frame cuts it off, and nothing hides it."


def compose_for(shot: dict, layout: str, ratio: str) -> str:
    c = shot.get("compose") or DEFAULT_COMPOSE.get(layout, "centre")
    if isinstance(c, dict):
        c = c.get(ratio.replace(":", "x")) or c.get(ratio) or DEFAULT_COMPOSE.get(layout, "centre")
    if c not in COMPOSE:
        raise ValueError(f"shot.compose '{c}' is not one of {sorted(COMPOSE)}")
    return COMPOSE[c][ratio]


REFUSE_LIST = ("any words or letters except the ones already printed on the real product", "extra logos", "watermarks",
               "distorted hands or extra fingers", "a changed product (shape, colour, label or logo different from the reference)")


# ------------------------------------------------------------------ reference pack
def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()[:16]


def scan(client: Path) -> list:
    d = client / "brand" / "references"
    return sorted(p for p in d.glob("*") if p.is_file() and p.suffix.lower() in IMG_EXT) if d.exists() else []


def pack_path(client: Path) -> Path:
    return client / "brand" / "references" / "pack.json"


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
            bad.append(f"{e['file']}: a person is in this photo: add person.name (their written OK goes in brand/references/consent/)")
    return bad


# ------------------------------------------------------------------ prompts
def build_prompt(client: Path, shot: dict, pack: dict, fixes: list | None = None, style_hint: str = "", ratio: str = "9:16", layout: str = "photo") -> tuple[str, list]:
    """Returns (prompt, [reference file paths]). The words on the ad are never part of the prompt: code draws them."""
    by_file = {e["file"]: e for e in pack.get("photos", [])}
    refs, lines = [], []
    for rel in shot.get("refs") or []:
        e = by_file.get(rel)
        if not e:
            raise ValueError(f"shot ref {rel} is not in brand/references/pack.json. Run: ads.py refs")
        p = client / rel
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
    if shot.get("type") == "hands":
        ptxt = "Show hands and forearms only. No face in the frame."
    parts = [f"{base} {scene}".strip(), " ".join(lines),
             (style_hint or "Real photograph, natural light, true colours, sharp focus on the subject, shallow depth of field."),
             f"{'Tall 9:16' if ratio == '9:16' else '4:5 portrait'} frame. The subject is large and sharp. "
             + compose_for(shot, layout, ratio) + ("" if shot.get("closeup") or not shot.get("needs_product", True) else " " + WHOLE)
             + (" Same scene, same product and same light as the tall version, only re-composed for this frame." if ratio == "4:5" else ""),
             ptxt, "Never include: " + "; ".join(REFUSE_LIST) + "."]
    if fixes:
        parts.append("The last attempt failed these checks, so fix them: " + "; ".join(fixes) + ".")
    return " ".join(x for x in parts if x), refs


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
    d = client / "brand" / "references"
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
