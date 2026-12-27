#!/usr/bin/env python3
"""jah-static-ads: make static Meta ad images from approved ideas. Standard library only (plus Chrome).

Commands (all take --folder <ads folder>; --client still works):
  doctor     which image engines are ready, the model ids, what you have spent
  winners    the picked ads in picked.md that every idea learns from (picture, days running, why, look)
  styles     the ad styles (--id X prints one style's section)
  choose     pick the route (photoshoot, native or card) and the style for an idea, starting from its picked ad
  refs       list your reference material (photos folder) and check the pack describes each one
  from-url   pull the public photos and facts from a web address (saves photos only after --confirm-rights)
  plan       read brief.json, write creative/<idea>/concept.json for each approved static idea (and one per variant)
  shotplan   show every picture to be made, with the engine, the price and anything that will be refused
  generate   make a NEW scene from the reference photos (free engine first; a paid one needs --yes and fits your cap)
  likeness   record the side-by-side check of a picture against the real photo, and a person's yes
  render     draw every concept at 1x1, 4x5 and 9x16, then check every size, the brand rules and every claim
  brandcheck check the brand design rules on the concepts without saving pictures
  sheet      one contact sheet picture of every ad (--variants <idea>: every variant and size of one idea side by side)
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
if __name__ == "__main__":      # run as a script: "import ads" elsewhere must get THIS module, not a second copy with its own Fail class
    sys.modules.setdefault("ads", sys.modules[__name__])
import advertiser  # noqa: E402
import brandkit  # noqa: E402
import checks  # noqa: E402
import choose  # noqa: E402
import claims  # noqa: E402
import engines  # noqa: E402
import layouts  # noqa: E402
import refs  # noqa: E402
import rules  # noqa: E402
import wsfiles  # noqa: E402

# Meta's recommended sizes (checked 2026-12-19): 4:5 = 1440x1800, 9:16 = 1440x2560. No official 1:1 size was found: 1440x1440 keeps the same width.
SIZES = {"1x1": (1440, 1440), "4x5": (1440, 1800), "9x16": (1440, 2560)}
ASPECT = {"1x1": "1:1", "4x5": "4:5", "9x16": "9:16"}
# 9:16 keeps about 14% top, 35% bottom and 6% each side free of text and logos (Meta Reels guide). Others: 6% all round.
HEADLINE_MAX = 40   # fallback only: the real limits come from advertiser.defaults (headline_warn_chars, headline_max_chars)
PRIMARY_MAX = 125   # Instagram feed primary text, before "more"


class OwnPicture(Exception):
    """This shape cannot be cut from the master picture of another shape: it needs its own picture. Not a design fault."""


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
    return {"fit": int(fit), "outside": int(out), "hit": (attr("hit") or "").split(), "clash": (attr("clash") or "").split(), "items": items, "which": attr("which") or "", "bg": attr("bg") or "",
            "band": float(attr("band") or 0), "onshot": (attr("onshot") or "").split(),
            "hlpx": int(float(attr("hlpx") or 0)), "need": int(float(attr("need") or 0)), "compact": attr("compact") == "1",
            "hlrows": int(float(attr("hlrows") or 0))}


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
    try:
        return brandkit.load_brand(client)
    except brandkit.BrandError as e:
        raise Fail(str(e))


def facts(client: Path, required: bool = True) -> dict:
    """advertiser.json (or an old client.json), through the shared loader."""
    return wsfiles.load(client, required=required)


def at(client: Path, rel: str) -> Path:
    return wsfiles.at(client, rel)


def head_limits(client: Path) -> dict:
    d = advertiser.defaults(wsfiles.ws(client), facts(client, required=False))
    return {"warn": int(d.get("headline_warn_chars", 27)), "max": int(d.get("headline_max_chars", HEADLINE_MAX)), "used": d["_used"]}


def require_pick(client: Path, learns_from, who: str) -> dict:
    """Every ad learns from a picked winner. No bypass: an advertiser with no competitor picks their own past winner or any ad."""
    if not learns_from or not isinstance(learns_from, dict) or not any(learns_from.values()):
        raise Fail(f"{who}: learns_from is empty. Every ad starts from a picked ad. Run: ads.py winners, then set learns_from "
                   "to {\"pick\": \"<pick id>\"}. No competitor? Pick one of your own past winners, or any ad from the Ad Library, into picked.md.")
    pick = advertiser.find_pick(wsfiles.ws(client), learns_from)
    if not pick:
        raise Fail(f"{who}: learns_from {json.dumps(learns_from)} does not match any pick in picked.md. Run: ads.py winners to see the picks.")
    return pick


def idea_id(i: dict) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", str(i.get("id") or "").lower()).strip("-")


def check_brief_pick(client: Path, c: dict):
    """The concept was made from brief.json at plan time. The idea must still be there today, and still name the same pick."""
    brief = read_json(at(client, "brief.json"), "brief.json")
    ideas = brief.get("ideas") if isinstance(brief, dict) else None
    want = c.get("variant_of") or c["id"]
    now = next((i for i in ideas or [] if isinstance(i, dict) and idea_id(i) == want), None)
    if now is None:
        raise Fail(f"{c['id']}: its idea is no longer in brief.json. Run plan again.")
    ws = wsfiles.ws(client)
    mine, theirs = advertiser.find_pick(ws, c.get("learns_from")), advertiser.find_pick(ws, now.get("learns_from"))
    if (mine or {}).get("id") != (theirs or {}).get("id"):      # by pick id: a brief may name the same pick by its ad_id
        raise Fail(f"{c['id']}: the pick changed in brief.json. Run plan again.")
    require_pick(client, now.get("learns_from"), c["id"])


def require_picks(client: Path, ideas: list):
    """One stop that names every approved idea with no pick, and how to fix it."""
    ws = wsfiles.ws(client)
    bad = [idea_id(i) or str(i.get("name") or "?") for i in ideas if not advertiser.find_pick(ws, i.get("learns_from"))]
    if bad:
        raise Fail(f"These ideas name no picked ad: {', '.join(bad)}.\n"
                   "1) Run the research skill and build the board.\n"
                   "2) Pick the ads you want yours to be like (they go in picked.md).\n"
                   "3) Add \"learns_from\": {\"pick\": \"pick-N\"} to each idea in brief.json.\n"
                   "Run ads.py winners to see the pick ids.")


def concept_paths(client: Path, idea: str | None, with_variants: bool = False):
    base = at(client, "creative")
    out = sorted(base.glob("*/concept.json")) if base.exists() else []
    if not idea:
        return out
    keep = []
    for p in out:
        if p.parent.name == idea:
            keep.append(p)
        elif with_variants:
            try:
                if json.loads(p.read_text()).get("variant_of") == idea:
                    keep.append(p)
            except ValueError:
                pass
    return keep


# ---------- commands ----------

IO_FACTORY = engines.IO   # tests replace this with a fake network and a fake shell
ITEMS = ("scene", "shape", "label_text", "logo", "colours", "hands", "face", "claims")
COPY_KEYS = ("kicker", "cta_sub", "items", "footer", "badge", "compare", "quote_by", "proof", "stat", "source", "source_url", "thread",
             "thread_title", "problem", "fix", "problem_title", "fix_title", "person_name", "person_role", "sub", "callouts", "button_text",
             "item_sources", "stat_label", "pins", "notifications", "post", "quote", "calendar", "date", "logo", "button", "name_card")
ROUTES = ("photoshoot", "native", "card")
CARD_LAYOUTS = ("offer", "checklist", "stat", "compare", "problemfix", "review", "typeled", "thread", "native", "split", "sentence")
SCREEN_ROWS = {"screens-row": (2, 5), "labelled-screens": (2, 3)}     # how many real screenshots each look takes
LABEL_MAX = 18                                                         # a screen label is one or two short words
PREVIEW_NOTE = "PREVIEW. Not approved, not for launch."
AI_NOTE = ("Picture made with AI from your reference photos. Meta may add an 'AI info' label: leave it, never strip picture metadata. "
           "The original untouched file is in the idea's source/ folder.")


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
    print(f"Spent so far: ${t['spent']['usd']:.2f} and {t['spent']['credits']} credits. Caps: ${float(cfg['spend_cap_usd']):.2f} and {cfg['credit_cap']} credits.")
    for state, why_held in (("uncertain", "the provider may have charged for a picture that never arrived"), ("reserved", "a run is still going, or it was cut off")):
        n = t[state]
        if n["rows"]:
            print(f"{state.capitalize()} spend: ${n['usd']:.2f} and {n['credits']} credits in {n['rows']} request(s) ({why_held}). It counts toward your caps. "
                  "Check the provider. If it did not charge you, change \"status\" to \"released\" for that entry in spend.json in the creative folder.")
    print("(Which keys exist is shown by name only. No key value is ever printed.)")
    w = wsfiles.ws(client)
    print(f"Folder layout: {w.layout}. Facts file: {w.facts_kind or 'missing: make advertiser.json (or an old client.json)'}")
    for rel in ("brief.json", "brand/references"):
        print(f"{'ok     ' if at(client, rel).exists() else 'missing'} {wsfiles.rel(client, at(client, rel))}")
    for line in logo_report(client):
        print(line)
    print(f"picks in picked.md: {len(advertiser.picks(w))}")
    return 0


def logo_report(client: Path) -> list:
    """The doctor's lines about the logo: which file each of brand.logo and brand.logo_light uses, or what to set."""
    try:
        b = (facts(client, required=False) or {}).get("brand") or {}
    except STOPS:
        b = {}
    out, found = [], 0
    for key, names in (("logo", brandkit.LOGO_NAMES), ("logo_light", brandkit.LOGO_LIGHT_NAMES)):
        what = "the logo" if key == "logo" else "the light logo (for dark backgrounds)"
        try:
            hit = brandkit.find_logo(client, key, b.get(key))
        except brandkit.BrandError as e:
            out.append(f"missing {what}: {e}")
            continue
        if hit:
            out.append(f"ok      {what}: {brandkit._short(client, hit)} (advertiser.json brand.{key})")
            found += 1
            continue
        usual = next((at(client, f"brand/{n}") for n in names if at(client, f"brand/{n}").exists()), None)
        if usual:
            out.append(f"ok      {what}: {brandkit._short(client, usual)}")
            found += 1
        else:
            out.append(f"missing {what}: set advertiser.json brand.{key} to the file's path, or save it as {names[0]} in the brand folder")
    if found < 2:
        cands = brandkit.logo_candidates(client)
        if cands:
            out.append("        logo files found in your brand folder (set the path yourself, nothing is picked for you): " + ", ".join(cands))
    return out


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
    where = wsfiles.rel(client, refs.photos_dir(client))
    ask = ("What do you have? Photos of the people to show, the product or place, screenshots of the real thing, results, "
           "member or customer wins, reviews. Drop them in " + where + "/.")
    if not n:
        if a.require:
            raise Fail(f"0 reference files in {where}/. {ask}")
        print(f"0 reference files in {where}/. {ask}")
        print("Nothing real on file does not stop the run: the picture is made with AI (an AI photoshoot) from the scene you describe.")
        return 0
    print(f"{n} reference file(s) in {where}/pack.json:")
    for e in pack["photos"]:
        print(f"  {e['file']:44} kind={e.get('kind') or '?':8} shows: {e.get('shows') or '(empty: open the photo and write it)'}")
    bad = refs.pack_problems(pack)
    if bad:
        print(f"\nFill these in {where}/pack.json (open each photo first). Kinds: {', '.join(refs.KINDS)}")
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
    print(f"Saved {r['saved']} photo(s) in the photos folder and wrote source.json there (facts and where each photo came from).")
    print("Next: python3 scripts/ads.py refs   then open each photo and fill in what it shows and what must stay exact.")
    return 0


