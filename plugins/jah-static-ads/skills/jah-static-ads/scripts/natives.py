"""Native looks: ads that read as a normal post or phone screen, drawn in code with the advertiser's own colors and fonts.

  notes        a phone notes checklist                     copy: headline, items, sub, date (optional)
  calendar     a month page with one real date ringed      copy: headline, sub, calendar {year, month, day}
  pinned       a photo with place tags and a bottom card    copy: headline, sub, kicker, pins; photo
  messages     a phone message thread (words set in code)   copy: headline, thread [{from, text}], thread_title
  lockscreen   a lock screen with notifications             copy: headline, notifications [{app, title, text}]; optional photo
  founder-post a first-person post by the listed founder    copy: headline, post, person_name, person_role; photo of the founder
  dashboard    a real screenshot, framed, with one line     copy: headline, sub, optional button; photo (the real screenshot)
  screens-row  2 to 5 real screenshots in a row, middle one largest   copy: headline, sub; screens (real files)
  labelled-screens  2 or 3 real screenshots, a short label on each    copy: headline, sub, screen_labels; screens (real files)
  member-win   a real member or customer win from proof     copy: headline, quote (word for word from proof), person_name (only if proof has it)

Each returns the same pieces as designs.py. Decorative phone parts (status bar, keyboard, home bar) sit outside the safe box and carry
no ad words. Every word that matters sits in the safe box, so the fit, safe-box and contrast checks cover it. In 9:16 the background,
color blocks and the photo run the full height, so no tall ad has an empty third.
"""
from __future__ import annotations

import calendar as _cal
from string import Template

from designs import _base, _foot_row, _p, _sub, mix
from layouts import esc, parse_focus, rgba

LAYOUTS = ("notes", "calendar", "pinned", "messages", "lockscreen", "founder-post", "dashboard", "member-win", "screens-row", "labelled-screens")
SCREEN_LAYOUTS = ("dashboard", "screens-row", "labelled-screens")     # these show real screenshots in a window frame


def _dark(br) -> bool:
    from brandkit import lum
    return lum(br["bg"]) < 0.2


def _paper(br):
    return br["bg"] if _dark(br) else br.get("surface") or "#ffffff"


def _tall(c) -> bool:
    return c["H"] / c["W"] > 1.6


def _status(c, color):
    W = c["W"]
    top, fs = (_p(c, 40), _p(c, 40)) if _tall(c) else (_p(c, 22), _p(c, 32))
    return (f'<div class="sbar" style="position:absolute;z-index:1;left:{_p(c, 80)}px;right:{_p(c, 80)}px;top:{top}px;display:flex;'
            f'justify-content:space-between;font:600 {fs}px/1 {c["brand"]["label_css"]};color:{color}">'
            f'<span>9:41</span><span style="display:flex;gap:{_p(c, 12)}px;align-items:flex-end">'
            + "".join(f'<i style="display:block;width:{_p(c, 9)}px;height:{_p(c, 12 + 8 * i)}px;background:{color};border-radius:2px"></i>' for i in range(4))
            + f'<i style="display:block;margin-left:{_p(c, 12)}px;width:{_p(c, 52)}px;height:{_p(c, 26)}px;border:3px solid {color};border-radius:8px"></i></span></div>')


def _home(c, color):
    return (f'<div style="position:absolute;z-index:1;left:50%;bottom:{_p(c, 22)}px;width:{_p(c, 300)}px;margin-left:{-_p(c, 150)}px;height:{_p(c, 11)}px;'
            f'border-radius:9px;background:{color};opacity:.85"></div>')


def _keyboard(c, bg, key):
    """Rows of blank keys at the bottom of the screen: reads as a phone, carries no words."""
    W, H = c["W"], c["H"]
    kh = round(H * 0.30)
    rows, out = (10, 9, 7, 3), []
    gap = _p(c, 14)
    y = gap * 2
    rh = round((kh - gap * 7) / 4)
    for n in rows:
        kw = round((W - gap * (n + 1)) / 10) if n > 3 else None
        if n == 3:
            widths = [round(W * 0.18), round(W * 0.5), round(W * 0.18)]
        else:
            widths = [kw] * n
        total = sum(widths) + gap * (len(widths) - 1)
        x = round((W - total) / 2)
        for w in widths:
            out.append(f'<i style="position:absolute;left:{x}px;top:{y}px;width:{w}px;height:{rh}px;border-radius:{_p(c, 12)}px;background:{key}"></i>')
            x += w + gap
        y += rh + gap
    return f'<div style="position:absolute;z-index:1;left:0;right:0;bottom:0;height:{kh}px;background:{bg}">{"".join(out)}</div>'


