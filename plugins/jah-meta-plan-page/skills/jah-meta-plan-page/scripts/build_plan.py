#!/usr/bin/env python3
"""Build the private ads plan page a client approves, or the plan file for your own business.

  build_plan.py --client DIR [--config FILE] [--out DIR] [--review | --offline]

Own business (advertiser.json with type own): no website and no votes. It writes one local file, plan/plan.md, from
whatever exists (the offer, kpis.json, the audit, research, the picked ads, brief.json), lists what is not made yet,
and never refuses for a missing input. The approval website below is a client step.

Client: reads (names are fixed): advertiser.json (or an old client.json), reference/audit-YYYY-MM-DD.md (newest), kpis.json, research.md, brief.json,
and when present launch-sheet.json, launch/ad-package.json, the ad files in creative/<idea>/ and reports/latest.json
(the weekly ads report: it becomes the first section).

Hosted build (default): writes OUT/ with a public login page that holds no plan text, and server functions that
check the password and hold the plan. --review builds the same page with a "review copy" line on top, and marks every
answer as a test, so you can try the live link before the client sees it. Offline build (--offline): one HTML file, no password, for demos only.

Exit 0 = built. Exit 1 = refused (the list says what to fix). Exit 2 = wrong usage.
"""
import argparse
import base64
import csv
import hashlib
import html
import io
import json
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import advertiser  # noqa: E402
import kpi_block  # noqa: E402
import weekly_report  # noqa: E402
from kpi_block import money  # noqa: E402

TEMPLATES = HERE.parent / "templates"
E = html.escape
SECTIONS = [("overview", "Overview"), ("audit", "Account Audit"), ("research", "Research"), ("creatives", "Creatives"),
            ("campaigns", "Campaigns"), ("funnel", "Funnel"), ("plan", "30/60/90 Plan"), ("kpis", "KPIs"), ("open", "Still Open")]
# A client page never names the tools behind it.
TOOL_NAMES = ["Claude", "Anthropic", "Vercel", "Blob", "ScrapeCreators", "Apify", "fal.ai", "Gemini", "Higgsfield", "Zernio", "n8n",
              "Supabase", "Nexus", "Codex", "OpenAI", "ChatGPT", "Midjourney", "jah-", "Playwright", "Firecrawl", "Pipeboard", "Canva"]
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]
KIND = {"benchmark", "own", "estimate"}
RULE_KEYS = ["stop_base_multiple", "stop_per_result_multiple", "min_days", "ignore_recent_days", "keep_min_results", "keep_multiple", "scale_min_results",
             "scale_window_days", "scale_step_pct", "scale_every_days", "fatigue_frequency", "fatigue_ctr_drop_pct", "fatigue_cost_rise_pct"]
OLD_RULE_KEYS = ["min_results", "min_results_to_scale", "stop_spend_multiple"]  # the stop rule before 2026-12-20
OURS = {"us", "we", "agency", "our team"}  # owners shown as "We are on it", with nothing for the client to answer
OFFLINE_BANNER = ('<div class="banner">OFFLINE DEMO. This file has no password. Anyone who gets the file can read the whole plan, '
                  'and answers stay on this device. Do not send it to a client: use the hosted version.</div>')


REVIEW_BANNER = '<div class="banner rev">Review copy. Answers sent from this page are tests.</div>'
SIZES = [("4x5", "Feed, 4:5"), ("1x1", "Square, 1:1"), ("9x16", "Story and Reel, 9:16")]
IMAGE, VIDEO = {".png", ".jpg", ".jpeg", ".webp"}, {".mp4"}
MAX_MEDIA = 4_000_000  # the host refuses an answer over 4.5 MB
KEEP = {".vercel", "node_modules", "package-lock.json", ".env.local", ".gitignore"}  # survive a rebuild, so the link stays the same
MONEY_QUESTION = "What does 1 new customer pay you, what does it cost you to serve them, and how many leads out of 10 become customers?"


class Refused(Exception):
    def __init__(self, problems):
        super().__init__("; ".join(problems))
        self.problems = problems


# ---------- small markdown to safe html ----------
def inline(text):
    t = E(text)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"(?<![\w*])\*([^*\n]+)\*(?![\w*])", r"<em>\1</em>", t)
    t = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener noreferrer">\1</a>', t)
    return t


