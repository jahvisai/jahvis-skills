"""HTML for each static-ad layout. Every word on the ad is drawn here, never by an image model.

A layout gets: size (W, H), safe box (left, top, width, height in px), brand, copy (dict), photo (file URL or ""),
and an optional focus (CSS background-position for the photo, like "50% 30%").
It returns one full HTML page. The page measures itself and sets data attributes the script reads back:
  data-fit="1"        every headline fits its box
  data-outside="N"    N text or logo boxes stick out of the safe box (must be 0)

Design idea: the photo carries the whole canvas, the words sit in the safe box on top of it. In 9:16 the top 14% and
bottom 35% are photo only, so nothing important is lost behind Meta's buttons and captions.
"""
from __future__ import annotations

import html
import json
import re

LAYOUTS = ["photo", "split", "offer", "review", "checklist", "compare", "stat", "thread", "problemfix", "native", "founder", "beforeafter", "editorial", "typeled", "callout",
           "notes", "calendar", "pinned", "messages", "lockscreen", "founder-post", "dashboard", "member-win", "screens-row", "labelled-screens",
           "sentence"]
NATIVE = ("notes", "calendar", "pinned", "messages", "lockscreen", "founder-post", "dashboard", "member-win", "screens-row", "labelled-screens")   # drawn by natives.py
NEEDS_PROOF = ["review"]  # layouts that refuse to render without a proof line that comes from client.json
TOP_LAYOUTS = ("photo", "offer", "founder")  # with a photo these put the words at the TOP, so the product (composed low in the frame) stays clear
DARK = ("photo", "offer", "split", "review", "stat", "native", "founder", "beforeafter", "editorial", "typeled", "callout")
NEEDS_BOX = ("editorial", "typeled", "callout")   # these plan empty space for the words, so they need the product box
SERIF = '"Didot","Bodoni 72","Baskerville","Iowan Old Style","Palatino Linotype",Georgia,serif'
CONDENSED = 'Impact,"Haettenschweiler","Franklin Gothic Condensed","Arial Narrow Bold","Arial Black",sans-serif'
TECH = '"Helvetica Neue","Avenir Next","Segoe UI",Arial,sans-serif'


def is_tall(W, H):
    return H / W > 1.6


def photo_rect(layout, W, H):
    """Where the picture sits on the canvas: (x, y, w, h). Most layouts use the whole canvas."""
    if layout == "typeled":
        if is_tall(W, H):
            y = round(H * 0.40)
            return 0, y, W, H - y
        x = round(W * 0.50)
        return x, 0, W - x, H
    return 0, 0, W, H


def esc(text: str) -> str:
    """Escape, then turn *word* into a highlighted word."""
    out = html.escape(str(text), quote=True)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", out)


def rgba(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def _items(items, cls="it") -> str:
    return "".join(f'<li class="{cls} t"><span class="tick"></span><span>{esc(i)}</span></li>' for i in items)


def _cta(copy, opt_sub=False) -> str:
    if not copy.get("cta"):
        return ""
    sub = f'<div class="ctasub t{" opt" if opt_sub else ""}">{esc(copy["cta_sub"])}</div>' if copy.get("cta_sub") else ""
    return f'<div class="ctawrap"><div class="cta t">{esc(copy["cta"])}</div>{sub}</div>'


def _logo(brand) -> str:
    url = brand.get("logo_light_url") if brand.get("_dark") else brand.get("logo_url")
    url = url or brand.get("logo_url")
    return f'<img class="logo" src="{url}" alt="">' if url else ""


def _footer(copy) -> str:
    return f'<div class="foot t">{esc(copy["footer"])}</div>' if copy.get("footer") else ""


def _kicker(copy) -> str:
    return f'<div class="kicker t">{esc(copy["kicker"])}</div>' if copy.get("kicker") else ""


def _sub(copy) -> str:
    return f'<p class="sub t">{esc(copy["sub"])}</p>' if copy.get("sub") else ""


def _badge(copy, cls="badge") -> str:
    badge = copy.get("badge") or {}
    if not badge:
        return ""
    return (f'<div class="{cls}"><span class="b1 t">{esc(badge.get("top", ""))}</span>'
            f'<span class="b2 t">{esc(badge.get("big", ""))}</span>'
            f'<span class="b3 t">{esc(badge.get("bottom", ""))}</span></div>')


def _top(brand) -> str:
    return f'<div class="top">{_logo(brand)}</div>'


# ---------- one body per layout ----------

def _body_photo(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="128">{esc(copy["headline"])}</h1>' + _sub(copy)
            + _cta(copy) + _footer(copy) + "</div>")


def _body_split(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="132">{esc(copy["headline"])}</h1>' + _sub(copy)
            + (f'<ul class="list opt">{_items(copy.get("items", []))}</ul>' if copy.get("items") else "")
            + _cta(copy, True) + _footer(copy) + "</div>")


def _body_offer(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="140">{esc(copy["headline"])}</h1>'
            + (f'<p class="sub osm t">{esc(copy["sub"])}</p>' if copy.get("sub") else "")
            + '<div class="orow2">' + (f'<ul class="list">{_items(copy.get("items", []))}</ul>' if copy.get("items") else "")
            + _badge(copy) + '</div>' + _cta(copy) + _footer(copy) + "</div>")


def _body_review(copy, brand) -> str:
    by = f'<div class="by t">{esc(copy["quote_by"])}</div>' if copy.get("quote_by") else ""
    proof = f'<div class="proof t"><span class="seal"></span><span>{esc(copy["proof"])}</span></div>'
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<div class="qcard"><div class="qmark" aria-hidden="true"></div>'
              f'<h1 class="hl t" data-max="104">{esc(copy["headline"])}</h1>{by}</div>'
            + proof + _cta(copy) + _footer(copy) + "</div>")


def _body_checklist(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="124">{esc(copy["headline"])}</h1>'
            + f'<div class="card"><ul class="list">{_items(copy.get("items", []), "it big")}</ul>'
            + (f'<div class="last t">{esc(copy["sub"])}</div>' if copy.get("sub") else "")
            + "</div>" + _cta(copy) + _footer(copy) + "</div>")


def _body_compare(copy, brand) -> str:
    c = copy.get("compare", {})
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="112">{esc(copy["headline"])}</h1>'
            + f'<div class="cols"><div class="col old"><div class="ct t">{esc(c.get("left_title", "The usual way"))}</div>'
              f'<ul class="list">{_items(c.get("left", []), "it x")}</ul></div>'
              f'<div class="col new"><div class="ct t">{esc(c.get("right_title", brand["name"]))}</div>'
              f'<ul class="list">{_items(c.get("right", []), "it")}</ul></div></div>'
            + _cta(copy) + _footer(copy) + "</div>")


def _body_stat(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<div class="bignum t">{esc(copy.get("stat", ""))}</div>'
            + f'<h1 class="hl t" data-max="92">{esc(copy["headline"])}</h1>' + _sub(copy)
            + f'<div class="srcline t">Source: {esc(copy.get("source", ""))}</div>' + _cta(copy) + _footer(copy) + "</div>")


def _body_thread(copy, brand) -> str:
    bubs = "".join(f'<div class="bub {"us" if m.get("from") == "us" else "them"} t">{esc(m.get("text", ""))}</div>' for m in copy.get("thread", []))
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="100">{esc(copy["headline"])}</h1>'
            + f'<div class="phone"><div class="phead t">{esc(copy.get("thread_title", "Messages"))}</div><div class="bubs">{bubs}</div></div>'
            + '<div class="illus t">Illustration of a typical chat. Not a real customer.</div>' + _cta(copy) + _footer(copy) + "</div>")


def _body_problemfix(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="92">{esc(copy["headline"])}</h1>'
            + f'<div class="pf"><div class="pfp"><div class="pt t">{esc(copy.get("problem_title", "The problem"))}</div><p class="pb t">{esc(copy.get("problem", ""))}</p></div>'
              f'<div class="pfa"></div>'
              f'<div class="pff"><div class="pt t">{esc(copy.get("fix_title", "The fix"))}</div><p class="pb t">{esc(copy.get("fix", ""))}</p></div></div>'
            + _cta(copy) + _footer(copy) + "</div>")


def _body_native(copy, brand) -> str:
    return ('<div class="grp">' + f'<h1 class="hl nat t" data-max="76">{esc(copy["headline"])}</h1>'
            + (f'<p class="natsub t">{esc(copy["sub"])}</p>' if copy.get("sub") else "") + "</div>")


