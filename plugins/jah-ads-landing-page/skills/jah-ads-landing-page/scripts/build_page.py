#!/usr/bin/env python3
"""jah-ads-landing-page: build one landing page, its thank-you pages and the lead function from a template.

  python3 scripts/build_page.py build  --client <folder> --idea <idea id> [--template quote --style a] [--page landing/page.json]
  python3 scripts/build_page.py sample --template quote --style a --out <folder>       (the library samples: made-up business)
  python3 scripts/build_page.py init   --client <folder> --template quote --style a    (copy a sample page.json to edit)
  python3 scripts/build_page.py check  --out <folder>

Reads client.json, brief.json and landing/page.json. Standard library only. Prints STOP: and exits 1 when something is wrong.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import struct
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import components as C  # noqa: E402
from components import attr, e  # noqa: E402

SKILL = HERE.parent
TEMPLATE = SKILL / "template"           # the plumbing: api/, lib/, vercel.json, package.json, .env.example
TEMPLATES = SKILL / "templates"         # one folder per page design
SHARED = SKILL / "shared"
LIB = SKILL / "library"
STOPWORDS = set("the and for you your our with that this are from have has not but all can get out any new now one per".split())
MATCH_MIN = 0.7
NAME_RE = re.compile(r"^[a-z][a-z0-9_]{0,30}$")


class Fail(Exception):
    pass


def read_json(p: Path, what: str, required=True):
    if not p.exists():
        if required:
            raise Fail(f"{what} not found: {p}")
        return None
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as ex:
        raise Fail(f"{p.name} is not valid JSON ({ex})")


# ---------------------------------------------------------------- small helpers

def words(text) -> set:
    return {w for w in re.findall(r"[a-z0-9$%]+", str(text).lower().replace("*", "")) if len(w) >= 3 and w not in STOPWORDS}


def message_match(promise: str, headline: str) -> float:
    p = words(promise)
    return 1.0 if not p else len(p & words(headline)) / len(p)


def env_value(path: Path, key: str) -> str:
    if not path.exists():
        return ""
    for ln in path.read_text(errors="ignore").splitlines():
        ln = ln.strip().removeprefix("export ")
        if ln.startswith(key + "="):
            return ln.split("=", 1)[1].strip().strip('"').strip("'")
    return ""


def lum(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def contrast(a: str, b: str) -> float:
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)


def image_size(path: Path):
    b = path.read_bytes()
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return struct.unpack(">II", b[16:24])
    if b[:2] == b"\xff\xd8":
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            m = b[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None


PIXEL = ("<script>!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?n.callMethod.apply(n,arguments):n.queue.push(arguments)};"
         "if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version='2.0';n.queue=[];t=b.createElement(e);t.async=!0;t.src=v;"
         "s=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}(window,document,'script','https://connect.facebook.net/en_US/fbevents.js');"
         "fbq('init','%s');fbq('track','PageView');</script>")


# ---------------------------------------------------------------- images

class Images:
    """Finds photos (library or the client's own), copies the ones used and makes <img> tags with sizes."""

    def __init__(self, out: Path, client: Path | None, base: str, sample: bool, notes: list):
        self.out, self.client, self.base, self.sample, self.notes = out, client, base, sample, notes
        self.used_library = set()
        self.first = None
        self.dest = out if sample else out / "assets"

    def _lib(self, name):
        sizes = {}
        for w in (800, 1400):
            f = LIB / "photos" / f"{name}-{w}.jpg"
            if f.exists():
                sizes[w] = f
        if not sizes:
            raise Fail(f"library photo '{name}' not found in library/photos/")
        return sizes

    def tag(self, im: dict, sizes="100vw", eager=False, cls=""):
        alt = attr(im.get("alt", ""))
        focus = im.get("focus")
        style = f' style="object-position:{attr(focus)}"' if focus else ""
        loading = 'fetchpriority="high" decoding="async"' if eager else 'loading="lazy" decoding="async"'
        if im.get("name"):
            self.used_library.add(im["name"])
            files = self._lib(im["name"])
            big = files[max(files)]
            w, h = image_size(big) or (1400, 933)
            if self.sample:
                url = lambda f: f"{self.base}photos/{f.name}"
            else:
                (self.dest).mkdir(parents=True, exist_ok=True)
                for f in files.values():
                    shutil.copy2(f, self.dest / f.name)
                url = lambda f: f"/assets/{f.name}"
            srcset = ", ".join(f"{url(f)} {image_size(f)[0]}w" for f in files.values())
            src = url(big)
            if eager and self.first is None:
                self.first = (srcset, sizes)
            return f'<img src="{src}" srcset="{srcset}" sizes="{sizes}" width="{w}" height="{h}" alt="{alt}"{style} {loading}>'
        if im.get("file"):
            if not self.client:
                raise Fail("image.file needs a client folder")
            src = self.client / im["file"]
            if not src.exists():
                raise Fail(f"image file '{im['file']}' is not in the client folder")
            if src.suffix.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                raise Fail(f"photos must be JPG, PNG or WebP, not {src.suffix}")
            kb = src.stat().st_size / 1024
            if kb > 300:
                self.notes.append(f"{im['file']} is {kb:.0f} KB: compress it under 300 KB so the page opens fast on a phone")
            self.dest.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, self.dest / src.name)
            dims = image_size(src)
            size = f' width="{dims[0]}" height="{dims[1]}"' if dims else ""
            if eager and self.first is None:
                self.first = (f"/assets/{src.name}", sizes)
            return f'<img src="/assets/{src.name}"{size} alt="{alt}"{style} {loading}>'
        raise Fail("an image needs 'name' (library photo) or 'file' (a photo in the client folder)")