def md_to_html(text):
    out, para, lst, tbl = [], [], None, []

    def flush():
        nonlocal para, lst, tbl
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para = []
        if lst:
            tag, items = lst
            out.append(f"<{tag}>" + "".join(f"<li>{inline(i)}</li>" for i in items) + f"</{tag}>")
            lst = None
        if tbl:
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in tbl if not re.fullmatch(r"\s*\|?[\s:|-]+\|?\s*", r)]
            if rows:
                out.append('<div class="tw"><table><thead><tr>' + "".join(f"<th>{inline(c)}</th>" for c in rows[0]) + "</tr></thead><tbody>"
                           + "".join("<tr>" + "".join(f'<td data-h="{E(rows[0][n]) if n < len(rows[0]) else ""}">{inline(c)}</td>' for n, c in enumerate(r)) + "</tr>" for r in rows[1:]) + "</tbody></table></div>")
            tbl = []

    for line in text.splitlines():
        s = line.rstrip()
        m = re.match(r"^(#{1,6})\s+(.*)", s)
        if not s.strip():
            flush()
        elif m:
            flush()
            lvl = min(max(len(m.group(1)) + 1, 3), 4)  # page headings own h1 and h2
            out.append(f"<h{lvl}>{inline(m.group(2))}</h{lvl}>")
        elif s.lstrip().startswith("|"):
            if para or lst:
                flush()
            tbl.append(s)
        elif re.match(r"^\s*[-*]\s+", s):
            if tbl or para or (lst and lst[0] != "ul"):
                flush()
            lst = lst or ("ul", [])
            lst[1].append(re.sub(r"^\s*[-*]\s+", "", s))
        elif re.match(r"^\s*\d+[.)]\s+", s):
            if tbl or para or (lst and lst[0] != "ol"):
                flush()
            lst = lst or ("ol", [])
            lst[1].append(re.sub(r"^\s*\d+[.)]\s+", "", s))
        else:
            if tbl or lst:
                flush()
            para.append(s.strip())
    flush()
    return "\n".join(out)


# ---------- section pieces ----------
def link(cell):
    """Plain text, except that a bare web address becomes a short link."""
    t = str(cell)
    if re.fullmatch(r"https?://[^\s\"<>]+", t):
        return f'<a href="{E(t)}" target="_blank" rel="noopener noreferrer">{E(re.sub(r"^https?://(www[.])?", "", t).split("/")[0])}</a>'
    return E(t)


def table(head, rows):
    """Returns (html, md, csv) for one table. Cells are plain text."""
    h = ('<div class="tw"><table><thead><tr>' + "".join(f"<th>{E(c)}</th>" for c in head) + "</tr></thead><tbody>"
         + "".join("<tr>" + "".join(f'<td data-h="{E(head[n])}">{link(c)}</td>' for n, c in enumerate(r)) + "</tr>" for r in rows) + "</tbody></table></div>")
    md = "| " + " | ".join(head) + " |\n|" + "|".join("---" for _ in head) + "|\n" + "\n".join(
        "| " + " | ".join(str(c).replace("|", "/") for c in r) + " |" for r in rows) + "\n"
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(head)
    w.writerows(rows)
    return h, md, buf.getvalue()


class Sec:
    def __init__(self, sid, title):
        self.id, self.title, self.h, self.m, self.c = sid, title, [], [], []

    def lead(self, text):
        self.h.append(f'<p class="lead">{inline(text)}</p>')
        self.m.append(text + "\n")

    def para(self, text):
        self.h.append(f"<p>{inline(text)}</p>")
        self.m.append(text + "\n")

    def head(self, text):
        self.h.append(f"<h3>{E(text)}</h3>")
        self.m.append(f"### {text}\n")

    def bullets(self, items):
        items = [i for i in items if i]
        if items:
            self.h.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            self.m.append("\n".join(f"- {i}" for i in items) + "\n")

    def tbl(self, head, rows, name=""):
        h, md, c = table(head, rows)
        self.h.append(h)
        self.m.append(md)
        self.c.append((name + "\n" if name else "") + c)

    def both(self, html_text, md_text):
        self.h.append(html_text)
        self.m.append(md_text + "\n")

    def raw_md(self, text):
        text = re.sub(r"\A\s*#\s+[^\n]*\n", "", text)  # the section already has its own title
        self.h.append(md_to_html(text))
        self.m.append(text.strip() + "\n")

    def out(self):
        return {"id": self.id, "title": self.title, "html": "\n".join(self.h),
                "md": f"# {self.title}\n\n" + "\n".join(self.m), "csv": "\n".join(self.c)}


# ---------- reading the client folder ----------
def word_problems(text, where, fix):
    """A client page never names a tool and never has an em-dash."""
    bad = [f"{where} names a tool: {n}. {fix}" for n in TOOL_NAMES if re.search(rf"(?<![A-Za-z]){re.escape(n)}", text, re.I)]
    return bad + ([f"{where} has an em-dash. Use a comma, colon or period"] if chr(8212) in text else [])


def read_json(path, problems, required=True):
    if not path.exists():
        if required:
            problems.append(f"missing {path.name}")
        return None
    try:
        return json.loads(path.read_text())
    except ValueError as e:
        problems.append(f"{path.name} is not valid JSON ({e})")
        return None


def newest_audit(ref_dir):
    """The newest audit in the reference folder (pass ws.file("reference"))."""
    files = sorted(ref_dir.glob("audit-????-??-??.md")) if ref_dir.is_dir() else []
    return files[-1] if files else None