def _avatar(c, photo, initial, size):
    if photo:
        return f'<span class="avt" style="background-image:url(\'{photo}\')"></span>'
    return f'<span class="avt ini">{esc(initial)}</span>'


# ------------------------------------------------------------------ notes
def notes(c):
    cp, br = c["copy"], c["brand"]
    paper, ink, acc = _paper(br), br["ink"], br["accent"]
    rows = "".join(f'<li class="nrow t"><span class="nck"></span><span>{esc(i)}</span></li>' for i in cp.get("items", []))
    date = f'<div class="ndate t">{esc(cp["date"])}</div>' if cp.get("date") else ""
    sub = f'<p class="nlast t">{esc(cp["sub"])}</p>' if cp.get("sub") else ""
    body = (f'<div class="grp d nn"><div class="dtop">{date}<h1 class="hl t" data-max="150">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid"><ul class="nrows">{rows}</ul>{sub}</div>{_foot_row(c, _dark(br))}</div>')
    css = _base(c) + _sub(Template("""
.nn{color:$ink}.nn .hl{color:$ink;line-height:1.04}
.nn .hl em{color:$ink;text-decoration:underline $hi;text-decoration-thickness:.1em;text-underline-offset:.09em;text-decoration-skip-ink:none}
.ndate{font-weight:600;font-size:$df;opacity:.75;margin-bottom:$g2}
.nrows{list-style:none;display:flex;flex-direction:column;gap:$g}
.nrow{display:flex;align-items:flex-start;gap:$g;font-weight:600;font-size:$rf;line-height:1.2}
.nck{flex:none;width:$ck;height:$ck;border-radius:50%;background:$acc;position:relative;margin-top:4px}
.nck:after{content:"";position:absolute;left:34%;top:18%;width:28%;height:50%;border:solid $afg;border-width:0 $tw $tw 0;transform:rotate(45deg)}
.nlast{margin-top:$g;font-weight:800;font-size:$lf;line-height:1.2}
.nn .dbot .ctasub,.nn .dfoot{color:$ink}
"""), ink=ink, acc=acc, afg=br["accent_fg"], hi=rgba(br.get("em") or acc, .42), g=_p(c, 30), g2=_p(c, 14), df=_p(c, 34), rf=_p(c, 58), ck=_p(c, 58),
                                tw=max(5, _p(c, 9)), lf=_p(c, 56))
    W, H = c["W"], c["H"]
    line = mix(paper, ink, .1)
    ruled = f'<div class="fld" style="top:0;background:{paper} repeating-linear-gradient(180deg,transparent 0,transparent {_p(c, 96)}px,{line} {_p(c, 96)}px,{line} {_p(c, 99)}px)"></div>'
    nav = (f'<div style="position:absolute;z-index:1;left:{_p(c, 60)}px;top:{_p(c, 120)}px;font:600 {_p(c, 46)}px/1 {br["label_css"]};color:{acc}">&#8249; Notes</div>')
    tools = "".join(f'<i style="width:{_p(c, 56)}px;height:{_p(c, 56)}px;border:4px solid {acc};border-radius:{_p(c, 14)}px;display:block"></i>' for _ in range(4))
    bar = (f'<div style="position:absolute;z-index:1;left:{_p(c, 90)}px;right:{_p(c, 90)}px;bottom:{_p(c, 70)}px;display:flex;justify-content:space-between">{tools}</div>')
    chrome = (nav + bar + _home(c, ink)) if _tall(c) else ""     # in 1x1 and 4x5 the safe box reaches near the edge: no toolbar there
    return dict(body=body, css=css, fields=ruled + _status(c, ink) + chrome, bg="", base_bg=paper, base_fg=ink, band="filled")


