"""Section components for jah-ads-landing-page. Our own code, no third-party source.

Each component is a function  fn(props: dict, ctx: Ctx) -> str  that returns one HTML section.
A page is a list of sections in page.json:  {"c": "faq", ...props}.  Swap, reorder or delete any section by editing that list.
The look (type, colour, photo treatment) comes from the template's style.css, not from here.
"""
from __future__ import annotations

import html
import json
import re

REG = {}


def comp(name):
    def deco(fn):
        REG[name] = fn
        return fn
    return deco


def e(t) -> str:
    """Escape text. *word* becomes <em>word</em>."""
    s = html.escape(str(t if t is not None else ""), quote=True)
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", s)


def attr(t) -> str:
    return html.escape(str(t), quote=True)


class Ctx:
    """What a component may use: the brand, the rendered form, an image helper and the page mode."""

    def __init__(self, brand, form_html, img_fn, sample, checkout_url=""):
        self.brand, self.form, self.img, self.sample, self.checkout_url = brand, form_html, img_fn, sample, checkout_url

    def tel(self):
        return "tel:" + re.sub(r"[^\d+]", "", self.brand.get("phone", ""))

    def tag(self):
        return '<span class="stag">Sample</span>' if self.sample else ""


def sec(cls, inner, p=None, wide=False):
    p = p or {}
    ident = f' id="{attr(p["id"])}"' if p.get("id") else ""
    v = f' v-{attr(p["v"])}' if p.get("v") else ""
    return f'<section class="sec {cls}{v}"{ident}><div class="w">{inner}</div></section>'


def head(p, kicker_key="kicker"):
    k = f'<p class="kicker">{e(p[kicker_key])}</p>' if p.get(kicker_key) else ""
    h = f'<h2>{e(p["title"])}</h2>' if p.get("title") else ""
    s = f'<p class="lede">{e(p["lede"])}</p>' if p.get("lede") else ""
    return f'<header class="sec-h">{k}{h}{s}</header>'


def bullets(items, cls="ticks"):
    return f'<ul class="{cls}">' + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>" if items else ""


def proofline(p):
    return f'<p class="proofline">{e(p["proof_line"])}</p>' if p.get("proof_line") else ""


# ------------------------------------------------------------------ heroes (one per template)

def _fig(p, ctx, cls="hero-fig", sizes="(min-width:900px) 46vw, 100vw", eager=True):
    im = p.get("image")
    if not im:
        return ""
    cap = f'<figcaption class="chip">{e(p["caption"])}</figcaption>' if p.get("caption") else ""
    return f'<figure class="{cls}">{ctx.img(im, sizes=sizes, eager=eager)}{cap}</figure>'


def _cta_row(p, ctx):
    if ctx.form:
        return f'<div class="formwrap">{ctx.form}</div>'
    if ctx.checkout_url:
        return f'<a class="btn" href="{attr(ctx.checkout_url)}">{e(p.get("cta_label", "Buy now"))}</a>'
    return ""


@comp("hero.quote")
def hero_quote(p, ctx):
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy">'
            f'<p class="eyebrow">{e(p.get("eyebrow", ""))}</p><h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'{_cta_row(p, ctx)}{bullets(p.get("bullets"))}{proofline(p)}</div>{_fig(p, ctx)}</div></section>')


@comp("hero.visit")
def hero_visit(p, ctx):
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy">'
            f'<p class="eyebrow">{e(p.get("eyebrow", ""))}</p><h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'{_cta_row(p, ctx)}<p class="or">Prefer to talk? <a href="{ctx.tel()}">Call {e(ctx.brand.get("phone", ""))}</a></p>{proofline(p)}</div>'
            f'{_fig(p, ctx, "hero-fig arch")}</div></section>')


@comp("hero.quiz")
def hero_quiz(p, ctx):
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy">'
            f'<p class="eyebrow">{e(p.get("eyebrow", ""))}</p><h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'{_fig(p, ctx, "hero-fig sticker", "(min-width:900px) 30vw, 70vw")}{proofline(p)}</div>'
            f'<div class="quiz-card">{ctx.form}</div></div></section>')