# ---------------------------------------------------------------- the form

def render_form(flow: dict, privacy_url: str, sample: bool, tel: str = "") -> tuple:
    """Returns (html, question_ids). One fieldset per step; the shared script shows them one at a time."""
    steps = flow.get("steps", [])
    contact = flow.get("contact", {})
    ids = []
    parts = []
    req_msg = lambda s: f' data-req data-msg="{attr(s.get("error", "Please fill this in."))}"'
    for s in steps:
        if not NAME_RE.match(s.get("id", "")):
            raise Fail(f"form step id '{s.get('id')}' must be lowercase letters, digits and underscores")
        if s["id"] in ids or s["id"] in ("name", "email", "phone", "consent"):
            raise Fail(f"form step id '{s['id']}' is used twice or reserved")
        ids.append(s["id"])
        show = f" data-show='{attr(json.dumps(s['show_if']))}'" if s.get("show_if") else ""
        t = s.get("type", "choice")
        auto = " data-auto" if t == "choice" and not s.get("multi") else ""
        hint = f'<p class="hint">{e(s["hint"])}</p>' if s.get("hint") else ""
        if t == "choice":
            kind = "checkbox" if s.get("multi") else "radio"
            opts = "".join(
                f'<label class="opt"><input type="{kind}" name="{s["id"]}" value="{attr(o["v"])}"><span class="opt-b"><b>{e(o["l"])}</b>'
                f'{"<small>" + e(o["sub"]) + "</small>" if o.get("sub") else ""}</span></label>' for o in s["options"])
            body = f'<div class="opts"{req_msg(s)}>{opts}</div>'
        elif t == "select":
            opts = '<option value="">Choose one</option>' + "".join(f'<option value="{attr(o["v"])}">{e(o["l"])}</option>' for o in s["options"])
            body = f'<label class="fld"><span class="vh">{e(s["q"])}</span><select name="{s["id"]}"{req_msg(s)}>{opts}</select></label>'
        else:  # text
            mode = f' inputmode="{attr(s["inputmode"])}"' if s.get("inputmode") else ""
            auto_c = f' autocomplete="{attr(s["autocomplete"])}"' if s.get("autocomplete") else ""
            body = (f'<label class="fld"><span class="vh">{e(s["q"])}</span><input type="text" name="{s["id"]}" placeholder="{attr(s.get("placeholder", ""))}"'
                    f'{mode}{auto_c}{req_msg(s)}></label>')
        nav = (f'<div class="row"><button type="button" class="back" data-back>Back</button>'
               f'<button type="button" class="btn" data-next>{e(s.get("next", "Next"))}</button></div>')
        parts.append(f'<fieldset data-step data-id="{s["id"]}"{show}{auto}><legend>{e(s["q"])}</legend>{hint}{body}<p class="err" role="alert" hidden></p>{nav}</fieldset>')
    # contact step (always last)
    fields = contact.get("fields", {"name": "required", "email": "required", "phone": "optional"})
    fld = ""
    spec = {"name": ("Your name", "text", "name", ""), "email": ("Email", "email", "email", "email"), "phone": ("Phone", "tel", "tel", "tel")}
    for k, (label, typ, ac, mode) in spec.items():
        mode_attr = f' inputmode="{mode}"' if mode else ""
        if k not in fields:
            if k == "name":
                raise Fail("contact.fields must include name")
            fld += f'<input type="hidden" name="{k}" value="">'
            continue
        reqd = fields[k] == "required"
        tag = f' data-req data-msg="Please add your {k}."' if reqd else ""
        opt = "" if reqd else ' <span class="opt-tag">(optional)</span>'
        fld += f'<label class="fld">{label}{opt}<input type="{typ}" name="{k}" autocomplete="{ac}"{mode_attr}{tag}></label>'
    consent = contact.get("consent") or "I agree to be contacted about my request. Message and data rates may apply."
    contact_html = (f'<fieldset data-step data-id="contact"><legend>{e(contact.get("title", "Where should we send it?"))}</legend>{fld}'
                    f'<div class="hp" aria-hidden="true"><label>Website<input name="company_website" tabindex="-1" autocomplete="off"></label></div>'
                    f'<label class="consent"><input type="checkbox" name="consent" required><span>{e(consent)} <a href="{attr(privacy_url)}">Privacy policy</a></span></label>'
                    f'<p class="err" role="alert" hidden></p>'
                    f'<div class="row">{"<button type=button class=back data-back>Back</button>" if steps else ""}<button type="submit" class="btn">{e(contact.get("submit", "Send"))}</button></div>'
                    f'<p class="sample-done" role="status" hidden></p>'
                    f'{"<p class=fine>" + e(contact["note"]) + "</p>" if contact.get("note") else ""}</fieldset>')
    parts.append(contact_html)
    meta = ('<div class="flow-meta"><span class="flow-bar" aria-hidden="true"><i></i></span><span class="flow-count" aria-live="polite"></span></div>' if steps else "")
    layout = attr(flow.get("layout", "cards"))
    sm = " data-sample" if sample else ""
    form = (f'<form class="flow" id="start" data-layout="{layout}"{sm} novalidate data-error="{attr(flow.get("error", "Something went wrong. Please try again."))}">'
            f'{meta}{"".join(parts)}</form>')
    return form, ids