def kpi_problems(k):
    bad = []
    for key in ("goal_event", "target_cost_per_result", "max_cost_per_result"):
        if k.get(key) in (None, ""):
            bad.append(f"kpis.json: {key} is missing")
    b = k.get("benchmarks")
    if not isinstance(b, list) or not b:
        bad.append("kpis.json: benchmarks is empty (each needs metric, value, unit, source, year, kind)")
    else:
        for i, row in enumerate(b):
            for f in ("metric", "value", "unit", "source", "year", "kind"):
                if row.get(f) in (None, ""):
                    bad.append(f"kpis.json: benchmarks[{i}].{f} is missing")
            if row.get("kind") not in KIND:
                bad.append(f"kpis.json: benchmarks[{i}].kind must be benchmark, own or estimate")
    r = k.get("rules")
    if not isinstance(r, dict):
        bad.append("kpis.json: rules is missing")
    else:
        old = [f for f in OLD_RULE_KEYS if f in r]
        if old:
            bad.append(f"kpis.json: rules holds old keys ({', '.join(old)}). The stop rule changed. Run jah-ads-kpis again to write the new rules")
        for f in RULE_KEYS:
            if f not in r:
                bad.append(f"kpis.json: rules.{f} is missing")
            elif isinstance(r[f], bool) or not isinstance(r[f], (int, float)) or r[f] <= 0:
                bad.append(f"kpis.json: rules.{f} must be a number over 0")
    return bad


def section_for(item):
    """Where an open question sits. "section" in client.json wins. If it is not set, the words decide."""
    if item.get("section") in {k for k, _ in SECTIONS if k != "open"}:
        return item["section"]
    q = str(item.get("question", "")).lower()
    for sec, pat in (("creatives", r"photo|picture|video|logo|headline|on the ads?\b|in the ads?\b"), ("kpis", r"profit|margin|close rate|customer pay"),
                     ("campaigns", r"budget|spend|daily|audience|city|zip"), ("funnel", r"website|page should|booking|form\b|phone|crm|thank"),
                     ("audit", r"ad account|pixel|payment|card\b|meta|instagram|facebook|domain|tracking")):
        if re.search(pat, q):
            return sec
    return "overview"


def nice_date(d):
    m = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", str(d or ""))
    return f"{MONTHS[int(m.group(2)) - 1]} {int(m.group(3))}" if m and 1 <= int(m.group(2)) <= 12 else str(d or "")


def idea_files(ws, idea_id, sheet):
    """Finished files for one idea: [(size, path)]. Reads launch-sheet.json, then creative/<idea>/<size>.*"""
    client = ws.ads
    out, root = {}, client.resolve()
    rows = (sheet if isinstance(sheet, list) else (sheet or {}).get("rows", [])) if sheet else []
    for r in rows:
        if r.get("idea") == idea_id:
            for size, rel in (r.get("files") or {}).items():
                f = (client / str(rel)).resolve()
                if size in dict(SIZES) and root in f.parents and f.is_file():
                    out.setdefault(size, f)
    for size, _ in SIZES:
        for ext in (".png", ".jpg", ".jpeg", ".webp", ".mp4"):
            f = ws.file(f"creative/{idea_id}/{size}{ext}")
            if f.is_file():
                out.setdefault(size, f)
    return [(size, out[size]) for size, _ in SIZES if size in out and out[size].suffix.lower() in IMAGE | VIDEO]


def idea_card(i, files, media, pick=None):
    """One ad idea as a card. Returns html and markdown. Puts each small enough file in media {name: path}.

    `pick` is the picked ad the idea learns from, when its learns_from names one in picked.md."""
    cp, title = i.get("copy") or {}, i["name"]
    m = f"### {title}\n"
    shots = ""
    for size, f in files:
        label = dict(SIZES)[size]
        if f.stat().st_size > MAX_MEDIA:
            shots += f'<figure class="late s{size}"><div>This video is ready. The file is too large for this page, so we send it on its own.</div><figcaption>{label}</figcaption></figure>'
            continue
        name = f"{i['id']}-{size}{f.suffix.lower()}"
        media[name] = f
        tag = f'<video controls preload="metadata" playsinline src="@@MEDIA:{name}@@"></video>' if f.suffix.lower() in VIDEO else f'<img loading="lazy" src="@@MEDIA:{name}@@" alt="{E(title)}, {label}">'
        shots += f'<figure class="s{size}">{tag}<figcaption>{label}</figcaption></figure>'
    h = f'<div class="ihead"><span class="chip">{E(str(i.get("format") or "ad").capitalize())} ad</span><h3>{E(title)}</h3></div>'
    h += f'<div class="shots">{shots}</div>' if shots else '<p class="noshot">Picture not made yet. You are choosing the idea and the words.</p>'
    if files:
        m += f"- Files ready: {', '.join(dict(SIZES)[s] for s, _ in files)}\n"
    facts = ""
    cta = cp.get("cta")
    cta = str(cta).replace("_", " ").capitalize() if cta and str(cta).isupper() else cta
    for label, val in (("First line", i.get("hook")), ("Main point", i.get("main_point")), ("Line on the picture", cp.get("on_image_line")), ("Button", cta)):
        if val:
            facts += f"<div><dt>{label}</dt><dd>{E(str(val))}</dd></div>"
            m += f"- {label}: {val}\n"
    h += f'<dl class="facts">{facts}</dl>' if facts else ""
    more = ""
    for label, key in (("Text options", "primary_texts"), ("Headline options", "headlines"), ("Description options", "descriptions")):
        opts = [str(x) for x in cp.get(key) or [] if x]
        if opts:
            more += f"<h4>{label}</h4><ol>" + "".join(f"<li>{E(x)}</li>" for x in opts) + "</ol>"
            m += f"- {label}:\n" + "".join(f"  {n}. {x}\n" for n, x in enumerate(opts, 1))
    if i.get("rule"):
        more += f"<h4>Rule this ad must pass</h4><p>{E(str(i['rule']))}</p>"
        m += f"- Rule this ad must pass: {i['rule']}\n"
    lf = i.get("learns_from") if isinstance(i.get("learns_from"), dict) else {}
    pick = pick or {}
    who, where = lf.get("competitor") or pick.get("advertiser") or lf.get("pick"), lf.get("link") or pick.get("link")
    if who:
        more += f"<h4>Learned from</h4><p>{E(str(who))}" + (f" ({link(where)})" if where else "") + "</p>"
        m += f"- Learned from: {who}" + (f" ({where})" if where else "") + "\n"
    h += f'<details class="more"><summary>See all the words</summary>{more}</details>' if more else ""
    return h, m