def cmd_winners(a):
    client = Path(a.client)
    w = wsfiles.ws(client)
    found = advertiser.picks(w)
    if not found:
        print("No picked ads yet. Run the research skill, build the board and pick the ads you want yours to be like. Then come back.")
        print(f"(picked.md lives at {wsfiles.rel(client, w.picked_file)}. No competitor? Pick one of your own past winners, or any ad from the Ad Library.)")
        return 1
    print(f"{len(found)} picked ad(s) in {wsfiles.rel(client, w.picked_file)}:")
    for pk in found:
        print(f"\n  {pk['id']}  ({pk.get('format') or 'format not given'}, {pk.get('days_running') or '?'} days running)")
        print(f"    picture: {pk.get('picture') or '(none saved)'}")
        print(f"    why:     {pk.get('why') or '(not written)'}")
        print(f"    look:    {pk.get('look') or '(not written: say what the picture is, in your own words)'}")
    print("\nEvery idea names one of these in learns_from: {\"pick\": \"<id>\"}.")
    return 0


def idea_ok(i: dict) -> bool:
    """Official brief.json shape: status "approved" and format "static"."""
    return i.get("status") == "approved" and str(i.get("format", "")).lower() == "static"


def _route(client: Path, iid: str, d: dict, style: dict | None, layout: str, has_picture: bool, pick: dict) -> tuple:
    route = d.get("route") or (style or {}).get("route") or ""
    if not route:
        if layout in layouts.NATIVE:
            route = "native"
        elif has_picture:
            route = "photoshoot"
        elif layout in CARD_LAYOUTS:
            route = "card"
        else:
            route = "photoshoot"
    if route not in ROUTES:
        raise Fail(f"{iid}: static_design.route '{route}' is not one of {', '.join(ROUTES)}")
    reason = str(d.get("route_reason") or "").strip()
    if route == "card" and not reason:
        if choose.pick_is_card(pick):
            reason = f"the picked ad '{pick['id']}' is itself a text card"
        else:
            raise Fail(f"{iid}: a text card is the last choice, and the picked ad '{pick['id']}' is not a text card. Use the photoshoot or native route, "
                       "or say why in static_design.route_reason (for example: you asked for a text card).")
    return route, reason


def _shot_from_spec(iid: str, d: dict) -> dict:
    """The photoshoot spec: the picked ad's structure in words, never its picture. A new prompt is built from it with your own material."""
    spec = d.get("spec") or {}
    if not isinstance(spec, dict) or not spec.get("subject"):
        return {}
    scene = ". ".join(str(spec[k]).strip().rstrip(".") for k in ("subject", "framing", "light", "background") if spec.get(k))
    return {"type": spec.get("type") or "scene", "scene": scene, "refs": list(d.get("refs") or []), "needs_product": bool(spec.get("product")),
            "person": d.get("person") or {"type": "none"}, "compose": spec.get("compose") or d.get("compose") or "low",
            "words": list(spec.get("words") or []), "symbols": list(spec.get("symbols") or [])}


def _screens_from(iid: str, layout: str, screens) -> list:
    """static_design.screens: a list of real screenshot files, each a path or {"file": ..., "label": ...}."""
    lo, hi = SCREEN_ROWS[layout]
    out = []
    for x in screens or []:
        x = {"file": x} if isinstance(x, str) else dict(x or {})
        if not str(x.get("file") or "").strip():
            raise Fail(f"{iid}: every entry in static_design.screens needs a file (a real screenshot in your photos folder)")
        out.append({"file": str(x["file"]).strip(), "label": str(x.get("label") or "").strip()})
    if not lo <= len(out) <= hi:
        raise Fail(f"{iid}: the {layout} look needs {lo} to {hi} real screenshots in static_design.screens, and it has {len(out)}.")
    if layout == "labelled-screens":
        for x in out:
            if not x["label"] or len(x["label"]) > LABEL_MAX or len(x["label"].split()) > 2:
                raise Fail(f"{iid}: each screen in the labelled-screens look needs a label of one or two short words (up to {LABEL_MAX} characters). "
                           f"'{x['file']}' has '{x['label']}'.")
    return out


def _founder(adv: dict) -> dict | None:
    for pp in adv.get("people") or []:
        if pp.get("may_appear") and (pp.get("is_owner") or str(pp.get("role", "")).lower() in ("founder", "owner")):
            return pp
    return None