@comp("hero.poster")
def hero_poster(p, ctx):
    stats = "".join(f"<li><b>{e(s['n'])}</b><span>{e(s['l'])}</span></li>" for s in p.get("stats", []))
    return (f'<section class="hero">{_fig(p, ctx, "hero-bg", "100vw")}<div class="w hero-over"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p></div>'
            f'<div class="w"><div class="formbar">{ctx.form}</div></div>'
            f'{"<ul class=statrow>" + stats + "</ul>" if stats else ""}</section>')


@comp("hero.statement")
def hero_statement(p, ctx):
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy">'
            f'<p class="eyebrow">{e(p.get("eyebrow", ""))}</p><h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'{bullets(p.get("bullets"), "rules")}{proofline(p)}{_fig(p, ctx, "hero-fig desk", "(min-width:900px) 44vw, 100vw")}</div><aside class="intake" aria-label="Free consultation request">{ctx.form}</aside></div></section>')


@comp("hero.product")
def hero_product(p, ctx):
    bundles = ""
    if p.get("bundles"):
        rows = ""
        for i, b in enumerate(p["bundles"]):
            sav = f'<i class="save">{e(b["save"])}</i>' if b.get("save") else ""
            rows += (f'<label class="bundle"><input type="radio" name="bundle" value="{attr(b["id"])}" data-price="{attr(b.get("price", ""))}"{" checked" if i == 0 else ""}>'
                     f'<span class="bundle-b"><b>{e(b["name"])}</b>{sav}<small>{e(b.get("note", ""))}</small><em>{e(b["price"])}</em></span></label>')
        bundles = f'<fieldset class="bundles"><legend>Choose a size</legend>{rows}</fieldset>'
    return (f'<section class="hero"><div class="w hero-grid">{_fig(p, ctx, "hero-fig tile", "(min-width:900px) 50vw, 100vw")}'
            f'<div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p><h1>{e(p["headline"])}</h1>'
            f'<p class="price"><b>{e(p.get("price", ""))}</b><span>{e(p.get("unit_price", ""))}</span></p>'
            f'<p class="sub">{e(p.get("sub", ""))}</p>{bundles}'
            f'<a class="btn" id="start" href="{attr(ctx.checkout_url or "#")}"{" data-browser-event=" + chr(34) + attr(getattr(ctx, "browser_event", "")) + chr(34) if getattr(ctx, "browser_event", "") else ""}>{e(p.get("cta_label", "Add to cart"))}</a>'
            f'<p class="fineline">{e(p.get("fine", ""))}</p>{bullets(p.get("bullets"))}{proofline(p)}</div></div></section>')


def _board(m):
    b = m["board"]
    times = "".join(f"<i>{e(t)}</i>" for t in b.get("times", []))
    rows = ""
    for crew in b.get("crews", []):
        jobs = "".join(f'<div class="b-job tone-{attr(j.get("tone", "a"))}" style="--s:{int(j["s"])};--l:{int(j["l"])}"><b>{e(j["t"])}</b><small>{e(j.get("where", ""))}</small></div>' for j in crew.get("jobs", []))
        rows += f'<div class="b-row"><span class="b-crew">{e(crew["name"])}</span><div class="b-track">{jobs}</div></div>'
    c = b.get("card", {})
    card = "".join(f"<li><span>{e(k)}</span><b>{e(v)}</b></li>" for k, v in c.get("rows", []))
    msgs = "".join(f'<p class="{"out" if x.get("out") else "in"}">{e(x["text"])}</p>' for x in b.get("sms", {}).get("msgs", []))
    return (f'<div class="mock board" role="img" aria-label="{attr(m.get("alt", "Illustration of a job schedule board"))}">'
            f'<div class="b-head"><b>{e(b.get("day", ""))}</b><span class="b-pill">{e(b.get("summary", ""))}</span></div>'
            f'<div class="b-times"><span></span><div>{times}</div></div><div class="b-rows">{rows}</div>'
            f'<div class="b-card"><p class="b-ct">{e(c.get("title", ""))}</p><ul>{card}</ul></div>'
            f'<div class="sms"><p class="sms-h">{e(b.get("sms", {}).get("from", ""))}</p>{msgs}</div></div>')