def read_facts(ws, problems):
    """The facts through the shared loader: advertiser.json first, then an old client.json."""
    if not ws.facts_file:
        problems.append("missing advertiser.json (or an old client.json)")
        return None
    try:
        return advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        problems.append(str(e))
        return None


def build_plan(client, cfg):
    problems = []
    ws = advertiser.locate(client)
    client = ws.ads
    cj = read_facts(ws, problems)
    kp = read_json(ws.file("kpis.json"), problems)
    brief = read_json(ws.file("brief.json"), problems)
    audit = newest_audit(ws.file("reference"))
    if not audit:
        problems.append("missing reference/audit-YYYY-MM-DD.md")
    research = ws.file("research.md")
    if not research.exists() or not research.read_text().strip():
        problems.append("missing or empty research.md")
    if kp is not None:
        problems += kpi_problems(kp)
    ideas = [i for i in (brief or {}).get("ideas", [])] if isinstance(brief, dict) else []
    if brief is not None and not ideas:
        problems.append("brief.json has 0 ideas. A plan with nothing to approve is not a plan")
    for i in ideas:
        if not re.fullmatch(r"[a-z0-9_-]+", str(i.get("id", ""))) or not i.get("name"):
            problems.append(f"brief.json idea needs a lowercase id (letters, digits, - and _) and a name: {i.get('id')!r}")
    if problems:
        raise Refused(problems)
    sheet = read_json(ws.file("launch-sheet.json"), problems, required=False)
    pkg = read_json(ws.file("launch/ad-package.json"), problems, required=False)
    if problems:
        raise Refused(problems)

    name = cj.get("name") or "Your business"
    secs = {}

    s = Sec("overview", "Overview")
    goal = cj.get("goal") or {}
    offer = cj.get("offer") or {}
    budget = cj.get("budget") or {}
    s.lead(f"This is the ads plan for **{name}**. Read each section, answer the questions, and choose Yes, Change it or No on each ad. Then approve at the bottom.")
    one = {"cpl": "lead", "customer": "new customer"}.get(kpi_block.result_key(kp), "result")
    tiles = [(money(budget["monthly"]), "ad budget a month")] if budget.get("monthly") else []
    tiles += [(money(kp["target_cost_per_result"]), f"target for 1 {one}"), (str(len(ideas)), "ad ideas to choose from")]
    if kpi_block.num(goal.get("monthly_target")) is not None:
        n = kpi_block.num(goal["monthly_target"])
        tiles.insert(0, (f"{n:,.0f}", (re.sub(r"^[\d,.\s]+", "", str(goal["monthly_target"])) or str(goal.get("result") or "results")) + " a month is the goal"))
    s.both('<div class="tiles">' + "".join(f"<div><b>{E(v)}</b><span>{E(t)}</span></div>" for v, t in tiles) + "</div>", "\n".join(f"- {v} {t}" for v, t in tiles))
    s.head("What we are selling")
    facts = [("The result we want", goal.get("result")), ("The offer", offer.get("what")), ("Price", offer.get("price")), ("Deadline", offer.get("deadline")),
             ("Guarantee", offer.get("guarantee")), ("Proof", "; ".join(str(p) for p in offer.get("proof") or [])), ("Who approves spending", budget.get("approver"))]
    s.tbl(["What", "Your plan"], [[a, b] for a, b in facts if b], "The offer")
    if cj.get("rules"):
        s.head("Rules we follow")
        s.bullets([str(r) for r in cj["rules"]])
    secs["overview"] = s

    s = Sec("audit", "Account Audit")
    s.lead(f"What we found in your ad account on {nice_date(audit.stem[6:])}, {audit.stem[6:10]}, and what we fix first.")
    s.raw_md(audit.read_text())
    secs["audit"] = s

    s = Sec("research", "Research")
    s.lead("What your competitors run, and how your buyers talk.")
    s.raw_md(research.read_text())
    picked = advertiser.picks(ws)
    if picked:
        s.head("Ads we want ours to be like")
        s.tbl(["Advertiser", "Format", "Days running", "Why we picked it", "Link"],
              [[p.get("advertiser", ""), p.get("format", ""), p.get("days_running", ""), p.get("why", ""), p.get("link", "")] for p in picked], "Picked ads")
    secs["research"] = s

    s = Sec("creatives", "Creatives")
    s.lead(f"{len(ideas)} ad ideas. For each one choose **Yes**, **Change it** or **No**. Your choice is saved when you press the button.")
    secs["creatives"] = s
    media, idea_cards, waiting, big = {}, [], [], []
    for i in ideas:
        files = idea_files(ws, i["id"], sheet)
        big += [f"{f.relative_to(client.resolve()) if client.resolve() in f.parents else f.name} is over 4 MB. Save a smaller copy" for _, f in files if f.suffix.lower() in IMAGE and f.stat().st_size > MAX_MEDIA]
        if not files and i.get("status") != "dropped":
            waiting.append(i["name"])
        h, m = idea_card(i, files, media, advertiser.find_pick(ws, i.get("learns_from")))
        idea_cards.append({"id": i["id"], "title": i["name"], "html": h, "md": m})
    if big:
        raise Refused(big)

    s = Sec("campaigns", "Campaigns")
    if pkg:
        camp, aset = pkg.get("campaign") or {}, pkg.get("ad_set") or {}
        s.lead((pkg.get("placement") or {}).get("reason") or "How the ads are set up.")
        s.tbl(["Level", "Name", "Detail"], [["Campaign", camp.get("name", ""), camp.get("objective", "")],
                                           ["Ad set", aset.get("name", ""), f"{money(aset.get('daily_budget_cents', 0) / 100)} a day, {aset.get('optimization_goal', '')}"],
                                           *[["Ad", a.get("name", ""), a.get("idea", "")] for a in pkg.get("ads", [])]], "Structure")
        s.para("Everything is built switched off. Nothing spends money until you say yes and we turn it on.")
    else:
        s.lead(f"We set up the campaign after you approve the ad ideas. The budget is {money(budget.get('monthly'))} a month. Every ad is built switched off, and nothing spends money until you say yes.")
    secs["campaigns"] = s

    s = Sec("funnel", "Funnel")
    tools = cj.get("tools") or {}
    steps = cfg.get("funnel_steps") or ["Someone sees the ad on Facebook or Instagram.", "They tap it and land on your page.",
                                        "They fill in the form.", "The lead reaches your list with the name of the ad that brought it.", "You follow up."]
    s.lead("What happens from the moment someone sees your ad.")
    s.both('<ol class="flow">' + "".join(f"<li>{E(str(x))}</li>" for x in steps) + "</ol>", "\n".join(f"{n}. {x}" for n, x in enumerate(steps, 1)))
    if cj.get("website"):
        s.para(f"Website: {cj['website']}")
    if tools.get("crm"):
        s.para(f"Leads are saved in: {tools['crm']}")
    secs["funnel"] = s

    s = Sec("plan", "30/60/90 Plan")
    r = kp["rules"]
    phases = cfg.get("phases") or [
        {"days": "Days 1 to 30", "do": ["Check tracking and send a test lead.", "Turn on the approved ads.", f"Judge an ad only after it ran {r['min_days']:g} full days."]},
        {"days": "Days 31 to 60", "do": ["Turn off ads that reach their stop line.", f"Add budget in {r['scale_step_pct']} percent steps, at most every {r['scale_every_days']} days, and only after {r['scale_min_results']:g} results.", "Add new ads together, once a week."]},
        {"days": "Days 61 to 90", "do": ["Keep what works and replace worn-out ads.", "Replace an ad when people are tired of it: seen often, fewer clicks and a higher cost.", "Review the numbers together and plan the next 90 days."]}]
    s.lead("What we do in each 30 days.")
    s.both('<div class="phases">' + "".join(f"<article><h3>{E(ph['days'])}</h3><ul>" + "".join(f"<li>{E(str(d))}</li>" for d in ph["do"]) + "</ul></article>" for ph in phases) + "</div>",
           "\n".join(f"### {ph['days']}\n\n" + "\n".join(f"- {d}" for d in ph["do"]) + "\n" for ph in phases))
    secs["plan"] = s

    s = Sec("kpis", "KPIs")
    s.lead(f"The numbers we watch, what they mean, and what we do about them. The result we count: **{kp['goal_event']}**.")
    s.head("Our target numbers")
    s.tbl(["Number", "What it means", "Our target", "Average for other businesses", "We step in when"], kpi_block.number_rows(cj, kp), "Target numbers")
    s.head("The money math")
    maths = kpi_block.money_rows(cj, kp)
    if maths:
        s.tbl(["Question", "Answer"], maths, "The money math")
    else:
        s.para("We can show this when you answer the question about what 1 customer is worth.")
    s.head("When we stop an ad, keep it or spend more")
    s.tbl(["Rule", "What happens", "Why"], kpi_block.rule_rows(cj, kp), "Rules")
    s.para(f"**Who decides:** {kpi_block.who_decides(cj)}")
    s.head("Where the numbers come from")
    s.tbl(["Measure", "Value", "Source", "Year", "How sure we are"],
          [[kpi_block.METRICS[kpi_block.metric_key(b["metric"])][0] if re.fullmatch(r"[a-z0-9_]+", str(b["metric"])) and kpi_block.metric_key(b["metric"]) else str(b["metric"]).replace("_", " "),
            kpi_block.value(b), b["source"], b["year"], {"benchmark": "Published average for other businesses", "own": "Measured in your account", "estimate": "Our estimate until we have your numbers"}[b["kind"]]] for b in kp["benchmarks"]], "Sources")
    secs["kpis"] = s

    # Open items. owner "you" is a note for the person who runs the ads, so it never reaches the client.
    questions, notes, private = [], [], 0
    for it in cj.get("open_items") or []:
        owner, q = str(it.get("owner") or "").strip(), str(it.get("question") or "").strip()
        if not q:
            continue
        if owner.lower() == "you":
            private += 1
            continue
        row = {"id": "q-" + hashlib.sha1(q.encode()).hexdigest()[:8], "question": q, "owner": owner or budget.get("approver") or "You", "due": nice_date(it.get("due")), "section": section_for(it)}
        (notes if owner.lower() in OURS | {str(cfg.get("agency", "")).lower()} - {""} else questions).append(row)
    if not maths and not any(q["section"] == "kpis" for q in questions):
        questions.append({"id": "q-economics", "question": MONEY_QUESTION, "owner": budget.get("approver") or "You", "due": "", "section": "kpis"})
    if waiting:
        notes.append({"id": "n-pictures", "question": f"We are still making the pictures for {len(waiting)} ad idea{'s' if len(waiting) > 1 else ''}: {', '.join(waiting)}.", "owner": "Us", "due": "", "section": "creatives"})
    seen = set()
    questions = [q for q in questions if not (q["id"] in seen or seen.add(q["id"]))]
    s = Sec("open", "Still Open")
    s.lead("Everything left before ads can start. Press a line to go to it.")
    s.m.append("\n".join([f"- Ad to choose: {i['title']}" for i in idea_cards] + [f"- Question for {q['owner']}: {q['question']}" + (f" (by {q['due']})" if q["due"] else "") for q in questions]
                         + [f"- We are on it: {n['question']}" for n in notes]) + "\n")
    _, _, c = table(["Item", "Section", "For", "Due"], [[f"Choose: {i['title']}", "Creatives", budget.get("approver") or "You", ""] for i in idea_cards]
                    + [[q["question"], dict(SECTIONS)[q["section"]], q["owner"], q["due"]] for q in questions + notes])
    s.c.append(c)
    secs["open"] = s

    sections = [secs[k].out() for k, _ in SECTIONS]
    weekly, bad = weekly_report.read(client, ws.file("reports/latest.json"))
    if weekly:  # the page fills this section in from weekly_report, as plain text
        sections.insert(0, Sec("weekly", "Weekly report").out())
    plan = {"title": cfg["title"], "client": name, "sections": sections, "ideas": idea_cards, "questions": questions, "notes": notes,
            "people": [str(p) for p in cfg.get("people") or []], "media": sorted(media)}
    text = json.dumps(plan, ensure_ascii=False)
    bad += word_problems(text, "the plan text", "Rewrite the source file")
    if weekly:
        bad += word_problems(json.dumps(weekly, ensure_ascii=False), weekly_report.WHERE, "Rename that ad or fix that line, then run the weekly report again")
        plan["weekly_report"] = weekly
    if bad:
        raise Refused(bad)
    return plan, media, private


