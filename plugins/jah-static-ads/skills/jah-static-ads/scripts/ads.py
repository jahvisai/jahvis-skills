#!/usr/bin/env python3
"""jah-static-ads: make static Meta ad images from approved ideas. Standard library only (plus Chrome).

Commands (all take --client <folder>):
  doctor     which image engines are ready, the model ids, what you have spent
  styles     the 13 ad styles (--id X prints one style's section)
  choose     pick the best style for an idea, with the reason, the missing facts, the picture price and what is ruled out
  refs       list your reference photos (brand/references/) and check the pack describes each one
  from-url   pull the public photos and facts from a web address (saves photos only after --confirm-rights)
  plan       read brief.json, write creative/<idea>/concept.json for each approved static idea
  shotplan   show every picture to be made, with the engine, the price and anything that will be refused
  generate   make a NEW scene from the reference photos (free engine first; a paid one needs --yes and fits your cap)
  likeness   record the side-by-side check of a picture against the real photo, and a person's yes
  render     draw every concept at 1x1, 4x5 and 9x16, then check every size
  sheet      one contact sheet picture of every ad
  launch     write launch-sheet.json rows
  check      re-check the finished files and the launch sheet

Exit code 0 means every check passed. Zero ads rendered is a failure, never a pass.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import html as htmllib
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import checks  # noqa: E402
import choose  # noqa: E402
import engines  # noqa: E402
import layouts  # noqa: E402
import refs  # noqa: E402
import rules  # noqa: E402

# Meta's recommended sizes (checked 2026-12-19): 4:5 = 1440x1800, 9:16 = 1440x2560. No official 1:1 size was found: 1440x1440 keeps the same width.
SIZES = {"1x1": (1440, 1440), "4x5": (1440, 1800), "9x16": (1440, 2560)}
ASPECT = {"1x1": "1:1", "4x5": "4:5", "9x16": "9:16"}
# 9:16 keeps about 14% top, 35% bottom and 6% each side free of text and logos (Meta Reels guide). Others: 6% all round.
HEADLINE_MAX = 27   # Facebook feed headline length
PRIMARY_MAX = 125   # Instagram feed primary text, before "more"


class Fail(Exception):
    pass

CTA_ENUM = {"apply now": "APPLY_NOW", "book now": "BOOK_TRAVEL", "buy now": "BUY_NOW", "contact us": "CONTACT_US", "download": "DOWNLOAD",
            "get offer": "GET_OFFER", "get quote": "GET_QUOTE", "learn more": "LEARN_MORE", "no button": "NO_BUTTON", "open link": "OPEN_LINK",
            "shop now": "SHOP_NOW", "sign up": "SIGN_UP", "subscribe": "SUBSCRIBE", "watch more": "WATCH_MORE"}


def cta_enum(label: str) -> str:
    """The brief holds a button label like "Book Now". The launch sheet holds Meta's button name (BOOK_TRAVEL is Meta's name for Book Now)."""
    s = str(label or "").strip()
    if re.fullmatch(r"[A-Z_]+", s):
        return s
    return CTA_ENUM.get(s.lower(), "LEARN_MORE")



def safe_box(size_key: str):
    W, H = SIZES[size_key]
    if size_key == "9x16":
        top, bottom, side = round(H * 0.14), round(H * 0.35), round(W * 0.06)
    else:
        top = bottom = round(H * 0.06)
        side = round(W * 0.06)
    return side, top, W - 2 * side, H - top - bottom


def find_chrome() -> str:
    env = os.environ.get("CHROME_PATH")
    cands = [env] if env else []
    cands += ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Chromium.app/Contents/MacOS/Chromium",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"]
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"):
        p = shutil.which(name)
        if p:
            cands.append(p)
    for c in cands:
        if c and Path(c).exists():
            return c
    raise Fail("Chrome not found. Install Google Chrome, or set CHROME_PATH to its file.")


def png_size(path: Path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise Fail(f"{path.name} is not a PNG")
    return struct.unpack(">II", head[16:24])


def chrome_run(args: list[str], timeout=90) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as prof:
        cmd = [find_chrome(), "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
               "--allow-file-access-from-files", f"--user-data-dir={prof}", "--virtual-time-budget=6000"] + args
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def screenshot(html_path: Path, out: Path, w: int, h: int):
    r = chrome_run([f"--window-size={w},{h}", "--force-device-scale-factor=1", f"--screenshot={out}", html_path.as_uri()])
    if not out.exists():
        raise Fail("Chrome made no picture: " + (r.stderr or "")[-300:])
    got = png_size(out)
    if got != (w, h):
        raise Fail(f"{out.name} came out {got[0]}x{got[1]}, wanted {w}x{h}")


def measure_page(html_path: Path, w: int, h: int, notext_png: Path) -> dict:
    """One Chrome run on the page with its words hidden: reads the page's own measurements and takes a small picture of what is behind the words."""
    for _try in range(2):     # a busy machine can make Chrome stop before the page finishes: try once more
        r = chrome_run([f"--window-size={w},{h}", "--force-device-scale-factor=0.5", f"--screenshot={notext_png}", "--dump-dom", html_path.as_uri() + "?notext=1"])
        if 'data-fit="' in r.stdout and notext_png.exists():
            break

    def attr(name):
        m = re.search(r'data-%s="([^"]*)"' % name, r.stdout)
        return htmllib.unescape(m.group(1)) if m else None
    fit, out = attr("fit"), attr("outside")
    if fit is None or out is None or not notext_png.exists():
        raise Fail("the page never finished measuring itself (fonts or photo did not load)")
    try:
        items = json.loads(attr("items") or "[]")
    except ValueError:
        items = []
    return {"fit": int(fit), "outside": int(out), "hit": (attr("hit") or "").split(), "clash": (attr("clash") or "").split(), "items": items, "which": attr("which") or ""}


# ---------- client folder ----------

def read_json(p: Path, what: str):
    if not p.exists():
        raise Fail(f"{what} not found: {p}")
    try:
        return json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"{p.name} is not valid JSON ({e})")


def lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def load_brand(client: Path) -> dict:
    cj = read_json(client / "client.json", "client.json")
    bj_path = client / "brand" / "brand.json"
    bj = json.loads(bj_path.read_text()) if bj_path.exists() else {}
    colors = bj.get("colors") or {}
    listed = (cj.get("brand") or {}).get("colors") or []
    primary = colors.get("primary") or (listed[0] if listed else "#1f3a5f")
    accent = colors.get("accent") or (listed[1] if len(listed) > 1 else "#f2a900")
    ink = colors.get("ink") or "#14202e"
    bg = colors.get("bg") or "#f4f7fa"
    for k, v in (("primary", primary), ("accent", accent), ("ink", ink), ("bg", bg)):
        if not re.fullmatch(r"#[0-9a-fA-F]{3}|#[0-9a-fA-F]{6}", v):
            raise Fail(f"brand color {k} '{v}' is not a hex color like #1f3a5f")
    font = bj.get("font") or ((cj.get("brand") or {}).get("fonts") or [""])[0]
    fontface = ""
    for f in sorted((client / "brand" / "fonts").glob("*")) if (client / "brand" / "fonts").exists() else []:
        if f.suffix.lower() in (".ttf", ".otf", ".woff", ".woff2"):
            fontface += f'@font-face{{font-family:"{f.stem.split("-")[0]}";src:url("{f.as_uri()}");font-weight:100 900}}'
    stack = ", ".join(x for x in [f'"{font}"' if font else "", '"Helvetica Neue"', "Arial", "sans-serif"] if x)
    if font and fontface and f'"{font}"' not in fontface:
        fontface += ""
    logo = None
    for name in ("logo.svg", "logo.png", "logo.jpg"):
        if (client / "brand" / name).exists():
            logo = (client / "brand" / name).as_uri()
            break
    light = None
    for name in ("logo-white.svg", "logo-white.png", "logo-light.svg", "logo-light.png"):
        if (client / "brand" / name).exists():
            light = (client / "brand" / name).as_uri()
            break
    return {"logo_light_url": light, "name": cj.get("name", "Your business"), "primary": primary, "accent": accent, "ink": ink, "bg": bg,
            "accent_fg": "#101418" if lum(accent) > 0.35 else "#ffffff", "font_css": stack, "fontface": fontface,
            "logo_url": logo}


def concept_paths(client: Path, idea: str | None):
    base = client / "creative"
    out = sorted(base.glob("*/concept.json")) if base.exists() else []
    return [p for p in out if not idea or p.parent.name == idea]


# ---------- commands ----------

IO_FACTORY = engines.IO   # tests replace this with a fake network and a fake shell
ITEMS = ("scene", "shape", "label_text", "logo", "colours", "hands", "face", "claims")
COPY_KEYS = ("kicker", "cta_sub", "items", "footer", "badge", "compare", "quote_by", "proof", "stat", "source", "source_url", "thread",
             "thread_title", "problem", "fix", "problem_title", "fix_title", "person_name", "person_role", "sub", "callouts")
AI_NOTE = ("Background scene made with AI from your reference photos. Meta may add an 'AI info' label: leave it, never strip picture metadata. "
           "The original untouched file is in creative/<idea>/source/.")


def styles_dir() -> Path:
    return Path(__file__).resolve().parent.parent / "references"


def load_styles() -> dict:
    data = json.loads((styles_dir() / "styles.json").read_text())
    return {s["id"]: s for s in data["styles"]}


def cmd_doctor(a):
    client = Path(a.client)
    env = engines.load_env(client / ".env")
    io = IO_FACTORY()
    cfg = engines.load_cfg(client)
    print("Chrome:", end=" ")
    try:
        print(find_chrome())
    except Fail as e:
        print("MISSING -", e)
    chain = engines.build_chain(env, cfg, io)
    print("Image engines ready, in the order they are tried:", ", ".join(chain) or "NONE")
    why = {"codex": "install Codex and run: codex login (ChatGPT plan, no key)", "gemini": "add GEMINI_API_KEY to .env",
           "fal": "add FAL_KEY to .env", "higgsfield": "install the Higgsfield CLI and run: higgsfield auth login"}
    for n in ("codex", "gemini", "fal", "higgsfield"):
        listed = n in cfg["engines"]
        state = "ready" if engines.available(n, env, io) else "not set up: " + why[n]
        print(f"  {n:11} {state}{'' if listed else '  (not in creative/settings.json engines, so never used)'}")
    S = engines.SETTINGS
    print(f"Model ids (one settings block, scripts/engines.py, checked {S['checked']}):")
    print(f"  gemini {S['gemini']['model']} (detail: {S['gemini']['detail_model']})  {S['gemini']['source_models']}")
    print(f"  fal    {S['fal']['model']}  {S['fal']['source']}")
    print(f"  codex  {S['codex']['what']}  {S['codex']['source']}")
    print(f"  higgsfield {S['higgsfield']['model']} via CLI  {S['higgsfield']['source']}")
    t = engines.ledger_total(client)
    print(f"Spent so far: ${t['usd']:.2f} and {t['credits']} credits. Caps: ${float(cfg['spend_cap_usd']):.2f} and {cfg['credit_cap']} credits.")
    print("(Which keys exist is shown by name only. No key value is ever printed.)")
    for rel in ("client.json", "brief.json", "brand/logo.svg", "brand/references"):
        print(f"{'ok     ' if (client / rel).exists() else 'missing'} {rel}")
    return 0


def style_section(sid: str) -> str:
    """Only this style's section of references/styles.md (so a run opens one short section, not the whole library)."""
    text = (styles_dir() / "styles.md").read_text()
    m = re.search(r"^## [^\n]*\(`" + re.escape(sid) + r"`\)\s*$.*?(?=^## |\Z)", text, re.S | re.M)
    if not m:
        raise Fail(f"no section for style '{sid}' in references/styles.md")
    return m.group(0).rstrip() + "\n"


def cmd_choose(a):
    results = choose.run(Path(a.client), a.idea or "")
    if a.apply:
        done = choose.apply_style(Path(a.client), results)
        print("style written to brief.json for:", ", ".join(done) if done else "none (every idea already had a style or layout)", file=sys.stderr)
    if a.json:
        print(json.dumps(results if not a.idea else results[0], indent=2))
    else:
        print("\n\n".join(choose.render(r) for r in results))
    return 0


def cmd_styles(a):
    if getattr(a, "id", None):
        if a.id not in load_styles():
            raise Fail(f"style '{a.id}' is not one of: {', '.join(load_styles())}")
        print(style_section(a.id), end="")
        return 0
    for s in load_styles().values():
        print(f"{s['id']:16} {s['layout']:11} {s['name']}: {s['why']}")
    return 0