@comp("hero.app")
def hero_app(p, ctx):
    m = p.get("mock", {})
    if m.get("board"):
        mock = _board(m)
        return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
                f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>{_cta_row(p, ctx)}{proofline(p)}</div>{mock}</div></section>')
    side = "".join(f'<li{" class=on" if i == 0 else ""}>{e(x)}</li>' for i, x in enumerate(m.get("nav", [])))
    bars = "".join(f'<i style="--h:{h}%"></i>' for h in m.get("bars", []))
    rows = "".join(f"<li><span>{e(a)}</span><b>{e(b)}</b></li>" for a, b in m.get("rows", []))
    mock = (f'<div class="mock" role="img" aria-label="{attr(m.get("alt", "Illustration of the app"))}"><ul class="m-side">{side}</ul>'
            f'<div class="m-main"><p class="m-t">{e(m.get("title", ""))}</p><div class="m-bars">{bars}</div><ul class="m-rows">{rows}</ul></div></div>')
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>{_cta_row(p, ctx)}{proofline(p)}</div>{mock}</div></section>')


@comp("hero.event")
def hero_event(p, ctx):
    d = p.get("when", {})
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'<dl class="when"><div><dt>Date</dt><dd>{e(d.get("date", ""))}</dd></div><div><dt>Time</dt><dd>{e(d.get("time", ""))}</dd></div>'
            f'<div><dt>Where</dt><dd>{e(d.get("where", ""))}</dd></div></dl>{proofline(p)}</div>'
            f'<div class="reg"><h2 class="reg-t">{e(p.get("form_title", "Save your seat"))}</h2>{ctx.form}</div>{_fig(p, ctx, "hero-fig duo", "(min-width:900px) 50vw, 100vw")}</div></section>')


@comp("hero.voucher")
def hero_voucher(p, ctx):
    o = p.get("offer", {})
    badge = f'<div class="badge" aria-hidden="true"><b>{e(o.get("big", ""))}</b><span>{e(o.get("small", ""))}</span></div>' if o else ""
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'<div class="coupon"><p class="coupon-t">{e(p.get("coupon_title", "Your voucher"))}</p>{ctx.form}</div>{proofline(p)}</div>'
            f'<div class="hero-fig plate">{_fig(p, ctx, "plate-img", "(min-width:900px) 44vw, 90vw")}{badge}</div></div></section>')


# ------------------------------------------------------------------ the middle sections

@comp("ticker")
def ticker(p, ctx):
    return f'<section class="ticker" aria-label="At a glance"><div class="w"><ul>' + "".join(f"<li>{e(i)}</li>" for i in p["items"]) + "</ul></div></section>"


@comp("steps")
def steps(p, ctx):
    items = "".join(f'<li><h3>{e(s["t"])}</h3><p>{e(s.get("d", ""))}</p></li>' for s in p["items"])
    return sec("steps", head(p) + f'<ol class="step-list">{items}</ol>', p)


@comp("agenda")
def agenda(p, ctx):
    items = "".join(f'<li><time>{e(s.get("time", ""))}</time><div><h3>{e(s["t"])}</h3><p>{e(s.get("d", ""))}</p></div></li>' for s in p["items"])
    return sec("agenda", head(p) + f'<ol class="agenda-list">{items}</ol>', p)


@comp("features")
def features(p, ctx):
    items = "".join(f'<li><h3>{e(s["t"])}</h3><p>{e(s.get("d", ""))}</p>{"<b class=right>" + e(s["r"]) + "</b>" if s.get("r") else ""}</li>' for s in p["items"])
    return sec("features", head(p) + f'<ol class="rows">{items}</ol>', p)


@comp("tabs")
def tabs(p, ctx):
    n = p["items"]
    radios = "".join(f'<input class="tab-r" type="radio" name="tabs" id="tab{i}" {"checked" if i == 0 else ""}>' for i in range(len(n)))
    labels = "".join(f'<label for="tab{i}">{e(t["label"])}</label>' for i, t in enumerate(n))
    panes = "".join(f'<div class="pane" data-i="{i}"><h3>{e(t["title"])}</h3><p>{e(t["text"])}</p>{bullets(t.get("points"))}</div>' for i, t in enumerate(n))
    return sec("tabs", head(p) + f'<div class="tabbox">{radios}<div class="tab-l">{labels}</div><div class="panes">{panes}</div></div>', p)


def _quote(q, ctx):
    who = f'<footer><b>{e(q.get("who", ""))}</b> {e(q.get("where", ""))}</footer>'
    return f'<blockquote><p>{e(q["q"])}</p>{who}{ctx.tag()}</blockquote>'