def cmd_plan(a):
    client = Path(a.client)
    adv = facts(client)
    brief = read_json(at(client, "brief.json"), "brief.json")
    ideas = brief.get("ideas") if isinstance(brief, dict) else None
    if not ideas:
        raise Fail("brief.json has no 'ideas' list. Run the brief skill first.")
    chosen = [i for i in ideas if idea_ok(i)]
    if not chosen:
        raise Fail('no approved static ideas in brief.json (an idea needs status "approved" and format "static")')
    only = [x.strip() for x in str(getattr(a, "idea", "") or "").split(",") if x.strip()]
    if only:                            # --idea touches that idea (and its variants) and nothing else in the batch
        missing = [x for x in only if x not in [idea_id(i) for i in chosen]]
        if missing:
            raise Fail(f"--idea {', '.join(missing)}: no approved static idea with that id in brief.json. Approved ids: {', '.join(idea_id(i) for i in chosen)}")
        chosen = [i for i in chosen if idea_id(i) in only]
    label = str(brief.get("test") or "").lower()
    if label and label not in ("hook", "angle"):
        raise Fail('brief.json "test" must be "hook" (same picture, new words) or "angle" (a new idea)')
    require_picks(client, chosen)
    lim = head_limits(client)
    print(f"headline limits: warn over {lim['warn']}, fail over {lim['max']} characters ({lim['used']})")
    styles = load_styles()
    made = 0
    for i in chosen:
        iid = idea_id(i)
        if not iid:
            raise Fail(f"idea '{i.get('name', '?')}' has no id")
        pick = require_pick(client, i.get("learns_from"), iid)
        cp = i.get("copy") or {}
        d = i.get("static_design") or {}
        style = d.get("style") or ""
        if style and style not in styles:
            raise Fail(f"{iid}: style '{style}' is not one of: {', '.join(styles)}")
        head = d.get("headline") or cp.get("on_image_line") or i.get("hook") or ""
        if not head:
            raise Fail(f"{iid}: no copy.on_image_line or hook for the image")
        p = at(client, f"creative/{iid}/concept.json")
        if p.exists() and not a.force:
            print(f"keep   {iid} (concept.json exists)")
            continue
        photo = d.get("photo") or ""
        # a generated picture stays linked when the plan is written again, also when the brief still names an older photo
        made_link = {} if (photo and getattr(a, "brief_photo", False)) else picture_on_record(client, iid, p, photo)
        shot = dict(d.get("shot") or {})
        if not shot and d.get("photo_prompt"):
            shot = {"type": "scene", "scene": d["photo_prompt"], "refs": [], "needs_product": False}
        layout = d.get("layout") or (styles[style]["layout"] if style else ("photo" if photo or shot or d.get("spec") else "offer"))
        route, reason = _route(client, iid, d, styles.get(style), layout, bool(photo or shot or d.get("spec")), pick)
        if route == "photoshoot" and not shot and not photo:
            shot = _shot_from_spec(iid, d)
            if not shot and layout not in layouts.NATIVE:
                raise Fail(f"{iid}: the photoshoot route needs static_design.spec: the picked ad's structure in words (subject, framing, light, "
                           "where the words sit, what makes it work). See references/routes.md. Or give a real photo.")
        if layout in ("founder", "founder-post"):
            f = _founder(adv)
            if f and not (shot.get("person") or {}).get("name"):
                shot = shot or {"type": "team_at_work", "scene": "", "refs": [], "needs_product": False}
                shot["person"] = {"type": "real", "name": f["name"], "role": f.get("role") or "founder", **({"stand_in": shot.get("person", {}).get("stand_in")} if (shot.get("person") or {}).get("stand_in") else {})}
        if shot:
            shot.setdefault("type", "scene")
            shot.setdefault("refs", [])
            shot.setdefault("needs_product", shot["type"] not in ("scene",) and bool(shot["refs"]))
            shot.setdefault("person", {"type": "none"})
        sub = str(d["sub"] if "sub" in d else (cp.get("sub") or "")).strip()     # only what the copy gives. main_point is a planning note: never drawn
        copy = {"headline": head, "sub": sub, "cta": cp.get("cta") or "Learn More", "button_text": cp.get("button_text") or "", "kicker": "", "cta_sub": "",
                "items": [], "footer": "", "badge": None, "compare": None, "quote_by": "", "proof": ""}
        for k in COPY_KEYS:
            if k in d:
                copy[k] = d[k]
        person = shot.get("person") or {}
        if person.get("type") == "real":
            copy.setdefault("person_name", person.get("name", ""))
            copy.setdefault("person_role", person.get("role", ""))
        headlines = cp.get("headlines") or [head[:lim["max"]]]
        for h in headlines:
            if len(h) > lim["warn"]:
                print(f"note   {iid}: headline '{h}' is {len(h)} characters; Facebook feed may cut it after {lim['warn']} (fails over {lim['max']})")
        concept = {
            "id": iid, "style": style, "layout": layout, "route": route, "route_reason": reason, "copy": copy,
            "learns_from": {"pick": pick["id"]}, "look": pick.get("look", ""), "pick_format": pick.get("format", ""),
            "test": label or "angle", "spec": d.get("spec") or {},
            "photo": photo, "photo_by_size": d.get("photo_by_size") or {}, "photo_focus": d.get("photo_focus", ""), "photo_min": d.get("photo_min", 0.44),
            "photo_source": d.get("photo_source") or ("client" if photo else ""), "shot": shot,
            "ad": {"primary_texts": cp.get("primary_texts") or [head], "headlines": headlines,
                   "descriptions": cp.get("descriptions") or [], "cta": cta_enum(cp.get("cta"))}}
        for k in ("before_after", "sample"):
            if k in d:
                concept[k] = d[k]
        if layout in SCREEN_ROWS:
            concept["screens"] = _screens_from(iid, layout, d.get("screens"))
        if made_link:
            concept.update(made_link)
            print(f"kept   {iid}: the generated picture stays linked ({made_link['photo']})")
            if photo and photo != made_link["photo"]:
                print(f"note   {iid}: the brief names another photo ({photo}). It was not used, because this idea has a generated picture. "
                      f"To switch to the brief's photo: ads.py plan --idea {iid} --force --brief-photo")
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(concept, indent=2) + "\n")
        made += 1
        print(f"wrote  {wsfiles.rel(client, p)}  (route {route}, style {style or '-'}, layout {layout}, learns from {pick['id']})")
        for v in d.get("variants") or []:
            vid = re.sub(r"[^a-z0-9-]+", "-", str(v.get("id") or "").lower()).strip("-")
            if not vid:
                raise Fail(f"{iid}: every entry in static_design.variants needs an id (a, b, short-hook...)")
            vc = json.loads(json.dumps(concept))
            vc.update({"id": f"{iid}--{vid}", "variant_of": iid, "test": label or "hook"})
            vc["copy"].update(v.get("copy") or {})
            for k in ("style", "layout"):
                if v.get(k):
                    vc[k] = v[k] if k == "layout" else v[k]
            if v.get("style") and not v.get("layout"):
                vc["layout"] = styles[v["style"]]["layout"]
            if v.get("edit"):
                vc["edit"] = v["edit"]
            if v.get("copy", {}).get("headline"):
                vc["ad"]["headlines"] = [v["copy"]["headline"].replace("*", "")[:lim["max"]]] + headlines
            vp = at(client, f"creative/{iid}--{vid}/concept.json")
            # a variant that got its own picture (generate --edit) keeps it, unless --brief-photo moved the whole idea to the brief's photo
            own = {} if (photo and getattr(a, "brief_photo", False)) else picture_on_record(client, f"{iid}--{vid}", vp)
            if own:
                vc.update(own)
                vc["own_picture"] = True
                print(f"kept   {iid}--{vid}: this variant's own picture stays linked ({own['photo']})")
            vp.parent.mkdir(parents=True, exist_ok=True)
            vp.write_text(json.dumps(vc, indent=2) + "\n")
            made += 1
            print(f"wrote  {wsfiles.rel(client, vp)}  (variant {vid} of {iid}, {vc['test']} test)")
    print(f"{made} concept(s) written, {len(chosen)} approved static idea(s) in brief.json")
    return 0


def picture_on_record(client: Path, iid: str, concept_path: Path, brief_photo: str = "") -> dict:
    """The picture link of an idea that already has a generated picture (its likeness.json has an attempt). Writing the plan again
    never drops it: the link the old concept.json holds is kept, and a link that was lost is put back from the last attempt.
    When the brief names its own photo and the old plan does not point at a generated picture, nothing generated is in use: {}."""
    att = load_likeness(client, iid)["attempts"]
    if not att:
        return {}
    old = {}
    if concept_path.exists():
        try:
            old = json.loads(concept_path.read_text())
        except ValueError:
            old = {}
    if old.get("photo") and old.get("photo_source") == "ai":
        return {"photo": old["photo"], "photo_by_size": old.get("photo_by_size") or {}, "photo_source": "ai"}
    if brief_photo:
        return {}
    files = att[-1].get("files") or {"4x5": att[-1]["file"]}
    link = {"photo": files.get("4x5") or att[-1]["file"], "photo_source": "ai", "photo_by_size": {"9x16": files["9x16"]} if "9x16" in files else {}}
    if (old.get("shot") or {}).get("use_tall") and "9x16" in files:
        link["photo_by_size"] = {s: files["9x16"] for s in SIZES}
    return link


def refuse_checks(client: Path, c: dict, pack: dict):
    """Every refusal that can be decided before any picture is made."""
    adv = facts(client)
    ai = rules.ai_rules(client)
    shot = c.get("shot") or {}
    if shot.get("scene") or shot.get("refs"):
        rules.check_scene_text(shot, ai)
        rules.check_product(shot, pack, ai.get("product_real_photo_only", False))
        rules.check_person(client, shot.get("person"), True, adv, ai)
    if c.get("layout") == "review" and (shot.get("person") or {}).get("type") == "ai":
        raise rules.Refuse("REFUSED: an AI person cannot be the reviewer. Use a scene with no person.")
    return adv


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
    out = at(client, "creative/shotplan.md")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    print(f"\nwrote {wsfiles.rel(client, out)}. Fallback order if the first engine fails: {' > '.join(chain[1:]) or 'none'}.")
    return 1 if refused else 0