# ------------------------------------------------------------------ calendar
def calendar(c):
    cp, br = c["copy"], c["brand"]
    cal = cp.get("calendar") or {}
    y, m, d = int(cal.get("year") or 2026), int(cal.get("month") or 1), int(cal.get("day") or 1)
    first, days = _cal.monthrange(y, m)
    first = (first + 1) % 7          # weeks start on Sunday
    cells = "".join('<span class="cd"></span>' for _ in range(first))
    for n in range(1, days + 1):
        cells += f'<span class="cd ring t">{n}</span>' if n == d else f'<span class="cd{" past" if n < d else ""}">{n}</span>'
    wd = "".join(f'<span class="wd">{x}</span>' for x in "SMTWTFS")
    month = f"{_cal.month_name[m]} {y}"
    sub = f'<p class="csub t">{esc(cp["sub"])}</p>' if cp.get("sub") else ""
    body = (f'<div class="grp d cl"><div class="dtop"><h1 class="hl t" data-max="150">{esc(cp["headline"])}</h1>{sub}</div>'
            f'<div class="dmid" id="calmid"><div class="calc"><div class="calh t">{esc(month)}</div><div class="calg">{wd}{cells}</div></div></div>'
            f'{_foot_row(c, True)}</div>')
    paper, ink = _paper(br), br["ink"]
    css = _base(c) + _sub(Template("""
.cl{color:$ink}.cl .hl{color:$ink}.cl .hl em{color:$acc}
.csub{margin-top:$g2;font-weight:600;font-size:$sf;line-height:1.25}
.calc{background:$surf;color:$sink;border-radius:$rd;overflow:hidden;box-shadow:0 24px 60px rgba(0,0,0,.25);margin-top:$g}
.calh{background:$pri;color:$opri;font-family:$lab;font-weight:800;letter-spacing:.12em;text-transform:uppercase;text-align:center;font-size:$hf;padding:$hp 0}
.calg{display:grid;grid-template-columns:repeat(7,1fr);padding:$gp;row-gap:$rg}
.wd{text-align:center;font-weight:700;font-size:$wf;opacity:.55}
.cd{text-align:center;font-weight:600;font-size:$cf;line-height:1.6;position:relative}
.cd.past{opacity:.35}
.cd.ring{color:$sink;font-weight:900}
.cd.ring:before{content:"";position:absolute;left:50%;top:50%;width:$rs;height:$rs;margin:-$rh 0 0 -$rh;border:$rw solid $acc;border-radius:50%;transform:rotate(-8deg)}
.cl .dbot .ctasub,.cl .dfoot{color:$fink}
"""), ink=ink, acc=br["accent"], surf=br.get("surface") or "#fff", sink=("#14202e" if not _dark(br) else ink), pri=br["primary"],
                                opri=_on(br["primary"]), lab=br["label_css"], g=_p(c, 30), g2=_p(c, 16), sf=_p(c, 48),
                                rd=_p(c, 30), hf=_p(c, 44), hp=_p(c, 16), gp=_p(c, 22), rg=_p(c, 4), wf=_p(c, 30), cf=_p(c, 42), rs=_p(c, 78),
                                rh=_p(c, 39), rw=max(5, _p(c, 8)), fink="#ffffff")
    fields = (f'<div class="fld" style="top:0;background:{paper}"></div>'
              f'<div class="fld" data-top="#calmid" data-pad="-{_p(c, 160)}" style="background:{br["primary"]}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=paper, base_fg=ink)


def _lum(h):
    from brandkit import lum
    return lum(h)


def _on(h):
    """White or near-black text on this color, whichever reads better."""
    lv = _lum(h)
    return "#ffffff" if (1.05 / (lv + 0.05)) >= ((lv + 0.05) / 0.0573) else "#111111"


# ------------------------------------------------------------------ pinned
def pinned(c):
    cp, br, photo = c["copy"], c["brand"], c["photo"]
    pin_svg = '<svg viewBox="0 0 24 24"><path d="M12 2a7 7 0 0 0-7 7c0 5 7 13 7 13s7-8 7-13a7 7 0 0 0-7-7Zm0 9.5A2.5 2.5 0 1 1 12 6a2.5 2.5 0 0 1 0 5.5Z" fill="currentColor"/></svg>'
    pins = "".join(f'<span class="pin t">{pin_svg}<span>{esc(x)}</span></span>' for x in cp.get("pins") or [])
    kick = f'<div class="pk t">{esc(cp["kicker"])}</div>' if cp.get("kicker") else ""
    sub = f'<p class="psub t">{esc(cp["sub"])}</p>' if cp.get("sub") else ""
    body = (f'<div class="grp d pn2"><div class="dtop"><div class="pins">{pins}</div></div>'
            f'<div class="pcard">{kick}<h1 class="hl t" data-max="130">{esc(cp["headline"])}</h1>{sub}{_foot_row(c, _dark(br))}</div></div>')
    surf, ink = br.get("surface") or "#fff", (br["ink"] if _dark(br) else "#14202e")
    css = _base(c) + _sub(Template("""
.pins{display:flex;flex-wrap:wrap;gap:$g2}
.pin{display:inline-flex;align-items:center;gap:$g3;background:rgba(12,14,18,.72);color:#fff;border-radius:999px;padding:$pv $ph;font-weight:700;font-size:$pf}
.pin svg{height:$pf;width:$pf}
.pcard{background:$surf;color:$ink;border-radius:$rd;padding:$cp;display:flex;flex-direction:column;gap:$g2;box-shadow:0 26px 70px rgba(0,0,0,.4)}
.pk{font-family:$lab;font-weight:800;letter-spacing:.16em;text-transform:uppercase;font-size:$kf;color:$ink;opacity:.8}
.pn2 .hl{color:$ink}.pn2 .hl em{color:$em}
.psub{font-weight:600;font-size:$sf;line-height:1.28}
.pn2 .dbot .ctasub,.pn2 .dfoot{color:$ink}
"""), surf=surf, ink=ink, em=br["primary"], lab=br["label_css"], g2=_p(c, 18), g3=_p(c, 10), pv=_p(c, 12), ph=_p(c, 24), pf=_p(c, 36), rd=_p(c, 34),
                                cp=_p(c, 44), kf=_p(c, 30), sf=_p(c, 44))
    bg = (f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>' if photo else
          f'<div class="bgimg" style="background:linear-gradient(170deg,{br["primary"]},{br["bg"]})"></div>')
    veil = '<div class="veil" style="background:linear-gradient(180deg,rgba(0,0,0,.4) 0%,rgba(0,0,0,0) 30%,rgba(0,0,0,0) 60%,rgba(0,0,0,.35) 100%)"></div>'
    return dict(body=body, css=css, fields="", bg=bg, veil=veil, base_bg=br["bg"], base_fg="#fff", band="filled")


# ------------------------------------------------------------------ phone screens
def messages(c):
    cp, br, photo = c["copy"], c["brand"], c["photo"]
    dark = _dark(br)
    screen, ink = (br["bg"], br["ink"]) if dark else ("#ffffff", "#14202e")
    them = mix(screen, ink, .12)
    bubs = "".join(f'<div class="bub {"us" if m.get("from") == "us" else "them"} t">{esc(m.get("text", ""))}</div>' for m in cp.get("thread", []))
    title = esc(cp.get("thread_title") or br.get("name") or "Messages")
    body = (f'<div class="grp d ms"><div class="dtop"><h1 class="hl t" data-max="120">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid"><div class="mbubs">{bubs}</div><div class="illus t">An illustration of a typical chat. Not a real customer.</div></div>'
            f'{_foot_row(c, dark)}</div>')
    css = _base(c) + _sub(Template("""
.ms{color:$ink}.ms .hl{color:$ink}.ms .hl em{color:$pri}
.ms .dmid{flex:1;justify-content:center}
.mbubs{display:flex;flex-direction:column;gap:$g2;margin-top:$g}
.ms .bub{max-width:82%;font-weight:600;font-size:$bf;line-height:1.2;padding:$bv $bh;border-radius:$brd}
.ms .bub.them{align-self:flex-start;background:$them;color:$ink;border-bottom-left-radius:10px}
.ms .bub.us{align-self:flex-end;background:$pri;color:$opri;border-bottom-right-radius:10px}
.ms .illus{margin-top:$g2;font-weight:600;font-size:$il;opacity:.85}
.ms .dbot .ctasub,.ms .dfoot{color:$ink}
"""), ink=ink, pri=br["primary"], opri=_on(br["primary"]), them=them, g=_p(c, 30), g2=_p(c, 20),
                                bf=_p(c, 50 if _tall(c) else 64), bv=_p(c, 22 if _tall(c) else 28), bh=_p(c, 32 if _tall(c) else 40), brd=_p(c, 40), il=_p(c, 32))
    W, H = c["W"], c["H"]
    head = (f'<div style="position:absolute;z-index:1;left:0;right:0;top:0;height:{min(round(H * 0.12), c["safe"][1] - _p(c, 8))}px;background:{mix(screen, ink, .05)};'
            f'border-bottom:2px solid {mix(screen, ink, .12)};display:flex;align-items:flex-end;justify-content:center;gap:{_p(c, 18)}px;padding-bottom:{_p(c, 22)}px;'
            f'font:700 {_p(c, 40)}px/1 {br["label_css"]};color:{ink}"><span style="width:{_p(c, 64)}px;height:{_p(c, 64)}px;border-radius:50%;background:{br["accent"]};display:block"></span>{title}</div>')
    keys = _keyboard(c, mix(screen, ink, .07), mix(screen, ink, .16)) if _tall(c) else ""
    fields = f'<div class="fld" style="top:0;background:{screen}"></div>' + (head + _status(c, ink) if _tall(c) else "") + keys
    return dict(body=body, css=css, fields=fields, bg="", base_bg=screen, base_fg=ink, band="filled")


def lockscreen(c):
    cp, br, photo = c["copy"], c["brand"], c["photo"]
    cards = "".join(f'<div class="nt2 t"><div class="nta"><span class="nti"></span><b>{esc(n.get("app") or br.get("name") or "")}</b><span>now</span></div>'
                    f'<div class="ntt">{esc(n.get("title", ""))}</div><div class="ntx">{esc(n.get("text", ""))}</div></div>' for n in cp.get("notifications") or [])
    body = (f'<div class="grp d lk"><div class="dtop"><h1 class="hl t" data-max="130">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid"><div class="nts">{cards}</div></div>{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.lk{color:#fff}.lk .hl{color:#fff;text-shadow:0 4px 30px rgba(0,0,0,.4)}.lk .hl em{color:$acc}
.nts{display:flex;flex-direction:column;gap:$g2;margin-top:$g}
.nt2{background:rgba(245,245,247,.9);color:#15171a;border-radius:$rd;padding:$cp;display:flex;flex-direction:column;gap:$g3}
.nta{display:flex;align-items:center;gap:$g3;font-size:$af;font-weight:600;color:#3c4047}.nta b{flex:1;text-transform:uppercase;letter-spacing:.06em}
.nti{width:$ic;height:$ic;border-radius:$ir;background:$pri;display:block}
.ntt{font-weight:800;font-size:$tf;line-height:1.2}.ntx{font-weight:500;font-size:$xf;line-height:1.25}
"""), acc=br["accent"], pri=br["primary"], g=_p(c, 30), g2=_p(c, 20), g3=_p(c, 10), rd=_p(c, 40), cp=_p(c, 32), af=_p(c, 30), ic=_p(c, 44),
                                ir=_p(c, 11), tf=_p(c, 44), xf=_p(c, 40))
    W, H = c["W"], c["H"]
    bg = (f'<div class="bgimg" style="background-image:url(\'{photo}\')"></div>' if photo else
          f'<div class="bgimg" style="background:radial-gradient(90% 60% at 30% 20%,{rgba(br["accent"], .35)},transparent 60%),linear-gradient(170deg,{br["primary"]},{br["bg"]})"></div>')
    veil = '<div class="veil" style="background:rgba(0,0,0,.22)"></div>'
    clock = (f'<div style="position:absolute;z-index:1;left:0;right:0;top:{round(H * 0.035)}px;text-align:center;color:#fff;font:300 {round(min(W, H) * 0.16)}px/1 {br["head_css"]};'
             f'text-shadow:0 4px 30px rgba(0,0,0,.3)">9:41</div>')
    btn = lambda side: (f'<i style="position:absolute;z-index:1;{side}:{_p(c, 110)}px;bottom:{_p(c, 90)}px;width:{_p(c, 110)}px;height:{_p(c, 110)}px;border-radius:50%;'
                        f'background:rgba(0,0,0,.35);display:block"></i>')
    return dict(body=body, css=css, fields=(clock + btn("left") + btn("right") + _home(c, "#ffffff")) if _tall(c) else "", bg=bg, veil=veil, band="filled",
                base_bg=br["bg"], base_fg="#fff")


# ------------------------------------------------------------------ founder post
def founder_post(c):
    cp, br, photo = c["copy"], c["brand"], c["photo"]
    dark = _dark(br)
    paper, ink = (br["bg"], br["ink"]) if dark else (br.get("surface") or "#fff", "#14202e")
    name = cp.get("person_name") or ""
    who = (f'<div class="fph">{_avatar(c, photo, (name or "?")[:1], 0)}<div class="fpn"><b class="t">{esc(name)}</b>'
           f'<span class="t">{esc(cp.get("person_role", ""))}</span></div></div>')
    post = f'<p class="fpt t">{esc(cp.get("post") or cp.get("sub") or "")}</p>' if (cp.get("post") or cp.get("sub")) else ""
    body = (f'<div class="grp d fp"><div class="dtop">{who}<h1 class="hl t" data-max="118">{esc(cp["headline"])}</h1>{post}</div>'
            f'<div id="fpend"></div>{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.fp{color:$ink}.fp .hl{color:$ink;line-height:1.08;margin-top:$g}.fp .hl em{color:$em}
.fph{display:flex;align-items:center;gap:$g2}
.avt{flex:none;width:$av;height:$av;border-radius:50%;background-size:cover;background-position:50% 25%;display:block;border:4px solid $acc}
.avt.ini{display:flex;align-items:center;justify-content:center;background:$acc;color:$afg;font-weight:900;font-size:$avf}
.fpn{display:flex;flex-direction:column;gap:4px}.fpn b{font-size:$nf;font-weight:800}.fpn span{font-size:$rf;font-weight:600;opacity:.75}
.fpt{margin-top:$g2;font-weight:500;font-size:$pf;line-height:1.36}
.fp .dbot{background:rgba(10,12,16,.62);border-radius:$rd;padding:$g3 $g2}
"""), ink=ink, em=br["primary"] if not dark else br["accent"], acc=br["accent"], afg=br["accent_fg"], g=_p(c, 24), g2=_p(c, 22), g3=_p(c, 14),
                                av=_p(c, 110), avf=_p(c, 50), nf=_p(c, 44), rf=_p(c, 34), pf=_p(c, 44), rd=_p(c, 26))
    region = (f'background:{br["primary"]} url(\'{photo}\') 50% 30%/cover no-repeat' if photo else f'background:linear-gradient(170deg,{br["primary"]},{br["bg"]})')
    fields = (f'<div class="fld" style="top:0;background:{paper}"></div>'
              f'<div class="fld" data-top="#fpend" data-pad="{_p(c, 10)}" style="{region}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=paper, base_fg=ink)


# ------------------------------------------------------------------ real screenshots in a window frame
def _frame(c, url: str, wh, max_w: int, max_h: int, focus: str = "") -> str:
    """One real screenshot in a window frame. The WHOLE screenshot shows: the frame takes the picture's own shape and is made
    smaller until it fits max_w and max_h. Nothing is cut off unless a photo_focus asks for a crop (then the frame is filled)."""
    br = c["brand"]
    pad, bar, rd = _p(c, 14), _p(c, 52), _p(c, 26)      # the frame is rounded; the picture inside keeps its square corners, so none of it is cut
    w, h = (wh or (16, 10))
    iw = max(40, max_w - 2 * pad)
    room_h = max(40, max_h - bar - pad)
    if focus:                       # asked for: fill the frame and keep this part of the picture in view
        ih = min(room_h, round(iw * h / w))
        ih = max(ih, min(room_h, round(iw * 0.5)))
        fit, pos = "cover", parse_focus(focus)[0]
    else:
        ih = round(iw * h / w)
        if ih > room_h:
            ih, iw = room_h, max(40, round(room_h * w / h))
        fit, pos = "contain", "50% 50%"
    frame = mix(br["bg"], br["ink"], .14)
    dot = mix(frame, br["ink"], .35)
    dots = "".join(f'<i style="width:{_p(c, 20)}px;height:{_p(c, 20)}px;border-radius:50%;background:{dot};display:block"></i>' for _ in range(3))
    return (f'<div class="shotf" style="background:{frame};border-radius:{rd}px;padding:{bar}px {pad}px {pad}px;position:relative;'
            f'box-shadow:0 {_p(c, 26)}px {_p(c, 70)}px rgba(0,0,0,.4);flex:none">'
            f'<div style="position:absolute;left:{_p(c, 22)}px;top:{_p(c, 16)}px;display:flex;gap:{_p(c, 11)}px">{dots}</div>'
            f'<div class="shot" data-grow="{"crop" if focus else "fit"}" style="width:{iw}px;height:{ih}px;background:{frame} url(\'{url}\') {pos}/{fit} no-repeat"></div></div>')


def _shot_css(c, cls: str, extra: str = "") -> str:
    br = c["brand"]
    return _base(c) + _sub(Template("""
.grp.d.$cls{color:$ink;justify-content:center;gap:$g}
.$cls>*{flex:none}
.$cls .hl{color:$ink}.$cls .hl em{color:$acc}
.$cls .dk{font-family:$lab;font-weight:800;letter-spacing:.14em;text-transform:uppercase;font-size:$kf;margin-bottom:$g2;opacity:.85}
.$cls .dsub{margin-top:$g2;font-weight:600;font-size:$sf;line-height:1.25}
.$cls .shots{display:flex;align-items:center;justify-content:center;gap:$sg;flex:none}
.$cls .scol{display:flex;flex-direction:column;align-items:center;gap:$g2;flex:none}
.$cls .slab{font-family:$lab;font-weight:800;letter-spacing:.12em;text-transform:uppercase;font-size:$lf;line-height:1}
.$cls .dbot .ctasub,.$cls .dfoot{color:$ink}
.$cls .dbot .cta{white-space:nowrap}
.$cls .dbot .logo{max-width:42%;object-fit:contain;object-position:left center}
"""), cls=cls, ink=br["ink"], acc=br["accent"], lab=br["label_css"], kf=_p(c, 32), g=_p(c, 44), g2=_p(c, 18), sf=_p(c, 46),
        sg=_p(c, 22), lf=_p(c, 30)) + extra


def _words(c, max_px: int) -> str:
    cp = c["copy"]
    kick = f'<div class="dk t">{esc(cp["kicker"])}</div>' if cp.get("kicker") else ""
    sub = f'<p class="dsub t">{esc(cp["sub"])}</p>' if cp.get("sub") else ""
    return f'<div class="dtop">{kick}<h1 class="hl t" data-max="{max_px}">{esc(cp["headline"])}</h1>{sub}</div>'


def _shot_room(c, words: float) -> int:
    """How tall the screenshots may be: the safe box less the room the words and the button row need."""
    return max(round(c["safe"][3] * 0.28), round(c["safe"][3] - words * 1440 * c["s"]))


def _screens_done(c, body: str, cls: str) -> dict:
    br = c["brand"]
    fields = f'<div class="fld" style="top:0;background:{br["bg"]}"></div>'
    return dict(body=body, css=_shot_css(c, cls), fields=fields, bg="", base_bg=br["bg"], base_fg=br["ink"], band="pattern")


def dashboard(c):
    """One real screenshot, whole, in a window frame under the words. The logo and the button share a row UNDER the frame."""
    cp, photo = c["copy"], c["photo"]
    # 9:16: the screenshot gets the full width of the safe box first, and the headline is made smaller to fit under it
    room = round(c["safe"][3] * 0.6) if c["TL"] else _shot_room(c, 0.5)
    frame = _frame(c, photo, cp.get("_photo_wh"), c["safe"][2], room, c.get("focus") or "") if photo else ""
    body = f'<div class="grp d db">{_words(c, 140)}<div class="shots">{frame}</div>{_foot_row(c, _dark(c["brand"]))}</div>'
    return _screens_done(c, body, "db")


def _screens(c) -> list:
    return [x for x in (c["copy"].get("_screens") or []) if x.get("url")]


def screens_row(c):
    """2 to 5 real screenshots side by side, the middle one largest, then the words and the button row."""
    shots = _screens(c)
    n = max(1, len(shots))
    gap = _p(c, 22)
    weights = [1.5 if i == n // 2 and n > 2 else 1.0 for i in range(n)]
    room_w = c["safe"][2] - gap * (n - 1)
    room_h = _shot_room(c, 0.52)
    frames = "".join(_frame(c, x["url"], x.get("wh"), round(room_w * wt / sum(weights)), room_h) for x, wt in zip(shots, weights))
    body = f'<div class="grp d sr"><div class="shots">{frames}</div>{_words(c, 124)}{_foot_row(c, _dark(c["brand"]))}</div>'
    return _screens_done(c, body, "sr")


def labelled_screens(c):
    """2 or 3 real screenshots, each with a short label above it, then the words and the button row."""
    shots = _screens(c)
    n = max(1, len(shots))
    gap = _p(c, 22)
    room_w = c["safe"][2] - gap * (n - 1)
    room_h = _shot_room(c, 0.56)
    cols = "".join(f'<div class="scol"><div class="slab t">{esc(x.get("label", ""))}</div>{_frame(c, x["url"], x.get("wh"), round(room_w / n), room_h)}</div>' for x in shots)
    body = f'<div class="grp d ls"><div class="shots">{cols}</div>{_words(c, 118)}{_foot_row(c, _dark(c["brand"]))}</div>'
    return _screens_done(c, body, "ls")


# ------------------------------------------------------------------ member win
def member_win(c):
    cp, br = c["copy"], c["brand"]
    dark = _dark(br)
    surf = br.get("surface") or "#fff"
    sink = br["ink"] if dark else "#14202e"
    name = cp.get("person_name") or "A member"
    kick = f'<div class="mk t">{esc(cp["kicker"])}</div>' if cp.get("kicker") else ""
    body = (f'<div class="grp d mw"><div class="dtop">{kick}<h1 class="hl t" data-max="130">{esc(cp["headline"])}</h1></div>'
            f'<div class="dmid" id="mwmid"><div class="mwc"><div class="mwh"><span class="avt ini">{esc(name[:1])}</span><b class="t">{esc(name)}</b>'
            f'<span class="mwtag t">Win</span></div><p class="mwq t">{esc(cp.get("quote", ""))}</p>'
            f'<div class="mwr"><i></i><i></i><i></i></div></div></div>{_foot_row(c, True)}</div>')
    css = _base(c) + _sub(Template("""
.mw{color:$ink}.mw .hl{color:$ink}.mw .hl em{color:$acc}
.mk{font-family:$lab;font-weight:800;letter-spacing:.14em;text-transform:uppercase;font-size:$kf;margin-bottom:$g2}
.mwc{background:$surf;color:$sink;border-radius:$rd;padding:$cp;display:flex;flex-direction:column;gap:$g2;box-shadow:0 26px 70px rgba(0,0,0,.3);margin-top:$g}
.mwh{display:flex;align-items:center;gap:$g2}.mwh b{flex:1;font-size:$nf;font-weight:800}
.avt{flex:none;width:$av;height:$av;border-radius:50%;display:flex;align-items:center;justify-content:center;background:$acc;color:$afg;font-weight:900;font-size:$avf}
.mwtag{background:$pri;color:$opri;font-weight:800;font-size:$tf;padding:6px 20px;border-radius:999px;text-transform:uppercase;letter-spacing:.08em}
.mwq{font-weight:600;font-size:$qf;line-height:1.3}
.mwr{display:flex;gap:$g2}.mwr i{display:block;width:$rw;height:$rh;border-radius:999px;background:$mute}
"""), ink=br["ink"] if dark else "#ffffff", acc=br["accent"], lab=br["label_css"], surf=surf, sink=sink, pri=br["primary"],
                                opri=_on(br["primary"]), afg=br["accent_fg"], mute=mix(surf, sink, .14),
                                g=_p(c, 30), g2=_p(c, 18), kf=_p(c, 32), rd=_p(c, 34), cp=_p(c, 44), nf=_p(c, 44), av=_p(c, 90), avf=_p(c, 44),
                                tf=_p(c, 28), qf=_p(c, 60), rw=_p(c, 120), rh=_p(c, 40))
    top_bg = br["bg"] if dark else br["primary"]
    fields = (f'<div class="fld" style="top:0;background:{top_bg}"></div>'
              f'<div class="fld" data-top="#mwmid" data-pad="-{_p(c, 160)}" style="background:{br["primary"]}"></div>')
    return dict(body=body, css=css, fields=fields, bg="", base_bg=top_bg, base_fg="#fff")


MAKERS = {"notes": notes, "calendar": calendar, "pinned": pinned, "messages": messages, "lockscreen": lockscreen,
          "founder-post": founder_post, "dashboard": dashboard, "member-win": member_win, "screens-row": screens_row,
          "labelled-screens": labelled_screens}


def make(layout: str, ctx: dict) -> dict:
    return MAKERS[layout](ctx)
