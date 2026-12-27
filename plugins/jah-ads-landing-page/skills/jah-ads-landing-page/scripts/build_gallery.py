#!/usr/bin/env python3
"""Build library/gallery.html: a visual picker. Pick your business type, see the best template, the runner-up and the style.
Run build_library.py first (it makes the sample pages). Thumbnails are screenshots of OUR OWN sample pages (headless Chrome via Playwright, optional).
  python3 scripts/build_gallery.py [--no-thumbs]
"""
import json, sys, html
from pathlib import Path
LIB = Path(__file__).resolve().parent.parent / "library"

def thumbs():
    try:
        from playwright.sync_api import sync_playwright
    except Exception:
        print("playwright not installed: keeping the thumbnails that already exist"); return
    (LIB / "thumbs").mkdir(exist_ok=True)
    idx = json.loads((LIB / "index.json").read_text())
    with sync_playwright() as p:
        try: b = p.chromium.launch(channel="chrome")
        except Exception: b = p.chromium.launch()
        for t in idx["templates"]:
            for s in "ab":
                pg = b.new_page(viewport={"width": 390, "height": 760}, device_scale_factor=1)
                pg.goto((LIB / "samples" / f"{t}-{s}" / "index.html").as_uri()); pg.wait_for_timeout(500)
                pg.add_style_tag(content=".sticky{display:none!important}")
                pg.screenshot(path=str(LIB / "thumbs" / f"{t}-{s}.jpg"), type="jpeg", quality=72); pg.close()
        b.close()

SAMPLE_BIZ = {"quote": "home repair company", "visit": "dental office", "quiz": "coaching studio", "trial": "gym", "consult": "accounting firm", "product": "coffee roaster", "saas": "scheduling software", "event": "business networking group", "voucher": "taco restaurant", "donate": "community food bank", "app": "household budgeting app"}
WHY = {"quote": "Same job, quote first: the visitor sees a price range before anyone calls.", "visit": "Same job, booking first: pick a reason, then a time.",
       "quiz": "Same job, advice first: a short quiz sorts people.", "trial": "Same job, try first: a free class or trial.",
       "consult": "Same layout, for people who want to talk first.", "product": "Same job, buy first: one product, one price, one button.",
       "saas": "Same job, demo first: show the tool, start a trial.", "event": "Same job, seat first: date and place on top.", "voucher": "Same job, deal first: one offer on the phone.", "donate": "Same job, give first: pick an amount, see where it goes.", "app": "Same job, app first: a phone on the page and a waitlist."}

def main():
    if "--no-thumbs" not in sys.argv: thumbs()
    idx = json.loads((LIB / "index.json").read_text())
    T = idx["templates"]
    groups = []
    for b in idx["businesses"]:
        if b["group"] not in groups: groups.append(b["group"])
    def phone(t, s, label, why=""):
        return (f'<figure class="ph"><a href="samples/{t}-{s}/index.html" target="_blank" rel="noopener"><span class="frame"><img loading="lazy" width="390" height="760" '
                f'src="thumbs/{t}-{s}.jpg" alt="Sample page: {html.escape(T[t]["name"])}, style {s.upper()}"></span></a>'
                f'<figcaption><b>{html.escape(label)}</b><br>{html.escape(T[t]["name"])}, style {s.upper()} ({html.escape(T[t]["styles"][s])})<br><i>Sample: {SAMPLE_BIZ[t]}</i>{("<br><span class=why>" + html.escape(why) + "</span>") if why else ""}</figcaption></figure>')
    cards = ""
    for b in idx["businesses"]:
        best, run = b["best"], b["runner_up"]
        rs = "b" if b["style"] == "a" else "a"
        reg = '<p class="warn">Regulated: read the warning list in SKILL.md. No outcome promises.</p>' if b["regulated"] else ""
        cards += (f'<article class="biz" data-group="{html.escape(b["group"])}" id="{b["id"]}"><header><h3>{html.escape(b["label"])}</h3><p>{html.escape(b["why"])}</p>{reg}</header>'
                  f'<div class="pair">{phone(best, b["style"], "Best")}{phone(run, rs, "Runner-up", WHY[run])}</div>'
                  f'<p class="say">Say: <code>make a {best} page, style {b["style"]}, for my {html.escape(b["label"].lower())}</code></p></article>')
    tpl = "".join(f'<li><b>{html.escape(v["name"])}</b> <span>{html.escape(v["visitor"])}. {html.escape(v["form"])}. Fonts: {html.escape(v["fonts"])}.</span></li>' for v in T.values())
    chips = '<button class="on" data-g="all">All</button>' + "".join(f'<button data-g="{html.escape(g)}">{html.escape(g)}</button>' for g in groups)
    page = f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Landing page picker</title>