# ---------- own business: one local plan file, no website ----------
NOT_MADE = "not made yet"


def soft_json(path):
    """(data, note). Never raises: a missing or broken file becomes a note in the plan file."""
    if not path.is_file():
        return None, NOT_MADE
    try:
        return json.loads(path.read_text()), ""
    except ValueError:
        return None, f"{path.name} is there but is not valid JSON, so it was skipped"


def own_plan_md(ws, adv):
    """The plan file for your own business: the offer, the targets, the picked ads, the ideas and what is still open.
    No votes, no website, no secrets. Missing inputs are listed as not made yet and never block it."""
    rel = lambda p: str(p.relative_to(ws.ads)) if ws.ads in p.parents else p.name  # noqa: E731
    missing, out = [], [f"# Ads plan: {adv.get('name') or 'your business'}", "",
                         "Your own business plan file. You approve your own ads. The approval website is a client step, so it is not made here.", ""]
    o, eco, goal = adv.get("offer") or {}, adv.get("economics") or {}, adv.get("goal") or {}
    out += ["## The offer", ""]
    rows = [("What you sell", o.get("what")), ("The result it gives", o.get("result")), ("Price", o.get("price")), ("Billing", o.get("billing")),
            ("Guarantee", o.get("guarantee")), ("Deadline", o.get("deadline")),
            ("Reason to act now", o.get("reason_to_act") or "none, and none is invented")]
    out += [f"- {a}: {b}" for a, b in rows if b] + [f"- Proof: {p}" for p in o.get("proof") or []]
    if not o.get("what"):
        missing.append("the offer (offer.what in advertiser.json)")
    out += ["", "## The targets", ""]
    kp, note = soft_json(ws.file("kpis.json"))
    if isinstance(kp, dict):
        for label, key in (("The result counted", "goal_event"), ("Target cost for 1 result", "target_cost_per_result"), ("Most you pay for 1 result", "max_cost_per_result")):
            if kp.get(key) not in (None, ""):
                out.append(f"- {label}: {money(kp[key]) if key != 'goal_event' else kp[key]}")
    else:
        out.append(f"- kpis.json: {note}")
        missing.append(f"the targets (kpis.json, {note})")
        if goal.get("result"):
            out.append(f"- What counts as a result: {goal['result']}")
        if eco.get("max_cost_per_result") not in (None, ""):
            out.append(f"- Most you can pay for 1 result: {money(eco['max_cost_per_result'])}")
    out += ["", "## Account audit", ""]
    audit = newest_audit(ws.file("reference"))
    out.append(f"- Newest audit: {rel(audit)}" if audit else f"- Audit: {NOT_MADE}")
    if not audit:
        missing.append("the account audit")
    out += ["", "## Research", ""]
    research = ws.file("research.md")
    has_research = research.is_file() and research.read_text().strip()
    out.append(f"- Research notes: {rel(research)}" if has_research else f"- Research: {NOT_MADE}")
    if not has_research:
        missing.append("the research")
    out += ["", "## The picked ads", ""]
    picked = advertiser.picks(ws)
    for p in picked:
        bits = [p.get(k) for k in ("advertiser", "format") if p.get(k)] + ([f"running {p['days_running']} days"] if p.get("days_running") else [])
        out.append(f"- {p['id']}: {', '.join(bits) or 'no details'}" + (f". Why: {p['why']}" if p.get("why") else "") + (f" ({p['link']})" if p.get("link") else ""))
    if not picked:
        out.append(f"- Picked ads: {NOT_MADE}")
        missing.append("the picked ads (picked.md)")
    out += ["", "## The ideas", ""]
    brief, note = soft_json(ws.file("brief.json"))
    ideas = [i for i in (brief or {}).get("ideas", []) if isinstance(i, dict)] if isinstance(brief, dict) else []
    for i in ideas:
        lf = i.get("learns_from") or {}
        src = lf.get("pick") or lf.get("competitor") or ""
        out.append(f"- {i.get('name') or i.get('id') or 'an idea'}: {i.get('status') or 'proposed'}" + (f", {i['format']}" if i.get("format") else "")
                   + (f", learns from {src}" if src else "") + (f". First line: {i['hook']}" if i.get("hook") else ""))
    if not ideas:
        out.append(f"- Ideas: {note or NOT_MADE}" if brief is None else "- Ideas: brief.json has 0 ideas")
        missing.append("the ad ideas (brief.json)")
    out += ["", "## Still open", ""]
    items = [str(it.get("question") or "").strip() for it in adv.get("open_items") or [] if isinstance(it, dict)]
    out += [f"- {q}" for q in items if q] + [f"- Not made yet: {m}" for m in missing]
    if not any(items) and not missing:
        out.append("- Nothing open.")
    return "\n".join(out) + "\n", missing