def build_routing(page: dict, ids: list) -> dict:
    r = page.get("routing") or {}
    return {"questions": ids, "require_phone": (page.get("flow", {}).get("contact", {}).get("fields", {}).get("phone") == "required"),
            "default": r.get("default", {"redirect": "/thank-you"}), "rules": r.get("rules", [])}


# ---------------------------------------------------------------- page assembly

def font_faces(tpl: dict, base: str, inline: bool = False) -> str:
    """inline=True embeds the fonts in the page (library samples: a page opened by double-click cannot load font files in Chrome)."""
    import base64
    out = ""
    for f in tpl["fonts"]:
        style = f.get("style", "normal")
        url = (f'data:font/woff2;base64,{base64.b64encode((LIB / "fonts" / f["file"]).read_bytes()).decode()}' if inline else f'{base}fonts/{f["file"]}')
        out += (f'@font-face{{font-family:"{f["family"]}";src:url({url}) format("woff2");font-weight:{f["weight"]};'
                f'font-style:{style};font-display:swap}}')
    return out


def tokens_css(tokens: dict, tpl: dict) -> str:
    v = "".join(f'--{k.replace("_", "-")}:{val};' for k, val in tokens.items())
    return f':root{{{v}--f-head:{tpl["font_head"]};--f-body:{tpl["font_body"]};--f-mono:{tpl.get("font_mono", "ui-monospace,monospace")}}}'


