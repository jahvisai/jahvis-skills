"""The advertiser's brand colors -> a full, readable color set for a page. Standard library only.

Where the colors come from (first one found wins):
  1. advertiser.json brand.design   the full design rules: {"mode": "dark", "palette": {"primary", "accent", "text",
                                    "background", ...}, "fonts": {"headline", "body"}}
  2. <ads folder>/brand/brand.json  {"colors": {"primary": "#0f6e7a", "accent": "#ffb703", "ink": "#12303a", "bg": "#eef7f8"}}
  3. brand.colors in advertiser.json (or an old client.json): ["#0f6e7a", "#ffb703"] first = primary, second = accent,
                                    or {"primary": ..., "accent": ..., "ink": ..., "bg": ...}
Only primary is needed. Colors are #rgb or #rrggbb. Fonts by job come from brand.design.fonts (read_fonts).

The page keeps the light or dark mode of the chosen style. Every pair of colors that carries text must reach 4.5:1.
When a brand color cannot, its lightness is moved (hue stays) and the change is written in the notes.
"""
from __future__ import annotations

import colorsys
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
TEXT = 4.5      # normal text
UI = 3.0        # a button or border against the page
TOKENS = ("bg", "ink", "muted", "accent", "accent_ink", "accent2", "surface", "dark", "dark_ink", "line", "line_strong")


def norm(h):
    h = str(h or "").strip()
    if not HEX.match(h):
        return None
    h = h.lstrip("#").lower()
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    return "#" + h


def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def to_hex(r, g, b):
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(c * 255))) for c in (r, g, b))


def lum(h):
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    r, g, b = (f(c) for c in rgb(h))
    return .2126 * r + .7152 * g + .0722 * b


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + .05) / (lb + .05)


def hls(h):
    r, g, b = rgb(h)
    return colorsys.rgb_to_hls(r, g, b)  # (hue 0-1, lightness, saturation)


def from_hls(h, l, s):
    return to_hex(*colorsys.hls_to_rgb(h % 1.0, max(0, min(1, l)), max(0, min(1, s))))


def mix(a, b, t):
    ra, rb = rgb(a), rgb(b)
    return to_hex(*(x + (y - x) * t for x, y in zip(ra, rb)))


def is_dark(h):
    return lum(h) < 0.18


def with_lightness(hex_, l):
    h, _, s = hls(hex_)
    return from_hls(h, l, s)


def fit(fg, bgs, need):
    """Move fg's lightness (same hue) away from the backgrounds until it reaches `need` on all of them. Returns hex."""
    if all(contrast(fg, b) >= need for b in bgs):
        return fg
    h, l0, s = hls(fg)
    avg = sum(lum(b) for b in bgs) / len(bgs)
    step = -0.01 if avg > 0.4 else 0.01
    l = l0
    for _ in range(100):
        l += step
        if not 0 <= l <= 1:
            break
        c = from_hls(h, l, s)
        if all(contrast(c, b) >= need for b in bgs):
            return c
    return "#000000" if avg > 0.4 else "#ffffff"


FONT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 _-]{0,60}$")


def _design(cj: dict) -> dict:
    d = (cj.get("brand") or {}).get("design") if isinstance(cj.get("brand"), dict) else None
    return d if isinstance(d, dict) else {}


def read_fonts(cj: dict):
    """Fonts by job from brand.design.fonts: ({"headline": ..., "body": ...}, problems). Only plain font names are kept."""
    fonts = _design(cj).get("fonts")
    out, problems = {}, []
    if isinstance(fonts, dict):
        for job in ("headline", "body"):
            v = str(fonts.get(job) or "").strip()
            if not v:
                continue
            if FONT_NAME.match(v):
                out[job] = v
            else:
                problems.append(f"brand.design.fonts.{job} '{v}' is not a plain font name, so it was skipped")
    return out, problems


def read_brand(client: Path, cj: dict):
    """Returns ({primary, accent?, ink?, bg?, mode?}, where, problems) or (None, "", [])."""
    problems = []
    cands = []
    design = _design(cj)
    pal = design.get("palette") if isinstance(design.get("palette"), dict) else {}
    if pal:
        cands.append(("advertiser.json brand.design", {"primary": pal.get("primary") or pal.get("brand"), "accent": pal.get("accent"),
                                                       "ink": pal.get("text") or pal.get("ink"), "bg": pal.get("background") or pal.get("bg")}))
    mode = design.get("mode") if design.get("mode") in ("light", "dark") else None
    try:
        bj = advertiser.locate(client).file("brand/brand.json") if client else None
    except advertiser.AdvertiserError:
        bj = None
    if bj is None or not bj.exists():
        bj = Path(client) / "brand" / "brand.json" if client else None
    if bj is not None and bj.exists():
        try:
            cands.append(("brand/brand.json", json.loads(bj.read_text()).get("colors")))
        except (json.JSONDecodeError, AttributeError):
            problems.append("brand/brand.json is not valid JSON, so it was skipped")
    cands.append((f"{cj.get('_source') or 'client.json'} brand.colors", (cj.get("brand") or {}).get("colors")))
    for where, c in cands:
        if isinstance(c, list):
            c = {k: v for k, v in zip(("primary", "accent"), c)}
        if not isinstance(c, dict):
            continue
        out = {}
        for k in ("primary", "accent", "ink", "bg"):
            if c.get(k) in (None, ""):
                continue
            v = norm(c[k])
            if v:
                out[k] = v
            else:
                problems.append(f"{where} {k} '{c[k]}' is not a #rrggbb color, so it was skipped")
        if out.get("primary"):
            if mode and where.endswith("brand.design"):
                out["mode"] = mode
            return out, where, problems
    return None, "", problems