def cmd_refs(a):
    client = Path(a.client)
    pack = refs.update_pack(client)
    n = len(pack["photos"])
    if not n:
        if a.require:
            raise Fail("0 reference photos in brand/references/. Add photos of the product, place, team, service or logo (or run from-url).")
        print("0 reference photos in brand/references/. You can still make people, places and scenes from text, but never your product.")
        return 0
    print(f"{n} reference photo(s) in brand/references/pack.json:")
    for e in pack["photos"]:
        print(f"  {e['file']:44} kind={e.get('kind') or '?':8} shows: {e.get('shows') or '(empty: open the photo and write it)'}")
    bad = refs.pack_problems(pack)
    if bad:
        print("\nFill these in brand/references/pack.json (open each photo first):")
        for b in bad:
            print(" -", b)
        return 1
    print("The reference pack is complete.")
    return 0


def cmd_from_url(a):
    client = Path(a.client)
    r = refs.from_url(client, a.url, IO_FACTORY(), a.confirm_rights or "")
    f = r["source"]["facts"]
    print(f"Page: {f.get('title') or '(no title)'}  price: {f.get('price') or 'not found'}")
    if not a.confirm_rights:
        print(f"Found {r['found']} photo(s). NOTHING was saved.")
        for i in r["source"]["images"]:
            print("  ", i["url"])
        print("Ask the owner: do you own these photos or have written permission to use them in ads? If yes, run again with --confirm-rights \"Their Name\".")
        return 0
    print(f"Saved {r['saved']} photo(s) in brand/references/ and wrote brand/references/source.json (facts and where each photo came from).")
    print("Next: python3 scripts/ads.py refs   then open each photo and fill in what it shows and what must stay exact.")
    return 0


def idea_ok(i: dict) -> bool:
    """Official brief.json shape: status "approved" and format "static"."""
    return i.get("status") == "approved" and str(i.get("format", "")).lower() == "static"


def cmd_plan(a):
    client = Path(a.client)
    brief = read_json(client / "brief.json", "brief.json")
    ideas = brief.get("ideas") if isinstance(brief, dict) else None
    if not ideas:
        raise Fail("brief.json has no 'ideas' list. Run the brief skill first.")
    chosen = [i for i in ideas if idea_ok(i)]
    if not chosen:
        raise Fail('no approved static ideas in brief.json (an idea needs status "approved" and format "static")')
    styles = load_styles()
    made = 0
    for i in chosen:
        iid = re.sub(r"[^a-z0-9-]+", "-", str(i.get("id") or "").lower()).strip("-")
        if not iid:
            raise Fail(f"idea '{i.get('name', '?')}' has no id")
        cp = i.get("copy") or {}
        d = i.get("static_design") or {}  # optional extras this skill reads: style, shot, layout, photo, items, badge, compare...
        style = d.get("style") or ""
        if style and style not in styles:
            raise Fail(f"{iid}: style '{style}' is not one of: {', '.join(styles)}")
        head = d.get("headline") or cp.get("on_image_line") or i.get("hook") or ""
        if not head:
            raise Fail(f"{iid}: no copy.on_image_line or hook for the image")
        p = client / "creative" / iid / "concept.json"
        if p.exists() and not a.force:
            print(f"keep   {iid} (concept.json exists)")
            continue
        photo = d.get("photo") or ""
        shot = dict(d.get("shot") or {})
        if not shot and d.get("photo_prompt"):
            shot = {"type": "scene", "scene": d["photo_prompt"], "refs": [], "needs_product": False}
        if shot:
            shot.setdefault("type", "scene")
            shot.setdefault("refs", [])
            shot.setdefault("needs_product", shot["type"] not in ("scene",) and bool(shot["refs"]))
            shot.setdefault("person", {"type": "none"})
        point = str(i.get("main_point") or "")
        sub = d["sub"] if "sub" in d else (point if len(point) <= 70 else "")
        copy = {"headline": head, "sub": sub, "cta": cp.get("cta") or "Learn More", "kicker": "", "cta_sub": "", "items": [], "footer": "",
                "badge": None, "compare": None, "quote_by": "", "proof": ""}
        for k in COPY_KEYS:
            if k in d:
                copy[k] = d[k]
        layout = d.get("layout") or (styles[style]["layout"] if style else ("photo" if photo or shot else "offer"))
        concept = {
            "id": iid, "style": style, "layout": layout, "copy": copy,
            "photo": photo, "photo_by_size": d.get("photo_by_size") or {}, "photo_focus": d.get("photo_focus", ""), "photo_min": d.get("photo_min", 0.44),
            "photo_source": d.get("photo_source") or ("client" if photo else ""), "shot": shot,
            "ad": {"primary_texts": cp.get("primary_texts") or [head], "headlines": cp.get("headlines") or [head[:HEADLINE_MAX]],
                   "descriptions": cp.get("descriptions") or [], "cta": cta_enum(cp.get("cta"))}}
        for k in ("before_after", "sample"):
            if k in d:
                concept[k] = d[k]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(concept, indent=2) + "\n")
        made += 1
        print(f"wrote  creative/{iid}/concept.json  (style {style or '-'}, layout {layout})")
    print(f"{made} concept(s) written, {len(chosen)} approved static idea(s) in brief.json")
    return 0


def refuse_checks(client: Path, c: dict, pack: dict):
    """Every refusal that can be decided before any picture is made."""
    cj = read_json(client / "client.json", "client.json")
    shot = c.get("shot") or {}
    if shot.get("scene") or shot.get("refs"):
        rules.check_scene_text(shot)
        rules.check_product(shot, pack)
        rules.check_person(client, shot.get("person"), True)
    if c.get("layout") == "review" and (shot.get("person") or {}).get("type") == "ai":
        raise rules.Refuse("REFUSED: an AI person cannot be the reviewer. Use a scene with no person.")
    return cj


def cmd_shotplan(a):
    client = Path(a.client)
    env = engines.load_env(client / ".env")
    io = IO_FACTORY()
    cfg = engines.load_cfg(client)
    chain = engines.build_chain(env, cfg, io)
    pack = refs.update_pack(client)
    paths = concept_paths(client, a.idea)
    if not paths:
        raise Fail("0 concepts. Run plan first.")
    lines = ["# Shot plan", "", "| idea | style | shot | references | people | first engine and price |", "|---|---|---|---|---|---|"]
    refused = 0
    for p in paths:
        c = json.loads(p.read_text())
        shot = c.get("shot") or {}
        if not shot.get("scene") and not shot.get("refs"):
            lines.append(f"| {c['id']} | {c.get('style') or c['layout']} | none: {c.get('photo_source') or 'no photo'} | - | - | no picture to make |")
            continue
        try:
            refuse_checks(client, c, pack)
            q = engines.quote(chain[0], cfg, {"refs": shot.get("refs")}, io) if chain else {"text": "no engine set up (run doctor)"}
            lines.append(f"| {c['id']} | {c.get('style') or c['layout']} | {shot.get('type')} | {', '.join(shot.get('refs') or []) or 'none (text only)'} | "
                         f"{(shot.get('person') or {}).get('type', 'none')} | {chain[0] if chain else '-'}: {q['text']} |")
        except rules.Refuse as e:
            refused += 1
            lines.append(f"| {c['id']} | {c.get('style') or c['layout']} | {shot.get('type')} | - | - | {e} |")
    out = client / "creative" / "shotplan.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {out.relative_to(client)}. Fallback order if the first engine fails: {' > '.join(chain[1:]) or 'none'}.")
    return 1 if refused else 0