def page_html(page: dict, tpl: dict, tokens: dict, ctx_images: Images, base: str, sample: bool, pixel_id: str, notes: list, ids_out: list, checkout="") -> str:
    brand = page["brand"]
    flow = page.get("flow")
    form_html, ids = ("", [])
    if flow is not None:
        form_html, ids = render_form(flow, brand["privacy_url"], sample)
    ids_out.extend(ids)
    ctx = C.Ctx(brand, form_html, lambda im, sizes="100vw", eager=False: ctx_images.tag(im, sizes, eager), sample, checkout)
    body = ""
    for s in page["sections"]:
        name = s.get("c")
        fn = C.REG.get(name)
        if not fn:
            raise Fail(f"unknown section '{name}'. Known: {', '.join(sorted(C.REG))}")
        body += fn(s, ctx)
    skin = (TEMPLATES / tpl["id"] / "style.css").read_text()
    css = tokens_css(tokens, tpl) + font_faces(tpl, base, sample) + (SHARED / "base.css").read_text() + (SHARED / "sections.css").read_text() + skin
    js = (SHARED / "lead-form.js").read_text()
    style = page["style"]
    pre = ""
    if ctx_images.first:
        srcset, sizes = ctx_images.first
        pre = (f'<link rel="preload" as="image" imagesrcset="{attr(srcset)}" imagesizes="{attr(sizes)}" fetchpriority="high">'
               if "," in srcset or " " in srcset else f'<link rel="preload" as="image" href="{attr(srcset)}" fetchpriority="high">')
    main_font = tpl["fonts"][0]["file"]
    if not sample:
        pre += f'<link rel="preload" href="{base}fonts/{main_font}" as="font" type="font/woff2" crossorigin>'
    bar = '<div class="sample-bar"><b>SAMPLE PAGE</b>: a made-up business. Names, numbers, reviews and photos are examples, not real.</div>' if sample else ""
    top_call = f'<a class="call" href="{ctx.tel()}">{e(brand.get("phone", ""))}</a>' if brand.get("phone") else ""
    foot_bits = " &middot; ".join(x for x in [e(brand.get("address", "")), f'<a href="{ctx.tel()}">{e(brand.get("phone", ""))}</a>' if brand.get("phone") else ""] if x)
    routing_json = ""
    if sample:
        routing_json = f'<script type="application/json" id="routing">{json.dumps(build_routing(page, ids), separators=(",", ":"))}</script>'
    sticky = C.sticky(brand, page.get("sticky", {}).get("mode", ""), page.get("sticky", {}).get("label", ""), ctx)
    px = (PIXEL % pixel_id) if pixel_id else ""
    meta = page.get("meta", {})
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>{e(meta.get("title", brand["name"]))}</title><meta name="description" content="{attr(meta.get("description", ""))}">'
            f'<meta name="robots" content="noindex"><meta name="theme-color" content="{attr(tokens.get("bg", "#ffffff"))}">'
            f'<script>document.documentElement.className+=" js"</script>{pre}<style>{css}</style>{px}</head>'
            f'<body class="t-{tpl["id"]}" data-style="{attr(style)}"><a class="skip" href="#main">Skip to content</a>{bar}'
            f'<header class="top"><div class="w"><a class="brand" href="/">{e(brand["name"])}</a>{top_call}</div></header>'
            f'<main id="main">{body}</main>'
            f'<footer class="foot"><div class="w"><span>{e(brand["name"])}{" &middot; " + foot_bits if foot_bits else ""}</span><a href="{attr(brand["privacy_url"])}">Privacy policy</a></div></footer>'
            f'{sticky}{routing_json}<script>{js}</script></body></html>')