def derive(base: dict, brand: dict):
    """base = the style's tokens. Returns (new tokens, notes). Only keys that exist in base are replaced."""
    notes = []
    if brand.get("bg"):
        mode_dark = is_dark(brand["bg"])
    elif brand.get("mode") in ("light", "dark"):
        mode_dark = brand["mode"] == "dark"  # brand.design says light or dark: it beats the style's own mode
    else:
        mode_dark = is_dark(base["bg"])
    p = brand["primary"]
    h, _, s = hls(p)
    gray = s < 0.08
    ts = 0.05 if gray else min(s * 0.5, 0.30)  # how much of the brand hue tints the page
    if mode_dark:
        bg = brand.get("bg") or from_hls(h, .085, ts)
        surface = mix(bg, "#ffffff", .07)
        ink = brand.get("ink") or from_hls(h, .94, min(ts, .2))
        dark = mix(bg, "#000000", .35)
        dark_ink = ink
    else:
        bg = brand.get("bg") or from_hls(h, .955, ts)
        surface = mix(bg, "#ffffff", .75)
        ink = brand.get("ink") or from_hls(h, .10, min(ts + .1, .4))
        dark = from_hls(h, .09, min(ts + .1, .35))
        dark_ink = from_hls(h, .95, .15)
    t = {"bg": bg, "surface": surface}
    ink2 = fit(ink, [bg, surface], 7.0)
    if ink2 != ink:
        notes.append(f"text color {ink} was moved to {ink2} so it reads clearly on the page background")
    t["ink"] = ink2
    t["muted"] = fit(mix(ink2, bg, .30), [bg, surface], 5.0)
    t["dark"], t["dark_ink"] = dark, fit(dark_ink, [dark], 7.0)

    # the button color: search by lightness for the nearest color that has readable button text and stands out from the page
    h0, l0, s0 = hls(p)
    light_text, dark_text = "#ffffff", fit(from_hls(h, .08, .2), [bg], 7.0) if not mode_dark else bg
    if mode_dark:
        dark_text = bg

    def ok(c, strict):
        best = max((light_text, dark_text), key=lambda x: contrast(x, c))
        return contrast(best, c) >= TEXT and (contrast(c, bg) >= UI or not strict), best
    pick = None
    for strict in (True, False):
        for d in range(0, 101):
            for sign in (1, -1):
                l = l0 + sign * d / 100
                if not 0.02 <= l <= 0.98:
                    continue
                c = from_hls(h0, l, s0)
                good, txt = ok(c, strict)
                if good:
                    pick = (c, txt)
                    break
            if pick:
                break
        if pick:
            break
    accent, accent_ink = pick or (p, "#ffffff")
    if accent != p:
        why = []
        if contrast(p, bg) < UI:
            why.append("too close to the page color to stand out as a button")
        if contrast(max((light_text, dark_text), key=lambda x: contrast(x, p)), p) < TEXT:
            why.append("the button words would be hard to read")
        notes.append(f"brand color {p} was changed to {accent} for buttons ({' and '.join(why) or 'to pass the 4.5:1 text check'}); same hue, lightness moved")
    else:
        notes.append(f"brand color {p} is used as it is for buttons")
    t["accent"], t["accent_ink"] = accent, accent_ink
    a2 = brand.get("accent") or accent
    a2f = fit(a2, [bg, surface], TEXT)
    if brand.get("accent") and a2f != a2:
        notes.append(f"second brand color {a2} was changed to {a2f} for small colored text (needs 4.5:1 on the page)")
    t["accent2"] = a2f
    r, g, b = (round(c * 255) for c in rgb(ink2))
    t["line"] = f"rgba({r},{g},{b},.16)"
    t["line_strong"] = fit(mix(ink2, bg, .45), [bg], UI)
    if brand.get("bg") is None and mode_dark != is_dark(base["bg"]):
        pass
    out = dict(base)
    out.update({k: v for k, v in t.items() if k in base})
    return out, notes