<style>
:root{{--ink:#15171a;--mut:#555b63;--bg:#f6f4ef;--line:#d9d5cb;--acc:#0b57d0}}
*{{box-sizing:border-box}}body{{margin:0;font:16px/1.5 system-ui,-apple-system,Segoe UI,sans-serif;background:var(--bg);color:var(--ink)}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 20px 80px}}h1{{font-size:clamp(1.8rem,5vw,3rem);line-height:1.05;letter-spacing:-.03em;margin:0 0 8px}}
.lead{{color:var(--mut);max-width:60ch;margin:0 0 20px}}.chips{{display:flex;flex-wrap:wrap;gap:8px;margin:0 0 24px;position:sticky;top:0;background:var(--bg);padding:10px 0;z-index:2}}
.chips button{{border:1px solid var(--ink);background:#fff;padding:8px 14px;border-radius:99px;font:inherit;cursor:pointer;min-height:44px}}.chips button.on{{background:var(--ink);color:#fff}}
.chips button:focus-visible,a:focus-visible{{outline:3px solid var(--acc);outline-offset:2px}}
.grid{{display:grid;gap:22px;grid-template-columns:repeat(auto-fill,minmax(min(100%,520px),1fr))}}
.biz{{background:#fff;border:1px solid var(--line);border-radius:14px;padding:18px}}.biz h3{{margin:0 0 4px;font-size:1.25rem}}.biz header p{{margin:0;color:var(--mut)}}
.warn{{color:#8a3b00!important;font-weight:600;margin-top:6px!important}}
.pair{{display:flex;gap:14px;margin:14px 0}}.ph{{margin:0;flex:1;min-width:0}}.frame{{display:block;border:6px solid #1a1a1a;border-radius:22px;overflow:hidden;aspect-ratio:390/560;background:#ddd}}
.frame img{{display:block;width:100%;height:100%;object-fit:cover;object-position:top}}figcaption{{font-size:.85rem;color:var(--mut);margin-top:6px}}figcaption b{{color:var(--ink)}}figcaption .why{{color:var(--ink);font-weight:600}}
.say{{margin:0;font-size:.9rem;color:var(--mut)}}code{{background:#eef0f3;padding:2px 6px;border-radius:4px;font-size:.85em}}
h2{{margin:44px 0 12px}}ul.tp{{padding:0;list-style:none;display:grid;gap:8px}}ul.tp li{{background:#fff;border:1px solid var(--line);border-radius:10px;padding:10px 14px}}ul.tp span{{color:var(--mut)}}
</style></head><body><main class="wrap"><h1>Pick your business. See the page.</h1>
<p class="lead">Choose the kind of business you run. Each card shows the best template and a runner-up on a phone. Tap a phone to open the full sample. All names, numbers and photos in the samples are made up. Then tell Claude the line under the card.</p>
<div class="chips" role="group" aria-label="Filter by business group">{chips}</div>
<div class="grid">{cards}</div>
<h2>The eleven templates</h2><ul class="tp">{tpl}</ul></main>
<script>document.querySelectorAll('.chips button').forEach(function(b){{b.addEventListener('click',function(){{document.querySelectorAll('.chips button').forEach(function(x){{x.classList.toggle('on',x===b)}});var g=b.dataset.g;document.querySelectorAll('.biz').forEach(function(c){{c.hidden=!(g==='all'||c.dataset.group===g)}})}})}});</script></body></html>'''
    (LIB / "gallery.html").write_text(page)
    print("OK: wrote", LIB / "gallery.html", len(idx["businesses"]), "business types")

main()