def thank_html(key: str, ty: dict, page: dict, tpl: dict, tokens: dict, base: str, pixel_id: str, sample: bool) -> str:
    brand = page["brand"]
    steps = "".join(f"<li>{e(s)}</li>" for s in ty.get("steps", []))
    call = (f'<a class="btn" href="tel:{re.sub(r"[^0-9+]", "", brand["phone"])}">{e(ty.get("call_label", "Call " + brand["phone"]))}</a>' if ty.get("call") and brand.get("phone") else "")
    css = tokens_css(tokens, tpl) + font_faces(tpl, base) + (SHARED / "base.css").read_text() + (
        ".ty{padding:clamp(40px,9vw,96px) 0 80px}.ty h1{font-family:var(--f-head);font-size:clamp(34px,7vw,56px);line-height:1.05;max-width:16em}"
        ".ty p.lead{font-size:1.2rem;margin:16px 0 0;max-width:34em}.ty ol{margin:26px 0 30px;display:grid;gap:12px;counter-reset:s;max-width:34em}"
        ".ty li{counter-increment:s;padding-left:46px;position:relative;font-weight:600}.ty li:before{content:counter(s);position:absolute;left:0;top:-2px;width:32px;height:32px;"
        "border-radius:50%;background:var(--accent);color:var(--accent-ink);display:grid;place-items:center;font-weight:800;font-size:15px}")
    px = (PIXEL % pixel_id) if pixel_id else ""
    bar = '<div class="sample-bar"><b>SAMPLE PAGE</b>: a made-up business.</div>' if sample else ""
    return (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">'
            f'<title>Thank you | {e(brand["name"])}</title><meta name="robots" content="noindex"><style>{css}</style>{px}</head>'
            f'<body class="t-{tpl["id"]}" data-style="{attr(page["style"])}">{bar}<header class="top"><div class="w"><a class="brand" href="/">{e(brand["name"])}</a></div></header>'
            f'<main><div class="w ty"><h1>{e(ty["headline"])}</h1><p class="lead">{e(ty.get("text", ""))}</p>'
            f'{"<ol>" + steps + "</ol>" if steps else ""}{call}</div></main>'
            f'<footer class="foot"><div class="w"><span>{e(brand["name"])}</span><a href="{attr(brand["privacy_url"])}">Privacy policy</a></div></footer></body></html>')


# ---------------------------------------------------------------- checks

RISKY_REGULATED = re.compile(
    r"\b(guarantee[sd]? (?:results?|outcomes?|to win|success)|cures?|cured|pain[- ]?free|painless|lose \d+ ?(?:lb|lbs|pounds|kg)|results? (?:in|within) \d+|"
    r"risk[- ]free|no[- ]?fail|permanent(?:ly)? (?:results?|fix)|we (?:will )?win|best (?:dentist|lawyer|attorney|accountant)|100% (?:safe|effective|success))\b", re.I)
FAKE_URGENCY = re.compile(r"\b(only \d+ (?:spots?|seats?|left|remaining)|countdown|offer ends (?:tonight|today|in \d+)|last chance|hurry)\b", re.I)


