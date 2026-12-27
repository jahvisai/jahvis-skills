"""Designed layouts for the text-led styles: checklist, stat, review, compare, problemfix, thread, and the photo-free offer and native looks.

Each function returns the pieces layouts.build() puts on the page: the words (body), the colour fields behind them (fields),
extra CSS, and the page colours. Every word is still drawn here in HTML, never by an image model. The page script in layouts.py
keeps the same checks: every headline fits, nothing leaves the safe box, text blocks do not overlap, and the words are readable.

How a layout fills the canvas: the words fill the safe box (the group stretches to its full height). Colour fields are
full-bleed blocks that snap to the words after the headline has been fitted (data-top, data-bottom, data-pad, data-end), so a
long headline never leaves a field behind. A real photo, when there is one, is used as a deliberate region, not as a wash.
"""
from __future__ import annotations

from string import Template

from layouts import esc, rgba

NEW = ("checklist", "stat", "review", "compare", "problemfix", "thread", "sentence")   # always drawn by this module
SERIF_Q = '"Iowan Old Style","Palatino Linotype",Palatino,Georgia,serif'


def handles(layout: str, photo) -> bool:
    """These two keep their photo looks (words over a scene) when there is a photo, and use this module when there is none."""
    import natives
    return layout in NEW or layout in natives.LAYOUTS or (layout in ("offer", "native") and not photo)


def _logo(brand, light: bool) -> str:
    url = (brand.get("logo_light_url") if light else brand.get("logo_url")) or brand.get("logo_url")
    return f'<img class="logo" src="{url}" alt="">' if url else ""


def _foot_row(c, light: bool) -> str:
    """Logo on the left, button and web address on the right."""
    cp, br = c["copy"], c["brand"]
    sub = f'<div class="ctasub t">{esc(cp["cta_sub"])}</div>' if cp.get("cta_sub") else ""
    show = cp.get("cta") and cp.get("button") is not False          # static_design.button false: no button on this ad
    cta = f'<div class="ctawrap"><div class="cta t">{esc(cp["cta"])}</div>{sub}</div>' if show else (f'<div class="ctawrap">{sub}</div>' if sub else "")
    foot = f'<div class="foot t dfoot">{esc(cp["footer"])}</div>' if cp.get("footer") else ""
    return f'<div class="dbot">{_logo(br, light)}{cta}</div>{foot}'


def mix(a: str, b: str, t: float) -> str:
    """A solid colour t of the way from a to b (hex in, hex out)."""
    def rgb(h):
        h = h.lstrip("#")
        h = "".join(ch * 2 for ch in h) if len(h) == 3 else h
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(rgb(a), rgb(b)))


def _p(c, n):
    return round(n * c["s"])


def is_dark(br: dict) -> bool:
    """A dark brand: brand.design.mode says dark, or the brand background itself is dark."""
    import brandkit
    return br.get("mode") == "dark" or brandkit.lum(br["bg"]) < 0.2


def _glows(c, color: str, strength: float = .22) -> str:
    """Two soft glows in opposite corners, so a plain dark ground is not flat. Decorative: they carry no words."""
    W, H = c["W"], c["H"]
    r = round(W * 1.1)
    return (f'<div style="position:absolute;z-index:0;right:{-round(r * .5)}px;top:{-round(r * .55)}px;width:{r}px;height:{r}px;border-radius:50%;'
            f'background:radial-gradient(closest-side,{rgba(color, strength)},{rgba(color, 0)})"></div>'
            f'<div style="position:absolute;z-index:0;left:{-round(r * .55)}px;top:{H - round(r * .45)}px;width:{r}px;height:{r}px;border-radius:50%;'
            f'background:radial-gradient(closest-side,{rgba(color, strength * .7)},{rgba(color, 0)})"></div>')


def _sub(tpl: Template, **kw) -> str:
    """Fill a CSS template. A whole number is a length in pixels."""
    return tpl.substitute({k: (f"{v}px" if isinstance(v, int) and not isinstance(v, bool) else v) for k, v in kw.items()})