def _body_founder(copy, brand) -> str:
    who = (f'<div class="who t"><b>{esc(copy.get("person_name", ""))}</b><span>{esc(copy.get("person_role", ""))}</span></div>'
           if copy.get("name_card") and str(copy.get("person_name") or "").strip() else "")      # the name card is drawn only when the idea asks for it
    return (_top(brand) + '<div class="grp">' + _kicker(copy)
            + f'<h1 class="hl t" data-max="112">{esc(copy["headline"])}</h1>' + who + _sub(copy) + _cta(copy) + _footer(copy) + "</div>")


def _body_beforeafter(copy, brand) -> str:
    return (_top(brand) + '<div class="grp">'
            + '<div class="bal"><span class="chip t">Before</span><span class="chip t">After</span></div>'
            + f'<h1 class="hl t" data-max="92">{esc(copy["headline"])}</h1>' + _sub(copy)
            + f'<div class="srcline t">{esc(copy.get("footer", ""))}</div>' + _cta(copy) + "</div>")


def _body_editorial(copy, brand) -> str:
    link = f'<div class="clink t">{esc(copy["cta"])}<span class="arr"></span></div>' if copy.get("cta") else ""
    return (_top(brand) + '<div class="grp ed">' + _kicker(copy) + f'<h1 class="hl ed t" data-max="150">{esc(copy["headline"])}</h1>'
            + '<div class="rule"></div>' + _sub(copy) + link + _footer(copy) + "</div>")


def _body_typeled(copy, brand) -> str:
    cta = f'<div class="tbtn t">{esc(copy["cta"])}</div>' if copy.get("cta") else ""
    return (_top(brand) + '<div class="grp tl">' + _kicker(copy) + f'<h1 class="hl tl t" data-max="220">{esc(copy["headline"])}</h1>'
            + _sub(copy) + cta + _footer(copy) + "</div>")


def _body_callout(copy, brand) -> str:
    """With the product box, each call-out sits on the canvas and a thin line joins it to its point on the product. With no box (no picture yet,
    or a picture nobody marked) there is nothing to point at, so the same facts are drawn as a numbered list under the headline."""
    boxed = bool(copy.get("_box"))
    calls = "".join(
        f'<div class="call" data-fx="{float((c.get("at") or [0.5, 0.5])[0])}" data-fy="{float((c.get("at") or [0.5, 0.5])[1])}">'
        f'<span class="cn t">{n:02d}</span><span class="ct2 t">{esc(c.get("text", ""))}</span></div>' for n, c in enumerate(copy.get("callouts") or [], 1))
    btn = f'<div class="obtn t">{esc(copy["cta"])}</div>' if copy.get("cta") else ""
    head = _top(brand) + '<div class="grp co">' + _kicker(copy) + f'<h1 class="hl co t" data-max="118">{esc(copy["headline"])}</h1>'
    if not boxed:
        return head + (f'<div class="calls">{calls}</div>' if calls else "") + btn + _footer(copy) + "</div>"
    return head + btn + _footer(copy) + "</div>" + '<!--CALLS-->' + calls + '<svg id="lines" class="lines" xmlns="http://www.w3.org/2000/svg"></svg>'


BODIES = {"photo": _body_photo, "split": _body_split, "offer": _body_offer, "review": _body_review,
          "checklist": _body_checklist, "compare": _body_compare, "stat": _body_stat, "thread": _body_thread,
          "problemfix": _body_problemfix, "native": _body_native, "editorial": _body_editorial, "typeled": _body_typeled, "callout": _body_callout, "founder": _body_founder, "beforeafter": _body_beforeafter}

CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(W)dpx;height:%(H)dpx;overflow:hidden}
%(fontface)s
body{font-family:%(font)s;position:relative;background:%(bg)s;color:%(fg)s;-webkit-font-smoothing:antialiased}
.bgimg{position:absolute;inset:0 %(wide)s;background-size:cover;background-position:%(focus)s;transform:scale(%(zoom)s);transform-origin:%(origin)s}
.veil,.panel{position:absolute}
.veil{inset:0}
.safe.np .grp{margin-top:auto;margin-bottom:auto}
.safe.tp .grp{margin-top:%(gap)dpx;margin-bottom:auto}
.safe{position:absolute;left:%(sl)dpx;top:%(st)dpx;width:%(sw)dpx;height:%(sh)dpx;display:flex;flex-direction:column;
  justify-content:flex-start;gap:%(gap)dpx}
.top{flex:none;display:flex}
.logo{height:%(logoh)dpx;width:auto;display:block}
.grp{display:flex;flex-direction:column;gap:%(gap)dpx;min-height:0;margin-top:auto}
.kicker{font-weight:800;font-size:%(k)dpx;letter-spacing:.14em;text-transform:uppercase;color:%(kcolor)s;align-self:flex-start}
.hl{font-weight:900;line-height:1.02;letter-spacing:-.015em;text-wrap:balance;overflow-wrap:break-word}
.hl em{font-style:normal;color:%(emcolor)s}
.sub{font-weight:600;font-size:%(sub)dpx;line-height:1.28;text-wrap:pretty;opacity:.95}
.ctawrap{display:flex;flex-direction:column;align-items:flex-start;gap:%(gap2)dpx}
.cta{background:%(accent)s;color:%(accent_fg)s;font-weight:900;font-size:%(cta)dpx;padding:%(ctapv)dpx %(ctaph)dpx;border-radius:999px;line-height:1.1;
  box-shadow:0 10px 30px rgba(0,0,0,.28)}
