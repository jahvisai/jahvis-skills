"""The advertiser's brand for jah-static-ads: colors and fonts by job, and the brand check that fails a build which breaks them.

Where the brand comes from, first match wins:
  1. advertiser.json brand.design: mode (light or dark), palette by job (background, surface, text, primary, headline, accent,
     on_primary), fonts by job (headline, body, label, any extra), headline.colors, headline.never_colors, banned_backgrounds, never.
  2. The old short form: brand/brand.json colors (primary, accent, ink, bg) and font, then brand.colors and brand.fonts.
Every font file in the brand fonts folder is loaded, so layouts can use a headline, body and label font.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

import advertiser
import checks
import wsfiles

HEX = re.compile(r"#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}")
FALLBACK = '"Helvetica Neue", Arial, sans-serif'


class BrandError(Exception):
    pass


def norm(c: str) -> str:
    h = str(c or "").strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}", h):
        h = "#" + "".join(ch * 2 for ch in h[1:])
    return h


def rgb(c: str) -> tuple:
    h = norm(c).lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def lum(c: str) -> float:
    return checks.luminance(rgb(c))


def mix(a: str, b: str, t: float) -> str:
    x, y = rgb(a), rgb(b)
    return "#%02x%02x%02x" % tuple(round(p + (q - p) * t) for p, q in zip(x, y))


def near(a: tuple, b: tuple, d: int = 14) -> bool:
    return all(abs(int(p) - int(q)) <= d for p, q in zip(a, b))


def _stack(name: str) -> str:
    return (f'"{name}", ' if name else "") + FALLBACK


def _read_brand_json(p: Path) -> dict:
    if not p.exists():
        return {}
    text = p.read_text().strip()
    if not text:
        return {}
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise BrandError(f"brand/brand.json is not valid JSON ({e})")
    return data if isinstance(data, dict) else {}


LOGO_NAMES = ("logo.svg", "logo.png", "logo.jpg")
LOGO_LIGHT_NAMES = ("logo-white.svg", "logo-white.png", "logo-light.svg", "logo-light.png")
LOGO_TYPES = (".svg", ".png", ".jpg", ".jpeg", ".webp")


def logo_places(client, value: str) -> list:
    """Where a brand.logo path may point: a full or ~/ path as written, else inside the ads folder, the brand folder or the work folder."""
    w = wsfiles.ws(client)
    p = Path(os.path.expanduser(str(value).strip()))
    if p.is_absolute():
        return [p]
    bases = [w.ads] + [b for b in (getattr(w, "brand_folder", None), getattr(w, "root", None)) if b]
    return list(dict.fromkeys((Path(b) / p) for b in bases))


def find_logo(client, key: str, value) -> Path | None:
    """The file for brand.logo or brand.logo_light. None when the field is empty. A path that points at nothing stops the run."""
    if not str(value or "").strip():
        return None
    tried = logo_places(client, value)
    hit = next((t for t in tried if t.is_file()), None)
    if not hit:
        raise BrandError(f"advertiser.json brand.{key} is '{value}', and no file is there. Looked in: "
                         + ", ".join(_short(client, t) for t in tried) + ". Fix the path, or leave the field empty.")
    if hit.suffix.lower() not in LOGO_TYPES:
        raise BrandError(f"advertiser.json brand.{key} '{value}' is not a picture file ({', '.join(LOGO_TYPES)}).")
    return hit


def _short(client, path: Path) -> str:
    """A path a person can read: relative to the ads folder when it is inside it, else from the home folder (~/)."""
    try:
        return Path(path).resolve().relative_to(wsfiles.ads_dir(client).resolve()).as_posix()
    except ValueError:
        return advertiser.portable(path)


def logo_candidates(client, limit: int = 6) -> list:
    """Logo files found in the brand folder (three levels deep), for the doctor to suggest. Never used on their own."""
    w = wsfiles.ws(client)
    base = getattr(w, "brand_folder", None)
    if not base or not Path(base).is_dir():
        return []
    out = []
    for f in sorted(Path(base).rglob("*")):
        if len(f.relative_to(base).parts) <= 4 and f.is_file() and f.suffix.lower() in LOGO_TYPES and "logo" in f.name.lower():
            out.append(f.relative_to(base).as_posix())
            if len(out) >= limit:
                break
    return out


def load_brand(client) -> dict:
    adv = wsfiles.load(client)
    b = adv.get("brand") or {}
    design = b.get("design") or {}
    pal = design.get("palette") or {}
    bj = _read_brand_json(wsfiles.at(client, "brand/brand.json"))
    colors = bj.get("colors") or {}
    listed = b.get("colors") or []
    dark = str(design.get("mode", "")).lower() == "dark"
    primary = pal.get("primary") or colors.get("primary") or (listed[0] if listed else "#1f3a5f")
    accent = pal.get("accent") or colors.get("accent") or (listed[1] if len(listed) > 1 else "#f2a900")
    ink = pal.get("text") or colors.get("ink") or ("#f2f2f2" if dark else "#14202e")
    bg = pal.get("background") or colors.get("bg") or ("#0d1117" if dark else "#f4f7fa")
    for k, v in (("primary", primary), ("accent", accent), ("ink", ink), ("bg", bg)):
        if not HEX.fullmatch(str(v)):
            raise BrandError(f"brand color {k} '{v}' is not a hex color like #1f3a5f")
    surface = pal.get("surface") or (mix(bg, ink, 0.1) if dark else "#ffffff")
    head = design.get("headline") or {}
    allowed = [norm(c) for c in head.get("colors") or []]
    never = [norm(c) for c in head.get("never_colors") or []]
    hl = norm(pal.get("headline") or "")
    if allowed and hl not in allowed:
        hl = allowed[0]
    em = (allowed[1] if len(allowed) > 1 else allowed[0]) if allowed else norm(accent)
    if em in never:
        em = hl or norm(ink)
    for k, v in (("surface", surface), ("headline", hl), ("on_primary", pal.get("on_primary") or "")):
        if v and not HEX.fullmatch(str(v)):
            raise BrandError(f"brand color {k} '{v}' is not a hex color like #1f3a5f")
    fonts = design.get("fonts") or {}
    one = bj.get("font") or ((b.get("fonts") or [""])[0])
    body_font = fonts.get("body") or one
    head_font = fonts.get("headline") or body_font
    label_font = fonts.get("label") or body_font
    fontface = ""
    fdir = wsfiles.at(client, "brand/fonts")
    for f in sorted(fdir.glob("*")) if fdir.exists() else []:
        if f.suffix.lower() in (".ttf", ".otf", ".woff", ".woff2"):
            fam = f.stem.split("-")[0]
            weight = "700" if re.search(r"bold|black|heavy", f.stem, re.I) else "100 900"
            fontface += f'@font-face{{font-family:"{fam}";src:url("{f.as_uri()}");font-weight:{weight}}}'
    logo = light = None            # advertiser.json brand.logo and brand.logo_light win; else the usual file names in the brand folder
    named, named_light = find_logo(client, "logo", b.get("logo")), find_logo(client, "logo_light", b.get("logo_light"))
    if named:
        logo = named.as_uri()
    if named_light:
        light = named_light.as_uri()
    for name in LOGO_NAMES if not logo else ():
        p = wsfiles.at(client, f"brand/{name}")
        if p.exists():
            logo = p.as_uri()
            break
    for name in LOGO_LIGHT_NAMES if not light else ():
        p = wsfiles.at(client, f"brand/{name}")
        if p.exists():
            light = p.as_uri()
            break
    on_acc = pal.get("on_primary") if pal.get("on_primary") and norm(accent) == norm(primary) else None
    return {"logo_light_url": light, "name": adv.get("name") or "Your business", "primary": primary, "accent": accent, "ink": ink, "bg": bg,
            "surface": surface, "hl": hl, "em": em, "mode": "dark" if dark else ("light" if design.get("mode") else ""),
            "accent_fg": on_acc or ("#101418" if lum(accent) > 0.35 else "#ffffff"),
            "font_css": _stack(body_font), "head_css": _stack(head_font), "label_css": _stack(label_font),
            "fonts": {"body": body_font, "headline": head_font, "label": label_font, **{k: v for k, v in fonts.items() if k not in ("body", "headline", "label")}},
            "fontface": fontface, "logo_url": logo, "design": design}


def brand_css(brand: dict) -> str:
    """Rules a layout gets on top of its own CSS: the brand's headline color, highlight color and fonts by job."""
    css = f".hl{{font-family:{brand['head_css']}}}.kicker,.ctasub,.foot,.srcline,.chip{{font-family:{brand['label_css']}}}"
    if brand.get("hl"):
        css += f".hl{{color:{brand['hl']}!important}}"
    if brand.get("design"):
        css += f".hl em{{color:{brand['em']}!important}}"
    return css