@comp("proof.band")
def proof_band(p, ctx):
    big = (f'<div class="score"><b>{e(p["rating"])}</b><span>{e(p.get("rating_label", ""))}</span><small>{e(p.get("source", ""))}</small></div>' if p.get("rating") else "")
    qs = "".join(_quote(q, ctx) for q in p.get("quotes", []))
    return sec("proof", head(p) + f'<div class="proof-grid">{big}<div class="quotes">{qs}</div></div>', p)


@comp("proof.stats")
def proof_stats(p, ctx):
    items = "".join(f'<li><b>{e(s["n"])}</b><span>{e(s["l"])}</span></li>' for s in p["items"])
    note = f'<p class="note">{e(p["note"])}</p>' if p.get("note") else ""
    return sec("stats", head(p) + f'<ul class="stat-list">{items}</ul>{note}', p)


@comp("proof.credentials")
def proof_creds(p, ctx):
    items = "".join(f'<li><b>{e(s["t"])}</b><span>{e(s.get("d", ""))}</span></li>' for s in p["items"])
    return sec("creds", head(p) + f'<ul class="cred-list">{items}</ul>', p)


@comp("tiles")
def tiles(p, ctx):
    items = "".join(f'<li><h3>{e(s["t"])}</h3><p>{e(s.get("d", ""))}</p></li>' for s in p["items"])
    return sec("tiles", head(p) + f'<ul class="tile-list">{items}</ul>', p)


@comp("comparison")
def comparison(p, ctx):
    cols = p["cols"]
    th = "".join(f"<th scope=col{' class=us' if i == 0 else ''}>{e(c)}</th>" for i, c in enumerate(cols))
    rows = ""
    for r in p["rows"]:
        cells = ""
        for i, v in enumerate(r["v"]):
            txt = ("Yes" if v is True else "No" if v is False else e(v))
            mark = "yes" if v is True else "no" if v is False else "txt"
            cells += f'<td class="{mark}{" us" if i == 0 else ""}">{txt}</td>'
        rows += f'<tr><th scope=row>{e(r["l"])}</th>{cells}</tr>'
    note = f'<p class="note">{e(p["note"])}</p>' if p.get("note") else ""
    return sec("compare", head(p) + f'<div class="tbl"><table><thead><tr><td></td>{th}</tr></thead><tbody>{rows}</tbody></table></div>{note}', p)


@comp("gallery")
def gallery(p, ctx):
    figs = ""
    for g in p["images"]:
        cap = f'<figcaption>{e(g["caption"])}</figcaption>' if g.get("caption") else ""
        figs += f'<figure class="g-{attr(g.get("span", "1"))}">{ctx.img(g, sizes="(min-width:900px) 33vw, 90vw", eager=False)}{cap}</figure>'
    note = f'<p class="note">{e(p["note"])}</p>' if p.get("note") else ""
    return sec("gallery", head(p) + f'<div class="gal">{figs}</div>{note}', p)


@comp("calculator")
def calculator(p, ctx):
    ins = ""
    for i in p["inputs"]:
        if i["type"] == "range":
            ins += (f'<label class="calc-f">{e(i["label"])}<span class="rv" data-for="{attr(i["id"])}">{e(i.get("default", i["min"]))}</span>'
                    f'<input type="range" id="c_{attr(i["id"])}" min="{i["min"]}" max="{i["max"]}" step="{i.get("step", 1)}" value="{i.get("default", i["min"])}"></label>')
        else:
            opts = "".join(f'<option value="{attr(k)}">{e(k)}</option>' for k in i["options"])
            ins += f'<label class="calc-f">{e(i["label"])}<select id="c_{attr(i["id"])}">{opts}</select></label>'
    cfg = json.dumps({"base": p.get("base", 0), "terms": p["terms"], "spread": p.get("spread", 0.15), "round": p.get("round", 50)}, separators=(",", ":"))
    return sec("calc", head(p) + f'<div class="calc" data-calc=\'{attr(cfg)}\'><div class="calc-in">{ins}</div>'
               f'<div class="calc-out" aria-live="polite"><p>{e(p.get("result_label", "Typical range"))}</p><b class="calc-n">-</b>'
               f'<small>{e(p.get("note", "A rough guide, not a quote."))}</small><a class="btn" href="#start">{e(p.get("cta", "Get my exact price"))}</a></div></div>', p)


