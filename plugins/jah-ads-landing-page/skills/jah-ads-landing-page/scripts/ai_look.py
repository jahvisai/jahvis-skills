"""A cheap check for pages that look made by a machine. It warns and gives the reason. It never blocks a build.

  python3 scripts/build_page.py look --folder <ads folder>
Rules: generic headline phrases, a small label above every section, the same card grid again and again, emojis,
placeholder copy, and three palettes that show up on a lot of generated pages.
"""
from __future__ import annotations

import re

import brand as B

GENERIC = re.compile(
    r"\b(elevate your|unlock (?:the|your)|revolution\w*|supercharge|next level|game[- ]?chang\w*|seamless\w*|cutting[- ]edge|all[- ]in[- ]one|"
    r"transform your|leverage|unleash|streamline|fast[- ]paced|trusted partner|one[- ]stop[- ]shop|world[- ]class|state[- ]of[- ]the[- ]art|"
    r"tailored (?:solutions|to your)|empower\w*|innovative solutions?|your journey|reimagine\w*|holistic)\b", re.I)
EMOJI = re.compile("[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B50\u2705\u274C\u2764]")
PLACEHOLDER = re.compile(
    r"(lorem ipsum|\byour (?:company|business|brand) name\b|\[[^\]\d]{2,40}\]|\btbd\b|coming soon|insert [\w ]{2,25} here|"
    r"\bxxx+\b|\b(?:john|jane) doe\b|\bacme\b|click here|example text|tagline here|headline here|your text here)", re.I)
GRIDS = {"tiles", "features", "steps", "proof.stats", "proof.credentials", "team"}
SKIP_KEYS = {"c", "id", "name", "file", "focus", "v", "href", "map_link", "image", "images"}


def _strings(o, key=""):
    if isinstance(o, str):
        if key not in SKIP_KEYS:
            yield o
    elif isinstance(o, dict):
        for k, v in o.items():
            yield from _strings(v, k)
    elif isinstance(o, list):
        for v in o:
            yield from _strings(v, key)


def palette_flags(tokens: dict):
    """Palettes that many generated pages share. Returns a list of (rule, reason)."""
    out = []
    try:
        bg, ac = tokens["bg"], tokens["accent"]
    except KeyError:
        return out
    bh, bl, bs = B.hls(bg)
    ah, al, as_ = B.hls(ac)
    if B.lum(bg) > .8 and 25 / 360 <= bh <= 60 / 360 and bs >= .15 and (ah <= 28 / 360 or ah >= 350 / 360) and as_ >= .4:
        out.append(("palette", "a cream page with a terracotta accent is the most common generated palette. Use the advertiser's own brand colors or a less expected pair"))
    if B.lum(bg) < .03 and as_ >= .85 and .4 <= al <= .75:
        out.append(("palette", "a black page with one loud accent color is a common generated look. Try the advertiser's brand colors or a softer pair"))
    if 255 / 360 <= ah <= 300 / 360 and as_ > .5:
        out.append(("palette", "a purple accent is a common generated look. Use the advertiser's brand colors unless purple is theirs"))
    return out


def look(page: dict, tokens: dict | None = None, brand_colors: bool = False):
    """Returns a list of {"rule", "reason"}. brand_colors=True means the palette is the advertiser's own, so it is not judged."""
    w = []
    texts = list(_strings({"sections": page.get("sections", []), "meta": page.get("meta", {})}))
    blob = " \n".join(texts)
    for m in sorted({m.group(0).lower() for m in GENERIC.finditer(blob)}):
        w.append({"rule": "generic-phrase", "reason": f"\"{m}\" could be on any website. Say the specific thing this business does, with a number or a name"})
    if EMOJI.search(blob):
        w.append({"rule": "emoji", "reason": "emojis in the copy look generated and print badly on some phones. Use words or a real photo"})
    for m in sorted({m.group(0).lower() for m in PLACEHOLDER.finditer(blob)}):
        w.append({"rule": "placeholder", "reason": f"placeholder wording \"{m}\" is still on the page. Replace it with the real fact or remove the line"})
    secs = page.get("sections", [])
    titled = [s for s in secs if s.get("title")]
    labelled = [s for s in titled if s.get("kicker")]
    if len(titled) >= 4 and len(labelled) / len(titled) >= .75:
        w.append({"rule": "labels", "reason": f"{len(labelled)} of {len(titled)} sections start with a small uppercase label. Keep one or two; let the headings do the work"})
    sizes: dict = {}
    for s in secs:
        if s.get("c") in GRIDS and isinstance(s.get("items"), list):
            sizes.setdefault(len(s["items"]), []).append(s["c"])
    for n, names in sorted(sizes.items()):
        if len(names) >= 3:
            w.append({"rule": "same-grid", "reason": f"{len(names)} sections ({', '.join(names)}) are the same grid of {n} cards. Make one of them a list, a table, a photo or one big number"})
    if tokens and not brand_colors:
        w += [{"rule": r, "reason": why} for r, why in palette_flags(tokens)]
    return w