def _pixels(png: Path, step: int = 6):
    w, h, rows = checks.read_png_rows(png)
    for y in range(0, h, step):
        row = rows[y]
        for x in range(0, w, step):
            yield row[x * 3], row[x * 3 + 1], row[x * 3 + 2]


def problems(brand: dict, items: list, notext_png: Path, base_bg: str, has_photo: bool, label: str = "") -> list:
    """Every design rule the drawn ad breaks, in plain words. [] when there are no design rules (see note())."""
    d = brand.get("design") or {}
    if not d:
        return []
    out = []
    mode = str(d.get("mode", "")).lower()
    px = list(_pixels(notext_png))
    mean = sum(checks.luminance(p) for p in px) / max(1, len(px))
    bgc = norm(base_bg) if HEX.fullmatch(str(base_bg or "")) else ""
    if mode == "dark" and ((bgc and lum(bgc) > 0.4) or (not has_photo and mean > 0.4)):
        out.append(f"{label}the background is light ({bgc or 'mostly light pixels'}), and this brand is dark-mode only. Use a dark background.")
    if mode == "light" and bgc and lum(bgc) < 0.03 and bgc not in {norm(brand[k]) for k in ("primary", "accent", "surface", "bg")}:
        out.append(f"{label}the background is near black ({bgc}), and this brand is light-mode. Use a light background or a brand color.")
    for ban in d.get("banned_backgrounds") or []:
        bn = norm(ban)
        share = sum(1 for p in px if near(p, rgb(bn), 10)) / max(1, len(px))
        if bgc == bn or share > 0.25:
            out.append(f"{label}the background uses {bn}, which design.banned_backgrounds forbids.")
    head = d.get("headline") or {}
    never = [norm(c) for c in head.get("never_colors") or []]
    allowed = [norm(c) for c in head.get("colors") or []]
    seen = set()
    for it in items:
        if it.get("k") != "hl":
            continue
        r, g, b, _a = checks.css_color(it.get("c", ""))
        col = (round(r), round(g), round(b))
        word = it.get("t", "")
        which = "a highlighted headline word" if it.get("e") else "the headline"
        for nv in never:
            if near(col, rgb(nv), 8) and (word, nv) not in seen:
                seen.add((word, nv))
                out.append(f"{label}{which} ('{word}') uses {nv}, which design.headline.never_colors forbids.")
        if allowed and not any(near(col, rgb(a), 8) for a in allowed) and (word, "allowed") not in seen:
            seen.add((word, "allowed"))
            out.append(f"{label}{which} ('{word}') uses #%02x%02x%02x, and design.headline.colors allows only {', '.join(allowed)}." % col)
    return out


def note(brand: dict) -> list:
    """What a person checks by eye, and a note when there are no design rules at all."""
    d = brand.get("design") or {}
    if not d:
        return ["brand check: no design rules in advertiser.json brand.design, so only the colors and font were used. Add brand.design to have the build check them."]
    lines = ["brand check: the design rules in advertiser.json brand.design were checked on every size."]
    for n in d.get("never") or []:
        lines.append(f"  check by eye: never {n}" if not str(n).lower().startswith("never") else f"  check by eye: {n}")
    return lines