from shoot import ITEMS, cmd_box, cmd_generate, cmd_likeness, gate_ai, load_likeness  # noqa: E402,F401


def png_add_text(path: Path, key: str, text: str):
    """Write one note into the finished PNG (a tEXt chunk) so the file itself says it uses an AI picture."""
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n" or data[-12:][4:8] != b"IEND":
        raise Fail(f"{path.name} is not a normal PNG")
    body = key.encode("latin-1") + b"\0" + text.encode("latin-1", "replace")
    chunk = struct.pack(">I", len(body)) + b"tEXt" + body + struct.pack(">I", zlib.crc32(b"tEXt" + body) & 0xFFFFFFFF)
    path.write_bytes(data[:-12] + chunk + data[-12:])


def proof_entries(client: Path) -> list[str]:
    adv = facts(client)
    return [str(x).strip() for x in ((adv.get("offer") or {}).get("proof") or []) if str(x).strip()]


def check_proof(client: Path, cid: str, copy: dict):
    """The review layout shows a quote and a proof line. Both must come word for word from offer.proof in advertiser.json (or an old client.json)."""
    entries = proof_entries(client)
    if not entries:
        raise Fail(f"{cid}: the review layout needs proof, and there is none in offer.proof. Add a real review or rating there first.")
    proof = str(copy.get("proof") or "").strip()
    if not proof:
        raise Fail(f"{cid}: the review layout needs copy.proof (a proof line copied from offer.proof in advertiser.json (or an old client.json))")
    if proof not in entries:
        raise Fail(f"{cid}: copy.proof '{proof}' is not one of the lines in offer.proof in advertiser.json (or an old client.json). Proof is never invented.")
    by = str(copy.get("quote_by") or "").strip()
    if by and not any(by in e for e in entries):
        raise Fail(f"{cid}: quote_by '{by}' is not in offer.proof in advertiser.json (or an old client.json) next to the quote")
    quote = re.sub(r"\*", "", str(copy.get("headline") or "")).strip().strip("\"\u201c\u201d")
    if not any(quote and quote in e for e in entries):
        raise Fail(f"{cid}: the quote '{quote}' does not appear in offer.proof in advertiser.json (or an old client.json). Quotes are never invented.")


def check_member_win(client: Path, cid: str, copy: dict):
    """A member win shows a real person's own words, copied from proof word for word, and their name only if that proof line has it."""
    quote = str(copy.get("quote") or "").strip().strip("\"\u201c\u201d")
    hit = [e for e in proof_entries(client) if quote and quote in e]
    if not hit:
        raise Fail(f"{cid}: the member win '{quote[:50]}' is not in offer.proof word for word. A win is copied from proof, never written for them.")
    name = str(copy.get("person_name") or "").strip()
    if name and not any(name in e for e in hit):
        raise Fail(f"{cid}: the name '{name}' is not in the proof line with that win. Leave person_name empty, or add the name to the proof line if it is true.")


def resolve_concept(client: Path, cpath: Path) -> dict:
    """A variant without its own picture uses its parent's picture, and is checked against the parent's likeness record."""
    c = json.loads(cpath.read_text())
    if c.get("variant_of") and not c.get("own_picture"):
        pp = at(client, f"creative/{c['variant_of']}/concept.json")
        if pp.exists():
            parent = json.loads(pp.read_text())
            for k in ("photo", "photo_by_size", "photo_source", "shot"):
                c[k] = parent.get(k, c.get(k))
            c["_likeness_owner"] = c["variant_of"]
    return c


BAND_KINDS = ("place", "product", "service", "team")


def band_photo(client: Path) -> str:
    """A photo of the advertiser's own for the 9:16 band under a text card: the first place, product, service or team photo with no named person."""
    try:
        pack = refs.load_pack(client)
    except Exception:
        return ""
    for e in pack.get("photos", []):
        if e.get("kind") in BAND_KINDS and not (e.get("person") or {}).get("present"):
            p = at(client, e["file"])
            if p.exists() and not wsfiles.is_research(client, p):
                return p.as_uri()
    return ""


def drawn_copy(c: dict) -> dict:
    """The copy as drawn: copy.button_text is the words on the picture; Meta's button name (copy.cta) is used only when it is blank."""
    copy = dict(c.get("copy", {}))
    if str(copy.get("button_text") or "").strip():
        copy["cta"] = copy["button_text"]
    return copy


SCREEN_KINDS = ("screenshot", "result")


def real_screen(client: Path, cid: str, rel: str, kinds: dict | None = None) -> tuple:
    """A picture drawn as the advertiser's own real screen. It must be a picture file, not from the research folder, and listed in the
    reference pack as a screenshot or a result. The pack is what a person filled in: the skill cannot see where a file came from,
    so a generated picture is kept out by never being listed as a screenshot. Returns (the file, its width and height)."""
    p = at(client, str(rel))
    if not p.is_file():
        raise Fail(f"{cid}: the screenshot {rel} not found")
    if wsfiles.is_research(client, p):
        raise Fail(f"{cid}: the screenshot {rel} sits in the research folder. Those are other advertisers' pictures: use a real screenshot of your own.")
    if kinds is None:
        kinds = {str(e.get("file")): e.get("kind") for e in refs.load_pack(client).get("photos", [])}
    if kinds.get(str(rel)) not in SCREEN_KINDS:
        raise Fail(f"{cid}: {rel} is not listed as a real screenshot. This look shows only real screens: put it in the photos folder, "
                   "run python3 scripts/ads.py refs and set its kind to screenshot or result. A generated picture is never shown as a screen.")
    try:
        wh = checks.image_size(p)
    except Exception:
        wh = None
    if not wh or not all(wh) or not whole_picture(p):
        raise Fail(f"{cid}: the screenshot {rel} is not a whole PNG or JPEG picture (the file is cut short or is not a picture). Save it again.")
    return p, tuple(wh)


def png_text(path: Path, key: str) -> str | None:
    """The note saved in a PNG under this key by png_add_text. None when the file has no such note."""
    data = Path(path).read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    at_, want = 8, key.encode("latin-1")
    while at_ + 8 <= len(data):
        n, kind = struct.unpack(">I", data[at_:at_ + 4])[0], data[at_ + 4:at_ + 8]
        name, _, text = data[at_ + 8:at_ + 8 + n].partition(b"\0")
        if kind == b"tEXt" and name == want:
            return text.decode("latin-1")
        at_ += 12 + n
    return None


def is_preview(path: Path) -> bool:
    """True for a picture made by render --preview, whatever it is named now. The mark counts even with no words after it."""
    try:
        return png_text(path, "preview") is not None
    except OSError:
        return False


def whole_picture(path: Path) -> bool:
    """A PNG that ends with its closing chunk, or a JPEG that ends with its end marker. A file cut short, or only a header, is not
    a picture the page can draw: it would leave an empty frame."""
    data = Path(path).read_bytes()
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return len(data) > 57 and data[-8:-4] == b"IEND" and b"IDAT" in data
    if data[:2] == b"\xff\xd8":
        return len(data) > 128 and data.rstrip(b"\0\r\n")[-2:] == b"\xff\xd9"
    return False


def work_names(preview: bool) -> tuple:
    """The build folder and the temporary picture ending for one run. A preview has its own, so it can never hand its picture to
    a real render of the same ad that is running at the same time, or remove that render's files."""
    return ("_build-preview", ".preview-rendering") if preview else ("_build", ".rendering")


def has_person(c: dict) -> bool:
    person = (c.get("shot") or {}).get("person") or c.get("person") or {}
    return isinstance(person, dict) and str(person.get("type") or "none") not in ("none", "")


def person_box_needed(c: dict) -> bool:
    """A generated picture of a person under code-drawn words: the render must know where the person is, so the words go beside them."""
    return bool(has_person(c) and c.get("layout") in layouts.ZONE_LAYOUTS)     # also when they hold a product: mark both


def own_picture_line(iid: str, size: str) -> str:
    return (f"skipped. The {size} shape is cut from the tall 9x16 master here, and no cut of it keeps the head in the frame with room for the words. "
            f"It needs its own picture: after the yes, run ads.py generate --idea {iid} --variants, then render again.")


def box_command(iid: str, key: str) -> str:
    return (f"ads.py box --idea {iid} --size {key} --auto (it guesses on a plain background), or --box x0,y0,x1,y1 with fractions of the picture; "
            "several boxes with ; between them. Then open the box picture: the pink frames must cover the head, face, hands and body, and the product when they hold one")