def likeness_path(client: Path, iid: str) -> Path:
    return client / "creative" / iid / "likeness.json"


def load_likeness(client: Path, iid: str) -> dict:
    p = likeness_path(client, iid)
    return json.loads(p.read_text()) if p.exists() else {"attempts": []}


def make_compare(client: Path, ref_paths: list, gens: list, out: Path, n: int):
    """One picture: your real reference photos on the left, the new picture on the right. Open it and compare."""
    left = "".join(f'<figure><img src="{r.as_uri()}"><figcaption>REAL reference: {r.name}</figcaption></figure>' for r in ref_paths[:3])
    one = len(ref_paths) == 1
    lw, lcols, lmax = (460, "1fr", 900) if one else (900, "1fr 1fr", 440)
    page = (f'<!doctype html><meta charset="utf-8"><style>body{{margin:0;background:#222;color:#fff;font:700 22px Arial,sans-serif;width:1800px;height:1000px;display:flex;gap:20px;padding:20px;box-sizing:border-box}}'
            f'.l{{width:{lw}px;display:grid;grid-template-columns:{lcols};gap:16px;align-content:start}}figure{{margin:0}}figure img{{width:100%;max-height:{lmax}px;object-fit:contain;background:#333}}'
            f'.r{{flex:1;text-align:center}}.r img{{height:880px;max-width:48%;object-fit:contain;background:#333;margin:0 6px}}figcaption{{padding:6px 0;font-size:20px}}</style>'
            f'<body><div class="l">{left}</div><div class="r">{"".join(f'<img src="{g.as_uri()}">' for g in gens)}<div>NEW, attempt {n}: does it match the real thing?</div></div></body>')
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    screenshot(tmp, out, 1800, 1000)
    tmp.unlink()


def cmd_generate(a):
    client = Path(a.client)
    env = engines.load_env(client / ".env")
    io = IO_FACTORY()
    cfg = engines.load_cfg(client)
    pack = refs.update_pack(client)
    paths = concept_paths(client, a.idea)
    if not paths:
        raise Fail("no concepts. Run plan first.")
    made = 0
    for p in paths:
        c = json.loads(p.read_text())
        shot = c.get("shot") or {}
        iid = c["id"]
        if not shot.get("scene") and not shot.get("refs"):
            print(f"skip   {iid}: no shot to generate ({c.get('photo_source') or 'no photo'})")
            continue
        if c.get("photo_source") == "client" and not a.redo:
            print(f"skip   {iid}: uses the client's own photo")
            continue
        bad = refs.pack_problems(pack) if shot.get("refs") else []
        if bad:
            raise Fail("the reference pack is not finished: " + "; ".join(bad[:3]) + ". Run: ads.py refs")
        refuse_checks(client, c, pack)
        lk = load_likeness(client, iid)
        att = lk["attempts"]
        if att and att[-1]["status"] == "needs_check":
            raise Fail(f"{iid}: attempt {att[-1]['n']} has not been checked yet. Open creative/{iid}/compare-{att[-1]['n']}.png, then run likeness.")
        if att and att[-1]["status"] in ("passed", "confirmed") and not a.redo:
            print(f"ok     {iid}: attempt {att[-1]['n']} already {att[-1]['status']}. Use --redo to make another.")
            continue
        if len(att) >= 1 + int(cfg["redos"]):
            raise Fail(f"{iid}: {len(att)} attempts and none passed. Stop. Use a real photo for this ad, or change the shot.")
        fixes = []
        if att and att[-1]["status"] == "failed":
            fixes = [f"{k.replace('_', ' ')} did not match the reference" for k, v in att[-1]["items"].items() if v == "fail"]
            if att[-1].get("note"):
                fixes.append(att[-1]["note"])
        n = len(att) + 1
        chain = engines.build_chain(env, cfg, io, first=a.engine)
        ratios = ["9:16"] if shot.get("use_tall") else list(cfg["gen_aspects"])     # use_tall: one tall picture serves every size (a layout that crops hard)
        print(f"{iid}: attempt {n} of {1 + int(cfg['redos'])}. Engines: {' > '.join(chain) or 'none'}. Pictures: {', '.join(ratios)}")
        files, used, ref_paths = {}, None, []
        for ratio in ratios:
            key = ratio.replace(":", "x")
            prompt, ref_paths = refs.build_prompt(client, shot, pack, fixes, ratio=ratio, layout=c.get("layout", "photo"))
            job = {"prompt": prompt, "refs": ref_paths, "aspect": ratio}
            out = client / "creative" / iid / "source" / f"attempt-{n}-{key}.png"
            try:
                res = engines.generate(client, chain, env, cfg, job, out, io, a.yes, iid, detail=(n > 1))
            except engines.NeedYes as e:
                print(f"Nothing made. {len(ratios)} pictures per attempt ({', '.join(ratios)}), so the price below counts twice.", e)
                return 2
            except (engines.OverCap, engines.AllFailed) as e:
                raise Fail(str(e))
            for l in res["log"]:
                print(f"fallback: {l['engine']} {l['kind']}: {l['why']}")
            print(f"made   {out.relative_to(client)} with {res['engine']} ({res['model']}). {res['price']}")
            files[key] = str(out.relative_to(client))
            used = res
            chain = [res["engine"]] + [x for x in chain if x != res["engine"]]   # stay on the engine that worked
        first = files[ratios[0].replace(":", "x")]
        att.append({"n": n, "engine": used["engine"], "model": used["model"], "file": first, "files": files, "refs": shot.get("refs") or [],
                    "fixes": fixes, "status": "needs_check", "items": {}, "confirmed_by": ""})
        likeness_path(client, iid).write_text(json.dumps(lk, indent=2) + "\n")
        wide = files.get("4x5") or first
        c["photo"], c["photo_source"] = wide, "ai"
        c["photo_by_size"] = ({s2: files["9x16"] for s2 in SIZES} if shot.get("use_tall") else {"9x16": files["9x16"]}) if "9x16" in files else {}
        p.write_text(json.dumps(c, indent=2) + "\n")
        try:
            make_compare(client, ref_paths, [client / f for f in files.values()], client / "creative" / iid / f"compare-{n}.png", n)
            print(f"open   creative/{iid}/compare-{n}.png  (real photos on the left, new pictures on the right)")
        except Fail as e:
            print("note: no side-by-side picture:", e)
        print(f"next   check {', '.join(ITEMS)}, then: ads.py likeness --idea {iid} --attempt {n} --pass   (or --fail scene,shape,label_text,...)")
        made += 1
    print(f"{made} picture(s) made.")
    return 0