def check_page(page: dict, tpl: dict, tokens: dict, sample: bool) -> list:
    """Returns a list of STOP reasons (empty list means pass)."""
    bad = []
    brand = page.get("brand", {})
    text = json.dumps(page)
    if not brand.get("privacy_url"):
        bad.append("no privacy link: set brand.privacy_url (Meta ads need a working privacy policy)")
    if "{{" in text:
        bad.append("a {{placeholder}} is left in page.json")
    for a, b in tpl.get("contrast", [["ink", "bg"], ["muted", "bg"], ["accent_ink", "accent"]]):
        if a in tokens and b in tokens and contrast(tokens[a], tokens[b]) < 4.5:
            bad.append(f"colors {a} on {b} have contrast {contrast(tokens[a], tokens[b]):.1f}:1 (need 4.5:1)")
    sections = page.get("sections", [])
    if not sections or not sections[0].get("c", "").startswith("hero."):
        bad.append("the first section must be a hero (hero.<name>)")
    if tpl.get("regulated"):
        if not any(s.get("c") == "disclaimer" for s in sections):
            bad.append(f"template '{tpl['id']}' is for a regulated business (health, legal or money): add a 'disclaimer' section with the real required wording")
        m = RISKY_REGULATED.search(text)
        if m:
            bad.append(f"regulated page promises an outcome: \"{m.group(0)}\". Remove it (no outcome promises)")
    if FAKE_URGENCY.search(text) and not page.get("real_scarcity"):
        bad.append("fake urgency wording (countdown, 'only N left'): remove it, or set real_scarcity to the real reason")
    if not sample:
        if page.get("sample"):
            bad.append("page.json still says sample:true")
        for pat, why in ((r"example\.com", "example.com address"), (r"\b555\D{0,3}01\d", "fictional 555-01xx phone number"), (r"\(sample\)|sample review|made-up", "sample wording")):
            if re.search(pat, text, re.I):
                bad.append(f"sample content left in the page: {why}")
        for s in sections:
            if s.get("c") == "proof.band":
                if not s.get("source") and s.get("rating"):
                    bad.append("proof.band shows a rating but has no 'source' (where does the rating come from?)")
                for q in s.get("quotes", []):
                    if not q.get("source"):
                        bad.append("a review quote has no 'source' (a link or the place it was left). No proof without a source")
                        break
    # form + routing integrity
    flow = page.get("flow")
    if flow is None and not page.get("checkout_url"):
        bad.append("the page has no form and no checkout_url: nothing to convert")
    ids = {s["id"]: s for s in (flow or {}).get("steps", []) if "id" in s}
    routing = page.get("routing") or {}
    thank = page.get("thank_you", {})
    if "default" not in thank:
        bad.append("thank_you.default is missing")
    routes = [("default", routing.get("default", {"redirect": "/thank-you"}))] + [(r.get("name", "rule"), r.get("route", {})) for r in routing.get("rules", [])]
    for name, r in routes:
        to = r.get("redirect", "/thank-you")
        if to.startswith("https://"):
            if re.search(r"example\.(com|org)", to) and not sample:
                bad.append(f"route '{name}' sends to a placeholder address")
        elif to.startswith("/thank-you"):
            key = to.removeprefix("/thank-you").strip("/") or "default"
            if key not in thank:
                bad.append(f"route '{name}' goes to {to} but thank_you has no '{key}' page")
        else:
            bad.append(f"route '{name}' redirect '{to}' must start with /thank-you or https://")
    for rule in routing.get("rules", []):
        for c in rule.get("if", []):
            q = c.get("q")
            if q not in ids:
                bad.append(f"routing rule '{rule.get('name')}' uses question '{q}' that is not in the form")
                continue
            if ids[q].get("type", "choice") == "choice":
                vals = {o["v"] for o in ids[q]["options"]}
                for v in ([c["eq"]] if "eq" in c else c.get("in", c.get("not_in", []))):
                    if v not in vals and "not_in" not in c:
                        bad.append(f"routing rule '{rule.get('name')}': '{v}' is not an option of '{q}'")
    for s in sections:
        if s.get("c") == "tabs" and len(s["items"]) > 4:
            bad.append("tabs supports at most 4 items")
    return bad


def check_built(out: Path) -> list:
    bad = []
    idx = out / "index.html"
    if not idx.exists():
        return [f"{idx} not found"]
    h = idx.read_text()
    if "<iframe" in h:
        bad.append("an iframe is on the page: a form in another site's box hides the lead from the pixel")
    if 'name="company_website"' not in h and 'id="start"' in h and "<form" in h:
        bad.append("the spam trap field is missing")
    if "<form" in h and 'name="consent"' not in h:
        bad.append("the consent box is missing")
    if "{{" in h:
        bad.append("a {{placeholder}} is left in the built page")
    if "privacy" not in h.lower():
        bad.append("no privacy link in the built page")
    for t in out.glob("thank-you/**/index.html"):
        if re.search(r"fbq\(\s*['\"]track['\"]\s*,\s*['\"]Lead", t.read_text()):
            bad.append(f"{t.relative_to(out)} fires Lead (a refresh would count twice)")
    return bad