def preview_attempt(client: Path, c: dict, owner: str = "") -> dict:
    """The newest attempt for a preview: it needs a record and its files, but not the likeness yes (that is what a preview is for)."""
    iid = owner or c["id"]
    lk = load_likeness(client, iid)
    last = lk["attempts"][-1] if lk["attempts"] else None
    files = (last.get("files") or {"x": last["file"]}) if last else {}
    if not last or c.get("photo") not in files.values():
        raise Fail(f"{c['id']}: there is no generated picture to preview yet. Run generate first.")
    for rel in files.values():
        if not at(client, rel).exists():
            raise Fail(f"{c['id']}: {rel} is gone")
    return last


def render_concept(client: Path, brand: dict, cpath: Path, sizes: list, check_only: bool = False, ad_problems: list | None = None,
                   preview: bool = False):
    """ad_problems: what is already known to be wrong with the whole ad (a headline over the limit). It fails every size.
    preview: draw the newest picture inside the layout before it is approved (a stand-in, or a picture still waiting for its yes).
    A preview is stamped, saved as <size>.preview.png, and never takes the name <size>.png, so it cannot be launched."""
    c = resolve_concept(client, cpath)
    layout = c.get("layout", "offer")
    if layout not in layouts.LAYOUTS:
        raise Fail(f"{c['id']}: layout '{layout}' is not one of {layouts.LAYOUTS}")
    copy = drawn_copy(c)
    if not copy.get("headline"):
        raise Fail(f"{c['id']}: copy.headline is empty")
    require_pick(client, c.get("learns_from"), c["id"])
    check_brief_pick(client, c)
    route = c.get("route") or ""
    if route == "card" and not str(c.get("route_reason") or "").strip():
        raise Fail(f"{c['id']}: a text card needs route_reason (the picked ad is a text card, or you asked for one). Run plan again.")
    cj = facts(client)
    w = wsfiles.ws(client)
    ai = rules.ai_rules(client)
    is_ai = c.get("photo_source") == "ai"
    shot = c.get("shot") or {}
    if route == "photoshoot" and not c.get("photo"):
        iid = c.get("_likeness_owner") or c["id"]              # a photoshoot ad is never drawn without its picture
        last = (load_likeness(client, iid)["attempts"] or [None])[-1]
        if not last and (layout in layouts.NATIVE or c.get("before_after") or cj.get("sample") or c.get("sample")):
            pass        # nothing was ever generated: a native look draws itself, and a sample (made-up business) shows a drawn stand-in marked SAMPLE
        elif last:      # a lost link stops every layout, the native looks too: they would draw initials where the portrait belongs
            raise Fail(f"{c['id']}: this photoshoot idea has a generated picture on record (attempt {last['n']}) but concept.json no longer points at it, "
                       f"so it would be drawn with no picture. Put the link back: ads.py plan --idea {iid} --force (it keeps the picture), then render again.")
        else:
            raise Fail(f"{c['id']}: this is a photoshoot idea and it has no picture yet. Make it first: ads.py generate --idea {iid} --master "
                       "(or give a real photo in static_design.photo and run plan again).")
    person = shot.get("person") or c.get("person")
    attempt = None
    stamp = "PREVIEW" if preview else ""
    if is_ai:
        attempt = preview_attempt(client, c, c.get("_likeness_owner", "")) if preview else gate_ai(client, c, c.get("_likeness_owner", ""))
        stand_in = attempt.get("kind") == "design" and bool((person or {}).get("stand_in"))
        if stand_in and not preview:
            raise Fail(f"{c['id']}: this picture shows the described stand-in. Run generate --person-pass to put the real person in (step two). "
                       f"To see the stand-in inside the layout with the words first, run: ads.py render --idea {c['id']} --preview")
        if preview:
            stamp = "PREVIEW, STAND-IN" if stand_in else ("PREVIEW" if attempt.get("status") == "confirmed" else "PREVIEW, NOT APPROVED")
        pack = refs.load_pack(client)
        if shot.get("scene") or shot.get("refs"):
            rules.check_scene_text(shot, ai)
            rules.check_product(shot, pack, ai.get("product_real_photo_only", False))
    if person or layout in ("founder", "founder-post"):
        rules.check_person(client, person, is_ai, cj, ai)
    if layout in ("founder", "founder-post"):
        if (person or {}).get("type") != "real":
            raise rules.Refuse("REFUSED: the founder looks show the real founder listed in advertiser.json people: a real photo of them, or an AI photoshoot "
                               "made from their own reference photos. Never an invented person.")
        copy.setdefault("person_name", person.get("name", ""))
        copy.setdefault("person_role", person.get("role", ""))
        if layout == "founder" and copy.get("name_card") is not True:      # the name card is drawn only when the idea asks for it (name_card true)
            copy.pop("person_name", None)
            copy.pop("person_role", None)
    if layout == "member-win":
        check_member_win(client, c["id"], copy)
    if layout == "dashboard":
        if not c.get("photo") or is_ai:
            raise Fail(f"{c['id']}: the dashboard look shows a REAL screenshot of the product, tool or numbers (kind screenshot or result in the photos folder). Never an AI picture.")
        for rel in dict.fromkeys([c["photo"], *(c.get("photo_by_size") or {}).values()]):      # every file a size may draw
            real_screen(client, c["id"], rel)
    if layout in SCREEN_ROWS:
        shots = _screens_from(c["id"], layout, c.get("screens"))
        copy["_screens"] = []
        kinds = {str(e.get("file")): e.get("kind") for e in refs.load_pack(client).get("photos", [])}
        for x in shots:
            f, wh = real_screen(client, c["id"], x["file"], kinds)
            copy["_screens"].append({"url": f.as_uri(), "wh": wh, "label": x["label"]})
        if layout == "labelled-screens":
            copy["screen_labels"] = [x["label"] for x in shots]
    if layout == "messages":
        rules.check_thread(copy)
    probs0 = list(ad_problems or []) + claims.problems(w, cj, copy, c["id"])
    if layout == "review" and (person or {}).get("type") == "ai":
        raise rules.Refuse("REFUSED: an AI person cannot be the reviewer. Use a scene with no person.")
    if layout == "stat" or copy.get("stat"):
        rules.check_claims(copy, cj)
    if layout == "thread":
        rules.check_thread(copy)
    if layout == "beforeafter":
        rules.check_before_after(client, c, cj)
        ba = c["before_after"]
        c = {**c, "photo": ba["before"]}
        copy["_photo2"] = at(client, ba["after"]).as_uri()
        copy["footer"] = copy.get("footer") or f"Real client photos, {ba['date']}. Results vary."
    if cj.get("sample") or c.get("sample"):
        copy["_sample"] = True
    if layout in layouts.TOP_LAYOUTS and c.get("photo") and (is_ai or c.get("text_top")) and c.get("text_top", True):
        copy["_top"] = True
    if not c.get("photo"):
        bp = band_photo(client)
        if bp:
            copy["_band_photo"] = bp
    photo = ""
    if c.get("photo"):
        pp = at(client, c["photo"])
        if not pp.exists():
            raise Fail(f"{c['id']}: photo {c['photo']} not found")
        photo = pp.as_uri()
    elif layout == "photo":
        print(f"note   {c['id']}: no photo, drawing a brand-color background")
    by_size = {}  # a different photo for one size, when no crop of the main photo fits
    for s, rel in (c.get("photo_by_size") or {}).items():
        if s not in SIZES:
            raise Fail(f"{c['id']}: photo_by_size has an unknown size {s}")
        if not at(client, rel).exists():
            raise Fail(f"{c['id']}: photo {rel} not found")
        by_size[s] = at(client, rel).as_uri()
    if layout in layouts.NEEDS_PROOF:
        check_proof(client, c["id"], copy)
    bd = brand
    if c.get("brand"):
        bd = {**brand, **c["brand"]}
    if copy.get("logo") is False:             # static_design.logo false: this ad carries no logo
        bd = {**bd, "logo_url": None, "logo_light_url": None}
    if stamp:
        copy["_preview"] = stamp
    out_dir = cpath.parent
    build = out_dir / work_names(preview)[0]
    build.mkdir(exist_ok=True)
    needs_keep = bool(is_ai and person_box_needed(c))        # a person in the picture: the words go in the empty zone beside them
    needs_box = bool(is_ai and shot.get("needs_product") and not needs_keep)      # a person holding a product: one set of boxes covers both
    want_side = checks.wanted_side(shot.get("compose") if isinstance(shot.get("compose"), str) else "", (c.get("spec") or {}).get("words_at") or shot.get("words_at") or "")
    closeup = bool(shot.get("closeup"))
    rel_main = c.get("photo") or ""
    rel_by_size = dict(c.get("photo_by_size") or {})

    def one(s):
        """Draw one size under a temporary name, run every check, and only then give it its normal name. The launch step and the
        ad builder take any <size>.png they find, so a picture that failed must never have that name."""
        png, failed, tmp = (out_dir / f"{s}{end}.png" for end in ("", ".failed", work_names(preview)[1]))
        try:
            line, probs, bad = draw(s, tmp)
            if check_only:
                return line, probs
            if preview:                # a preview never takes or removes the real names
                pv = out_dir / f"{s}.preview.png"
                os.replace(tmp, pv)
                return line.replace(f"{s}.png", f"{s}.preview.png") + f"  preview saved: {wsfiles.rel(client, pv)}", probs
            if bad:
                png.unlink(missing_ok=True)
                os.replace(tmp, failed)
                line += f"  kept to look at: {wsfiles.rel(client, failed)}"
            else:
                os.replace(tmp, png)
                failed.unlink(missing_ok=True)
            return line, probs
        except OwnPicture as e:         # the master of another shape has no crop for this one: say so in one line, draw nothing
            if preview:
                (out_dir / f"{s}.preview.png").unlink(missing_ok=True)      # an older preview of this shape would mislead
                return f"skip   {c['id']}/{s}  {e}", []
            if not check_only:
                png.unlink(missing_ok=True)
            return f"FAIL   {c['id']}/{s}.png  not drawn", [f"{c['id']}/{s}: {e}"]
        except BaseException:
            if not check_only and not preview:
                png.unlink(missing_ok=True)
            raise
        finally:
            tmp.unlink(missing_ok=True)

    def draw(s, png):
        W, H = SIZES[s]
        cp, probs = dict(copy), []
        focus = c.get("photo_focus") or ""
        if isinstance(focus, dict):
            focus = focus.get(s, "")
        pm = c.get("photo_min", 0.44)
        pm = float(pm.get(s, 0.44) if isinstance(pm, dict) else pm)
        used_rel = rel_by_size.get(s) or rel_main
        if used_rel:
            try:
                cp["_photo_wh"] = checks.image_size(at(client, used_rel))
            except Exception:
                cp["_photo_wh"] = None
        bx = None
        if needs_box:
            used = used_rel
            key = next((k for k, v in (attempt.get("files") or {}).items() if v == used), None)
            bx = (attempt.get("box") or {}).get(key or "")
            if preview and not (bx and checks.box_valid(bx)):
                bx = None                # a preview may come before the product box is marked
                probs.append(f"{c['id']}/{s}: no product box yet, so the preview does not keep the words off the product")
            elif not bx or not checks.box_valid(bx):
                raise Fail(f"{c['id']}: no product box for the {key} picture. Open it, then run: ads.py box --idea {c['id']} --size {key} --box x0,y0,x1,y1 (fractions of the picture)")
        if bx:
            pos, zoom, _ = layouts.parse_focus(focus)
            if float(zoom) != 1.0:
                raise Fail(f"{c['id']}: photo_focus zoom cannot be used with a product box")
            if not closeup and checks.touches_edge(bx):
                probs.append(f"{c['id']}/{s}: the product touches the edge of the picture. Make the picture again with room around it, or set shot.closeup for a planned close-up")
            cb, cut = checks.map_box(bx, checks.image_size(at(client, used)), layouts.photo_rect(layout, W, H), pos)
            if cut and not closeup:
                probs.append(f"{c['id']}/{s}: the frame cuts off the product at this size. Change photo_focus for {s}, or use a picture composed for it")
            cp["_box"] = cb
        zones, from_master = [None], False
        if needs_keep:
            key = next((k for k, v in (attempt.get("files") or {}).items() if v == used_rel), None)
            boxes = checks.boxes_of((attempt.get("box") or {}).get(key or ""))
            if not boxes and preview:
                probs.append(f"{c['id']}/{s}: nobody marked where the person is in the {key} picture, so this preview may put words on them. "
                             f"Mark it: {box_command(c.get('_likeness_owner') or c['id'], key)}")
            elif not boxes:
                raise Fail(f"{c['id']}: nobody marked where the person is in the {key} picture, so the words cannot be kept off them. "
                           f"Mark it: {box_command(c.get('_likeness_owner') or c['id'], key)}")
            else:
                src_wh, rect, gap = checks.image_size(at(client, used_rel)), layouts.photo_rect(layout, W, H), round(W * 0.03)
                # only the tall master exists so far (the other shapes come from generate --variants after the yes), and nobody set a crop by hand
                from_master = (s != "9x16" and set(attempt.get("files") or {}) == {"9x16"} and not shot.get("use_tall") and not focus)
                if focus:
                    pos, zoom, _ = layouts.parse_focus(focus)
                    if float(zoom) != 1.0:
                        raise Fail(f"{c['id']}: photo_focus zoom cannot be used on a picture of a person")
                    cbs = checks.map_boxes(boxes, src_wh, rect, pos)
                    found, head_cut = checks.text_zones(cbs, safe_box(s), gap, want_side), checks.head_is_cut(cbs, rect)
                else:
                    focus, found, head_cut = checks.best_crop(boxes, src_wh, rect, safe_box(s), gap, want_side)
                    cbs = checks.map_boxes(boxes, src_wh, rect, focus)
                if from_master and (head_cut or not found):
                    raise OwnPicture(own_picture_line(c.get("_likeness_owner") or c["id"], s))
                if head_cut:
                    probs.append(f"{c['id']}/{s}: the frame cuts off the top of the person at this size. Give this size its own picture (generate --variants), or set photo_focus for {s}")
                cp["_keep"] = cbs
                if found:
                    zones = found[:2]
                else:
                    probs.append(f"{c['id']}/{s}: there is no empty space beside the person for the words at this size. Give this size its own picture "
                                 "(generate --variants), make the picture again with empty space where the words go, or mark only the face and hands as the box")
        hp = build / f"{s}.html"
        shade = "gradient under the words darkened" if cp.get("_keep") else "picture darkened"

        def try_zone(zone):
            """Draw with the words in this zone. Words hard to read: darken a little, then more, before giving up."""
            cp["_zone"] = zone
            for boost in (0, 1, 2):
                cp["_boost"] = boost
                hp.write_text(layouts.build(layout, (W, H), safe_box(s), bd, cp, by_size.get(s, photo), focus, pm))
                m = measure_page(hp, W, H, build / f"{s}-notext.png")
                con = checks.contrast_problems(m["items"], build / f"{s}-notext.png", W, H, label=f"{c['id']}/{s}: ")
                if not con or not m["fit"] or m["hit"]:      # a darker gradient cannot fix words that do not fit or that sit on the person
                    break
            return m, con, boost

        m, con, darkened = try_zone(zones[0])
        for z in zones[1:]:
            if m["fit"] and not m["hit"] and not m["outside"] and not con:
                break
            m2, con2, d2 = try_zone(z)
            if m2["fit"] and not m2["hit"] and not m2["outside"] and not con2:
                m, con, darkened = m2, con2, d2
                break
        else:
            if len(zones) > 1 and cp.get("_zone") is not zones[0] and not (m["fit"] and not m["hit"] and not m["outside"] and not con):
                m, con, darkened = try_zone(zones[0])       # no zone passed: show the first choice
        if from_master and (not m["fit"] or m["hit"]):       # a crop was found, but the words still do not fit beside the person in it
            raise OwnPicture(own_picture_line(c.get("_likeness_owner") or c["id"], s))
        bprobs = brandkit.problems(bd, m["items"], build / f"{s}-notext.png", m.get("bg", ""), bool(by_size.get(s, photo) or cp.get("_band_photo")), label=f"{c['id']}/{s}: ")
        if not check_only:
            screenshot(hp, png, W, H)
            if is_ai:
                png_add_text(png, "ai-disclosure", f"Background picture made with AI ({attempt['engine']}) from reference photos. Words and layout drawn by code.")
            if stamp:
                png_add_text(png, "preview", f"{stamp}. {PREVIEW_NOTE}")
        bad = (not m["fit"]) or m["outside"] or m["hit"] or m["clash"] or m.get("onshot") or con or probs or bprobs or probs0
        line = (f"{'FAIL' if bad else 'ok':4}   {c['id']}/{s}.png  {W}x{H}  text fits: {bool(m['fit'])}  outside safe box: {m['outside']}"
                f"  on product: {len(m['hit'])}  text clashes: {len(m['clash'])}  contrast fails: {len(con)}  brand: {len(bprobs)}" + (f"  ({shade}, step {darkened})" if darkened else ""))
        if s == "9x16" and m.get("band", 0) < 0.8:
            probs.append(f"{c['id']}/9x16: the band under the safe box is empty")
            bad = True
        if not m["fit"] and cp.get("_zone") and cp["_zone"]["side"] in ("top", "bottom") and m.get("need"):
            zr, side = cp["_zone"]["rect"], cp["_zone"]["side"]
            have, need, gap = round(zr[3] - zr[1]), int(m["need"]), round(W * 0.03)
            ends = (f"The person has to end above {max(0, int((zr[3] - need - gap) * 100 / H))}% of the height" if side == "bottom"
                    else f"The person has to start below {min(100, int((zr[1] + need + gap) * 100 / H) + 1)}% of the height")
            probs.append(f"{c['id']}/{s}: the words need a band about {need} pixels tall and the empty band {'under' if side == 'bottom' else 'above'} the person "
                         f"is {have} pixels (from {round(zr[1] * 100 / H)}% to {round(zr[3] * 100 / H)}% of the height). {ends}. "
                         "Make this picture again with the person ending there, or shorten the words")
        elif not m["fit"] and cp.get("_zone"):
            zr = cp["_zone"]["rect"]
            probs.append(f"{c['id']}/{s}: the words do not fit in the empty space beside the person ({round(zr[2] - zr[0])} x {round(zr[3] - zr[1])} pixels, "
                         f"{cp['_zone']['side']}). Shorten the words, give this size its own picture (generate --variants), or make the picture again with more empty space")
        elif not m["fit"]:
            probs.append(f"{c['id']}/{s}: text too long for its box")
        if m["outside"]:
            probs.append(f"{c['id']}/{s}: {m['outside']} item(s) outside the safe box ({m['which']})")
        if m["hit"]:
            probs.append(f"{c['id']}/{s}: words or logo sit on the {'person' if cp.get('_keep') else 'product'} ({', '.join(sorted(set(m['hit'])))}). "
                         "Plan more empty space in the shot, or move the text")
        if m["clash"]:
            probs.append(f"{c['id']}/{s}: text blocks overlap each other ({', '.join(m['clash'])})")
        if m.get("onshot"):
            probs.append(f"{c['id']}/{s}: the {' and the '.join('logo' if x == 'logo' else x + ' words' for x in sorted(set(m['onshot'])))} "
                         "sit on top of the framed screenshot. Nothing may cover a real screenshot")
        return line, probs + con + bprobs, bool(bad)

    return build, [(f"{c['id']}/{s}", (lambda s=s: one(s))) for s in sizes], probs0