def cmd_likeness(a):
    client = Path(a.client)
    lk = load_likeness(client, a.idea)
    att = [x for x in lk["attempts"] if x["n"] == a.attempt]
    if not att:
        raise Fail(f"{a.idea}: no attempt {a.attempt}. Run generate first.")
    x = att[0]
    if a.confirm:
        if x["status"] != "passed":
            raise Fail("a person can confirm only an attempt that passed the check. Run likeness --pass first.")
        x["status"], x["confirmed_by"] = "confirmed", a.confirm
        print(f"confirmed by {a.confirm}: {a.idea} attempt {a.attempt}")
    else:
        na = [s for s in (a.na or "").split(",") if s]
        failed = [s for s in (a.fail or "").split(",") if s]
        for s in na + failed:
            if s not in ITEMS:
                raise Fail(f"unknown item '{s}'. Items: {', '.join(ITEMS)}")
        if not a.passed and not failed:
            raise Fail("say --pass, or --fail <items>")
        if a.passed and failed:
            raise Fail("--pass and --fail together make no sense")
        x["items"] = {i: ("n/a" if i in na else "fail" if i in failed else "pass") for i in ITEMS}
        x["status"] = "failed" if failed else "passed"
        x["note"] = a.note or ""
        print(f"{a.idea} attempt {a.attempt}: {x['status']}")
        if failed:
            left = 1 + int(engines.load_cfg(client)["redos"]) - len(lk["attempts"])
            print(f"redo: {left} left. Run generate again (it adds what failed to the prompt)." if left > 0 else "no redos left: use a real photo for this ad.")
        else:
            print("next: show the person the compare picture. Only after they say yes: ads.py likeness --idea %s --attempt %d --confirm \"Their Name\"" % (a.idea, a.attempt))
    likeness_path(client, a.idea).write_text(json.dumps(lk, indent=2) + "\n")
    return 0


def cmd_box(a):
    """Record where the whole product sits in a generated picture, and draw it on the picture so you can check it by eye."""
    client = Path(a.client)
    lk = load_likeness(client, a.idea)
    if not lk["attempts"]:
        raise Fail(f"{a.idea}: no picture yet. Run generate first.")
    x = next((t for t in lk["attempts"] if t["n"] == a.attempt), None) if a.attempt else lk["attempts"][-1]
    if not x:
        raise Fail(f"{a.idea}: no attempt {a.attempt}")
    if a.size not in (x.get("files") or {}):
        raise Fail(f"{a.idea}: attempt {x['n']} has no {a.size} picture")
    try:
        box = [float(v) for v in a.box.split(",")]
    except ValueError:
        raise Fail("--box wants 4 numbers: x0,y0,x1,y1")
    if not checks.box_valid(box):
        raise Fail("--box wants 4 numbers between 0 and 1 with x0<x1 and y0<y1")
    x.setdefault("box", {})[a.size] = box
    likeness_path(client, a.idea).write_text(json.dumps(lk, indent=2) + "\n")
    src = client / x["files"][a.size]
    w, h = checks.image_size(src)
    sc = 900.0 / h
    page = (f'<!doctype html><meta charset="utf-8"><body style="margin:0;background:#222"><div style="position:relative;width:{round(w * sc)}px;height:900px">'
            f'<img src="{src.as_uri()}" style="width:100%;height:100%"><div style="position:absolute;border:4px solid #f0f;box-sizing:border-box;'
            f'left:{box[0] * 100:.2f}%;top:{box[1] * 100:.2f}%;width:{(box[2] - box[0]) * 100:.2f}%;height:{(box[3] - box[1]) * 100:.2f}%"></div></div>')
    out = client / "creative" / a.idea / f"box-{x['n']}-{a.size}.png"
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    screenshot(tmp, out, round(w * sc), 900)
    tmp.unlink()
    print(f"saved the {a.size} product box for {a.idea} attempt {x['n']}. Open {out.relative_to(client)}: the pink frame must hug the WHOLE product, cap to base.")
    return 0


def gate_ai(client: Path, c: dict):
    """An AI picture is used only after the likeness check passed and a person confirmed it, and it is still the same file."""
    lk = load_likeness(client, c["id"])
    last = lk["attempts"][-1] if lk["attempts"] else None
    if not last or c.get("photo") not in (last.get("files") or {"x": last["file"]}).values():
        raise Fail(f"{c['id']}: the AI picture has no likeness record. Run generate, check it against the real photo, then likeness.")
    if last["status"] != "confirmed" or not last.get("confirmed_by"):
        raise Fail(f"{c['id']}: attempt {last['n']} is '{last['status']}'. It needs a passed likeness check and a person's yes "
                   f"(ads.py likeness --idea {c['id']} --attempt {last['n']} --confirm \"Name\").")
    for rel in (last.get("files") or {"x": last["file"]}).values():
        if not (client / rel).exists():
            raise Fail(f"{c['id']}: {rel} is gone")