# ---------------------------------------------------------------- commands

def load_template(tid: str, style: str):
    d = TEMPLATES / tid
    if not (d / "template.json").exists():
        known = sorted(p.name for p in TEMPLATES.iterdir() if (p / "template.json").exists())
        raise Fail(f"template '{tid}' not found. Known: {', '.join(known)}")
    tpl = json.loads((d / "template.json").read_text())
    if style not in tpl["styles"]:
        raise Fail(f"style '{style}' not found for {tid}. Known: {', '.join(tpl['styles'])}")
    return tpl, dict(tpl["styles"][style]["tokens"])


def write_site(out: Path, page: dict, tpl: dict, tokens: dict, images: Images, pixel_id: str, sample: bool, base: str, notes: list):
    out.mkdir(parents=True, exist_ok=True)
    ids: list = []
    html_ = page_html(page, tpl, tokens, images, base, sample, pixel_id, notes, ids, page.get("checkout_url", ""))
    (out / "index.html").write_text(html_)
    if sample:
        return ids
    # fonts: copy only the files this template uses
    (out / "fonts").mkdir(exist_ok=True)
    for f in tpl["fonts"]:
        shutil.copy2(LIB / "fonts" / f["file"], out / "fonts" / f["file"])
    # thank-you pages
    for key, ty in page["thank_you"].items():
        d = out / "thank-you" / ("" if key == "default" else key)
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(thank_html(key, ty, page, tpl, tokens, "/", pixel_id, sample))
    # plumbing
    for rel in ("api/lead.js", "lib/lead.js", "vercel.json", "package.json", ".env.example"):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TEMPLATE / rel, out / rel)
    (out / "lib" / "routing.json").write_text(json.dumps(build_routing(page, ids), indent=2))
    (out / ".vercelignore").write_text("page.json\n")
    return ids


def cmd_build(a):
    client = Path(a.client).resolve()
    cj = read_json(client / "client.json", "client.json")
    bj = read_json(client / "brief.json", "brief.json")
    idea = next((i for i in bj.get("ideas", []) if i.get("id") == a.idea), None)
    if not idea:
        raise Fail(f"idea '{a.idea}' is not in brief.json")
    if idea.get("status") != "approved":
        raise Fail(f"idea '{a.idea}' is '{idea.get('status')}', not approved. Approve it first")
    out = Path(a.out).resolve() if a.out else client / "landing"
    page_path = Path(a.page).resolve() if a.page else out / "page.json"
    page = read_json(page_path, "page.json (run: build_page.py init --client ... --template ... first)")
    if a.template:
        page["template"] = a.template
    if a.style:
        page["style"] = a.style
    page.setdefault("style", "a")
    brand = page.setdefault("brand", {})
    for k_page, k_client in (("name", "name"), ("phone", "phone"), ("privacy_url", "privacy_url"), ("address", "address")):
        if not brand.get(k_page) and cj.get(k_client):
            brand[k_page] = cj[k_client]
    tpl, tokens = load_template(page["template"], page["style"])
    tokens.update({k: v for k, v in (page.get("theme") or {}).items() if k in tokens})
    sample = False
    bad = check_page(page, tpl, tokens, sample)
    if tpl.get("regulated") and not getattr(a, "regulated_ok", False):
        raise Fail(f"template '{tpl['id']}' is for a regulated business (health, legal, money or housing). Show the owner the warning list in SKILL.md, get a yes, then build again with --regulated-ok")
    hero = page["sections"][0] if page.get("sections") else {}
    promise = (idea.get("copy") or {}).get("on_image_line") or idea.get("hook") or ""
    score = message_match(promise, hero.get("headline", ""))
    if promise and score < MATCH_MIN:
        bad.append(f"the page headline does not repeat the ad's promise ({score:.0%} of its words; need {MATCH_MIN:.0%}). Ad: \"{promise}\" Page: \"{hero.get('headline', '')}\"")
    if bad:
        raise Fail("\n  - ".join(["the page cannot be built:"] + bad))
    notes: list = []
    pixel_id = a.pixel_id or env_value(client / ".env", "META_PIXEL_ID")
    if pixel_id and not re.fullmatch(r"\d{10,20}", pixel_id):
        raise Fail("META_PIXEL_ID must be only digits (10 to 20)")
    if not pixel_id:
        notes.append("no META_PIXEL_ID: the page has no pixel yet (add it to .env or pass --pixel-id)")
    out.mkdir(parents=True, exist_ok=True)
    images = Images(out, client, "/", False, notes)
    ids = write_site(out, page, tpl, tokens, images, pixel_id, False, "/", notes)
    if images.used_library and not a.allow_sample_photos:
        shutil.rmtree(out / "assets", ignore_errors=True)
        raise Fail(f"the page uses library sample photos ({', '.join(sorted(images.used_library))}). Use a photo of the business (image.file), "
                   "or an AI picture made from the business's own photos. To keep a stand-in on purpose, pass --allow-sample-photos")
    bad = check_built(out)
    if bad:
        raise Fail("\n  - ".join(["built page failed its checks:"] + bad))
    print(f"OK: built {out} (template {tpl['id']}, style {page['style']}, questions: {', '.join(ids) or 'none'})")
    print(f"headline match with the ad: {score:.0%}")
    for n in notes:
        print("NOTE:", n)


