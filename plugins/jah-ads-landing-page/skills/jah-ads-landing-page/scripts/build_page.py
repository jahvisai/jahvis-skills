#!/usr/bin/env python3
"""jah-ads-landing-page: build one landing page, its thank-you pages and the lead function from a template.

  python3 scripts/build_page.py build  --folder <ads folder> --idea <idea id> [--template quote --style a] [--page landing/page.json]
  python3 scripts/build_page.py sample --template quote --style a --out <folder>       (the library samples: made-up business)
  python3 scripts/build_page.py init   --folder <ads folder> --template quote --style a    (copy a sample page.json to edit)
  python3 scripts/build_page.py check  --out <folder>
  python3 scripts/build_page.py choose --folder <ads folder> --idea <idea id> [--business-type TEXT] [--json]   (template, style, Meta event)
  python3 scripts/build_page.py brief  --folder <ads folder> --audience ... --feeling calm --signature-kind promise --signature-text ... --real price,photo
  python3 scripts/build_page.py look   --folder <ads folder>                              (warns when a page looks machine-made)

The ads folder is for your own business, a student project or a client. --client <folder> still works.
Reads advertiser.json (or an old client.json), brief.json and landing/page.json, in a flat folder or a staged one
(brief in 2-creative/<dated batch>/, the page in 2-creative/<dated batch>/landing/). Standard library only.
Prints STOP: and exits 1 when something is wrong.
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
import brand as B  # noqa: E402
import ai_look as AL  # noqa: E402
import ads_folder as AF  # noqa: E402
import advertiser  # noqa: E402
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


lum = B.lum
contrast = B.contrast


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
    """Finds photos (library or the advertiser's own), copies the ones used and makes <img> tags with sizes."""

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
                raise Fail("image.file needs an ads folder")
            src = self.client / im["file"]
            if not src.exists():
                raise Fail(f"image file '{im['file']}' is not in the ads folder")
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
        raise Fail("an image needs 'name' (library photo) or 'file' (a photo in the ads folder)")


# ---------------------------------------------------------------- the Meta event

EVENTS = json.loads((TEMPLATE / "lib" / "events.json").read_text())
SMS_DEFAULT = ("Yes, you may text me about my request at this number. Message and data rates may apply. "
               "Reply STOP to opt out. This box is optional.")
FEELINGS = {
    "calm": "--r-btn:14px;--r-card:20px}.sec{padding:clamp(60px,10vw,120px) 0",
    "bold": "--r-btn:4px;--r-card:6px}.btn{font-weight:800;min-height:58px}h1,.sec h2{letter-spacing:-.035em",
    "warm": "--r-btn:999px;--r-card:24px;--r-field:14px;--r-opt:16px",
    "precise": "--r-btn:2px;--r-card:2px;--r-field:2px;--r-opt:2px",
    "playful": "--r-btn:18px;--r-card:28px;--r-opt:18px",
    "serious": "--r-btn:6px;--r-card:8px}.sec{padding:clamp(40px,6vw,76px) 0",
}
REAL = ("photo", "price", "reviews", "address", "phone")


def event_config(tpl: dict, page: dict, flow: dict | None) -> dict:
    """The event the server will send, and the page will repeat. Browser and server read this one dict."""
    base = tpl.get("event") or {"name": EVENTS["default"]}
    over = page.get("event") or {}
    cfg = {"name": over.get("name", base["name"])}
    if base.get("browser_only"):
        cfg["browser_only"] = True
    if cfg["name"] == base.get("name") and base.get("amount_field") and flow:
        step = next((s for s in flow.get("steps", []) if s.get("id") == base["amount_field"]), None)
        amounts = {}
        for o in (step or {}).get("options", []):
            try:
                amounts[str(o["v"])] = float(o["v"])
            except (ValueError, TypeError):
                pass
        cfg.update(amount_field=base["amount_field"], amounts=amounts, currency=over.get("currency", base.get("currency", "USD")))
        if any(o.get("v") == base.get("other_value") for o in (step or {}).get("options", [])):
            cfg.update(other_value=base["other_value"], custom=base["custom"])
    elif isinstance(over.get("value"), (int, float)):
        cfg.update(value=over["value"], currency=over.get("currency", "USD"))
    if over.get("amount_param"):
        cfg["amount_param"] = over["amount_param"]
    return cfg


def check_event(cfg: dict, tpl: dict, page: dict, flow: dict | None) -> list:
    bad = []
    name = cfg["name"]
    if name in EVENTS["never_from_page"]:
        bad.append(f"event '{name}' cannot come from this page: {EVENTS['never_from_page'][name]}")
        return bad
    if name not in EVENTS["standard"]:
        bad.append(f"event '{name}' is not a Meta standard event name (checked list: lib/events.json)")
        return bad
    allowed = (tpl.get("event") or {}).get("allowed") or [EVENTS["default"]]
    if name not in allowed:
        bad.append(f"template '{tpl['id']}' can honestly report {', '.join(allowed)}, not '{name}'")
    over = page.get("event") or {}
    if "value" in over and not (isinstance(over["value"], (int, float)) and 0 <= over["value"] <= 1_000_000):
        bad.append("event.value must be a number from 0 to 1000000, set by you here, never by the visitor")
    if over.get("currency") and not re.fullmatch(r"[A-Z]{3}", str(over["currency"])):
        bad.append("event.currency must be three capital letters, like USD")
    if over.get("amount_param") and not re.fullmatch(r"[a-z_]{1,20}", str(over["amount_param"])):
        bad.append("event.amount_param must be lowercase letters, like amount")
    if "amount_field" in cfg:
        if not cfg["amounts"] and "other_value" not in cfg:
            bad.append(f"the '{cfg['amount_field']}' step needs options whose value is a number, like 25")
        for k, v in cfg["amounts"].items():
            if not 1 <= v <= 100000:
                bad.append(f"gift amount {k} is outside 1 to 100000")
        if "custom" in cfg and not any(s.get("id") == cfg["custom"]["field"] for s in (flow or {}).get("steps", [])):
            bad.append(f"the 'other' option needs a text step with id '{cfg['custom']['field']}'")
    if cfg.get("browser_only") and not page.get("checkout_url"):
        bad.append("this template reports a checkout click, so the page needs checkout_url")
    return bad


# ---------------------------------------------------------------- the form

def sms_text(contact: dict) -> str:
    v = contact.get("sms_consent")
    return "" if not v else (SMS_DEFAULT if v is True else str(v))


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
    sms = sms_text(contact)
    sms_html = (f'<label class="consent sms-consent"><input type="checkbox" name="sms_consent" value="1"><span>{e(sms)}</span></label>' if sms and "phone" in fields else "")
    contact_html = (f'<fieldset data-step data-id="contact"><legend>{e(contact.get("title", "Where should we send it?"))}</legend>{fld}'
                    f'<div class="hp" aria-hidden="true"><label>Website<input name="company_website" tabindex="-1" autocomplete="off"></label></div>'
                    f'<label class="consent"><input type="checkbox" name="consent" required><span>{e(consent)} <a href="{attr(privacy_url)}">Privacy policy</a></span></label>{sms_html}'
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


def build_routing(page: dict, ids: list, tpl: dict | None = None) -> dict:
    r = page.get("routing") or {}
    contact = (page.get("flow") or {}).get("contact", {})
    out = {"questions": ids, "require_phone": contact.get("fields", {}).get("phone") == "required",
           "default": r.get("default", {"redirect": "/thank-you"}), "rules": r.get("rules", [])}
    if tpl:
        out["event"] = event_config(tpl, page, page.get("flow"))
    if sms_text(contact):
        out["sms_consent_text"] = sms_text(contact)
    return out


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
    ctx.browser_event = event_config(tpl, page, flow)["name"] if (tpl.get("event") or {}).get("browser_only") else ""
    body = ""
    for s in page["sections"]:
        name = s.get("c")
        fn = C.REG.get(name)
        if not fn:
            raise Fail(f"unknown section '{name}'. Known: {', '.join(sorted(C.REG))}")
        body += fn(s, ctx)
    skin = (TEMPLATES / tpl["id"] / "style.css").read_text()
    css = tokens_css(tokens, tpl) + font_faces(tpl, base, sample) + (SHARED / "base.css").read_text() + (SHARED / "sections.css").read_text() + skin
    feel = FEELINGS.get((page.get("design") or {}).get("feeling", ""))
    if feel:
        css += "body[data-style]{" + feel + "}"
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
        routing_json = f'<script type="application/json" id="routing">{json.dumps(build_routing(page, ids, tpl), separators=(",", ":"))}</script>'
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
        if any(x in tokens and not B.HEX.match(str(tokens[x])) for x in (a, b)):
            bad.append(f"theme colors must be #rrggbb: {a} or {b} is not")
            continue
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
    # event, texts, donate and app extras
    flow = page.get("flow")
    bad += check_event(event_config(tpl, page, flow), tpl, page, flow)
    contact = (flow or {}).get("contact", {})
    if contact.get("sms_consent"):
        if contact.get("fields", {}).get("phone") not in ("required", "optional"):
            bad.append("contact.sms_consent needs a phone field (contact.fields.phone)")
        if "stop" not in sms_text(contact).lower():
            bad.append("the text-message wording must tell people they can reply STOP")
    for s in sections:
        if s.get("c") == "funds":
            tot = sum(float(x.get("pct", 0)) for x in s.get("items", []))
            if abs(tot - 100) > 0.5:
                bad.append(f"funds: the percentages add to {tot:g}, they must add to 100")
            if not sample and not s.get("source"):
                bad.append("funds: name the report these numbers come from (source). No source, no numbers")
        if s.get("c") == "gifts" and not sample and not s.get("source"):
            bad.append("gifts: name where each 'what a gift does' line comes from (source)")
        if s.get("c") == "hero.phone":
            for st in s.get("stores", []):
                if not str(st.get("url", "")).startswith("https://"):
                    bad.append(f"store button '{st.get('label')}' must link to an https:// address")
    # form + routing integrity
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


# ---------------------------------------------------------------- the design brief

def read_design(path: Path):
    """The short design brief: who it is for, one feeling, one signature idea, what must be real. Returns (brief, problems)."""
    if not path.exists():
        return None, [f"no design brief at {path.name}. Run: python3 scripts/build_page.py brief --folder <ads folder> --audience \"...\" --feeling calm --signature-kind promise --signature-text \"...\" --real price,address"]
    try:
        b = json.loads(path.read_text())
    except json.JSONDecodeError as ex:
        return None, [f"{path.name} is not valid JSON ({ex})"]
    bad = []
    if len(str(b.get("audience", "")).strip()) < 8:
        bad.append("design brief: say who the page is for (audience), in a sentence")
    if b.get("feeling") not in FEELINGS:
        bad.append(f"design brief: feeling must be one of {', '.join(FEELINGS)}")
    sig = b.get("signature") or {}
    if sig.get("kind") not in ("promise", "number", "quote") or len(str(sig.get("text", "")).strip()) < 3:
        bad.append("design brief: the signature idea needs a kind (promise, number or quote) and text")
    if sig.get("kind") == "quote" and not sig.get("source"):
        bad.append("design brief: a signature quote needs its source. No proof without a source")
    real = b.get("must_be_real")
    if not isinstance(real, list) or not real or any(x not in REAL for x in real):
        bad.append(f"design brief: must_be_real is a list of {', '.join(REAL)} (at least one)")
    return (None if bad else b), bad


def apply_design(page: dict, brief: dict) -> None:
    """The brief changes the page: the feeling sets corners, spacing and weight, and the signature idea becomes a section after the hero."""
    page["design"] = {"feeling": brief["feeling"]}
    if not any(s.get("c") == "signature" for s in page["sections"]):
        sig = dict(brief["signature"])
        page["sections"].insert(1, {"c": "signature", **sig})


def _images(o):
    if isinstance(o, dict):
        if "alt" in o and ("file" in o or "name" in o):
            yield o
        for v in o.values():
            yield from _images(v)
    elif isinstance(o, list):
        for v in o:
            yield from _images(v)


def check_real(page: dict, cj: dict, brief: dict) -> list:
    """Things the brief says must be real: stop if the page cannot show them as real."""
    bad = []
    real = brief["must_be_real"]
    brand = page.get("brand", {})
    text = json.dumps(page)
    if "photo" in real and not any("file" in im for im in _images(page["sections"])):
        bad.append("the brief says the photo must be real: use a photo of the business (image.file), not a library sample")
    if "price" in real and not re.search(r"\$\s?\d|\bfree\b|\d+\s?(?:dollars|usd)", text, re.I):
        bad.append("the brief says the price must be real: show the price (or say free) on the page")
    if "reviews" in real:
        qs = [q for s in page["sections"] if s.get("c") == "proof.band" for q in s.get("quotes", [])]
        if not qs or any(not q.get("source") for q in qs):
            bad.append("the brief says reviews must be real: add a proof.band with reviews that each have a source")
    if "address" in real and not brand.get("address"):
        bad.append("the brief says the address must be real: add brand.address (or address in advertiser.json)")
    if "phone" in real and not brand.get("phone"):
        bad.append("the brief says the phone must be real: add brand.phone (or phone in advertiser.json)")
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
    for rel in ("api/lead.js", "lib/lead.js", "lib/events.json", "vercel.json", "package.json", ".env.example"):
        (out / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(TEMPLATE / rel, out / rel)
    (out / "lib" / "routing.json").write_text(json.dumps(build_routing(page, ids, tpl), indent=2))
    (out / ".vercelignore").write_text("page.json\ndesign-brief.json\n")
    return ids


def open_ads(a, required=True):
    """(ws, facts) for --folder (or the old --client). A plain-words STOP when the facts file is missing."""
    try:
        return AF.open_folder(Path(a.client).resolve(), required=required)
    except advertiser.AdvertiserError as ex:
        raise Fail(str(ex)) from ex


def brand_fonts(tpl: dict, cj: dict, notes: list) -> dict:
    """brand.design.fonts go first in the font list; the template's own font stays as the fallback."""
    fonts, problems = B.read_fonts(cj)
    notes += problems
    if not fonts:
        return tpl
    out = dict(tpl)
    if fonts.get("headline"):
        out["font_head"] = f'"{fonts["headline"]}",{tpl["font_head"]}'
    if fonts.get("body"):
        out["font_body"] = f'"{fonts["body"]}",{tpl["font_body"]}'
    notes.append(f"brand fonts (advertiser.json brand.design): {', '.join(f'{k} {v}' for k, v in fonts.items())}. "
                 "Add the font files to the page's fonts folder (or host them), or visitors see the template font")
    return out


def cmd_build(a):
    ws, cj = open_ads(a)
    client = ws.ads
    bj = read_json(ws.file("brief.json"), "brief.json")
    idea = next((i for i in bj.get("ideas", []) if i.get("id") == a.idea), None)
    if not idea:
        raise Fail(f"idea '{a.idea}' is not in brief.json")
    if idea.get("status") != "approved":
        raise Fail(f"idea '{a.idea}' is '{idea.get('status')}', not approved. Approve it first")
    out = Path(a.out).resolve() if a.out else ws.dir("landing")
    page_path = Path(a.page).resolve() if a.page else out / "page.json"
    page = read_json(page_path, "page.json (run: build_page.py init --folder ... --template ... first)")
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
    notes: list = []
    tpl = brand_fonts(tpl, cj, notes)
    brand_colors, brand_where, brand_problems = (None, "", [])
    if page.get("use_brand_colors", True) is not False:
        brand_colors, brand_where, brand_problems = B.read_brand(client, cj)
    if brand_colors:
        tokens, bnotes = B.derive(tokens, brand_colors)
        notes += [f"brand colors ({brand_where}): {n}" for n in bnotes]
    notes += brand_problems
    for k, v in (page.get("theme") or {}).items():  # page.json "theme" always wins over the template and the brand colors
        if k in tokens:
            tokens[k] = v
        else:
            notes.append(f"theme.{k} was ignored: it is not a color name here ({', '.join(sorted(tokens))})")
    sample = False
    brief, brief_bad = read_design(page_path.parent / "design-brief.json")
    bad = brief_bad
    if not brief_bad:
        apply_design(page, brief)
        bad += check_real(page, cj, brief)
    bad += check_page(page, tpl, tokens, sample)
    if tpl.get("regulated") and not getattr(a, "regulated_ok", False):
        raise Fail(f"template '{tpl['id']}' is for a regulated business (health, legal, money or housing). Show the owner the warning list in SKILL.md, get a yes, then build again with --regulated-ok")
    hero = page["sections"][0] if page.get("sections") else {}
    promise = (idea.get("copy") or {}).get("on_image_line") or idea.get("hook") or ""
    score = message_match(promise, hero.get("headline", ""))
    if promise and score < MATCH_MIN:
        bad.append(f"the page headline does not repeat the ad's promise ({score:.0%} of its words; need {MATCH_MIN:.0%}). Ad: \"{promise}\" Page: \"{hero.get('headline', '')}\"")
    if bad:
        raise Fail("\n  - ".join(["the page cannot be built:"] + bad))
    pixel_id = a.pixel_id or env_value(AF.env_file(ws), "META_PIXEL_ID")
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
    ev = event_config(tpl, page, page.get("flow"))
    print(f"Meta event: {ev['name']}" + (" (browser only: a click to checkout, never a sale)" if ev.get("browser_only") else "") + (" with a value the server checks" if ("amount_field" in ev or "value" in ev) else ""))
    kp = read_json(ws.file("kpis.json"), "kpis.json", required=False) or {}
    if kp.get("goal_event") and kp["goal_event"] != ev["name"]:
        notes.append(f"kpis.json goal_event is {kp['goal_event']} but this page reports {ev['name']}: set the campaign to optimize for {ev['name']}")
    if tpl["id"] == "donate":
        notes.append("This page reports a gift started, not money received. Report Donate from your donation tool, after the gift is paid")
    contact = (page.get("flow") or {}).get("contact", {})
    if "phone" in contact.get("fields", {}) and not contact.get("sms_consent") and re.search(r"\btext(?:s|ing)? (?:you|me|us)\b|\bsms\b|text message", json.dumps(page), re.I):
        notes.append("the page talks about texting but has no text-message box. Add contact.sms_consent (a separate, optional, unticked box) before you text anyone")
    for w in AL.look(page, tokens, brand_colors=bool(brand_colors)):
        notes.append(f"looks machine-made ({w['rule']}): {w['reason']}")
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


NEEDS_PROOF = ("tiles", "team", "comparison", "calculator", "pricing", "funds", "gifts")  # samples hold made-up facts


def cmd_init(a):
    ws, cj = open_ads(a, required=False)
    src = LIB / "page-json" / f"{a.template}.json"
    page = read_json(src, f"sample page {src.name}")
    page["style"] = a.style
    page["sample"] = False
    filled = []                                   # facts we already have go in now, so no sample fact can stay behind
    for key in ("name", "phone", "address"):
        if cj.get(key):
            page.setdefault("brand", {})[key] = cj[key]
            filled.append(key)
    if "checkout_url" in page and cj.get("checkout_url"):
        page["checkout_url"] = cj["checkout_url"]
        filled.append("checkout_url")
    out = ws.dir("landing")
    out.mkdir(parents=True, exist_ok=True)
    dst = out / "page.json"
    if dst.exists() and not a.force:
        raise Fail(f"{dst} already exists (use --force to replace it)")
    dst.write_text(json.dumps(page, indent=2, ensure_ascii=False) + "\n")
    bp = out / "design-brief.json"
    if not bp.exists():
        bp.write_text(json.dumps({"audience": "", "feeling": "", "signature": {"kind": "", "text": ""}, "must_be_real": []}, indent=2) + "\n")
    print(f"OK: wrote {dst}. Rewrite every sample line (copy, photos, reviews, phone) for the real business, fill in {bp.name} (or run the brief command), then run build.")
    if filled:
        print(f"filled in from {cj.get('_source') or 'advertiser.json'}: " + ", ".join(filled))
    proof = [s["c"] for s in page["sections"] if s.get("c", "").startswith("proof.") or s.get("c") in NEEDS_PROOF]
    if proof:
        print("sample sections with made-up numbers, reviews or people: " + ", ".join(dict.fromkeys(proof)) + ". Delete each one unless you have the real facts (from you or your client) and where they come from")


def cmd_choose(a):
    import choose as CH
    ws, _ = open_ads(a)
    if not ws.file("brief.json").exists():
        raise Fail(f"brief.json not found at {ws.file('brief.json')}. Make the brief first (the brief skill)")
    r = CH.choose(ws.ads, a.idea, getattr(a, "business_type", "") or "")
    print(json.dumps(r, indent=2, ensure_ascii=False) if a.json else CH.render_text(r))
    if r["decision"] == "stop":
        return 1


def cmd_look(a):
    ws, cj = open_ads(a, required=False)
    client = ws.ads
    page = read_json(Path(a.page).resolve() if a.page else ws.dir("landing") / "page.json", "page.json")
    tpl, tokens = load_template(page["template"], page.get("style", "a"))
    colors = B.read_brand(client, cj)[0] if page.get("use_brand_colors", True) is not False else None
    if colors:
        tokens, _ = B.derive(tokens, colors)
    warns = AL.look(page, tokens, brand_colors=bool(colors))
    for w in warns:
        print(f"WARN ({w['rule']}): {w['reason']}")
    print(f"{len(warns)} warning(s)" if warns else "OK: nothing here looks machine-made")


def cmd_brief(a):
    ws, _ = open_ads(a, required=False)
    d = ws.dir("landing")
    d.mkdir(parents=True, exist_ok=True)
    path = d / "design-brief.json"
    old = read_json(path, path.name) if path.exists() else {}
    if (old.get("audience") or old.get("feeling") or (old.get("signature") or {}).get("text")) and not a.force:   # the empty file from init may be filled
        raise Fail(f"{path} is already filled in (use --force to replace it)")
    brief = {"audience": a.audience or "", "feeling": a.feeling or "",
             "signature": {"kind": a.signature_kind or "", "text": a.signature_text or "", **({"source": a.signature_source} if a.signature_source else {})},
             "must_be_real": [x.strip() for x in (a.real or "").split(",") if x.strip()]}
    path.write_text(json.dumps(brief, indent=2, ensure_ascii=False) + "\n")
    _, bad = read_design(path)
    if bad:
        print(f"wrote {path}, but it is not complete yet:")
        for b in bad:
            print("  -", b)
        return
    print(f"OK: wrote {path}")


def cmd_check(a):
    bad = check_built(Path(a.out).resolve())
    if bad:
        raise Fail("\n  - ".join(["checks failed:"] + bad))
    print("OK: built page passes its checks")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--folder", "--client", dest="client", required=True)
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
    i.add_argument("--folder", "--client", dest="client", required=True)
    i.add_argument("--template", required=True)
    i.add_argument("--style", default="a")
    i.add_argument("--force", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("--out", required=True)
    ch = sub.add_parser("choose")
    ch.add_argument("--folder", "--client", dest="client", required=True)
    ch.add_argument("--idea", required=True)
    ch.add_argument("--business-type", help="what the person typed when asked what kind of business this is")
    ch.add_argument("--json", action="store_true")
    lk = sub.add_parser("look")
    lk.add_argument("--folder", "--client", dest="client", required=True)
    lk.add_argument("--page")
    br = sub.add_parser("brief")
    br.add_argument("--folder", "--client", dest="client", required=True)
    br.add_argument("--audience")
    br.add_argument("--feeling", choices=sorted(FEELINGS))
    br.add_argument("--signature-kind", choices=["promise", "number", "quote"])
    br.add_argument("--signature-text")
    br.add_argument("--signature-source")
    br.add_argument("--real", help="comma list from: " + ", ".join(REAL))
    br.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    try:
        return {"build": cmd_build, "sample": cmd_sample, "init": cmd_init, "check": cmd_check, "choose": cmd_choose, "look": cmd_look, "brief": cmd_brief}[a.cmd](a) or 0
    except Fail as ex:
        print(f"STOP: {ex}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