.ctasub{font-weight:700;font-size:%(sub2)dpx;opacity:.92}
.sub.osm{font-size:%(sub2)dpx}
.orow2{display:flex;align-items:center;gap:%(gap)dpx}.orow2 .list{flex:1}.orow2 .badge{align-self:center}
.foot{font-weight:600;font-size:%(foot)dpx;opacity:.92;line-height:1.3}
.list{list-style:none;display:flex;flex-direction:column;gap:%(gap2)dpx}
.it{display:flex;align-items:flex-start;gap:%(gap2)dpx;font-weight:700;font-size:%(item)dpx;line-height:1.2}
.it.big{font-size:%(itembig)dpx}
.tick{flex:none;width:%(tick)dpx;height:%(tick)dpx;border-radius:50%%;background:%(accent)s;position:relative;margin-top:2px}
.tick:after{content:"";position:absolute;left:32%%;top:20%%;width:30%%;height:50%%;border:solid %(accent_fg)s;border-width:0 %(tw)dpx %(tw)dpx 0;transform:rotate(45deg)}
.x .tick{background:#9aa0a6}.x .tick:after{border:0;left:22%%;top:46%%;width:56%%;height:0;border-top:%(tw)dpx solid #fff;transform:none}
.badge{align-self:flex-start;background:%(accent)s;color:%(accent_fg)s;border-radius:%(gap)dpx;padding:%(gap2)dpx %(gap)dpx;display:flex;flex-direction:column;align-items:center;line-height:1;
  box-shadow:0 12px 34px rgba(0,0,0,.3)}
.b1,.b3{font-weight:800;font-size:%(sub2)dpx;text-transform:uppercase;letter-spacing:.08em}
.b2{font-weight:900;font-size:%(big)dpx;margin:6px 0}
.disc{position:absolute;width:%(disc)dpx;height:%(disc)dpx;border-radius:50%%;background:%(accent)s;color:%(accent_fg)s;display:flex;flex-direction:column;
  align-items:center;justify-content:center;line-height:1;box-shadow:0 14px 40px rgba(0,0,0,.3);border:%(ring)dpx solid #fff}
.disc .b1,.disc .b3{font-size:%(b13)dpx}.disc .b2{font-size:%(b2)dpx;margin:4px 0}
.panel{background:%(panel)s;box-shadow:0 -14px 50px rgba(0,0,0,.22)}
.card{background:#fff;color:%(ink)s;border-radius:%(gap)dpx;padding:%(gap)dpx;box-shadow:0 18px 50px rgba(0,0,0,.18)}
.card .last{margin-top:%(gap)dpx;font-weight:900;font-size:%(sub)dpx;color:%(primary)s;line-height:1.2}
.cols{display:flex;gap:%(gap2)dpx}
.col{flex:1;border-radius:%(gap2)dpx;padding:%(gap)dpx %(gap2)dpx;display:flex;flex-direction:column;gap:%(gap2)dpx;box-shadow:0 14px 40px rgba(0,0,0,.14)}
.col.old{background:rgba(255,255,255,.88);color:#4a5058}.col.new{background:%(primary)s;color:#fff}
.col.new .tick{background:#fff}.col.new .tick:after{border-color:%(primary)s}
.ct{font-weight:900;font-size:%(sub)dpx;text-transform:uppercase;letter-spacing:.05em}
.col .it{font-size:%(item_c)dpx}
.qcard{position:relative;margin-top:%(qm2)dpx;background:#fff;color:%(ink)s;border-radius:%(gap)dpx;padding:%(qpad)dpx %(gap)dpx %(gap)dpx;box-shadow:0 20px 56px rgba(0,0,0,.34);
  display:flex;flex-direction:column;gap:%(gap2)dpx}
.qcard .hl{font-family:Georgia,"Times New Roman",serif;font-weight:700;font-style:italic;line-height:1.14;letter-spacing:0}
.qcard .hl em{color:%(primary)s}
.qmark{position:absolute;left:%(gap)dpx;top:%(qtop)dpx;width:%(qm)dpx;height:%(qm)dpx;border-radius:50%%;background:%(accent)s}
.qmark:before{content:"\\201C";position:absolute;inset:0;text-align:center;font:900 %(qg)dpx/%(qm)dpx Georgia,serif;color:%(accent_fg)s}
.by{font-weight:800;font-size:%(sub2)dpx;color:#5a6670}
.proof{align-self:flex-start;display:flex;align-items:center;gap:%(gap2)dpx;background:rgba(255,255,255,.16);border:2px solid rgba(255,255,255,.5);
  color:#fff;font-weight:800;font-size:%(sub2)dpx;padding:%(pp)dpx %(ph)dpx;border-radius:999px;backdrop-filter:blur(6px)}
.seal{flex:none;width:%(seal)dpx;height:%(seal)dpx;border-radius:50%%;background:%(accent)s;position:relative}
.seal:after{content:"";position:absolute;left:33%%;top:20%%;width:28%%;height:48%%;border:solid %(accent_fg)s;border-width:0 %(tw)dpx %(tw)dpx 0;transform:rotate(45deg)}
.bignum{font-weight:900;font-size:%(bn)dpx;line-height:.95;letter-spacing:-.03em;color:%(accent)s;white-space:nowrap}
.srcline{font-weight:600;font-size:%(foot)dpx;opacity:.85;line-height:1.3}
.phone{background:#fff;color:%(ink)s;border-radius:%(gap)dpx;padding:%(gap2)dpx %(gap2)dpx %(gap)dpx;box-shadow:0 18px 50px rgba(0,0,0,.2);display:flex;flex-direction:column;gap:%(gap2)dpx}
.phead{font-weight:800;font-size:%(sub2)dpx;text-align:center;color:#6b7680;border-bottom:2px solid #e6eaee;padding-bottom:%(gap2)dpx}
.bubs{display:flex;flex-direction:column;gap:%(gap2)dpx}
.bub{max-width:82%%;font-weight:600;font-size:%(item_c)dpx;line-height:1.22;padding:%(pp)dpx %(ph)dpx;border-radius:%(gap)dpx}
.bub.them{align-self:flex-start;background:#e9ecef;color:#111;border-bottom-left-radius:8px}
.bub.us{align-self:flex-end;background:%(primary)s;color:#fff;border-bottom-right-radius:8px}
.illus{font-weight:700;font-size:%(sub2)dpx;opacity:.8}
.pf{display:flex;flex-direction:column;gap:0}
.pfp,.pff{border-radius:%(gap)dpx;padding:%(gap)dpx;display:flex;flex-direction:column;gap:%(gap2)dpx;box-shadow:0 14px 40px rgba(0,0,0,.16)}
.pfp{background:rgba(255,255,255,.92);color:#4a5058}.pff{background:%(primary)s;color:#fff}
.pfa{align-self:center;width:0;height:0;border-left:%(gap)dpx solid transparent;border-right:%(gap)dpx solid transparent;border-top:%(gap)dpx solid %(primary)s;margin:-2px 0}
.pt{font-weight:900;font-size:%(k)dpx;letter-spacing:.12em;text-transform:uppercase;opacity:.9}
.pb{font-weight:800;font-size:%(sub)dpx;line-height:1.18}
.hl.nat{align-self:flex-start;background:rgba(255,255,255,.96);color:#111;font-weight:700;letter-spacing:0;line-height:1.12;padding:%(pp)dpx %(ph)dpx;border-radius:%(gap2)dpx;box-decoration-break:clone}
.natsub{align-self:flex-start;font-weight:700;font-size:%(sub2)dpx;color:#fff;text-shadow:0 2px 10px rgba(0,0,0,.6)}
.who{align-self:flex-start;background:%(whobg)s;color:%(whofg)s;border:%(wholine)s;border-radius:%(gap2)dpx;padding:%(pp)dpx %(ph)dpx;display:flex;flex-direction:column;gap:4px;box-shadow:0 10px 30px rgba(0,0,0,.25)}
.who b{font-weight:900;font-size:%(sub)dpx}.who span{font-weight:700;font-size:%(sub2)dpx;color:%(whosub)s}
.safe.zn .grp{margin-top:%(gap)dpx;margin-bottom:auto}
.safe.zn.z-left .grp,.safe.zn.z-right .grp{margin-top:auto;margin-bottom:auto}
.safe.zn.z-left .orow2,.safe.zn.z-right .orow2{flex-direction:column;align-items:flex-start;gap:%(gap2)dpx}
.safe.zn .orow2 .badge{align-self:flex-start}
.safe.zn .logo{max-width:100%%;object-fit:contain;object-position:left center}
.safe.zn.zc .grp{margin-top:auto;margin-bottom:auto;gap:%(gap2)dpx}
.zrow{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:%(gap2)dpx %(gap)dpx;margin-top:%(gap2)dpx}
.zrow .logo{height:%(logoh2)dpx;flex:none}
.bal{display:flex;justify-content:space-between}
.chip{background:rgba(0,0,0,.62);color:#fff;font-weight:900;font-size:%(k)dpx;letter-spacing:.14em;text-transform:uppercase;padding:%(pp)dpx %(ph)dpx;border-radius:999px}
.half{position:absolute;top:0;bottom:0;background-size:cover;background-position:center}
body.notext *{color:transparent!important;text-shadow:none!important;-webkit-text-fill-color:transparent!important}
body.notext .pvw{display:none}
.hl.nat em,.natsub em{color:inherit;font-style:normal}
.grp.nw{width:%(textw)dpx}
body.tall .grp.ed{margin-top:%(gap)dpx;margin-bottom:auto}
body.wide .grp.ed,body.wide .grp.tl{margin-top:auto;margin-bottom:auto}
body.tall .grp.tl{margin-top:%(gap)dpx;margin-bottom:auto}
.grp.ed{gap:%(gap)dpx;color:#f6f1e7}
.hl.ed{font-family:%(serif)s;font-weight:400;line-height:1.04;letter-spacing:-.01em}
.hl.ed em{font-style:italic;color:%(accent)s}
.grp.ed .kicker{font-family:%(tech)s;font-weight:600;letter-spacing:.3em;font-size:%(k)dpx;color:#f6f1e7;opacity:.92}
.rule{width:%(rulew)dpx;height:2px;background:%(accent)s}
.grp.ed .sub{font-family:%(serif)s;font-style:italic;font-weight:400;font-size:%(sub)dpx;opacity:1}
.clink{align-self:flex-start;font-family:%(tech)s;font-weight:600;font-size:%(sub2)dpx;letter-spacing:.16em;text-transform:uppercase;color:#f6f1e7;border-bottom:2px solid %(accent)s;padding-bottom:8px;display:flex;align-items:center;gap:16px}
.clink .arr:after{content:"\\2192";font-size:1.2em}
.grp.tl{gap:%(gap2)dpx;color:#fff}
.hl.tl{overflow-wrap:normal;word-break:normal;font-family:%(cond)s;font-weight:400;text-transform:uppercase;line-height:.92;letter-spacing:.005em}
.hl.tl em{color:%(accent)s}
.grp.tl .kicker{font-family:%(cond)s;font-weight:400;letter-spacing:.12em;font-size:%(sub)dpx;color:%(accent)s}
.grp.tl .sub{font-family:%(tech)s;font-weight:700;font-size:%(sub2)dpx}
.tbtn{align-self:flex-start;background:%(accent)s;color:%(accent_fg)s;font-family:%(cond)s;text-transform:uppercase;font-size:%(cta)dpx;letter-spacing:.05em;padding:%(ctapv)dpx %(ctaph)dpx;line-height:1}
.grp.co{gap:%(gap)dpx;width:%(textw)dpx;color:#fff;font-family:%(tech)s}
.hl.co{font-family:%(tech)s;font-weight:300;letter-spacing:-.02em;line-height:1.04}
.hl.co em{font-weight:700;color:%(accent)s}
.grp.co .kicker{font-weight:600;letter-spacing:.24em;font-size:%(k)dpx;color:%(accent)s}
.obtn{align-self:flex-start;border:2px solid #fff;color:#fff;font-weight:600;letter-spacing:.14em;text-transform:uppercase;font-size:%(sub2)dpx;padding:%(pp)dpx %(ph)dpx}
.call{position:absolute;left:%(sl)dpx;max-width:%(textw)dpx;display:flex;align-items:baseline;gap:%(gap2)dpx;color:#fff;font-family:%(tech)s;top:0}
.call .cn{font-weight:300;font-size:%(sub)dpx;color:%(accent)s}
.call .ct2{font-weight:500;font-size:%(item_c)dpx;line-height:1.2}
.lines{position:absolute;left:0;top:0;width:%(W)dpx;height:%(H)dpx;pointer-events:none}
.calls{display:flex;flex-direction:column;gap:%(gap2)dpx}
.calls .call{position:static;max-width:none}
.sample{position:absolute;right:%(gap2)dpx;top:%(gap2)dpx;background:rgba(255,255,255,.92);color:#111;font:800 %(foot)dpx Arial,sans-serif;letter-spacing:.08em;text-transform:uppercase;padding:8px 16px;border-radius:999px;z-index:9}
"""


ZONE_LAYOUTS = TOP_LAYOUTS        # words over a picture of a person: these put the whole text block in the empty zone beside the person
ZONE_SIDES = ("left", "right", "top", "bottom")
ZONE_ALPHA = (.46, .66, .82)      # how dark the gradient under the words is: first try, then two stronger tries. The person is never darkened.


def zone_veil(zone: dict, W: int, H: int, safe, boost: int = 0, keep=None) -> str:
    """A soft dark panel under the text zone only. It runs off the canvas where the zone ends at the safe edge and stops, with a soft
    edge, where the subject starts, so the person keeps full brightness. It never grows over a marked box (keep), also not over one
    that sits outside the safe box."""
    a = ZONE_ALPHA[max(0, min(int(boost), 2))]
    x0, y0, x1, y1 = zone["rect"]
    sl, st, sw, sh = safe
    f = round(W * 0.03)
    far = f * 4
    left, top, right, bottom = x0, y0, x1, y1

    def clear(l, t, r, b) -> bool:
        return not any(l < k[2] and r > k[0] and t < k[3] and b > k[1] for k in (keep or []))

    if x0 <= sl + 1 and clear(-far, top, right, bottom):
        left = -far
    if x1 >= sl + sw - 1 and clear(left, top, W + far, bottom):
        right = W + far
    if y0 <= st + 1 and clear(left, -far, right, bottom):
        top = -far
    if y1 >= st + sh - 1 and clear(left, top, right, H + far):
        bottom = H + far
    c = f"rgba(6,10,14,{a})"
    return (f'<div class="veil zv" style="inset:auto;left:{round(left)}px;top:{round(top)}px;width:{round(right - left)}px;height:{round(bottom - top)}px;'
            f'background:{c};box-shadow:0 0 {round(f * 1.2)}px {round(f * .4)}px {c}"></div>')


def _fill(layout, bg_html, photo, primary, accent, ink, bg, W, H, safe, top=False, zone=None, dark_brand=False, boost=0, keep=None):
    """Returns (veil_html, panel_html, base_bg, base_fg, panel_color, kcolor, emcolor)."""
    if layout == "offer" and photo and (zone or dark_brand):
        layout = "photo"            # no color band over a photo: the picture's own dark space carries the words
    if zone and photo and layout in ("photo", "founder"):
        return zone_veil(zone, W, H, safe, boost, keep), "", "#101418", "#ffffff", primary, accent, accent, bg_html
    sl, st, sw, sh = safe
    sb = (st + sh) / H * 100       # safe bottom, in percent of the height
    tall = H / W > 1.6
    dark = "rgba(6,10,14,"
    kcolor, emcolor = accent, accent
    veil, panel = "", ""
    base_bg, base_fg, panel_color = "#101418", "#ffffff", primary
    if top and layout in ("photo", "founder"):
        veil = (f'<div class="veil" style="background:linear-gradient(180deg,{dark}.66) 0%,{dark}.62) 16%,{dark}.28) 30%,{dark}0) 46%,{dark}0) 100%)"></div>')
    elif top and layout == "offer":
        base_bg, base_fg = primary, "#ffffff"
        veil = (f'<div class="veil" style="background:linear-gradient(180deg,{rgba(primary, .94)} 0%,{rgba(primary, .9)} 22%,{rgba(primary, .45)} 36%,{rgba(primary, 0)} 50%,{rgba(primary, 0)} 100%)"></div>')
    elif layout in ("photo", "founder"):
        t0 = st / H * 100 + 12
        z0 = max(sb - 62, t0 + 1); z1 = max(sb - 42, z0 + 3); z2 = max(sb - 24, z1 + 3)
        veil_bg = (f"linear-gradient(180deg,{dark}.5) 0%,{dark}0) {t0:.1f}%,{dark}0) {z0:.1f}%,{dark}.5) {z1:.1f}%,"
                   f"{dark}.86) {z2:.1f}%,{dark}.88) {sb:.1f}%,{dark}{.0 if tall else .88}) {min(sb + 12, 100):.1f}%,{dark}{.0 if tall else .88}) 100%)")
        if not photo:
            bg_html = f'<div class="bgimg" style="background:linear-gradient(160deg,{primary},{ink})"></div>'
        veil = f'<div class="veil" style="background:{veil_bg}"></div>'
    elif layout == "review":
        veil_bg = (f"linear-gradient(180deg,{dark}.62) 0%,{dark}.55) {sb - 55:.1f}%,{dark}.72) {sb:.1f}%,{dark}{.25 if tall else .72}) 100%)")
        if not photo:
            bg_html = f'<div class="bgimg" style="background:linear-gradient(160deg,{primary},{ink})"></div>'
        veil = f'<div class="veil" style="background:{veil_bg}"></div>'
    elif layout in ("offer", "stat") and not (top and layout == "offer"):
        base_bg, base_fg = primary, "#ffffff"
        a, b = (.93, .55) if tall else (.93, .8)
        veil_bg = (f"linear-gradient(180deg,{rgba(primary, .5)} 0%,{rgba(primary, .78)} {st / H * 100:.1f}%,{rgba(primary, a)} {sb - 36:.1f}%,"
                   f"{rgba(primary, a)} {sb:.1f}%,{rgba(primary, b)} 100%)")
        if photo:
            veil = f'<div class="veil" style="background:{veil_bg}"></div>'
        else:
            bg_html = (f'<div class="bgimg" style="background:radial-gradient(90% 60% at 85% 12%,{rgba(accent, .28)},transparent 60%),'
                       f'linear-gradient(165deg,{primary},{ink})"></div>')
    elif layout == "split":
        base_bg, base_fg, panel_color = primary, "#ffffff", primary
        if not photo:
            bg_html = (f'<div class="bgimg" style="background:radial-gradient(80% 50% at 70% 20%,{rgba(accent, .35)},transparent 60%),'
                       f'linear-gradient(160deg,{ink},{primary})"></div>')
        tail = (f",{rgba(primary, 0)} 64%,{rgba(primary, 1)} 80%" if tall else "")
        veil = f'<div class="veil" style="background:linear-gradient(180deg,{dark}.45) 0%,{dark}0) 24%{tail})"></div>'
    elif layout in ("checklist", "thread"):
        base_bg, base_fg = bg, ink
        kcolor, emcolor = primary, primary
        wash = (f"linear-gradient(180deg,{rgba(bg, .25)} 0%,{rgba(bg, .5)} {st / H * 100 + 6:.1f}%,{rgba(bg, .84)} {sb - 46:.1f}%,{rgba(bg, .88)} {sb - 20:.1f}%,"
                f"{rgba(bg, .5 if tall else .86)} {min(sb + 8, 100):.1f}%,{rgba(bg, .08 if tall else .7)} 100%)")
        veil = f'<div class="veil" style="background:{wash}"></div>'
    elif layout in ("compare", "problemfix"):
        base_bg, base_fg = bg, ink
        kcolor, emcolor = primary, primary
        fade_end = 52 if tall else 44
        wash = (f"linear-gradient(180deg,{rgba(bg, 0)} 0%,{rgba(bg, .2)} {fade_end * .45:.1f}%,{rgba(bg, .94)} {fade_end:.1f}%,{rgba(bg, .94)} {sb - 6:.1f}%,"
                f"{rgba(bg, .7 if tall else .96)} {70 if tall else min(sb + 4, 100):.1f}%,{rgba(bg, .97)} {78 if tall else 100:.1f}%,{rgba(bg, .97)} 100%)")
        veil = f'<div class="veil" style="background:{wash}"></div>'
    elif layout in ("editorial", "callout"):
        a0, a1 = (.76, .62) if layout == "editorial" else (.8, .7)
        if tall:
            g = f"linear-gradient(180deg,{dark}{a0}) 0%,{dark}{a1}) 42%,{dark}.4) 50%,{dark}0) 62%,{dark}0) 100%)" if layout == "editorial" else \
                f"linear-gradient(90deg,{dark}{a0}) 0%,{dark}{a1}) 40%,{dark}.3) 58%,{dark}0) 72%)"
        else:
            g = f"linear-gradient(90deg,{dark}{a0}) 0%,{dark}{a1}) 40%,{dark}.35) 58%,{dark}0) 74%)"
        veil = f'<div class="veil" style="background:{g},linear-gradient(180deg,{dark}.45) 0%,{dark}0) 14%)"></div>'
        if not photo:
            bg_html = f'<div class="bgimg" style="background:linear-gradient(160deg,{primary},{ink})"></div>'
    elif layout == "typeled":
        base_bg = primary
        veil = ""
    elif layout == "native":
        veil = f'<div class="veil" style="background:linear-gradient(180deg,{dark}.18) 0%,{dark}0) 30%,{dark}0) 60%,{dark}.3) 100%)"></div>'
        if not photo:
            bg_html = f'<div class="bgimg" style="background:linear-gradient(160deg,{primary},{ink})"></div>'
    elif layout == "beforeafter":
        veil = f'<div class="veil" style="background:linear-gradient(180deg,{dark}.45) 0%,{dark}0) 22%,{dark}0) {sb - 50:.1f}%,{dark}.82) {sb - 18:.1f}%,{dark}.88) 100%)"></div>'
    return veil, panel, base_bg, base_fg, panel_color, kcolor, emcolor, bg_html


def parse_focus(focus: str):
    """"50% 30%" picks the part of the photo that stays in view. "1.4@50% 30%@50% 100%" is zoom, position, zoom point."""
    parts = str(focus or "").split("@")
    if len(parts) == 1:
        return (parts[0] or "50% 38%"), "1", "50% 50%"
    zoom = parts[0] or "1"
    float(zoom)
    pos = parts[1] or "50% 38%"
    return pos, zoom, (parts[2] if len(parts) > 2 else pos)


def build(layout: str, size: tuple[int, int], safe: tuple[int, int, int, int], brand: dict, copy: dict, photo: str, focus: str = "", min_photo: float = 0.44) -> str:
    W, H = size
    u = W / 1440.0
    tall = 1.14 if H / W > 1.6 else 1.0  # 9:16 has room: make the small text bigger
    primary, accent, ink, bg = brand["primary"], brand["accent"], brand["ink"], brand["bg"]
    if layout not in LAYOUTS:
        raise ValueError(f"unknown layout {layout}")
    bg_html = ""
    if layout == "beforeafter":
        bg_html = (f'<div class="half" style="left:0;width:50%;background-image:url(\'{photo}\')"></div>'
                   f'<div class="half" style="left:50%;width:50%;background-image:url(\'{copy.get("_photo2", "")}\')"></div>'
                   '<div style="position:absolute;left:50%;top:0;bottom:0;width:6px;margin-left:-3px;background:#fff"></div>')
    elif photo:
        bg_html = f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>'
    import designs   # imported here because designs needs this module's helpers
    boost = int(copy.get("_boost") or 0)     # set by the renderer when words are hard to read: a darker gradient under the words, plain colours
    zone = copy.get("_zone") if (photo and layout in ZONE_LAYOUTS) else None
    dark_brand = designs.is_dark(brand)
    veil, _panel, base_bg, base_fg, panel_color, kcolor, emcolor, bg_html = _fill(
        layout, bg_html, photo, primary, accent, ink, bg, W, H, safe, bool(copy.get("_top")), zone, dark_brand, boost, copy.get("_keep"))
    scrim = ""
    if boost:
        if zone:
            scrim = ""                      # the zone gradient itself got darker; the rest of the picture is left alone
        else:                               # no marked subject: the old whole-picture scrim is the only safe way to make the words readable
            scrim = f'<div class="veil" style="background:rgba(8,12,10,{.34 if boost == 1 else .56})"></div>' if layout in DARK else ""
        kcolor = emcolor = "#ffffff" if layout in DARK else ink
    zs = 1.0
    if zone:                                # a narrow or short zone gets smaller type, so the list and the button still fit
        zx0, zy0, zx1, zy1 = zone["rect"]
        zs = (max(.8, min(1.0, (zx1 - zx0) / (safe[2] * .62))) if zone["side"] in ("left", "right")
              else max(.8, min(1.0, (zy1 - zy0) / (safe[3] * .55))))
    s = u * tall * zs
    box = copy.get("_box")
    TL = is_tall(W, H)
    prect = photo_rect(layout, W, H)
    if layout == "typeled" and photo:
        bg_html = (f'<div class="bgimg" style="left:{prect[0]}px;top:{prect[1]}px;width:{prect[2]}px;height:{prect[3]}px;right:auto;bottom:auto;inset:auto;'
                   f'left:{prect[0]}px;top:{prect[1]}px;background-image:url(\'{photo}\')"></div>'
                   f'<div style="position:absolute;background:{accent};' + (f'left:0;top:{prect[1] - 10}px;width:{W}px;height:10px' if TL else f'left:{prect[0] - 10}px;top:0;width:10px;height:{H}px') + '"></div>')
    gap_px = round(34 * s)
    if layout in ("editorial", "callout", "typeled") and box and not (TL and layout != "callout"):
        edge = prect[0] if layout == "typeled" else box[0]
        textw = max(300, round(edge - safe[0] - gap_px * 1.2))
    else:
        textw = safe[2]
    pos, zoom, origin = parse_focus(focus)
    vals = dict(
        W=W, H=H, sl=safe[0], st=safe[1], sw=safe[2], sh=safe[3], font=brand["font_css"], fontface=brand["fontface"],
        bg=base_bg, fg=base_fg, accent=accent, accent_fg=brand["accent_fg"], primary=primary, ink=ink, panel=panel_color,
        kcolor=kcolor, emcolor=emcolor, focus=pos, zoom=zoom, origin=origin, wide=(f"{-(1 / float(zoom) - 1) / 2 * 100:.2f}%" if float(zoom) < 1 else "0"),
        gap=round(34 * s), gap2=round(20 * s), logoh=round(90 * s), logoh2=round(70 * s), k=round(36 * s), sub=round(50 * s),
        sub2=round(38 * s), cta=round(58 * s), ctapv=round(30 * s), ctaph=round(64 * s),
        foot=round(30 * s), item=round(52 * s), itembig=round(56 * s), item_c=round(42 * s),
        tick=round(52 * s), tw=max(3, round(8 * u)), big=round(120 * s),
        disc=round(360 * u * (1.06 if tall > 1 else 1)), ring=max(5, round(8 * u)), b13=round(28 * s), b2=round(112 * s),
        textw=textw, serif=SERIF, cond=CONDENSED, tech=TECH, rulew=round(180 * s),
        whobg=(rgba(bg, .84) if dark_brand else "#ffffff"), whofg=(ink if dark_brand else (ink if _luma(ink) < .45 else "#101418")),
        whosub=(rgba(ink, .74) if dark_brand else "#5a6670"), wholine=(f"1px solid {rgba(ink, .26)}" if dark_brand else "0"),
        bn=round(min(300, 1180 / (0.6 * max(len(str(copy.get("stat", ""))), 3))) * s), qpad=round(120 * s), qtop=round(-34 * s), qm=round(96 * s), qm2=round(40 * s), qg=round(84 * s), pp=round(14 * s), ph=round(26 * s), seal=round(42 * s),
    )
    css = CSS % vals
    body = BODIES[layout](copy, {**brand, "_dark": layout in DARK}) if layout in BODIES else ""
    D = None
    if designs.handles(layout, photo):
        D = designs.make(layout, dict(W=W, H=H, s=u * (TALL_TYPE if TL else 1), safe=safe, brand=brand, copy=copy, photo=photo, TL=TL, focus=focus))
        body = D["body"]
        css += D["css"] + f"body{{background:{D['base_bg']};color:{D['base_fg']}}}"
        bg_html, veil = D.get("bg", ""), D.get("veil", "")
        scrim = f'<div class="veil" style="background:rgba(8,12,10,{.34 if boost == 1 else .56})"></div>' if (boost and photo) else ""
        if boost:
            css += ".hl em{color:inherit!important}"
    after = ""
    if "<!--CALLS-->" in body:      # the call-outs and their lines are placed on the canvas, not inside the safe box
        body, after = body.split("<!--CALLS-->")
    if layout in ("editorial", "typeled") and textw < safe[2]:
        body = body.replace('class="grp ed"', 'class="grp ed nw"').replace('class="grp tl"', 'class="grp tl nw"')
    # for the split layout the photo is on top and a solid sheet carries the words
    extra_html, js_split = (D["fields"] if D else ""), "var panel=null,disc=null;"
    if layout == "split":
        pad = round(46 * s)
        radius = round(60 * u)
        sb_px = safe[1] + safe[3]
        if H / W > 1.6:   # 9:16: a floating card that ends at the safe line, the photo shows under it
            bottom_css = f"bottom:{H - sb_px - pad}px;left:{safe[0] - pad}px;right:{safe[0] - pad}px;border-radius:{radius}px;"
        else:             # 4:5 and 1:1: a sheet from the bottom edge
            bottom_css = f"bottom:0;left:0;right:0;border-radius:{radius}px {radius}px 0 0;"
        extra_html = f'<div class="panel" style="{bottom_css}top:{H}px"></div>'
        if copy.get("badge"):
            extra_html += (f'<div class="disc" style="right:{safe[0]}px;top:0">{_inner_badge(copy)}</div>')
        js_split = (f"var panel=document.querySelector('.panel'),disc=document.querySelector('.disc'),PAD={pad},MINTOP={min_photo * H:.0f},DS={vals['disc']};")
    sample = '<div class="sample">Sample ad. Made-up business</div>' if copy.get("_sample") else ""
    sample += _stamp(W, H, str(copy.get("_preview") or ""))
    script = """
<script>
document.fonts.ready.then(function(){
  %(split)s
  var safe=document.querySelector('.safe'), hl=document.querySelector('.hl'), grp=document.querySelector('.grp');
  var SB=%(sb)d, HH=%(H)d;
  function snap(){
    var bn=document.querySelector('.bignum');
    if(bn){var cw=bn.parentElement.clientWidth, mx=+bn.dataset.max; bn.style.fontSize='100px'; var w=bn.getBoundingClientRect().width||1;
      bn.style.fontSize=Math.min(mx,100*cw/w)+'px';}
    document.querySelectorAll('.fld[data-top],.fld[data-bottom]').forEach(function(f){
      var pad=+(f.dataset.pad||0), r;
      if(f.dataset.top){r=document.querySelector(f.dataset.top); if(r) f.style.top=(r.getBoundingClientRect().top-pad)+'px';}
      if(f.dataset.bottomref){r=document.querySelector(f.dataset.bottomref); if(r) f.style.bottom=(HH-(r.getBoundingClientRect().top-(+f.dataset.padb||0)))+'px';}
      if(f.dataset.end==='safe') f.style.bottom=(HH-(SB+pad))+'px';
    });}
  function place(){ if(!panel) return; var gt=grp.getBoundingClientRect().top; panel.style.top=(gt-PAD)+'px';
    if(disc) disc.style.top=Math.max(%(st)d,(gt-PAD-DS*0.8))+'px'; }
  function tooHigh(){ return panel && (grp.getBoundingClientRect().top-PAD < MINTOP); }
  document.querySelectorAll('.dbot').forEach(function(b){      // logo and button do not fit on one row: stack them, logo first
    var c=b.querySelector('.ctawrap'), l=b.querySelector('.logo'); if(!c||!l) return;
    if(b.scrollWidth>b.clientWidth+1||c.getBoundingClientRect().right>b.getBoundingClientRect().right+1||l.getBoundingClientRect().right>c.getBoundingClientRect().left-8) b.classList.add('stack');});
  snap();
  var BOX0=%(box)s, KEEP=%(keep)s, fit=1;
  var ZSIDE='%(zside)s', hlpx=0, need=0, hlrows=0;
  if(hl){var HMAX=+hl.dataset.max*%(u)f, s=HMAX; hl.style.fontSize=s+'px';
    var dropped=false, floor=HMAX*0.6;
    function onBox(){ if(!BOX0) return false; var g=grp.getBoundingClientRect(); return g.bottom>BOX0[1]-12&&g.top<BOX0[3]&&g.right>BOX0[0]-12&&g.left<BOX0[2]; }
    function bad(){return safe.scrollHeight>safe.clientHeight+1||hl.scrollWidth>hl.clientWidth+1||tooHigh()||onBox();}
    hl.style.overflowWrap='normal';      // shrink the headline before a word is ever broken in two
    var SHF=Array.prototype.slice.call(document.querySelectorAll('.shot[data-grow="fit"]')), shk=0, half=HMAX*0.62;
    function fitHL(){
      s=HMAX; hl.style.fontSize=s+'px';
      while(bad()&&s>40){
        if(SHF.length&&s<=half&&shk<10&&!(hl.scrollWidth>hl.clientWidth+1)){shk++;      // the headline is at half size: now the screenshot gives up room, not the words
          SHF.forEach(function(e){e.style.width=Math.floor(e.offsetWidth*.94)+'px';e.style.height=Math.floor(e.offsetHeight*.94)+'px';});continue;}
        s-=3;hl.style.fontSize=s+'px';
        if(!dropped&&s<floor&&document.querySelector('.opt')){dropped=true;document.querySelectorAll('.opt').forEach(function(o){o.style.display='none'});
          s=HMAX;hl.style.fontSize=s+'px';}}}
    function compact(){      // a short, wide band above or under a person: the logo joins the button's row, so its height goes to the headline
      var tp=safe.querySelector('.top'), lg=tp&&tp.querySelector('.logo'), cw=grp.querySelector('.ctawrap'); if(!lg||!cw) return false;
      var row=document.createElement('div'); row.className='zrow'; cw.parentNode.insertBefore(row,cw); row.appendChild(cw); row.appendChild(lg);
      tp.style.display='none'; safe.classList.add('zc'); return true;}
    function lines(){return Math.round(hl.getBoundingClientRect().height/(s*1.02));}
    fitHL();
    if((ZSIDE==='top'||ZSIDE==='bottom')&&(bad()||s<HMAX*0.8)&&compact()) fitHL();
    if((ZSIDE==='left'||ZSIDE==='right')&&!bad()&&lines()>2){      // a narrow column beside a person: two even lines read better than three short ones
      var s0=s, low=Math.max(HMAX*0.42,s0*0.7);
      while(lines()>2&&s-3>=low){s-=3;hl.style.fontSize=s+'px';}
      if(lines()>2){s=s0;hl.style.fontSize=s+'px';}}
    if(hl.scrollWidth>hl.clientWidth+1) hl.style.overflowWrap='';
    if(safe.scrollHeight>safe.clientHeight+1||hl.scrollWidth>hl.clientWidth+1||onBox()) fit=0;
    // a headline that had to shrink this far is not a headline any more: under 60 percent across a band, under 42 percent in a side column
    if(ZSIDE&&s<((ZSIDE==='left'||ZSIDE==='right')?HMAX*0.42:floor)) fit=0;
    hlpx=s; hlrows=lines();
    if(!fit&&(ZSIDE==='top'||ZSIDE==='bottom')){      // how tall the band has to be for these words, with the headline at its smallest allowed size
      var keepS=s; hl.style.fontSize=Math.ceil(floor)+'px'; need=safe.scrollHeight; hl.style.fontSize=keepS+'px';}}
  var SH=Array.prototype.slice.call(document.querySelectorAll('.shot[data-grow]'));
  if(SH.length&&grp.children.length){      // real screenshots take the room the words left over, and never more than the safe box
    var kids=grp.children, ext=kids[kids.length-1].getBoundingClientRect().bottom-kids[0].getBoundingClientRect().top;
    var free=(safe.clientHeight-ext)*0.96, row=document.querySelector('.shots'), sumW=0, maxH=0;
    var fixedW=(parseFloat(getComputedStyle(row).columnGap)||0)*(SH.length-1);
    SH.forEach(function(e){sumW+=e.offsetWidth; maxH=Math.max(maxH,e.offsetHeight); fixedW+=e.parentElement.offsetWidth-e.offsetWidth;});
    var kw=(safe.clientWidth-fixedW-2)/sumW, kh=1+free/maxH;
    SH.forEach(function(e){
      if(e.dataset.grow==='crop'){ if(kh>1.02) e.style.height=Math.floor(e.offsetHeight*kh)+'px'; }
      else { var k=Math.min(kw,kh); if(k>1.02){ e.style.width=Math.floor(e.offsetWidth*k)+'px'; e.style.height=Math.floor(e.offsetHeight*k)+'px'; } }
    });
    if(safe.scrollHeight>safe.clientHeight+1) fit=0;
  }
  snap();place();
  var BOX=%(box)s, CLASH=%(clash)d;
  if(BOX && document.querySelector('.call')){
    var svg=document.getElementById('lines'), NS='http://www.w3.org/2000/svg';
    var lg=document.querySelector('.logo'), floor=lg?lg.getBoundingClientRect().bottom+26:0, prev=0;
    var cs2=Array.prototype.slice.call(document.querySelectorAll('.call')).sort(function(m,n){return (+m.dataset.fy)-(+n.dataset.fy);});
    cs2.forEach(function(c){
      var px=BOX[0]+(+c.dataset.fx)*(BOX[2]-BOX[0]), want=BOX[1]+(+c.dataset.fy)*(BOX[3]-BOX[1])-c.offsetHeight/2;
      var top=Math.max(want,floor,prev+16); c.style.top=top+'px'; prev=top+c.offsetHeight;
      var py=top+c.offsetHeight/2;
      var r=c.getBoundingClientRect(), ln=document.createElementNS(NS,'line');
      ln.setAttribute('x1',r.right+16);ln.setAttribute('y1',py);ln.setAttribute('x2',px);ln.setAttribute('y2',py);
      ln.setAttribute('stroke','#fff');ln.setAttribute('stroke-width',2);svg.appendChild(ln);
      var dt=document.createElementNS(NS,'circle');dt.setAttribute('cx',px);dt.setAttribute('cy',py);dt.setAttribute('r',8);dt.setAttribute('fill','%(accent)s');dt.setAttribute('stroke','#fff');dt.setAttribute('stroke-width',2);svg.appendChild(dt);});
  }
  function rects(e){var out=[],rg=document.createRange();rg.selectNodeContents(e);
    Array.prototype.forEach.call(rg.getClientRects(),function(q){if(q.width>1&&q.height>1)out.push(q);});
    var cs=getComputedStyle(e), bgc=cs.backgroundColor.match(/[\\d.]+/g)||[];
    if((bgc.length<4||+bgc[3]>0.05)&&cs.backgroundColor!=='rgba(0, 0, 0, 0)'||parseFloat(cs.borderTopWidth)>0){out.push(e.getBoundingClientRect());}
    if(!out.length&&/^(img|svg)$/i.test(e.tagName)){out.push(e.getBoundingClientRect());}
    return out;}
  var r=safe.getBoundingClientRect(), out=0, which=[], hits=[], texts=[], onshot=[];
  var SHOTS=Array.prototype.map.call(document.querySelectorAll('.shotf'),function(f){return f.getBoundingClientRect();});
  SHOTS.forEach(function(q){if(q.left<r.left-1||q.right>r.right+1||q.top<r.top-1||q.bottom>r.bottom+2){out++;which.push('screenshot:'+Math.round(q.left-r.left)+','+Math.round(q.top-r.top)+','+Math.round(r.right-q.right)+','+Math.round(r.bottom-q.bottom));}});
  document.querySelectorAll('.t,.logo').forEach(function(e){var b=e.getBoundingClientRect(); if(!b.width&&!b.height) return;
    var nm=((e.className&&e.className.baseVal===undefined?e.className:'logo')+'').split(' ')[0]||'logo';
    if(b.left<r.left-1||b.right>r.right+1||b.top<r.top-1||b.bottom>r.bottom+2){out++;which.push(nm+':'+Math.round(b.left-r.left)+','+Math.round(b.top-r.top)+','+Math.round(r.right-b.right)+','+Math.round(r.bottom-b.bottom));}
    if(BOX){rects(e).forEach(function(q){if(q.left<BOX[2]+10&&q.right>BOX[0]-10&&q.top<BOX[3]+10&&q.bottom>BOX[1]-10) hits.push(nm);});}
    KEEP.forEach(function(K){rects(e).forEach(function(q){if(q.left<K[2]&&q.right>K[0]&&q.top<K[3]&&q.bottom>K[1]&&hits.indexOf(nm)<0) hits.push(nm);});});
    SHOTS.forEach(function(q){if(b.left<q.right&&b.right>q.left&&b.top<q.bottom&&b.bottom>q.top&&onshot.indexOf(nm)<0) onshot.push(nm);});
    if(CLASH&&e.classList.contains('t')&&!e.querySelector('.t')) texts.push([nm,rects(e).map(function(q){var d=q.height*0.18;return {left:q.left,right:q.right,top:q.top+d,bottom:q.bottom-d};})]);});
  var clash=[];
  if(CLASH){for(var i=0;i<texts.length;i++)for(var j=i+1;j<texts.length;j++){var A=texts[i][1],B=texts[j][1],hit=false;
    A.forEach(function(p){B.forEach(function(q){if(p.left<q.right&&p.right>q.left&&p.top<q.bottom&&p.bottom>q.top)hit=true;});});
    if(hit)clash.push(texts[i][0]+'/'+texts[j][0]);}}
  var items=[], tw=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT);
  while(tw.nextNode()){var n=tw.currentNode, p=n.parentElement; if(!n.nodeValue.trim()||!p||!p.closest('.t')||p.closest('script,style')) continue;
    var cs=getComputedStyle(p), op=1, el=p; while(el&&el!==document.documentElement){op*=parseFloat(getComputedStyle(el).opacity);el=el.parentElement;}
    var rg=document.createRange(); rg.selectNodeContents(n); var q=rg.getBoundingClientRect(); if(q.width<2||q.height<2) continue;
    var tc=p.closest('.t'); items.push({t:n.nodeValue.trim().slice(0,28),x:q.left,y:q.top,w:q.width,h:q.height,c:cs.color,fs:parseFloat(cs.fontSize),fw:+cs.fontWeight||400,o:op,k:((tc.className||'')+'').split(' ')[0],e:p.closest('em')?1:0});}
  var bd=document.querySelector('.band'), bandH=HH-SB, cov=0;
  if(bd){bd.style.display='none';   // the band carries on the color the card ends with, just above the safe line
    var under=document.elementsFromPoint(Math.round(window.innerWidth*0.75),SB-3).filter(function(e){var b=getComputedStyle(e).backgroundColor;return !e.closest('.safe')&&b&&b!=='rgba(0, 0, 0, 0)'&&b.slice(-4)!==', 0)';});
    if(under.length) bd.style.setProperty('--bt',getComputedStyle(under[0]).backgroundColor);
    bd.style.display='';}
  if(bd&&bandH>0){var bb=bd.getBoundingClientRect(); cov=Math.max(0,Math.min(bb.bottom,HH)-Math.max(bb.top,SB))*Math.min(bb.width,window.innerWidth)/(bandH*window.innerWidth);}
  document.body.dataset.band=cov.toFixed(3);
  document.body.dataset.items=JSON.stringify(items);
  document.body.dataset.hit=hits.join(' '); document.body.dataset.clash=clash.join(' '); document.body.dataset.onshot=onshot.join(' ');
  document.body.dataset.which=which.join(' ');
  document.body.dataset.hlpx=Math.round(hlpx); document.body.dataset.hlrows=hlrows; document.body.dataset.need=Math.round(need); document.body.dataset.compact=safe.classList.contains('zc')?1:0;
  document.body.dataset.fit=fit; document.body.dataset.outside=out; if(location.search.indexOf('notext')>-1) document.body.classList.add('notext'); document.body.dataset.ready=1;
});
</script>""" % {"u": u * ((TALL_TYPE if TL else 1) if D else tall), "split": js_split, "st": safe[1], "box": (json.dumps([round(v) for v in box]) if box else "null"),
               "keep": json.dumps([[round(v) for v in b] for b in (copy.get("_keep") or [])]), "sb": safe[1] + safe[3], "H": H, "zside": (zone["side"] if (zone and not D) else ""), "clash": 1 if layout in ("editorial", "typeled", "callout") else 0, "accent": accent}
    if brand.get("head_css"):
        import brandkit
        css += brandkit.brand_css(brand)
    page_bg = D["base_bg"] if D else base_bg
    zone_cls, zone_style = "", ""
    if zone and not D:                      # the whole text block (logo and words) lives inside the empty zone beside the subject
        zone_cls = f' zn z-{zone["side"]}'
        zone_style = f' style="left:{round(zx0)}px;top:{round(zy0)}px;width:{round(zx1 - zx0)}px;height:{round(zy1 - zy0)}px"'
    band = _band(W, H, safe, brand, copy, photo, page_bg, (D or {}).get("band", "")) if TL else ""
    return (f'<!doctype html><html><head><meta charset="utf-8"><style>{css}</style></head><body class="{"tall" if TL else "wide"}" data-bg="{page_bg}">'
            f'{bg_html}{veil}{scrim}{extra_html}{band}<div class="safe{" np" if (not photo and not D and layout not in ("beforeafter",)) else ""}{" tp" if (copy.get("_top") and not zone) else ""}{zone_cls}"{zone_style}>{body}</div>{after}{sample}{script}</body></html>')


def _stamp(W: int, H: int, text: str) -> str:
    """The PREVIEW mark: a bar across the top edge and the same words repeated faintly over the whole picture, so it cannot be
    cropped away. It is not ad copy, so it carries no class the checks read, and it is hidden while the background is measured."""
    if not text:
        return ""
    line = esc(text + ". NOT FOR LAUNCH")
    bar_h, fs = round(H * 0.05), round(W * 0.03)
    rows = "".join(f'<div style="white-space:nowrap;font:900 {round(W * 0.05)}px/2.6 Arial,sans-serif;letter-spacing:.06em">{(esc(text) + " &nbsp; ") * 6}</div>' for _ in range(14))
    return (f'<div class="pvw" aria-hidden="true" style="position:absolute;inset:0;z-index:9;overflow:hidden;pointer-events:none">'
            f'<div style="position:absolute;left:-40%;top:-20%;width:180%;transform:rotate(-24deg);color:rgba(255,255,255,.17);text-shadow:0 0 3px rgba(0,0,0,.35)">{rows}</div>'
            f'<div style="position:absolute;left:0;right:0;top:0;height:{bar_h}px;background:#e6007e;color:#fff;display:flex;align-items:center;justify-content:center;'
            f'font:900 {fs}px/1 Arial,sans-serif;letter-spacing:.08em">{line}</div></div>')


BAND_PATTERNS = ("rings",)      # advertiser.json brand.design.pattern: the only drawn band pattern. Anything else: plain background and a glow
TALL_TYPE = 1.12      # 9:16 cards start with larger type; the fit loop scales the headline down when it must


def _echo(copy) -> str:
    """The word or number the band repeats as a large outline: the price, the stat, a quote mark or the highlighted word."""
    big = str((copy.get("badge") or {}).get("big") or copy.get("stat") or "").strip()
    if big:
        return big
    if copy.get("proof") or copy.get("quote"):
        return "\u201c"
    m = re.search(r"\*([^*]+)\*", str(copy.get("headline", "")))
    return m.group(1).split()[0] if m else ""


def _band(W, H, safe, brand, copy, photo, page_bg, filled="") -> str:
    """The 9:16 area under the safe box. Reels covers it, so it holds nothing a person must read, but it is never left flat:
    the advertiser's photo faded into the card, or a brand pattern drawn in code that carries the card down. Decorative only."""
    top = safe[1] + safe[3]
    bh = H - top
    attrs = f'class="band" aria-hidden="true" style="--bt:{page_bg};position:absolute;left:0;right:0;top:{top}px;bottom:0;z-index:1;overflow:hidden;pointer-events:none'
    if (photo or filled) and filled != "pattern":
        return f'<div {attrs}"></div>'      # the picture or the native screen already runs the full height
    bphoto = (copy.get("_band_photo") or "") if filled != "pattern" else ""
    if bphoto:
        return (f'<div {attrs}"><div style="position:absolute;inset:0;background:url(\'{bphoto}\') center/cover no-repeat"></div>'
                f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,var(--bt) 0%,color-mix(in srgb,var(--bt) 82%,transparent) 20%,'
                f'color-mix(in srgb,var(--bt) 22%,transparent) 60%,color-mix(in srgb,var(--bt) 8%,transparent) 100%)"></div></div>')
    acc, pri = brand["accent"], brand["primary"]
    fg = "#ffffff" if _luma(page_bg) < 0.5 else "#111111"
    if str((brand.get("design") or {}).get("pattern") or "").strip().lower() not in BAND_PATTERNS:
        # The brand's own background carries on, with one soft glow. No drawn shapes: a ring or a dot reads as clip art on most brands.
        gw, gh = round(W * 1.5), round(bh * 1.04)        # the glow fades to nothing before the top of the band, so no line shows where the band starts
        return (f'<div {attrs};background:var(--bt)"><div style="position:absolute;left:{round(W / 2 - gw / 2)}px;top:{round(bh * .58 - gh / 2)}px;width:{gw}px;'
                f'height:{gh}px;background:radial-gradient(closest-side,{rgba(pri, .26 if _luma(page_bg) < 0.5 else .12)},{rgba(pri, 0)})"></div></div>')
    ring = round(W * 0.95)
    echo = _echo(copy)
    efs = round(min(bh * 0.95, W * 1.5 / max(1, len(echo)))) if echo else 0
    logo = brand.get("logo_light_url") if _luma(page_bg) < 0.5 else brand.get("logo_url")
    parts = [
        f'<div style="position:absolute;inset:0;background:linear-gradient(180deg,{rgba(pri, 0)} 0%,{rgba(pri, .28)} 100%)"></div>',
        f'<div style="position:absolute;left:{-round(W * .38)}px;top:{round(bh * .30)}px;width:{ring}px;height:{ring}px;border-radius:50%;'
        f'border:{round(W * .035)}px solid {rgba(acc, .85)};box-sizing:border-box"></div>',
        f'<div style="position:absolute;left:{round(W * .30)}px;top:{round(bh * .16)}px;width:{round(W * .09)}px;height:{round(W * .09)}px;border-radius:50%;background:{acc}"></div>',
        f'<div style="position:absolute;left:0;right:0;top:0;height:{max(4, round(W * .006))}px;background:{rgba(fg, .14)}"></div>',
    ]
    if echo:
        parts.append(f'<div style="position:absolute;right:{-round(W * .03)}px;bottom:{-round(efs * .22)}px;font:900 {efs}px/1 {brand.get("head_css") or brand["font_css"]};'
                     f'letter-spacing:-.04em;white-space:nowrap;color:transparent;-webkit-text-stroke:{max(3, round(W * .004))}px {rgba(fg, .30)}">{esc(echo)}</div>')
    elif logo:
        parts.append(f'<img src="{logo}" style="position:absolute;right:{-round(W * .08)}px;bottom:{-round(bh * .12)}px;height:{round(bh * .8)}px;opacity:.12">')
    return f'<div {attrs};background:var(--bt)">' + "".join(parts) + "</div>"


def _luma(h: str) -> float:
    h = h.lstrip("#")
    if len(h) != 6:
        return 0.0
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def _inner_badge(copy) -> str:
    badge = copy.get("badge") or {}
    return (f'<span class="b1 t">{esc(badge.get("top", ""))}</span><span class="b2 t">{esc(badge.get("big", ""))}</span>'
            f'<span class="b3 t">{esc(badge.get("bottom", ""))}</span>')