STOPS = (Fail, ValueError, RuntimeError, rules.Refuse, advertiser.AdvertiserError, brandkit.BrandError)


def set_aside(folder: Path) -> str:
    """An ad that is stopped before it is drawn must not leave an older picture that can still be launched. Returns what to tell the person."""
    old = [folder / f"{s}.png" for s in SIZES if (folder / f"{s}.png").exists()]
    for f in old:
        os.replace(f, f.with_name(f"{f.stem}.failed.png"))
    return f" The older pictures for {folder.name} were set aside as *.failed.png." if old else ""


def cmd_render(a, check_only: bool | None = None):
    client = Path(a.client)
    only = a.check_only if check_only is None else check_only
    preview = bool(getattr(a, "preview", False)) and not only
    keep = only or preview            # these two never touch the real <size>.png files
    try:
        brand = load_brand(client)
    except STOPS as e:
        raise Fail(str(e) + ("" if keep else "".join(set_aside(p.parent) for p in concept_paths(client, a.idea, with_variants=True))))
    sizes = a.sizes.split(",")
    for s in sizes:
        if s not in SIZES:
            raise Fail(f"unknown size {s}. Use 1x1, 4x5 or 9x16")
    paths = concept_paths(client, a.idea, with_variants=True)
    if not paths:
        raise Fail("0 concepts to render. Run plan first. (Zero ads is a failure, not a pass.)")
    lim = head_limits(client)
    print(f"defaults: {lim['used']}")
    problems, tasks, builds, stops = [], [], [], []
    for p in paths:
        try:
            ad = json.loads(p.read_text()).get("ad") or {}
            long = [f"{p.parent.name}: headline '{h}' is {len(h)} characters, over the {lim['max']} limit" for h in ad.get("headlines") or [] if len(h) > lim["max"]]
            bd, t, p0 = render_concept(client, brand, p, sizes, only, long, preview)
        except STOPS as e:              # look at every ad before stopping, so no stopped ad keeps an older picture
            stops.append(str(e) + ("" if keep else set_aside(p.parent)))
            continue
        builds.append(bd)
        tasks += t
        problems += p0
    if stops:
        for bd in builds:
            shutil.rmtree(bd, ignore_errors=True)
        raise Fail("\n".join(stops))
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
    for n in brandkit.note(brand):
        print(n)
    if preview:
        skipped = sum(1 for line, _ in results if line.startswith("skip"))
        print(f"\nPreview only: {len(results) - skipped} picture(s) saved as <size>.preview.png, each stamped PREVIEW"
              + (f" ({skipped} shape(s) skipped: they need their own picture first)" if skipped else "") + ". "
              "A preview is for looking at the design. It is never launched: launch and check take only <size>.png from a real render.")
        if problems:
            print("\nA real render would stop on these:")
            for x in dict.fromkeys(problems):
                print(" -", x)
        return 1 if problems else 0
    if problems:
        print("\nFix these, then render again:")
        for x in dict.fromkeys(problems):
            print(" -", x)
        if not only:
            print("\nEach size that failed is saved as <size>.failed.png so you can look at it. It has no <size>.png, so it cannot be launched by mistake.")
        return 1
    print(f"\nRendered {len(paths)} ad(s) x {len(sizes)} size(s). All checks passed." if not only else
          f"\nChecked {len(paths)} ad(s) x {len(sizes)} size(s). All checks passed (no pictures saved).")
    return 0