@comp("pricing")
def pricing(p, ctx):
    cards = ""
    for pl in p["plans"]:
        items = "".join(f"<li>{e(i)}</li>" for i in pl.get("items", []))
        cards += (f'<article class="plan{" feat" if pl.get("featured") else ""}"><h3>{e(pl["name"])}</h3><p class="amt"><b>{e(pl["price"])}</b><span>{e(pl.get("per", ""))}</span></p>'
                  f'<ul>{items}</ul><a class="btn{" ghost" if not pl.get("featured") else ""}" href="#start">{e(pl.get("cta", "Choose"))}</a></article>')
    return sec("pricing", head(p) + f'<div class="plans">{cards}</div>', p)


@comp("team")
def team(p, ctx):
    cards = ""
    for m in p["people"]:
        ph = ctx.img(m["image"], sizes="(min-width:900px) 22vw, 60vw", eager=False) if m.get("image") else f'<span class="mono">{e("".join(w[0] for w in m["name"].split()[:2]))}</span>'
        cards += f'<article class="person"><div class="ph">{ph}</div><h3>{e(m["name"])}</h3><p class="role">{e(m.get("role", ""))}</p><p>{e(m.get("bio", ""))}</p></article>'
    return sec("team", head(p) + f'<div class="people">{cards}</div>', p)


@comp("schedule")
def schedule(p, ctx):
    rows = "".join(f'<div class="day"><h3>{e(d["day"])}</h3><ul>' + "".join(f'<li><time>{e(i["time"])}</time><span>{e(i["name"])}</span></li>' for i in d["items"]) + "</ul></div>" for d in p["days"])
    return sec("schedule", head(p) + f'<div class="days">{rows}</div>', p)


@comp("info")
def info(p, ctx):
    rows = "".join(f'<div><dt>{e(r["l"])}</dt><dd>{e(r["v"])}</dd></div>' for r in p["rows"])
    link = f'<a class="btn ghost" href="{attr(p["map_link"])}">Open in maps</a>' if p.get("map_link") else ""
    return sec("info", head(p) + f'<dl class="facts">{rows}</dl>{link}', p)


@comp("faq")
def faq(p, ctx):
    items = "".join(f'<details><summary>{e(q["q"])}</summary><p>{e(q["a"])}</p></details>' for q in p["items"])
    return sec("faq", head(p) + f'<div class="faq-list">{items}</div>', p)


@comp("cta")
def cta(p, ctx):
    ph = f'<a class="call-l" href="{ctx.tel()}">or call {e(ctx.brand.get("phone", ""))}</a>' if p.get("call", True) and ctx.brand.get("phone") else ""
    return sec("cta", f'<h2>{e(p["headline"])}</h2><p>{e(p.get("sub", ""))}</p><div class="cta-row"><a class="btn" href="#start">{e(p.get("label", "Get started"))}</a>{ph}</div>', p)


@comp("disclaimer")
def disclaimer(p, ctx):
    items = "".join(f"<li>{e(i)}</li>" for i in p["items"])
    return f'<section class="sec disc"><div class="w"><h2>{e(p.get("title", "Important"))}</h2><ul>{items}</ul></div></section>'


def sticky(brand, mode, label, ctx):
    """Fixed bar at the bottom of a phone screen. mode: phone, cta or both."""
    if not mode:
        return ""
    call = f'<a class="s-call" href="{ctx.tel()}"><span class="vh">Call </span>{e(brand.get("phone", ""))}</a>' if mode in ("phone", "both") and brand.get("phone") else ""
    go = f'<a class="s-go" href="#start">{e(label or "Get started")}</a>' if mode in ("cta", "both") else ""
    return f'<nav class="sticky" aria-label="Quick actions">{call}{go}</nav>'


# ------------------------------------------------------------------ donate and app templates (CSS and SVG only, no card details are taken)

@comp("hero.donate")
def hero_donate(p, ctx):
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>{_fig(p, ctx, "hero-fig story", "(min-width:900px) 40vw, 100vw")}'
            f'{bullets(p.get("bullets"))}{proofline(p)}</div>'
            f'<div class="give"><h2 class="give-t">{e(p.get("form_title", "Choose a gift"))}</h2>{ctx.form}'
            f'<p class="give-note">{e(p.get("form_note", "You finish your gift on our secure donation page. We never see or keep card details."))}</p></div></div></section>')