def png_add_text(path: Path, key: str, text: str):
    """Write one note into the finished PNG (a tEXt chunk) so the file itself says it uses an AI picture."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[-12:][4:8] != b"IEND":
        raise Fail(f"{path.name} is not a normal PNG")
    body = key.encode("latin-1") + b"\0" + text.encode("latin-1", "replace")
    chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body) & 0xFFFFFFFF)
    path.write_bytes(data[:-12] + chunk + data[-12:])


def proof_entries(client: Path) -> list[str]:
    cj = read_json(client / "client.json", "client.json")
    return [str(x).strip() for x in ((cj.get("offer") or {}).get("proof") or []) if str(x).strip()]


def check_proof(client: Path, cid: str, copy: dict):
    """The review layout shows a quote and a proof line. Both must come word for word from client.json offer.proof."""
    entries = proof_entries(client)
    if not entries:
        raise Fail(f"{cid}: the review layout needs proof, and client.json has none in offer.proof. Add a real review or rating there first.")
    proof = str(copy.get("proof") or "").strip()
    if not proof:
        raise Fail(f"{cid}: the review layout needs copy.proof (a proof line copied from client.json offer.proof)")
    if proof not in entries:
        raise Fail(f"{cid}: copy.proof '{proof}' is not one of the lines in client.json offer.proof. Proof is never invented.")
    by = str(copy.get("quote_by") or "").strip()
    if by and not any(by in e for e in entries):
        raise Fail(f"{cid}: quote_by '{by}' is not in client.json offer.proof next to the quote")
    quote = re.sub(r"\*", "", str(copy.get("headline") or "")).strip().strip("\"\u201c\u201d")
    if not any(quote and quote in e for e in entries):
        raise Fail(f"{cid}: the quote '{quote}' does not appear in client.json offer.proof. Quotes are never invented.")


def render_concept(client: Path, brand: dict, cpath: Path, sizes: list, check_only: bool = False):
    c = json.loads(cpath.read_text())
    layout = c.get("layout", "offer")
    if layout not in layouts.LAYOUTS:
        raise Fail(f"{c['id']}: layout '{layout}' is not one of {layouts.LAYOUTS}")
    copy = dict(c.get("copy", {}))
    if not copy.get("headline"):
        raise Fail(f"{c['id']}: copy.headline is empty")
    cj = read_json(client / "client.json", "client.json")
    is_ai = c.get("photo_source") == "ai"
    shot = c.get("shot") or {}
    person = shot.get("person") or c.get("person")
    if is_ai:
        gate_ai(client, c)
        pack = refs.load_pack(client)
        if shot.get("scene") or shot.get("refs"):
            rules.check_scene_text(shot)
            rules.check_product(shot, pack)
    if person or layout == "founder":
        rules.check_person(client, person, is_ai)
    if layout == "founder":
        if is_ai or (person or {}).get("type") != "real":
            raise rules.Refuse("REFUSED: the founder style needs a REAL photo of a real person with their written OK, never an AI picture or an AI person.")
        copy.setdefault("person_name", person.get("name", ""))
        copy.setdefault("person_role", person.get("role", ""))
    if layout == "review" and (person or {}).get("type") == "ai":
        raise rules.Refuse("REFUSED: an AI person cannot be the reviewer. Use a scene with no person.")
    if layout == "stat":
        rules.check_claims(copy, cj)
    if layout == "thread":
        rules.check_thread(copy)
    if layout == "beforeafter":
        rules.check_before_after(client, c, cj)
        ba = c["before_after"]
        c = {**c, "photo": ba["before"]}
        copy["_photo2"] = (client / ba["after"]).as_uri()
        copy["footer"] = copy.get("footer") or f"Real client photos, {ba['date']}. Results vary."
    if cj.get("sample") or c.get("sample"):
        copy["_sample"] = True
    if layout in layouts.TOP_LAYOUTS and c.get("photo") and (is_ai or c.get("text_top")) and c.get("text_top", True):
        copy["_top"] = True
    photo = ""
    if c.get("photo"):
        pp = client / c["photo"]
        if not pp.exists():
            raise Fail(f"{c['id']}: photo {c['photo']} not found")
        photo = pp.as_uri()
    elif layout == "photo":
        print(f"note   {c['id']}: no photo, drawing a brand-color background")
    by_size = {}  # a different photo for one size, when no crop of the main photo fits
    for s, rel in (c.get("photo_by_size") or {}).items():
        if s not in SIZES:
            raise Fail(f"{c['id']}: photo_by_size has an unknown size {s}")
        if not (client / rel).exists():
            raise Fail(f"{c['id']}: photo {rel} not found")
        by_size[s] = (client / rel).as_uri()
    if layout in layouts.NEEDS_PROOF:
        check_proof(client, c["id"], copy)
    bd = brand
    if c.get("brand"):
        bd = {**brand, **c["brand"]}
    out_dir = cpath.parent
    build = out_dir / "_build"
    build.mkdir(exist_ok=True)
    attempt = load_likeness(client, c["id"])["attempts"][-1] if is_ai else None
    needs_box = bool(is_ai and shot.get("needs_product"))
    closeup = bool(shot.get("closeup"))
    rel_main = c.get("photo") or ""
    rel_by_size = dict(c.get("photo_by_size") or {})

    def one(s):
        W, H = SIZES[s]
        cp, probs = dict(copy), []
        focus = c.get("photo_focus") or ""
        if isinstance(focus, dict):
            focus = focus.get(s, "")
        pm = c.get("photo_min", 0.44)
        pm = float(pm.get(s, 0.44) if isinstance(pm, dict) else pm)
        if needs_box:
            used = rel_by_size.get(s) or rel_main
            key = next((k for k, v in (attempt.get("files") or {}).items() if v == used), None)
            bx = (attempt.get("box") or {}).get(key or "")
            if not bx or not checks.box_valid(bx):
                raise Fail(f"{c['id']}: no product box for the {key} picture. Open it, then run: ads.py box --idea {c['id']} --size {key} --box x0,y0,x1,y1 (fractions of the picture)")
            pos, zoom, _ = layouts.parse_focus(focus)
            if float(zoom) != 1.0:
                raise Fail(f"{c['id']}: photo_focus zoom cannot be used with a product box")
            if not closeup and checks.touches_edge(bx):
                probs.append(f"{c['id']}/{s}: the product touches the edge of the picture. Make the picture again with room around it, or set shot.closeup for a planned close-up")
            cb, cut = checks.map_box(bx, checks.image_size(client / used), layouts.photo_rect(layout, W, H), pos)
            if cut and not closeup:
                probs.append(f"{c['id']}/{s}: the frame cuts off the product at this size. Change photo_focus for {s}, or use a picture composed for it")
            cp["_box"] = cb
        hp = build / f"{s}.html"
        darkened = 0
        for boost in (0, 1, 2):         # words hard to read: darken the picture a little, then more, before giving up
            cp["_boost"] = boost
            page = layouts.build(layout, (W, H), safe_box(s), bd, cp, by_size.get(s, photo), focus, pm)
            hp.write_text(page)
            m = measure_page(hp, W, H, build / f"{s}-notext.png")
            con = checks.contrast_problems(m["items"], build / f"{s}-notext.png", W, H, label=f"{c['id']}/{s}: ")
            darkened = boost
            if not con:
                break
        png = out_dir / f"{s}.png"
        if not check_only:
            screenshot(hp, png, W, H)
            if is_ai:
                png_add_text(png, "ai-disclosure", f"Background picture made with AI ({attempt['engine']}) from reference photos. Words and layout drawn by code.")
        bad = (not m["fit"]) or m["outside"] or m["hit"] or m["clash"] or con or probs
        line = (f"{'FAIL' if bad else 'ok':4}   {c['id']}/{s}.png  {W}x{H}  text fits: {bool(m['fit'])}  outside safe box: {m['outside']}"
                f"  on product: {len(m['hit'])}  text clashes: {len(m['clash'])}  contrast fails: {len(con)}" + (f"  (picture darkened, step {darkened})" if darkened else ""))
        if not m["fit"]:
            probs.append(f"{c['id']}/{s}: text too long for its box")
        if m["outside"]:
            probs.append(f"{c['id']}/{s}: {m['outside']} item(s) outside the safe box ({m['which']})")
        if m["hit"]:
            probs.append(f"{c['id']}/{s}: words or logo sit on the product ({', '.join(sorted(set(m['hit'])))}). Plan more empty space in the shot, or move the text")
        if m["clash"]:
            probs.append(f"{c['id']}/{s}: text blocks overlap each other ({', '.join(m['clash'])})")
        return line, probs + con

    return build, [(f"{c['id']}/{s}", (lambda s=s: one(s))) for s in sizes]


def cmd_render(a):
    client = Path(a.client)
    brand = load_brand(client)
    sizes = a.sizes.split(",")
    for s in sizes:
        if s not in SIZES:
            raise Fail(f"unknown size {s}. Use 1x1, 4x5 or 9x16")
    paths = concept_paths(client, a.idea)
    if not paths:
        raise Fail("0 concepts to render. Run plan first. (Zero ads is a failure, not a pass.)")
    problems, tasks, builds = [], [], []
    for p in paths:
        bd, t = render_concept(client, brand, p, sizes, a.check_only)
        builds.append(bd)
        tasks += t
    jobs = a.jobs or min(4, os.cpu_count() or 2)
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, jobs)) as ex:
            results = list(ex.map(lambda t: t[1](), tasks))
    finally:
        for bd in builds:
            shutil.rmtree(bd, ignore_errors=True)
    for line, probs in results:
        print(line)
        problems += probs
    if problems:
        print("\nFix these, then render again:")
        for x in problems:
            print(" -", x)
        return 1
    print(f"\nRendered {len(paths)} ad(s) x {len(sizes)} size(s). All checks passed.")
    return 0


def cmd_sheet(a):
    client = Path(a.client)
    paths = concept_paths(client, None)
    rows = []
    for p in paths:
        c = json.loads(p.read_text())
        imgs = [(s, p.parent / f"{s}.png") for s in SIZES]
        if not all(f.exists() for _, f in imgs):
            raise Fail(f"{c['id']}: missing a size. Render first.")
        cells = "".join(f'<div class="c"><img src="{f.as_uri()}" style="height:{RH}px"><span>{s}</span></div>' for s, f in imgs)
        rows.append(f'<div class="r"><div class="n">{c["id"]}</div><div class="cs">{cells}</div></div>')
    if not rows:
        raise Fail("0 ads to put on a sheet")
    zone = ""
    if a.zones:
        zone = (f'<style>.c:last-of-type{{position:relative}}.c:last-of-type:before{{content:"";position:absolute;left:0;right:0;top:{round(RH*.14)}px;'
                f'height:{round(RH*.51)}px;border:3px dashed #e11;pointer-events:none;box-sizing:border-box}}</style>')
    W = 1500
    H = 70 + len(rows) * (RH + 90)
    page = (f'<!doctype html><meta charset="utf-8"><style>body{{margin:0;background:#e9ecef;font-family:Arial,sans-serif;width:{W}px}}'
            f'.r{{padding:20px 30px 0}}.n{{font-weight:700;font-size:22px;margin-bottom:8px;color:#222}}.cs{{display:flex;gap:24px;align-items:flex-end}}'
            f'.c{{display:flex;flex-direction:column;gap:6px;font-size:16px;color:#555}}.c img{{display:block;box-shadow:0 2px 10px rgba(0,0,0,.25)}}</style>{zone}'
            f'<body><div style="height:10px"></div>{"".join(rows)}</body>')
    out = Path(a.out).resolve() if a.out else client / "creative" / "contact-sheet.png"
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    screenshot(tmp, out, W, H)
    tmp.unlink()
    print("wrote", out)
    return 0


RH = 560


def cmd_launch(a):
    client = Path(a.client)
    cj = read_json(client / "client.json", "client.json")
    url = cj.get("website") or ""
    if not url:
        raise Fail("client.json has no website: the ads need a link")
    if a.url:
        url = a.url
    key = cj.get("client_key") or re.sub(r"[^a-z0-9]+", "-", cj.get("name", "client").lower()).strip("-")
    campaign = a.campaign or f"{key}-{(cj.get('goal') or {}).get('result', 'leads')}".lower().replace(" ", "-")
    sheet_p = client / "launch-sheet.json"
    sheet = json.loads(sheet_p.read_text()) if sheet_p.exists() else []
    if not isinstance(sheet, list):
        raise Fail("launch-sheet.json must be a list of rows")
    paths = concept_paths(client, a.idea)
    if not paths:
        raise Fail("0 concepts: nothing to add to the launch sheet")
    for p in paths:
        c = json.loads(p.read_text())
        files = {}
        for s in SIZES:
            f = p.parent / f"{s}.png"
            if not f.exists():
                raise Fail(f"{c['id']}/{s}.png is missing. Render first.")
            files[s] = f"creative/{c['id']}/{s}.png"
        ad = c.get("ad", {})
        is_ai = c.get("photo_source") == "ai"
        lk = (load_likeness(client, c["id"])["attempts"] or [{}])[-1] if is_ai else {}
        if is_ai and lk.get("status") != "confirmed":
            raise Fail(f"{c['id']}: the AI picture was never confirmed by a person. Run likeness --confirm first.")
        person_ai = ((c.get("shot") or {}).get("person") or {}).get("type") == "ai"
        name = f"{c['id']} | static | v1"
        row = {"ad_name": name, "idea": c["id"], "format": "static", "files": files,
               "primary_texts": ad.get("primary_texts", []), "headlines": ad.get("headlines", []),
               "descriptions": ad.get("descriptions", []), "cta": ad.get("cta", "LEARN_MORE"), "url": url,
               "utm": {"source": "meta", "medium": "paid", "campaign": campaign, "term": a.adset, "content": name},
               "approved": False,
               "ai": {"generated": is_ai, "engine": lk.get("engine", ""), "model": lk.get("model", ""), "people": "ai" if person_ai else "none_or_real",
                      "likeness_confirmed_by": lk.get("confirmed_by", ""), "references": lk.get("refs", []),
                      "note": (AI_NOTE + (" It shows an AI-made person: never present them as a real customer." if person_ai else "")) if is_ai else ""}}
        sheet = [r for r in sheet if r.get("ad_name") != name] + [row]
        print("row    ", name)
    sheet_p.write_text(json.dumps(sheet, indent=2) + "\n")
    print(f"wrote launch-sheet.json ({len(sheet)} row(s)). approved stays false until you approve each ad.")
    if a.adset == "ADSET-TBD":
        print("note: utm term is ADSET-TBD. Replace it with the real ad set name before launch (the ad-builder skill does this).")
    return 0


def cmd_check(a):
    client = Path(a.client)
    sheet = read_json(client / "launch-sheet.json", "launch-sheet.json")
    static = [r for r in sheet if r.get("format") == "static"]
    if not static:
        raise Fail("0 static rows in launch-sheet.json")
    bad = []
    for r in static:
        for s, rel in (r.get("files") or {}).items():
            f = client / rel
            if not f.exists():
                bad.append(f"{r['ad_name']}: {rel} missing")
            elif png_size(f) != SIZES[s]:
                bad.append(f"{r['ad_name']}: {rel} is {png_size(f)}, wanted {SIZES[s]}")
        if set(r.get("files", {})) != set(SIZES):
            bad.append(f"{r['ad_name']}: needs all of 1x1, 4x5, 9x16")
        for h in r.get("headlines", []):
            if len(h) > HEADLINE_MAX:
                bad.append(f"{r['ad_name']}: headline '{h}' is {len(h)} characters, Facebook feed shows {HEADLINE_MAX}")
        pt = r.get("primary_texts") or []
        if not pt:
            bad.append(f"{r['ad_name']}: no primary text")
        elif len(pt[0]) > PRIMARY_MAX:
            print(f"note   {r['ad_name']}: first primary text is {len(pt[0])} characters, Instagram cuts it after about {PRIMARY_MAX}")
        ai = r.get("ai") or {}
        if ai.get("generated") and not ai.get("likeness_confirmed_by"):
            bad.append(f"{r['ad_name']}: AI picture with no person's likeness confirmation")
        for k in ("source", "medium", "campaign", "term", "content"):
            if not (r.get("utm") or {}).get(k):
                bad.append(f"{r['ad_name']}: utm {k} is empty")
    if bad:
        print("Problems:")
        for b in bad:
            print(" -", b)
        return 1
    print(f"{len(static)} static row(s) checked. All passed.")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("doctor", cmd_doctor), ("styles", cmd_styles), ("choose", cmd_choose), ("refs", cmd_refs), ("from-url", cmd_from_url), ("plan", cmd_plan),
                     ("shotplan", cmd_shotplan), ("generate", cmd_generate), ("likeness", cmd_likeness), ("box", cmd_box), ("render", cmd_render),
                     ("sheet", cmd_sheet), ("launch", cmd_launch), ("check", cmd_check)):
        sp = sub.add_parser(name)
        sp.add_argument("--client", default=".", help="the client folder (default: this folder)")
        sp.set_defaults(fn=fn)
        if name in ("plan", "shotplan", "generate", "render", "launch", "choose"):
            sp.add_argument("--idea", help="only this idea id")
        if name == "choose":
            sp.add_argument("--json", action="store_true", help="print the answer as JSON")
            sp.add_argument("--apply", action="store_true", help="write the best style into brief.json (only where the idea has no style yet)")
        if name == "styles":
            sp.add_argument("--id", help="print only this style's section of references/styles.md")
        if name == "plan":
            sp.add_argument("--force", action="store_true", help="overwrite concept.json files")
        if name == "refs":
            sp.add_argument("--require", action="store_true", help="fail when there are 0 reference photos")
        if name == "from-url":
            sp.add_argument("url")
            sp.add_argument("--confirm-rights", help="the owner's name, after they say they may use these photos")
        if name == "generate":
            sp.add_argument("--yes", action="store_true", help="yes, spend the money shown")
            sp.add_argument("--engine", choices=["codex", "gemini", "fal", "higgsfield"], help="try this engine first")
            sp.add_argument("--redo", action="store_true", help="make another attempt")
        if name == "likeness":
            sp.add_argument("--idea", required=True)
            sp.add_argument("--attempt", type=int, required=True)
            sp.add_argument("--pass", dest="passed", action="store_true")
            sp.add_argument("--fail", help="comma list of items that did not match: " + ", ".join(ITEMS))
            sp.add_argument("--na", help="comma list of items that do not apply (no hands in the picture, say)")
            sp.add_argument("--note")
            sp.add_argument("--confirm", help="the person's name, only after they looked and said yes")
        if name == "render":
            sp.add_argument("--sizes", default="1x1,4x5,9x16")
            sp.add_argument("--jobs", type=int, default=0, help="pages drawn at the same time (default: up to 4)")
            sp.add_argument("--check-only", action="store_true", help="run every check but do not save the pictures (fast)")
        if name == "box":
            sp.add_argument("--idea", required=True)
            sp.add_argument("--attempt", type=int)
            sp.add_argument("--size", required=True, choices=["4x5", "9x16"], help="which generated picture the box is for")
            sp.add_argument("--box", required=True, help="x0,y0,x1,y1 as fractions of the picture, around the whole product")
        if name == "sheet":
            sp.add_argument("--out")
            sp.add_argument("--zones", action="store_true", help="draw the 9:16 safe box on the last size")
        if name == "launch":
            sp.add_argument("--campaign")
            sp.add_argument("--adset", default="ADSET-TBD", help="utm_term: the ad set name. The ad-builder skill fills it when it picks the ad set")
            sp.add_argument("--url")
    a = ap.parse_args(argv)
    a.client = str(Path(a.client).resolve())
    try:
        return a.fn(a)
    except (Fail, ValueError, RuntimeError, rules.Refuse, choose.ChooseError) as e:
        print("STOP:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