def cmd_brandcheck(a):
    """The brand and claim checks on every concept, without saving pictures. It cannot be skipped: there is no flag for that."""
    return cmd_render(a, check_only=True)


RH = 560


def _sheet_rows(paths: list, label) -> list:
    rows = []
    for p in paths:
        c = json.loads(p.read_text())
        imgs = [(s, p.parent / f"{s}.png") for s in SIZES]
        if not all(f.exists() for _, f in imgs):
            raise Fail(f"{c['id']}: missing a size. Render first.")
        cells = "".join(f'<div class="c"><img src="{f.as_uri()}" style="height:{RH}px"><span>{s}</span></div>' for s, f in imgs)
        rows.append(f'<div class="r"><div class="n">{htmllib.escape(label(c))}</div><div class="cs">{cells}</div></div>')
    return rows


def cmd_sheet(a):
    client = Path(a.client)
    idea = getattr(a, "variants", None) or getattr(a, "idea", None)
    if idea:
        paths = concept_paths(client, idea, with_variants=True)
        if not paths:
            raise Fail(f"no concepts for idea '{idea}'. Run plan first.")
        label = lambda c: f"{c['id']}  " + (f"(variant of {c['variant_of']}: {c['copy'].get('headline', '').replace('*', '')})" if c.get("variant_of")
                                            else f"(version 1: {c['copy'].get('headline', '').replace('*', '')})")
    else:
        paths = concept_paths(client, None)
        label = lambda c: c["id"]
    rows = _sheet_rows(paths, label)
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
    name = f"variants-{idea}.png" if idea else "contact-sheet.png"
    out = Path(a.out).resolve() if a.out else at(client, f"creative/{name}")
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".html")
    tmp.write_text(page)
    screenshot(tmp, out, W, H)
    tmp.unlink()
    print("wrote", out)
    return 0