@comp("funds")
def funds(p, ctx):
    """Where the money goes: a bar and a list. Percentages must add to 100 and come from a named report."""
    items = p["items"]
    bar = "".join(f'<i class="f{i}" style="flex:{float(x["pct"])}" title="{attr(x["l"])} {attr(x["pct"])}%"></i>' for i, x in enumerate(items))
    rows = "".join(f'<li><span class="sw f{i}"></span><div><b>{e(x["l"])} <em class="pct">{e(x["pct"])}%</em></b><p>{e(x.get("d", ""))}</p></div></li>' for i, x in enumerate(items))
    src = f'<p class="note src">Source: {e(p["source"])}</p>' if p.get("source") else ""
    return sec("funds", head(p) + f'<div class="fundbar" role="img" aria-label="{attr(p.get("alt", "How each dollar is spent"))}">{bar}</div><ul class="fund-list">{rows}</ul>{src}', p)


@comp("gifts")
def gifts(p, ctx):
    """What a gift does: one big amount and one plain sentence per row. Every line must be a real, checkable fact."""
    rows = "".join(f'<li><b>{e(x["a"])}</b><p>{e(x["d"])}</p></li>' for x in p["items"])
    src = f'<p class="note src">Source: {e(p["source"])}</p>' if p.get("source") else ""
    return sec("gifts", head(p) + f'<ul class="gift-list">{rows}</ul>{src}', p)


def _phone(m, big=False):
    rows = "".join(f"<li><span>{e(a)}</span><b>{e(b)}</b></li>" for a, b in m.get("rows", []))
    bars = "".join(f'<i style="--h:{int(h)}%"></i>' for h in m.get("bars", []))
    return (f'<div class="phone{" big" if big else ""}" role="img" aria-label="{attr(m.get("alt", "Illustration of the app screen"))}"><span class="ph-cam"></span>'
            f'<div class="ph-screen"><p class="ph-t">{e(m.get("title", ""))}</p>{"<div class=ph-bars>" + bars + "</div>" if bars else ""}<ul class="ph-rows">{rows}</ul>'
            f'{"<p class=ph-btn>" + e(m["button"]) + "</p>" if m.get("button") else ""}</div></div>')


@comp("hero.phone")
def hero_phone(p, ctx):
    stores = "".join(f'<li><a class="btn ghost" href="{attr(s["url"])}" rel="noopener">{e(s["label"])}</a></li>' for s in p.get("stores", []))
    stores = f'<ul class="stores" aria-label="Get the app">{stores}</ul>' if stores else ""
    return (f'<section class="hero"><div class="w hero-grid"><div class="hero-copy"><p class="eyebrow">{e(p.get("eyebrow", ""))}</p>'
            f'<h1>{e(p["headline"])}</h1><p class="sub">{e(p.get("sub", ""))}</p>'
            f'<div class="formwrap"><h2 class="wl-t">{e(p.get("form_title", "Get early access"))}</h2>{ctx.form}</div>{stores}{proofline(p)}</div>'
            f'<div class="phone-stage">{_phone(p.get("mock", {}), True)}</div></div></section>')


@comp("screens")
def screens(p, ctx):
    items = "".join(f'<li>{_phone(x.get("ui", {}))}<h3>{e(x["t"])}</h3><p>{e(x.get("d", ""))}</p></li>' for x in p["items"])
    return sec("screens", head(p) + f'<ul class="screen-list">{items}</ul>', p)


@comp("signature")
def signature(p, ctx):
    """The one idea the page is remembered for, from the design brief. promise: one big sentence. number: a big figure. quote: a real quote with its source."""
    k = p.get("kind", "promise")
    if k == "number":
        inner = f'<p class="sig-n">{e(p["text"])}</p><p class="sig-l">{e(p.get("label", ""))}</p>'
    elif k == "quote":
        inner = f'<blockquote class="sig-q"><p>{e(p["text"])}</p><footer>{e(p.get("source", ""))}</footer></blockquote>'
    else:
        inner = f'<p class="sig-t">{e(p["text"])}</p>'
    return f'<section class="sec sig"><div class="w">{inner}</div></section>'