BASE = Template("""
.grp.d{flex:1;min-height:0;margin:0!important;gap:0;justify-content:space-between}
.d .dtop,.d .dmid{display:flex;flex-direction:column}
.d .dtop{align-items:flex-start}
.dbot{display:flex;align-items:center;justify-content:space-between;gap:$g;flex:none}
.dbot .ctawrap{margin-left:auto;align-items:flex-end}
.dbot .cta{white-space:nowrap}
.dbot.stack .cta{white-space:normal}
.dbot.stack{flex-direction:column;align-items:flex-start;gap:$g2}
.dbot.stack .ctawrap{margin-left:0;align-items:flex-start}
.dbot.stack .logo{max-width:100%!important}
.dfoot{margin-top:$g2}
.fld{position:absolute;left:0;right:0;bottom:0;z-index:0}
.safe{z-index:2}
.dbot .ctasub,.dfoot{color:#fff}
.cp .dfoot{margin-left:50%;padding-left:$gl;box-sizing:border-box}
.dbot .logo{height:$lh}
.d .hl{font-weight:900;letter-spacing:-.025em;line-height:.98}
""")


def _base(c):
    return _sub(BASE, g=_p(c, 34), g2=_p(c, 20), lh=_p(c, 100), gl=_p(c, 46))


# ------------------------------------------------------------------ checklist
def checklist(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    items = "".join(f'<li class="row t"><span class="box"></span><span>{esc(i)}</span></li>' for i in cp.get("items", []))
    last = f'<div class="payoff t">{esc(cp["sub"])}</div>' if cp.get("sub") else ""
    head = f'<h1 class="hl t" data-max="168">{esc(cp["headline"])}</h1>'
    ph = bool(photo)
    top_id = "dmid"
    body = (f'<div class="grp d ck{" ph" if ph else ""}"><div class="dtop" id="dtop">{head}</div>'
            f'<div class="dmid" id="dmid"><ul class="rows">{items}</ul>{last}</div>{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.ck .hl{color:$ink}.ck .hl em{color:$primary}
.ck.ph .hl{color:#fff}.ck.ph .hl em{color:$accent}
.ck .dtop{padding-bottom:$gp}
.rows{list-style:none;display:flex;flex-direction:column}
.row{display:flex;align-items:center;gap:$g;font-weight:800;font-size:$rt;line-height:1.12;color:#fff;padding:$rp 0;border-top:3px solid rgba(255,255,255,.24)}
.row:first-child{border-top:0}
.box{flex:none;width:$bx;height:$bx;border-radius:$br;background:$accent;position:relative}
.box:after{content:"";position:absolute;left:33%;top:14%;width:30%;height:56%;border:solid $afg;border-width:0 $tw $tw 0;transform:rotate(45deg)}
.payoff{margin-top:$g2;font-weight:900;font-size:$po;line-height:1.05;color:$accent}
.ck .cta{box-shadow:none}
"""), ink=br["ink"], primary=br["primary"], accent=br["accent"], afg=br["accent_fg"], g=_p(c, 34), g2=_p(c, 22),
                rt=_p(c, 64), rp=_p(c, 26), bx=_p(c, 64), br=_p(c, 14), tw=max(5, _p(c, 10)), po=_p(c, 84), gp=_p(c, 76))
    fields = (f'<div class="fld" data-top="#{top_id}" data-pad="{_p(c, 44)}" style="background:{br["primary"]}"></div>')
    veil = (f'<div class="fld" style="top:0;background:linear-gradient(180deg,rgba(6,10,14,.66),rgba(6,10,14,.45))"></div>' if ph else "")
    bg = f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>' if ph else ""
    return dict(body=body, css=css, fields=veil + fields, bg=bg, base_bg=br["bg"], base_fg=br["ink"])


# ------------------------------------------------------------------ stat
def stat(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    body = (f'<div class="grp d st"><div class="dtop"></div>'
            f'<div class="dmid"><div class="bignum t" data-max="{_p(c, 640)}">{esc(cp.get("stat", ""))}</div>'
            f'<div class="statrule"></div>'
            f'<h1 class="hl t" data-max="120">{esc(cp["headline"])}</h1>'
            + (f'<p class="sub t">{esc(cp["sub"])}</p>' if cp.get("sub") else "")
            + '</div><div class="dsrc">'
            + f'<div class="srcline t">Source: {esc(cp.get("source", ""))}</div></div>'
            + _foot_row(c, True) + '</div>')
    css = _base(c) + _sub(Template("""
.st{color:#fff}
.st .bignum{display:inline-block;align-self:flex-start;font-weight:900;color:$accent;letter-spacing:-.045em;line-height:.86;white-space:nowrap}
.st .statrule{width:$rw;height:$rh;background:$accent;margin:$g 0}
.st .hl{color:#fff;font-weight:800;letter-spacing:-.02em;line-height:1.02}.st .hl em{color:$accent}
.st .sub{margin-top:$g2;font-size:$sb;font-weight:600;opacity:.95}
.st .dsrc{padding:$g2 0 $g}
.st .srcline{font-size:$sf;font-weight:600;opacity:.92;line-height:1.3}
"""), accent=br["accent"], rw=_p(c, 220), rh=_p(c, 14), g=_p(c, 38), g2=_p(c, 24), sb=_p(c, 48), sf=_p(c, 34))
    W, H = c["W"], c["H"]
    rr = round(W * 0.62)
    deep = mix(br["primary"], br["ink"], .3)     # a deeper tone of the brand colour, so the big number stands out
    fields = (f'<div class="fld" style="top:0;background:{deep}"></div>'
              f'<div style="position:absolute;z-index:0;right:{-round(rr * .32)}px;top:{-round(rr * .30)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{rgba("#ffffff", .07)}"></div>')
    bg, veil = "", ""
    if photo:   # the real photo as a one-colour print: grey photo, brand colour multiplied on top
        bg = f'<div class="bgimg" style="background-image:url(\'{photo}\');filter:grayscale(1) contrast(1.15);z-index:0"></div>'
        veil = f'<div class="veil" style="background:{br["primary"]};mix-blend-mode:multiply;opacity:.9"></div><div class="veil" style="background:{rgba(br["primary"], .5)}"></div>'
        fields = ""
    return dict(body=body, css=css, fields=fields, bg=bg, veil=veil, base_bg=deep, base_fg="#fff")


# ------------------------------------------------------------------ review
def review(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    by = f'<div class="by t"><span class="brule"></span>{esc(cp["quote_by"])}</div>' if cp.get("quote_by") else ""
    proof = f'<div class="proof2 t"><span class="seal"></span><span>{esc(cp["proof"])}</span></div>'
    ph = bool(photo)
    body = (f'<div class="grp d rv{" ph" if ph else ""}"><div class="dtop"><div class="qglyph" aria-hidden="true">&#8220;</div></div>'
            f'<div class="dmid"><h1 class="hl t" data-max="150">{esc(cp["headline"])}</h1>{by}</div>'
            f'<div class="dproof" id="dproof">{proof}{_foot_row(c, True)}</div></div>')
    css = _base(c) + _sub(Template("""
.rv .qglyph{font-family:$serif;font-weight:900;font-size:$qs;line-height:.7;height:$qh;color:$qc;margin-left:-$qo}
.rv .hl{font-family:$serif;font-weight:700;font-style:italic;letter-spacing:-.01em;line-height:1.08;color:$hc;text-wrap:pretty}
.rv .hl em{color:$ec}
.rv .by{margin-top:$g;font-weight:800;font-size:$by;color:$hc;display:flex;align-items:center;gap:$g2}
.rv .brule{display:inline-block;width:$rw;height:$rh;background:$rc}
.rv .dmid{padding-bottom:$gp}
.rv .dproof{display:flex;flex-direction:column;gap:$g}
.proof2{display:flex;align-items:center;gap:$g2;color:#fff;font-weight:800;font-size:$pf;line-height:1.15}
.rv .seal{flex:none;width:$seal;height:$seal;border-radius:50%;background:$accent;position:relative}
.rv .seal:after{content:"";position:absolute;left:33%;top:20%;width:28%;height:48%;border:solid $afg;border-width:0 $tw $tw 0;transform:rotate(45deg)}
.rv .cta{box-shadow:none}
"""), serif=SERIF_Q, qs=_p(c, 760), qh=_p(c, 300), qo=_p(c, 18), qc=br["accent"] if ph else br["primary"],
                hc="#fff" if ph else br["ink"], ec=br["accent"] if ph else br["primary"], g=_p(c, 36), g2=_p(c, 22), by=_p(c, 48),
                rw=_p(c, 90), rh=_p(c, 10), rc=br["accent"], pf=_p(c, 46), gp=_p(c, 90), seal=_p(c, 56), accent=br["accent"], afg=br["accent_fg"], tw=max(4, _p(c, 8)))
    fields = (f'<div class="fld" data-top="#dproof" data-pad="{_p(c, 50)}" style="background:{br["primary"]}"></div>')
    if ph:
        bg = f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>'
        veil = f'<div class="veil" style="background:linear-gradient(180deg,rgba(6,10,14,.78),rgba(6,10,14,.62))"></div>'
        return dict(body=body, css=css, fields=fields, bg=bg, veil=veil, base_bg="#101418", base_fg="#fff")
    return dict(body=body, css=css, fields=fields, bg="", base_bg=br["bg"], base_fg=br["ink"])


# ------------------------------------------------------------------ compare
def compare(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    cm = cp.get("compare") or {}
    left, right = list(cm.get("left", [])), list(cm.get("right", []))
    n = max(len(left), len(right))
    rows = ""
    for i in range(n):
        l = f'<span class="xm"></span><span>{esc(left[i])}</span>' if i < len(left) else ""
        r = f'<span class="box"></span><span>{esc(right[i])}</span>' if i < len(right) else ""
        rows += f'<div class="crow"><div class="cl t">{l}</div><div class="cr t">{r}</div></div>'
    ph = bool(photo)
    body = (f'<div class="grp d cp{" ph" if ph else ""}"><div class="dtop" id="dtop"><h1 class="hl t" data-max="158">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid" id="dmid"><div class="chead"><div class="cl t">{esc(cm.get("left_title", "The usual way"))}</div>'
            f'<div class="cr t">{esc(cm.get("right_title", br["name"]))}</div></div>{rows}</div>{_foot_row(c, False)}</div>')
    css = _base(c) + _sub(Template("""
.cp .hl{color:$ink}.cp .hl em{color:$primary}.cp.ph .hl{color:#fff}.cp.ph .hl em{color:$accent}
.cp .dtop{padding-bottom:$gp}
.chead,.crow{display:grid;grid-template-columns:1fr 1fr}
.chead .cl,.chead .cr{font-weight:900;font-size:$ct;line-height:1;padding-bottom:$g2;letter-spacing:-.01em}
.chead .cl{color:$muted}.chead .cr{color:#fff;padding-left:$gl}
.crow{border-top:3px solid rgba(0,0,0,.12);font-weight:700;font-size:$rt;line-height:1.1}
.crow .cl,.crow .cr{display:flex;align-items:center;gap:$g2;padding:$rp 0}
.crow .cl{color:$muted;padding-right:$g}.crow .cr{color:#fff;padding-left:$gl;font-weight:800;border-top:0}
.crow .cr{margin-top:-3px;border-top:3px solid rgba(255,255,255,.24)}
.crow:first-of-type .cr{border-top:0}
.xm{flex:none;width:$bx;height:$bx;position:relative}
.xm:before,.xm:after{content:"";position:absolute;left:8%;top:46%;width:84%;height:$xw;background:$muted;border-radius:4px;transform:rotate(45deg)}
.xm:after{transform:rotate(-45deg)}
.box{flex:none;width:$bx;height:$bx;border-radius:$brd;background:$accent;position:relative}
.box:after{content:"";position:absolute;left:33%;top:14%;width:30%;height:56%;border:solid $afg;border-width:0 $tw $tw 0;transform:rotate(45deg)}
.cp .dbot{margin-top:$g}.cp .cta{box-shadow:none;padding-left:$g;padding-right:$g}
"""), ink=br["ink"], primary=br["primary"], accent=br["accent"], afg=br["accent_fg"], muted=rgba(br["ink"], .8), g=_p(c, 34), g2=_p(c, 20),
                gp=_p(c, 72), ct=_p(c, 62), rt=_p(c, 52), rp=_p(c, 28), bx=_p(c, 54), xw=max(5, _p(c, 8)), brd=_p(c, 12), tw=max(5, _p(c, 9)), gl=_p(c, 46))
    W = c["W"]
    fields = (f'<div class="fld" data-top="#dmid" data-pad="{_p(c, 40)}" style="background:{mix(br["bg"], br["ink"], .09)}"></div>'
              f'<div class="fld" data-top="#dmid" data-pad="{_p(c, 40)}" style="left:50%;background:{br["primary"]}"></div>')
    bg = f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>' if ph else ""
    veil = '<div class="fld" style="top:0;background:linear-gradient(180deg,rgba(6,10,14,.55),rgba(6,10,14,.25))"></div>' if ph else ""
    return dict(body=body, css=css, fields=veil + fields, bg=bg, base_bg=br["bg"], base_fg=br["ink"])


# ------------------------------------------------------------------ problemfix
def problemfix(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    ph = bool(photo)
    body = (f'<div class="grp d pf2{" ph" if ph else ""}"><div class="dtop" id="dtop"><h1 class="hl t" data-max="150">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid"><div class="pband" id="pband"><div class="plab t">{esc(cp.get("problem_title", "The problem"))}</div><p class="pbody t">{esc(cp.get("problem", ""))}</p></div>'
            f'<div class="fband" id="fband"><div class="plab t">{esc(cp.get("fix_title", "The fix"))}</div><p class="pbody t">{esc(cp.get("fix", ""))}</p></div></div>'
            f'{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.pf2 .hl{color:$ink}.pf2 .hl em{color:$primary}.pf2.ph .hl{color:#fff}.pf2.ph .hl em{color:$accent}
.pf2 .dtop{padding-bottom:$gp}
.pf2 .dmid{gap:$gg}
.fband .plab{color:#fff}
.plab{font-weight:900;font-size:$pl;line-height:1;color:$accent;letter-spacing:-.01em;margin-bottom:$g2}
.pbody{font-weight:800;font-size:$pb;line-height:1.1;letter-spacing:-.015em;color:#fff;text-wrap:pretty}
.pf2 .pband{padding-top:$pad}.pf2 .fband{padding-bottom:$padb}
.pf2 .cta{box-shadow:none}
"""), ink=br["ink"], primary=br["primary"], accent=br["accent"], g=_p(c, 30), g2=_p(c, 16), pl=_p(c, 58), pb=_p(c, 68),
                gg=_p(c, 180), pad=_p(c, 6), padb=_p(c, 6), gp=_p(c, 100))
    end = "safe" if c["TL"] else "canvas"
    arrow = (f'<div class="fld" data-top="#fband" data-pad="{_p(c, 95 + 60)}" style="left:{c["safe"][0]}px;right:auto;bottom:auto;width:{_p(c, 120)}px;height:{_p(c, 120)}px;'
             f'border-radius:50%;background:{br["accent"]};z-index:1"><svg viewBox="0 0 100 100" width="100%" height="100%"><path d="M50 24 L50 70 M30 52 L50 74 L70 52" fill="none" stroke="{br["accent_fg"]}" stroke-width="11" stroke-linecap="round" stroke-linejoin="round"/></svg></div>')
    fields = (f'<div class="fld" data-top="#pband" data-pad="{_p(c, 58)}" data-bottomref="#fband" data-padb="{_p(c, 95)}" style="background:{br["ink"]}"></div>'
              f'<div class="fld" data-top="#fband" data-pad="{_p(c, 95)}" style="background:{br["primary"]}"></div>' + arrow)
    bg = f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>' if ph else ""
    veil = '<div class="fld" style="top:0;background:linear-gradient(180deg,rgba(6,10,14,.55),rgba(6,10,14,.25))"></div>' if ph else ""
    return dict(body=body, css=css, fields=veil + fields, bg=bg, base_bg=br["bg"], base_fg=br["ink"])


# ------------------------------------------------------------------ thread
def thread(c):
    cp, br, s, photo = c["copy"], c["brand"], c["s"], c["photo"]
    bubs = "".join(f'<div class="bub {"us" if m.get("from") == "us" else "them"} t">{esc(m.get("text", ""))}</div>' for m in cp.get("thread", []))
    initial = esc((br.get("name") or "?").strip()[:1].upper())
    body = (f'<div class="grp d th"><div class="dtop"><h1 class="hl t" data-max="130">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid"><div class="phone2"><div class="phead2"><span class="av">{initial}</span><span class="pn t">{esc(cp.get("thread_title", "Messages"))}</span>'
            f'<span class="pill t">Illustration</span></div><div class="bubs">{bubs}</div></div>'
            f'<div class="illus t">An illustration of a typical chat. Not a real customer.</div></div>'
            f'{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.th{color:#fff}.th .hl{color:#fff}.th .hl em{color:$accent}
.th .dtop{padding-bottom:$g}
.phone2{background:$ink;border-radius:$pr;padding:$bez;box-shadow:0 30px 80px rgba(0,0,0,.35)}
.phone2>*{background:#fff}
.phead2{display:flex;align-items:center;gap:$g2;padding:$hp $hpx;border-radius:$ir $ir 0 0;border-bottom:3px solid #e9edf0;color:$ink}
.av{flex:none;width:$avs;height:$avs;border-radius:50%;background:$accent;color:$afg;font-weight:900;font-size:$avf;display:flex;align-items:center;justify-content:center}
.pn{font-weight:900;font-size:$pnf;flex:1}
.pill{flex:none;font-weight:800;font-size:$pif;color:$primary;border:3px solid $primary;border-radius:999px;padding:6px 20px}
.bubs{display:flex;flex-direction:column;gap:$g2;padding:$bp $bpx;border-radius:0 0 $ir $ir}
.th .bub{max-width:80%;font-weight:700;font-size:$bf;line-height:1.18;padding:$bv $bh;border-radius:$brd}
.th .bub.them{align-self:flex-start;background:#e8ecef;color:#10181d;border-bottom-left-radius:10px}
.th .bub.us{align-self:flex-end;background:$primary;color:#fff;border-bottom-right-radius:10px}
.th .illus{margin-top:$g2;font-weight:700;font-size:$il;color:#fff;opacity:.92}
.th .cta{box-shadow:none}
"""), ink=br["ink"], primary=br["primary"], accent=br["accent"], afg=br["accent_fg"], g=_p(c, 30), g2=_p(c, 22),
                pr=_p(c, 76), bez=_p(c, 14), ir=_p(c, 62), hp=_p(c, 28), hpx=_p(c, 36), avs=_p(c, 84), avf=_p(c, 44), pnf=_p(c, 46), pif=_p(c, 30),
                bp=_p(c, 38), bpx=_p(c, 36), bf=_p(c, 50), bv=_p(c, 22), bh=_p(c, 32), brd=_p(c, 40), il=_p(c, 34))
    W, H = c["W"], c["H"]
    rr = round(W * 0.7)
    fields = (f'<div class="fld" style="top:0;background:{br["primary"]}"></div>'
              f'<div style="position:absolute;z-index:0;left:{-round(rr * .4)}px;top:{-round(rr * .3)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{rgba(br["accent"], .14)}"></div>'
              f'<div style="position:absolute;z-index:0;right:{-round(rr * .45)}px;bottom:{-round(rr * .4)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{rgba("#ffffff", .06)}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=br["primary"], base_fg="#fff")


# ------------------------------------------------------------------ native (no photo)
def native(c):
    cp, br, s = c["copy"], c["brand"], c["s"]
    body = (f'<div class="grp d nt"><div class="dmid"><h1 class="hl nat t" data-max="140">{esc(cp["headline"])}</h1>'
            + (f'<p class="natsub t">{esc(cp["sub"])}</p>' if cp.get("sub") else "") + '</div></div>')
    css = _base(c) + _sub(Template("""
.nt{justify-content:center}.nt .hl.nat{font-weight:800;letter-spacing:-.02em;line-height:1.2;padding:$pp $ph;border-radius:$rd;font-size:inherit}
.nt .natsub{margin-top:$g;font-size:$sb;font-weight:800;color:#fff;text-shadow:none}
.nt .natsub{background:rgba(0,0,0,.78);align-self:flex-start;padding:$pp2 $ph2;border-radius:$rd}
"""), pp=_p(c, 6), ph=_p(c, 30), rd=_p(c, 22), g=_p(c, 34), sb=_p(c, 52), pp2=_p(c, 12), ph2=_p(c, 26))
    W, H = c["W"], c["H"]
    rr = round(W * 0.9)
    fields = (f'<div class="fld" style="top:0;background:{br["accent"]}"></div>'
              f'<div style="position:absolute;z-index:0;right:{-round(rr * .35)}px;bottom:{-round(rr * .35)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{br["primary"]}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=br["accent"], base_fg="#111")


# ------------------------------------------------------------------ offer (no photo)
def offer(c):
    """A light brand gets its brand color as the ground. A dark brand keeps its own dark ground: the headline in the brand's
    headline color, the highlight color only on the starred words, and the brand color only in the glow, ticks and badge."""
    cp, br, s = c["copy"], c["brand"], c["s"]
    dark = is_dark(br)
    ground, fg = (br["bg"], br["ink"]) if dark else (br["primary"], "#ffffff")
    badge = cp.get("badge") or {}
    items = "".join(f'<li class="oi t"><span class="tick"></span><span>{esc(i)}</span></li>' for i in cp.get("items", []))
    disc = (f'<div class="odisc"><span class="b1 t">{esc(badge.get("top", ""))}</span><span class="b2 t">{esc(badge.get("big", ""))}</span>'
            f'<span class="b3 t">{esc(badge.get("bottom", ""))}</span></div>') if badge else ""
    both = bool(items and disc)
    body = (f'<div class="grp d of"><div class="dtop">{_logo(br, True)}</div>'
            f'<div class="dmid"><h1 class="hl t" data-max="176">{esc(cp["headline"])}</h1>'
            + (f'<p class="osub t">{esc(cp["sub"])}</p>' if cp.get("sub") else "")
            + f'<div class="orow{" both" if both else ""}">' + (f'<ul class="olist">{items}</ul>' if items else "") + disc + '</div></div>'
            + _foot_row({**c, "brand": {**br, "logo_url": None, "logo_light_url": None}}, True) + '</div>')
    d = _p(c, 540) if both else _p(c, 620)
    css = _base(c) + _sub(Template("""
.of{color:$fg}.of .hl{color:$fg}.of .hl em{color:$accent}
.of .osub{margin-top:$g2;font-weight:600;font-size:$it;line-height:1.25;color:$fg}
.of .orow{display:flex;align-items:center;justify-content:space-between;gap:$g;margin-top:$g}
.of .orow:not(.both){justify-content:center}
.olist{list-style:none;display:flex;flex-direction:column;gap:$g2;flex:1}
.oi{display:flex;align-items:center;gap:$g2;font-weight:800;font-size:$it;line-height:1.1}
.of .tick{flex:none;width:$tk;height:$tk;border-radius:50%;background:$accent;position:relative}
.of .tick:after{content:"";position:absolute;left:32%;top:20%;width:30%;height:50%;border:solid $afg;border-width:0 $tw $tw 0;transform:rotate(45deg)}
.odisc{flex:none;width:$d;height:$d;border-radius:50%;background:$accent;color:$afg;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1;
  box-shadow:0 0 0 $ring $ringc}
.odisc .b1,.odisc .b3{font-weight:800;font-size:$bs;letter-spacing:0;text-transform:none}
.odisc .b2{font-weight:900;font-size:$bb;margin:$bm 0;letter-spacing:-.04em}
.of .cta{box-shadow:none}
.of .dbot .ctasub,.of .dfoot{color:$fg}
"""), accent=br["accent"], afg=br["accent_fg"], fg=fg, ringc=rgba(fg, .16), g=_p(c, 40), g2=_p(c, 24), it=_p(c, 58), tk=_p(c, 58), tw=max(5, _p(c, 9)),
                d=d, ring=_p(c, 22), bs=_p(c, 44), bb=round(d * (.34 if both else .3)), bm=_p(c, 10))
    W, H = c["W"], c["H"]
    rr = round(W * 0.8)
    if dark:
        fields = f'<div class="fld" style="top:0;background:{ground}"></div>' + _glows(c, br["primary"])
    else:
        fields = (f'<div class="fld" style="top:0;background:{ground}"></div>'
                  f'<div style="position:absolute;z-index:0;left:{-round(rr * .45)}px;top:{-round(rr * .35)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{rgba("#ffffff", .06)}"></div>'
                  f'<div style="position:absolute;z-index:0;right:{-round(rr * .3)}px;bottom:{-round(rr * .5)}px;width:{rr}px;height:{rr}px;border-radius:50%;background:{rgba(br["accent"], .14)}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=ground, base_fg=fg)


# ------------------------------------------------------------------ sentence (one plain sentence, nothing else)
def sentence(c):
    """One centred sentence on the brand's own ground. A second line, a button and the logo are each drawn only when asked for."""
    cp, br = c["copy"], c["brand"]
    dark = is_dark(br)
    ground, fg = br["bg"], br["ink"]
    sub = f'<p class="ssub t">{esc(cp["sub"])}</p>' if cp.get("sub") else ""
    btn = f'<div class="cta t">{esc(cp["cta"])}</div>' if str(cp.get("button_text") or "").strip() and cp.get("cta") else ""
    logo = _logo(br, dark) if cp.get("logo") is True else ""
    body = (f'<div class="grp d sn"><div class="dtop">{logo}</div>'
            f'<div class="dmid"><h1 class="hl t" data-max="{150 if c["TL"] else 118}">{esc(cp["headline"])}</h1>{sub}</div>'
            f'<div class="dbot">{btn}</div></div>')
    css = _base(c) + _sub(Template("""
.sn{color:$fg;text-align:center}
.sn .dtop,.sn .dmid,.sn .dbot{align-items:center;justify-content:center}
.sn .dbot{min-height:1px}
.sn .hl{color:$fg;font-weight:500;letter-spacing:-.012em;line-height:1.16;text-wrap:balance}
.sn .hl em{font-weight:800;color:$em}
.sn .ssub{margin-top:$g;font-weight:500;font-size:$sf;line-height:1.3;opacity:.86}
.sn .cta{box-shadow:none}
"""), fg=fg, em=br.get("em") or br["accent"], g=_p(c, 40), sf=_p(c, 44))
    fields = f'<div class="fld" style="top:0;background:{ground}"></div>' + _glows(c, br["primary"], .26 if dark else .12)
    return dict(body=body, css=css, fields=fields, bg="", base_bg=ground, base_fg=fg, band="filled")


MAKERS = {"checklist": checklist, "stat": stat, "review": review, "compare": compare, "problemfix": problemfix, "thread": thread,
          "native": native, "offer": offer, "sentence": sentence}


def make(layout: str, ctx: dict) -> dict:
    import natives
    if layout in natives.LAYOUTS:
        return natives.make(layout, ctx)
    return MAKERS[layout](ctx)