def write_own_plan(ws, adv):
    f = ws.file("plan/plan.md", create_parent=True)
    text, missing = own_plan_md(ws, adv)
    f.write_text(text)
    return f, missing


def own_facts(client):
    """(ws, facts) when the folder is your own business, else (ws, None)."""
    ws = advertiser.locate(client)
    if not ws.facts_file:
        return ws, None
    try:
        adv = advertiser.load(ws)
    except advertiser.AdvertiserError:
        return ws, None
    return ws, (adv if advertiser.is_own(adv) else None)


# ---------- writing the page ----------
def load_config(path):
    if not path.exists():
        raise Refused([f"no config at {path}. Copy templates/plan.config.json there and fill it in"])
    cfg = json.loads(path.read_text())
    bad = []
    if not cfg.get("title"):
        bad.append("plan.config.json: title is missing")
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", str(cfg.get("accent", ""))):
        bad.append("plan.config.json: accent must look like #0f6b5c")
    if bad:
        raise Refused(bad)
    return cfg


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4 for v in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def contrast(a, b):
    hi, lo = sorted((lum(a), lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def readable(color, ground, toward, ratio=4.5):
    """Move color toward white or black until text in it is easy to read on the ground (4.5 to 1 or better)."""
    rgb, end = [int(color[i:i + 2], 16) for i in (1, 3, 5)], 255 if toward == "white" else 0
    for step in range(0, 21):
        c = "#" + "".join(f"{round(v + (end - v) * step / 20):02x}" for v in rgb)
        if contrast(c, ground) >= ratio:
            return c
    return c


def color_css(cfg):
    """Any brand colour works: a pale one is darkened for text, a dark one is lightened for the dark sidebar."""
    a = cfg["accent"]
    dark_text = contrast(a, "#ffffff") < 4.5 <= contrast(a, "#111418")
    button, on = (a, "#111418") if dark_text else (readable(a, "#ffffff", "black"), "#ffffff")
    css = f"--accent:{a};--button:{button};--on-button:{on};--deep:{readable(a, '#f1f3f4', 'black')};--glow:{readable(a, '#262c33', 'white', 7)};"
    if re.fullmatch(r"#[0-9a-fA-F]{6}", str(cfg.get("ink", ""))):
        css += f"--ink:{readable(cfg['ink'], '#ffffff', 'black')};"
    return ":root{" + css + "}"


def logo_uri(client, cfg):
    p = cfg.get("logo")
    if not p:
        return ""
    f = (client / p)
    if not f.is_file() or f.stat().st_size > 200_000:
        raise Refused([f"plan.config.json: logo {p} is missing or over 200 KB"])
    kind = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml"}.get(f.suffix.lower())
    if not kind:
        raise Refused(["plan.config.json: logo must be png, jpg or svg"])
    return f"data:{kind};base64," + base64.b64encode(f.read_bytes()).decode()


def shell(cfg, client, mode, plan=None):
    pub = TEMPLATES / "site" / "public"
    page = (pub / "index.html").read_text()
    css = (pub / "style.css").read_text() + color_css(cfg)
    js = (pub / "weekly.js").read_text() + (pub / "app.js").read_text()
    logo = logo_uri(client, cfg)
    if logo:
        js = f"window.PLAN_LOGO={json.dumps(logo)};\n" + js
    data = ""
    if plan is not None:
        data = '<script type="application/json" id="plan-data">' + json.dumps(plan).replace("</", "<\\/") + "</script>"
    for k, v in (("@@TITLE@@", E(cfg["title"])), ("@@CSS@@", css), ("@@MODE@@", mode), ("@@BANNER@@", OFFLINE_BANNER if mode == "offline" else REVIEW_BANNER if cfg.get("_review") else ""),
                 ("@@PLANDATA@@", data), ("@@JS@@", js)):
        page = page.replace(k, v)
    assert "</script>" not in js
    return page


def fill_media(plan, src):
    """Put a real address where each picture goes."""
    for i in plan["ideas"]:
        i["html"] = re.sub(r"@@MEDIA:([^@]+)@@", lambda m: src(m.group(1)), i["html"])


def write_hosted(client, cfg, plan, media, out):
    out.mkdir(parents=True, exist_ok=True)
    for p in out.iterdir():
        if p.name not in KEEP:
            shutil.rmtree(p) if p.is_dir() and not p.is_symlink() else p.unlink()
    shutil.copytree(TEMPLATES / "site", out, ignore=shutil.ignore_patterns("public"), dirs_exist_ok=True)
    (out / "public").mkdir()
    (out / "public" / "index.html").write_text(shell(cfg, client, "hosted"))
    (out / "private-media").mkdir()
    (out / "private-media" / "README.txt").write_text("Ad pictures. Served only after the password.\n")
    for name, f in media.items():
        shutil.copyfile(f, out / "private-media" / name)
    fill_media(plan, lambda name: f"/api/media?id={name}")
    (out / "api" / "_plan-data.js").write_text("export default " + json.dumps(plan, indent=1) + ";\n")
    return out / "public" / "index.html"


def write_offline(client, cfg, plan, media, out):
    out.mkdir(parents=True, exist_ok=True)
    kinds = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".mp4": "video/mp4"}
    fill_media(plan, lambda name: f"data:{kinds[media[name].suffix.lower()]};base64," + base64.b64encode(media[name].read_bytes()).decode())
    f = out / "index.html"
    f.write_text(shell(cfg, client, "offline", plan))
    return f


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--client", required=True, help="the client folder")
    ap.add_argument("--config", help="default: <client>/plan.config.json")
    ap.add_argument("--out", help="default: <client>/plan/site (hosted) or <client>/plan/offline")
    kind = ap.add_mutually_exclusive_group()
    kind.add_argument("--review", action="store_true", help="a review copy: same page, but every answer is marked as a test")
    kind.add_argument("--offline", action="store_true", help="one file, no password, for demos only")
    a = ap.parse_args(argv)
    client = Path(a.client).expanduser().resolve()
    ws, own = own_facts(client)
    if own is not None:
        f, missing = write_own_plan(ws, own)
        print(f"Own-business plan file written: {f} ({len(missing)} input(s) not made yet). The approval website is a client step, so no site was built.")
        return 0
    try:
        cfg = load_config(Path(a.config) if a.config else client / "plan.config.json")
        plan, media, private = build_plan(client, cfg)
        cfg["_review"] = plan["review"] = a.review
        if a.offline:
            f = write_offline(client, cfg, plan, media, Path(a.out) if a.out else client / "plan" / "offline")
            print(f"OFFLINE DEMO written: {f}  (no password. Do not send to a client)")
        else:
            f = write_hosted(client, cfg, plan, media, Path(a.out) if a.out else client / "plan" / "site")
            print(f"{'REVIEW COPY' if a.review else 'HOSTED build'} written: {f.parent.parent}  ({len(plan['sections'])} sections, {len(plan['ideas'])} ideas, {len(plan['questions'])} questions, {len(media)} ad files)")
        if private:
            print(f"Left off the page: {private} open items whose owner is \"you\". They are your own to do list.")
    except Refused as r:
        print("PLAN NOT BUILT. Fix these:", file=sys.stderr)
        for p in r.problems:
            print(f" - {p}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