def cmd_launch(a):
    client = Path(a.client)
    adv = facts(client)
    url = adv.get("website") or ""
    if a.url:
        url = a.url
    if not url:
        raise Fail(f"{wsfiles.FACTS_NAME} has no website: the ads need a link (or pass --url)")
    key = adv.get("key") or adv.get("client_key") or re.sub(r"[^a-z0-9]+", "-", adv.get("name", "ads").lower()).strip("-")
    campaign = a.campaign or f"{key}-{(adv.get('goal') or {}).get('result') or 'leads'}".lower().replace(" ", "-")
    sheet_p = at(client, "launch-sheet.json")
    sheet = json.loads(sheet_p.read_text()) if sheet_p.exists() else []
    if not isinstance(sheet, list):
        raise Fail("launch-sheet.json must be a list of rows")
    paths = concept_paths(client, a.idea)
    if not paths:
        raise Fail("0 concepts: nothing to add to the launch sheet")
    for p in paths:
        c = resolve_concept(client, p)
        files = {}
        for s in SIZES:
            f = p.parent / f"{s}.png"
            if not f.exists():
                raise Fail(f"{c['id']}/{s}.png is missing. Render first.")
            if is_preview(f):
                raise Fail(f"{c['id']}/{s}.png is a preview picture (it carries the PREVIEW mark). A preview is never launched. Render first.")
            files[s] = wsfiles.rel(client, f)
        ad = c.get("ad", {})
        is_ai = c.get("photo_source") == "ai"
        lk = (load_likeness(client, c.get("_likeness_owner") or c["id"])["attempts"] or [{}])[-1] if is_ai else {}
        if is_ai and lk.get("status") != "confirmed":
            raise Fail(f"{c['id']}: the AI picture was never confirmed by a person. Run likeness --confirm first.")
        person = (c.get("shot") or {}).get("person") or {}
        person_ai = person.get("type") == "ai"
        version = c["id"].split("--", 1)[1] if c.get("variant_of") else "v1"
        name = f"{c.get('variant_of') or c['id']} | static | {version}"
        note = ""
        if is_ai:
            note = AI_NOTE + (" It shows an AI-made person: never present them as a real customer." if person_ai else "")
            if person.get("type") == "real":
                note += f" It is an AI photoshoot of {person.get('name')}, made from their own reference photos."
        row = {"ad_name": name, "idea": c.get("variant_of") or c["id"], "format": "static", "files": files,
               "primary_texts": ad.get("primary_texts", []), "headlines": ad.get("headlines", []),
               "descriptions": ad.get("descriptions", []), "cta": ad.get("cta", "LEARN_MORE"), "url": url,
               "utm": {"source": "meta", "medium": "paid", "campaign": campaign, "term": a.adset, "content": name},
               "approved": False, "learns_from": (c.get("learns_from") or {}).get("pick", ""), "route": c.get("route", ""), "test": c.get("test", ""),
               "ai": {"generated": is_ai, "engine": lk.get("engine", ""), "model": lk.get("model", ""),
                      "people": "ai" if person_ai else ("real_person_ai_photoshoot" if (is_ai and person.get("type") == "real") else "none_or_real"),
                      "likeness_confirmed_by": lk.get("confirmed_by", ""), "references": lk.get("refs", []), "note": note}}
        sheet = [r for r in sheet if r.get("ad_name") != name] + [row]
        print("row    ", name)
    sheet_p.parent.mkdir(parents=True, exist_ok=True)
    sheet_p.write_text(json.dumps(sheet, indent=2) + "\n")
    print(f"wrote {wsfiles.rel(client, sheet_p)} ({len(sheet)} row(s)). approved stays false until {advertiser.approver(adv)} approve(s) each ad.")
    if a.adset == "ADSET-TBD":
        print("note: utm term is ADSET-TBD. Replace it with the real ad set name before launch (the ad-builder skill does this).")
    return 0


def cmd_check(a):
    client = Path(a.client)
    sheet = read_json(at(client, "launch-sheet.json"), "launch-sheet.json")
    static = [r for r in sheet if r.get("format") == "static"]
    if not static:
        raise Fail("0 static rows in launch-sheet.json")
    lim = head_limits(client)
    print(f"headline limits: {lim['used']}")
    bad = []
    for r in static:
        for s, rel in (r.get("files") or {}).items():
            f = at(client, rel)
            if Path(str(rel)).name != f"{s}.png":
                bad.append(f"{r['ad_name']}: {rel} is not a finished picture (a finished one is named {s}.png). A preview or a failed picture is never launched")
            elif not f.exists():
                bad.append(f"{r['ad_name']}: {rel} missing")
            elif is_preview(f):
                bad.append(f"{r['ad_name']}: {rel} is a preview picture (it carries the PREVIEW mark). A preview is never launched")
            elif png_size(f) != SIZES[s]:
                bad.append(f"{r['ad_name']}: {rel} is {png_size(f)}, wanted {SIZES[s]}")
        if set(r.get("files", {})) != set(SIZES):
            bad.append(f"{r['ad_name']}: needs all of 1x1, 4x5, 9x16")
        for h in r.get("headlines", []):
            if len(h) > lim["max"]:
                bad.append(f"{r['ad_name']}: headline '{h}' is {len(h)} characters, over the {lim['max']} limit")
            elif len(h) > lim["warn"]:
                print(f"note   {r['ad_name']}: headline '{h}' is {len(h)} characters; Facebook feed may cut it after {lim['warn']}")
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
    for name, fn in (("doctor", cmd_doctor), ("winners", cmd_winners), ("styles", cmd_styles), ("choose", cmd_choose), ("refs", cmd_refs), ("from-url", cmd_from_url),
                     ("plan", cmd_plan), ("shotplan", cmd_shotplan), ("generate", cmd_generate), ("likeness", cmd_likeness), ("box", cmd_box),
                     ("render", cmd_render), ("brandcheck", cmd_brandcheck), ("sheet", cmd_sheet), ("launch", cmd_launch), ("check", cmd_check)):
        sp = sub.add_parser(name)
        sp.add_argument("--folder", "--client", dest="client", default=".", help="the ads folder: advertiser.json (or an old client.json) is there (default: this folder)")
        sp.set_defaults(fn=fn)
        if name in ("plan", "shotplan", "generate", "render", "brandcheck", "launch", "choose", "sheet"):
            sp.add_argument("--idea", help="only this idea id")
        if name == "choose":
            sp.add_argument("--json", action="store_true", help="print the answer as JSON")
            sp.add_argument("--apply", action="store_true", help="write the route and style into brief.json (only where the idea has none yet)")
        if name == "styles":
            sp.add_argument("--id", help="print only this style's section of references/styles.md")
        if name == "plan":
            sp.add_argument("--force", action="store_true", help="overwrite concept.json files (a generated picture stays linked)")
            sp.add_argument("--brief-photo", action="store_true", dest="brief_photo",
                            help="with --force: use the photo the brief names instead of the generated picture, for the idea and its variants")
        if name == "refs":
            sp.add_argument("--require", action="store_true", help="fail when there are 0 reference files")
        if name == "from-url":
            sp.add_argument("url")
            sp.add_argument("--confirm-rights", help="the owner's name, after they say they may use these photos")
        if name == "generate":
            sp.add_argument("--yes", action="store_true", help="yes, spend the money shown")
            sp.add_argument("--engine", choices=["codex", "gemini", "fal", "higgsfield"], help="try this engine first")
            sp.add_argument("--redo", action="store_true", help="make another attempt (never for an approved picture)")
            sp.add_argument("--master", action="store_true", help="make ONE master picture first; after its yes, run --variants")
            sp.add_argument("--variants", action="store_true", help="make the other shapes from the approved master picture")
            sp.add_argument("--person-pass", action="store_true", help="step two for a real person: the picked design, then their own photo")
            sp.add_argument("--photo-ok", help="the person's name, after they say yes to sending their photo to an image service")
            sp.add_argument("--edit", action="store_true", help="a hook test edit of an approved picture (one reference and a keep-list)")
        if name == "likeness":
            sp.add_argument("--idea", required=True)
            sp.add_argument("--attempt", type=int, required=True)
            sp.add_argument("--pass", dest="passed", action="store_true")
            sp.add_argument("--fail", help="comma list of items that did not match: " + ", ".join(ITEMS))
            sp.add_argument("--na", help="comma list of items that do not apply (no hands in the picture, say)")
            sp.add_argument("--note")
            sp.add_argument("--confirm", help="the person's name, only after they looked and said yes")
        if name in ("render", "brandcheck"):
            sp.add_argument("--sizes", default="1x1,4x5,9x16")
            sp.add_argument("--jobs", type=int, default=0, help="pages drawn at the same time (default: up to 4)")
            sp.add_argument("--check-only", action="store_true", help="run every check but do not save the pictures (fast)")
        if name == "render":
            sp.add_argument("--preview", action="store_true", help="draw the newest picture inside the layout before it is approved (a stand-in too). "
                            "Saved as <size>.preview.png with a PREVIEW stamp; never launched")
        if name == "box":
            sp.add_argument("--idea", required=True)
            sp.add_argument("--attempt", type=int)
            sp.add_argument("--size", required=True, choices=["4x5", "9x16"], help="which generated picture the box is for")
            sp.add_argument("--box", help="x0,y0,x1,y1 as fractions of the picture: around the whole product, or around the person (several boxes with ; between them)")
            sp.add_argument("--auto", action="store_true", help="guess the boxes from the picture (plain background only). Look at the box picture after")
        if name == "sheet":
            sp.add_argument("--out")
            sp.add_argument("--zones", action="store_true", help="draw the 9:16 safe box on the last size")
            sp.add_argument("--variants", help="this idea id: every variant and size of it side by side")
        if name == "launch":
            sp.add_argument("--campaign")
            sp.add_argument("--adset", default="ADSET-TBD", help="utm_term: the ad set name. The ad-builder skill fills it when it picks the ad set")
            sp.add_argument("--url")
    a = ap.parse_args(argv)
    a.client = str(Path(a.client).resolve())
    try:
        return a.fn(a)
    except (Fail, ValueError, RuntimeError, rules.Refuse, choose.ChooseError, advertiser.AdvertiserError, brandkit.BrandError) as e:
        print("STOP:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