def cmd_sample(a):
    page_file = LIB / "page-json" / f"{a.template}.json"
    page = read_json(page_file, f"sample page {page_file.name}")
    page["style"] = a.style
    tpl, tokens = load_template(a.template, a.style)
    sample = True
    bad = check_page(page, tpl, tokens, sample)
    if bad:
        raise Fail("\n  - ".join(["sample page failed its checks:"] + bad))
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    notes: list = []
    images = Images(out, None, a.base, True, notes)
    write_site(out, page, tpl, tokens, images, "", True, a.base, notes)
    print(f"OK: sample {a.template}-{a.style} -> {out}/index.html")


def cmd_init(a):
    client = Path(a.client).resolve()
    src = LIB / "page-json" / f"{a.template}.json"
    page = read_json(src, f"sample page {src.name}")
    page["style"] = a.style
    page["sample"] = False
    out = client / "landing"
    out.mkdir(parents=True, exist_ok=True)
    dst = out / "page.json"
    if dst.exists() and not a.force:
        raise Fail(f"{dst} already exists (use --force to replace it)")
    dst.write_text(json.dumps(page, indent=2, ensure_ascii=False) + "\n")
    print(f"OK: wrote {dst}. Rewrite every sample line (copy, photos, reviews, phone) for the real business, then run build.")


def cmd_check(a):
    bad = check_built(Path(a.out).resolve())
    if bad:
        raise Fail("\n  - ".join(["checks failed:"] + bad))
    print("OK: built page passes its checks")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--client", required=True)
    b.add_argument("--idea", required=True)
    b.add_argument("--out")
    b.add_argument("--page")
    b.add_argument("--template")
    b.add_argument("--style")
    b.add_argument("--pixel-id")
    b.add_argument("--allow-sample-photos", action="store_true")
    b.add_argument("--regulated-ok", action="store_true", help="the business owner has read the regulated-business warning list (SKILL.md) and said yes")
    s = sub.add_parser("sample")
    s.add_argument("--template", required=True)
    s.add_argument("--style", default="a")
    s.add_argument("--out", required=True)
    s.add_argument("--base", default="../../")
    i = sub.add_parser("init")
    i.add_argument("--client", required=True)
    i.add_argument("--template", required=True)
    i.add_argument("--style", default="a")
    i.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    try:
        {"build": cmd_build, "sample": cmd_sample, "init": cmd_init, "check": cmd_check}[a.cmd](a)
    except Fail as ex:
        print(f"STOP: {ex}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
