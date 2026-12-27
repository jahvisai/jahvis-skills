#!/usr/bin/env python3
"""Turn one report's numbers into a page people can read: HTML, PDF and CSV. Never sends anything.

  python3 render.py --client . --format pdf          # newest report, as a PDF (needs Chrome, Edge or Chromium)
  python3 render.py --client . --format html --week 2026-12-07

public_view() is the one shape a reader outside your team (a client, a partner) may see: no account IDs, no ad IDs, no file names. The HTML page, the plan page
and the portal all use it. The PDF is the HTML page printed by the browser already on this computer.
Exit codes: 0 written, 1 the PDF could not be made, 2 no report found.
"""
from __future__ import annotations

import argparse
import base64
import csv
import io
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import date
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import folders  # noqa: E402

NO = "not returned"  # a number Meta did not send. Never shown as 0
ACCENT = "#1f4b3f"  # used when delivery.json has no look.accent
SCHEMA = "ads-report/1"
# What the status color means. Words always sit beside the color.
STATUS = {"good": ("On target", "#1d7a4f", "#e4f3ea"), "watch": ("Above target", "#8a5808", "#fbf0da"),
          "over": ("Over the limit", "#b3372b", "#fbe6e3"), "early": ("Too early to judge", "#49566a", "#e9edf2"),
          "nodata": ("Check needed", "#49566a", "#e9edf2")}
LABELS = {"purchase": "sale", "complete_registration": "sign-up", "schedule": "booking",
          "onsite_conversion.messaging_conversation_started_7d": "conversation", "subscribe": "subscriber",
          "landing_page_view": "page view"}


def label(action_type):
    if not action_type:
        return "result"
    return LABELS.get(action_type) or str(action_type).split(".")[-1].replace("_", " ")


def unit(n, word):
    return word if n == 1 else word + "s"


def money(v, cur, short=False):
    if v is None:
        return NO
    text = "{:,.0f}".format(v) if short and (v >= 1000 or float(v).is_integer()) else "{:,.2f}".format(v)
    return "$" + text if cur == "USD" else ("%s %s" % (text, cur or "")).strip()


def whole(v):
    return NO if v is None else "{:,.0f}".format(v)


def pct(v):
    """Two decimals under 10, one above. 1.15 must not read as 1.1."""
    return NO if v is None else (("%.2f" if v < 10 else "%.1f") % v).rstrip("0").rstrip(".") + "%"


def span_of(week):
    s, e = date.fromisoformat(week["start"]), date.fromisoformat(week["end"])
    return "%s %d to %s %d" % (s.strftime("%b"), s.day, e.strftime("%b"), e.day)  # Windows does not know %-d


def write_atomic(path: Path, data):
    """Write beside the file, then swap it in, so a reader never sees half a file."""
    raw = data if isinstance(data, bytes) else data.encode("utf-8")
    tmp = tempfile.NamedTemporaryFile("wb", dir=path.parent, delete=False, suffix=".tmp")
    tmp.write(raw)
    tmp.close()
    os.chmod(tmp.name, 0o644)
    Path(tmp.name).replace(path)


# ---------- the words

def status_of(n):
    me = n["meta"]
    if me["no_delivery"] or me["results"] is None or me["tracking_warning"]:
        return "nodata"
    return {"within target": "good", "above target": "watch", "over the maximum": "over"}.get(me["verdict"], "early")


def headline(n):
    me, ru, cur = n["meta"], n["rules"], n["account"]["currency"]
    g = label(n["goal"]["action_type"])
    if me["no_delivery"]:
        return "No ads ran last week."
    if me["results"] is None or me["tracking_warning"]:
        return "We could not count results last week. The tracking needs a check first."
    if me["results"] == 0:
        return "The ads spent %s last week and brought no %s yet." % (money(me["spend"], cur, True), unit(0, g))
    start = "%g %s last week" % (me["results"], unit(me["results"], g))
    if me["cost_per_result"] is None:
        return start + "."
    start += (" at %s each" if me["results"] != 1 else " at %s") % money(me["cost_per_result"], cur, True)
    st, tgt, mx = status_of(n), ru["target_cost_per_result"], ru["max_cost_per_result"]
    if st == "good":
        return "%s. %s our %s target." % (start, "Right on" if me["cost_per_result"] == tgt else "Under", money(tgt, cur, True))
    if st == "watch":
        inside = ", still inside our %s limit" % money(mx, cur, True) if mx else ""
        return "%s. Above our %s target%s." % (start, money(tgt, cur, True), inside)
    if st == "over":
        return "%s. That is over our %s limit." % (start, money(mx, cur, True))
    return start + (". Too early to call it good or bad." if me["verdict"].startswith("no verdict") else ".")


def versus(now, before):
    if now is None or not before:
        return "no week before to compare"
    ch = (now - before) / before * 100
    return "same as the week before" if abs(ch) < 1 else "%s %d%% from the week before" % ("up" if ch > 0 else "down", round(abs(ch)))


def meanings(n):
    """Each number with one plain sentence. Rows we could not measure are left out, never shown as 0."""
    me, pr, cur, g = n["meta"], n["prior"], n["account"]["currency"], label(n["goal"]["action_type"])
    out = []

    def row(name, key, show, text):
        if me.get(key) is not None:
            out.append({"key": key, "label": name, "value": show(me[key]), "meaning": text, "compare": versus(me[key], pr.get(key))})
    row("Price to be seen", "cpm", lambda v: money(v, cur), "What 1,000 views of the ads cost.")
    row("Clicked the link", "link_ctr_pct", pct, "The share of views where someone clicked through.")
    row("Page opened", "lpv_rate_pct", pct, "The share of clicks where the page really opened.")
    seen_from = "page visits" if me.get("conversion_counted_from") == "landing page views" else "clicks"
    row("Became a " + g, "conversion_rate_pct", pct, "The share of %s that became a %s." % (seen_from, g))
    if me.get("frequency") is not None:
        out.append({"key": "frequency", "label": "Times each person saw an ad", "value": "%.1f" % me["frequency"],
                    "meaning": "3 or more in a week, with a rising cost, can mean people are tired of the ads.", "compare": ""})
    row("Sales per ad dollar (ROAS)", "roas", lambda v: "%.2f" % v, "Sales Meta counted, divided by ad spend.")
    return out


def public_view(n):
    """The report safe for any reader. This is also reports/latest.json, the file a plan page or portal shows."""
    me, pr, ru, rec = n["meta"], n["prior"], n["rules"], n["client_records"]
    cur, g = n["account"]["currency"], label(n["goal"]["action_type"])
    st, weeks = status_of(n), n.get("weeks_added_up") or 1
    over = " in the last %d weeks" % weeks if weeks > 1 else ""

    def ad(a, kind):
        if not a:
            return None
        if a["results"]:
            why = "%g %s from %s%s." % (a["results"], unit(a["results"], g), money(a["spend"], cur, True), over)
        else:
            why = "Spent %s%s and brought no %s." % (money(a["spend"], cur, True), over, unit(0, g))
        return {"name": a["ad"], "kind": kind, "spend": a["spend"], "results": a["results"],
                "cost_per_result": a["cost_per_result"], "why": why}
    more = ("impressions", "reach", "frequency", "link_clicks", "landing_page_views", "cpm", "link_ctr_pct",
            "cost_per_link_click", "lpv_rate_pct", "conversion_rate_pct", "roas")
    return {
        "schema": SCHEMA, "generated": n["generated"], "client_name": n.get("client_name") or n["account"].get("name"),
        "week": {"start": n["week"]["start"], "end": n["week"]["end"], "label": span_of(n["week"])},
        "currency": cur, "result_word": {"one": g, "many": unit(2, g)},
        "status": st, "status_label": STATUS[st][0], "headline": headline(n),
        "numbers": {"spend": me["spend"], "spend_before": pr["spend"], "results": me["results"], "results_before": pr["results"],
                    "cost_per_result": me["cost_per_result"], "cost_per_result_before": pr["cost_per_result"],
                    "target_cost": ru["target_cost_per_result"], "max_cost": ru["max_cost_per_result"],
                    **{k: me.get(k) for k in more},
                    "your_count": rec["count"], "gap": n["gap"], "qualified": rec.get("qualified"), "customers": rec.get("customers"),
                    "cost_per_qualified_lead": rec.get("cost_per_qualified_lead"), "cost_per_customer": rec.get("cost_per_customer")},
        "meanings": meanings(n), "best_ad": ad(n["best_ad"], "best"), "worst_ad": ad(n["worst_ad"], "worst"),
        "next_steps": n["next_steps"], "changed_this_week": n["changes_this_week"][:3], "history": n.get("history") or [],
        "ads": [{"name": a["ad"], "spend": a["spend"], "results": a["results"], "cost_per_result": a["cost_per_result"],
                 "link_ctr_pct": a.get("link_ctr_pct")} for a in n["ads"]]}


# ---------- CSV

CSV_COLUMNS = ["ad", "ad_set", "campaign", "spend", "results", "cost_per_result", "impressions", "reach", "frequency", "cpm",
               "link_clicks", "link_ctr_pct", "cost_per_link_click", "landing_page_views", "lpv_rate_pct", "conversion_rate_pct",
               "hook_rate_pct", "hold_rate_pct", "purchase_value", "roas"]


def to_csv(n):
    """One row per ad. An empty cell means no data. Names that start like a formula are made safe for a spreadsheet."""
    def cell(v):
        if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
            return "'" + v
        return "" if v is None else v
    out = io.StringIO()
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["week_start", "week_end"] + CSV_COLUMNS)
    for a in n["ads"]:
        w.writerow([n["week"]["start"], n["week"]["end"]] + [cell(a.get(c)) for c in CSV_COLUMNS])
    return out.getvalue()


# ---------- HTML

CSS = """
:root{--accent:__ACCENT__;--on:__ON__;--ink:#1c2226;--soft:#56616b;--line:#e3e1db;--ground:#f1efe9;--panel:#f7f6f2}
*{box-sizing:border-box;margin:0}
body{background:var(--ground);color:var(--ink);font:16px/1.5 "Avenir Next","Segoe UI",Roboto,Helvetica,Arial,sans-serif;
 padding:36px 20px;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.sheet{max-width:920px;margin:0 auto;background:#fff;border-radius:14px;overflow:hidden;border:1px solid var(--line)}
header{background:var(--accent);color:var(--on);padding:20px 44px;display:flex;justify-content:space-between;align-items:center;gap:20px}
.who{display:flex;align-items:center;gap:14px;font-weight:600;font-size:18px}
.who img{height:38px;max-width:160px;object-fit:contain;background:#fff;border-radius:6px;padding:4px}
.when{font-size:15px;text-align:right}
.when i{display:none;font-style:normal}
main{padding:34px 44px 30px}
.pill{display:inline-block;font-size:14px;font-weight:600;padding:4px 12px;border-radius:99px;margin-bottom:14px}
h1{font-size:36px;line-height:1.2;font-weight:600;letter-spacing:-.02em;text-wrap:balance;margin-bottom:28px}
h2{font-size:17px;font-weight:600;margin-bottom:12px}
.big{display:grid;grid-template-columns:repeat(3,1fr);border-top:1px solid var(--line);border-bottom:1px solid var(--line)}
.big div{padding:18px 20px}
.big div+div{border-left:1px solid var(--line)}
.big div:first-child{padding-left:0}
.big span{display:block;color:var(--soft);font-size:15px}
.big b{display:block;font-size:34px;line-height:1.2;font-weight:600;font-variant-numeric:tabular-nums}
.big small{color:var(--soft);font-size:14px}
section{margin-top:28px}
.gauge{position:relative;padding:28px 0}
.track{display:flex;height:16px;border-radius:8px;overflow:hidden}
.track i{display:block;height:100%}
.mark{position:absolute;top:22px;width:4px;height:28px;border-radius:2px;background:var(--ink);transform:translateX(-2px)}
.tag{position:absolute;font-size:14px;white-space:nowrap}
.now{top:-4px;font-weight:600}
.lim{top:50px;color:var(--soft)}
.path{display:grid;grid-template-columns:repeat(var(--n),1fr);gap:26px}
.path div{position:relative;background:var(--panel);border-radius:10px;padding:14px 16px}
.path b{display:block;font-size:22px;font-weight:600;font-variant-numeric:tabular-nums;line-height:1.25}
.path span{font-size:14px;color:var(--soft)}
.path em{display:block;font-style:normal;font-size:14px;margin-top:2px}
.path div+div:before{content:"";position:absolute;left:-18px;top:50%;width:9px;height:9px;border-top:2px solid #a7a399;
 border-right:2px solid #a7a399;transform:translateY(-50%) rotate(45deg)}
.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}
.ad{border:1px solid var(--line);border-radius:10px;padding:16px 18px}
.ad span{font-size:14px;font-weight:600}
.ad b{display:block;font-size:18px;font-weight:600;line-height:1.3;margin:2px 0 4px;overflow-wrap:anywhere}
.ad p{font-size:15px;color:var(--soft)}
.next{background:var(--ground);border-radius:10px;padding:20px 24px}
.next ol{padding-left:20px}
.next li{margin:4px 0}
.bars{display:flex;align-items:flex-end;gap:12px;height:124px}
.bars div{flex:1;max-width:96px;display:flex;flex-direction:column;justify-content:flex-end;height:100%;text-align:center;
 font-size:14px;font-variant-numeric:tabular-nums}
.bars i{display:block;background:#cfccc3;border-radius:4px 4px 0 0;margin:3px 0}
.bars div:last-child i{background:var(--accent)}
.bars small{color:var(--soft);font-size:13px;white-space:nowrap}
dl{display:grid;grid-template-columns:1fr 1fr;gap:16px 40px}
dt{font-size:15px;font-weight:600;display:flex;justify-content:space-between;gap:12px}
dt b{font-weight:600;font-variant-numeric:tabular-nums}
dd{margin:0;font-size:14px;color:var(--soft)}
table{width:100%;border-collapse:collapse;font-size:15px}
th{text-align:left;font-weight:600;font-size:14px;color:var(--soft)}
td,th{padding:8px 10px 8px 0;border-bottom:1px solid var(--line);vertical-align:top}
td+td,th+th{text-align:right;font-variant-numeric:tabular-nums}
footer{border-top:1px solid var(--line);margin-top:28px;padding-top:14px;font-size:14px;color:var(--soft)}
footer p+p{margin-top:4px}
@media(max-width:640px){
body{padding:0;background:#fff}
.sheet{border:0;border-radius:0}
header{padding:16px 20px;flex-direction:column;align-items:flex-start;gap:4px}
.when{text-align:left}.when br{display:none}.when i{display:inline}
main{padding:24px 20px}
h1{font-size:28px;margin-bottom:22px}
.big{grid-template-columns:1fr}
.big div,.big div:first-child{padding:12px 0}
.big div+div{border-left:0;border-top:1px solid var(--line)}
.path{grid-template-columns:1fr;gap:24px}
.path div+div:before{left:50%;top:-18px;transform:translateX(-50%) rotate(135deg)}
.two,dl{grid-template-columns:1fr}
.next{padding:18px}
}
@page{size:Letter;margin:0}
@media print{
body{padding:0;background:#fff;font-size:13px}
.sheet{border:0;border-radius:0;max-width:none}
header{padding:12px 44px}
.when br{display:none}.when i{display:inline}
main{padding:16px 44px 8px}
.pill{margin-bottom:8px}
h1{font-size:23px;margin-bottom:12px}
h2{font-size:14.5px;margin-bottom:7px}
.big div{padding:10px 18px}.big b{font-size:25px}
section{margin-top:14px}
.gauge{padding:24px 0 22px}.mark{top:18px}.lim{top:43px}
.path div{padding:9px 13px}.path b{font-size:18px}
.ad{padding:10px 14px}.ad b{font-size:15.5px}
.next{padding:12px 18px}.next li{margin:2px 0}
.big span,.ad p,dt,table{font-size:13px}
.big small,.path span,.path em,.ad span,dd,footer,.tag,.pill,th,.bars div,.bars small{font-size:12px}
.bars{height:76px}
footer{margin-top:12px;padding-top:7px}
section,.ad,tr{break-inside:avoid}
.more{break-before:page;padding-top:20px}
}
"""


def readable_on(hex_color):
    """Dark or white text, whichever reads better on this color."""
    rgb = [int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    lum = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#ffffff" if 1.05 / (lum + 0.05) >= (lum + 0.05) / 0.05 else "#14181b"


def logo_tag(look, client):
    """The logo, built into the page so the file works alone. Only an image inside the ads folder is read."""
    if not look.get("logo") or client is None:
        return ""
    root = Path(client).resolve()
    p = (root / look["logo"]).resolve()
    kind = {".png": "png", ".jpg": "jpeg", ".jpeg": "jpeg", ".svg": "svg+xml", ".webp": "webp"}.get(p.suffix.lower())
    if root not in p.parents or not kind or not p.is_file() or p.stat().st_size > 400_000:
        return ""
    return '<img alt="" src="data:image/%s;base64,%s">' % (kind, base64.b64encode(p.read_bytes()).decode())


def gauge(v):
    x, cur = v["numbers"], v["currency"]
    cost, tgt, mx = x["cost_per_result"], x["target_cost"], x["max_cost"]
    if cost is None or not tgt or not mx or mx <= tgt:
        return ""
    top = max(mx * 1.25, cost * 1.1)

    def at(amount):
        return min(100.0, amount / top * 100)
    # the label hugs the marker, but never runs off either side
    side = "left:%.1f%%" % at(cost) if at(cost) < 60 else "right:%.1f%%" % (100 - at(cost))
    return ('<section><h2>Cost per %s against our target</h2><div class="gauge">'
            '<span class="tag now" style="%s">Last week %s</span>'
            '<div class="track"><i style="width:%.1f%%;background:#bfe0cd"></i><i style="width:%.1f%%;background:#f3dba9"></i>'
            '<i style="flex:1;background:#efbdb6"></i></div><span class="mark" style="left:%.1f%%"></span>'
            '<span class="tag lim" style="right:%.1f%%">Target %s</span><span class="tag lim" style="right:%.1f%%">Limit %s</span>'
            '</div></section>') % (escape(v["result_word"]["one"]), side, money(cost, cur, True), at(tgt), at(mx) - at(tgt), at(cost),
                                   100 - at(tgt), money(tgt, cur, True), 100 - at(mx), money(mx, cur, True))


def path_html(v):
    x, many = v["numbers"], v["result_word"]["many"]
    if x["impressions"] is None:
        return ""
    steps = [("Ad views", x["impressions"], None, "")]
    if x["link_clicks"] is not None:
        steps.append(("Clicked the link", x["link_clicks"], x["link_ctr_pct"], "of views"))
    if x["landing_page_views"] is not None:
        steps.append(("Saw the page open", x["landing_page_views"], x["lpv_rate_pct"], "of clicks"))
    if x["results"] is not None and many not in ("link clicks", "page views"):
        steps.append((many[:1].upper() + many[1:], x["results"], x["conversion_rate_pct"],
                      "of page visits" if x["landing_page_views"] else "of clicks"))
    if len(steps) < 2:
        return ""
    cells = "".join("<div><span>%s</span><b>%s</b>%s</div>" % (
        escape(a), whole(b), "<em>%s %s</em>" % (pct(c), of) if c is not None else "") for a, b, c, of in steps)
    return '<section><h2>How people got there</h2><div class="path" style="--n:%d">%s</div></section>' % (len(steps), cells)


def ads_html(v):
    cur, g, cards = v["currency"], v["result_word"]["one"], ""
    for key, title, color in (("best_ad", "Best ad", STATUS["good"][1]), ("worst_ad", "Weakest ad", STATUS["over"][1])):
        a = v[key]
        if a:
            cost = "%s per %s. " % (money(a["cost_per_result"], cur), g) if a["cost_per_result"] else ""
            cards += '<div class="ad"><span style="color:%s">%s</span><b>%s</b><p>%s%s</p></div>' % (
                color, title, escape(a["name"] or NO), escape(cost), escape(a["why"]))
    if not cards:
        return "<section><h2>Best and weakest ad</h2><p>No single ad has enough %s to rank yet.</p></section>" % escape(v["result_word"]["many"])
    return '<section><h2>Best and weakest ad</h2><div class="two">%s</div></section>' % cards


def bars_html(v):
    rows, cur = [h for h in v["history"] if h["cost_per_result"]], v["currency"]
    if len(rows) < 3:
        return ""
    top, out = max(h["cost_per_result"] for h in rows), ""
    for h in rows:
        d = date.fromisoformat(h["week_start"])
        out += '<div>%s<i style="height:%d%%"></i><small>%s %d</small></div>' % (
            money(round(h["cost_per_result"]), cur, True) if h["cost_per_result"] >= 20 else money(h["cost_per_result"], cur),
            round(h["cost_per_result"] / top * 62), d.strftime("%b"), d.day)
    return '<section><h2>Cost per %s, week by week</h2><div class="bars">%s</div></section>' % (escape(v["result_word"]["one"]), out)


def counts_line(v):
    x, g = v["numbers"], v["result_word"]["many"]
    start = "Meta counted %s %s. " % (whole(x["results"]), g)
    if x["your_count"] is None:
        return start + "We have no list from you for this week, so we could not compare."
    if x["gap"] is None:
        return start + "Your records show %d." % x["your_count"]
    return start + "Your records show %d. %s" % (
        x["your_count"], "They match." if not x["gap"] else "The gap is %g. We check it with you before we explain it." % abs(x["gap"]))


def quality_line(v):
    """Leads that were real buyers, and leads that became customers, from the advertiser's own list."""
    x, cur, bits = v["numbers"], v["currency"], []
    for key, one, many, cost in (("qualified", "was a real buyer", "were real buyers", "cost_per_qualified_lead"),
                                 ("customers", "became a customer", "became customers", "cost_per_customer")):
        if x[key] is not None:
            bits.append("%d %s%s" % (x[key], one if x[key] == 1 else many, " (%s each)" % money(x[cost], cur) if x[cost] else ""))
    return "By your records, %s so far." % " and ".join(bits) if bits else ""


def full_html(v):
    """The second page: what each number means, and every ad."""
    cur, many = v["currency"], v["result_word"]["many"]
    notes = "".join("<div><dt>%s<b>%s</b></dt><dd>%s%s</dd></div>" % (
        escape(r["label"]), escape(r["value"]), escape(r["meaning"]),
        escape(" " + r["compare"][:1].upper() + r["compare"][1:] + "." if r["compare"] else "")) for r in v["meanings"])
    rows = "".join("<tr><td>%s</td><td>%s</td><td>%s</td><td>%s</td></tr>" % (
        escape(a["name"] or NO), money(a["spend"], cur), whole(a["results"]),
        money(a["cost_per_result"], cur) if a["cost_per_result"] else "none yet") for a in v["ads"][:20])
    return ('<div class="more"><section><h2>What the numbers mean</h2><dl>%s</dl></section><section><h2>Every ad</h2><table>'
            '<tr><th>Ad</th><th>Spent</th><th>%s</th><th>Cost each</th></tr>%s</table></section></div>') % (
        notes, escape(many[:1].upper() + many[1:]), rows)


def to_html(v, look=None, client=None):
    look = look or {}
    accent = look.get("accent") if re.fullmatch(r"#[0-9a-fA-F]{6}", str(look.get("accent") or "")) else ACCENT
    x, cur, many = v["numbers"], v["currency"], v["result_word"]["many"]
    word, color, tint = STATUS[v["status"]]
    big = [("Spent", money(x["spend"], cur, True), versus(x["spend"], x["spend_before"])),
           (many[:1].upper() + many[1:], whole(x["results"]), "%s the week before" % whole(x["results_before"])),
           ("Cost per " + v["result_word"]["one"], money(x["cost_per_result"], cur, True) if x["cost_per_result"] else "none yet",
            "target %s" % money(x["target_cost"], cur, True) if x["target_cost"] else "no target set")]
    changed = "Changed last week: %s." % "; ".join(c.rstrip(".") for c in v["changed_this_week"][:2]) if v["changed_this_week"] else ""
    foot = "".join("<p>%s</p>" % escape(t) for t in (counts_line(v), quality_line(v), changed) if t)
    css = CSS.replace("__ACCENT__", accent).replace("__ON__", readable_on(accent))
    parts = ['<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
             '<meta name="robots" content="noindex"><title>Ads report, %s</title><style>%s</style></head>' % (escape(v["week"]["label"]), css),
             '<body><div class="sheet"><header><div class="who">%s<span>%s</span></div><div class="when">Weekly ads report<i>, </i><br> %s</div></header><main>' % (
                 logo_tag(look, client), escape(v["client_name"] or "Ads"), escape(v["week"]["label"])),
             '<span class="pill" style="color:%s;background:%s">%s</span><h1>%s</h1>' % (color, tint, word, escape(v["headline"])),
             '<div class="big">%s</div>' % "".join("<div><span>%s</span><b>%s</b><small>%s</small></div>" % (escape(a), escape(b), escape(c)) for a, b, c in big),
             gauge(v), path_html(v), ads_html(v),
             '<section class="next"><h2>What we change next week</h2><ol>%s</ol></section>' % "".join("<li>%s</li>" % escape(s) for s in v["next_steps"]),
             bars_html(v), full_html(v) if look.get("detail") == "full" else "",
             "<footer>%s</footer></main></div></body></html>\n" % foot]
    return "".join(parts)


# ---------- PDF

def find_browser(system=None, env=None, which=shutil.which, exists=os.path.exists):
    """Chrome, Edge or Chromium already on this computer. Set REPORT_BROWSER to name another one."""
    env, system = os.environ if env is None else env, system or sys.platform
    if env.get("REPORT_BROWSER"):
        return env["REPORT_BROWSER"] if exists(env["REPORT_BROWSER"]) else None
    spots = []
    if system == "darwin":
        spots = ["/Applications/%s.app/Contents/MacOS/%s" % (a, a) for a in ("Google Chrome", "Microsoft Edge", "Chromium", "Brave Browser")]
    elif system.startswith("win"):
        roots = [env.get(k) for k in ("PROGRAMFILES", "PROGRAMFILES(X86)", "LOCALAPPDATA") if env.get(k)]
        spots = [r + s for s in (r"\Google\Chrome\Application\chrome.exe", r"\Microsoft\Edge\Application\msedge.exe") for r in roots]
    for s in spots:
        if exists(s):
            return s
    for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "microsoft-edge", "chrome", "msedge"):
        if which(name):
            return which(name)
    return None


def to_pdf(html: Path, pdf: Path, browser=None, wait=60):
    """Print the page to PDF. Returns None when it worked, else the reason in plain words."""
    browser = browser or find_browser()
    if not browser:
        return "No Chrome, Edge or Chromium was found on this computer"
    tmp = Path(tempfile.mkdtemp(prefix="ads-report-"))
    out = tmp / "report.pdf"
    try:
        # its own empty profile: your open browser and your logins are never touched
        p = subprocess.Popen([browser, "--headless=new", "--disable-gpu", "--no-first-run", "--user-data-dir=" + str(tmp / "profile"),
                              "--no-pdf-header-footer", "--print-to-pdf=" + str(out), html.resolve().as_uri()],
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        end, done = time.time() + wait, False
        while time.time() < end and not done:
            # Chrome can stay open after the file is written, so watch the file and not only the program
            ended = p.poll() is not None
            done = out.exists() and out.read_bytes().rstrip().endswith(b"%%EOF")
            if ended:
                break
            time.sleep(0.1)
        if p.poll() is None:
            p.terminate()
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()
        if not done:
            return "The browser did not finish the PDF"
        write_atomic(pdf, out.read_bytes())
        return None
    except OSError as e:
        return "The browser could not start (%s)" % e.__class__.__name__
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def newest(client: Path, week=None):
    found = sorted(folders.reports(client).glob("%s/numbers.json" % (week or "????-??-??")))
    return found[-1].parent if found else None


def make_file(folder: Path, fmt: str):
    """(path of the file in this format, a note or None). No browser means the HTML page instead of a PDF, and it says so."""
    if fmt != "pdf":
        return folder / {"md": "report.md", "html": "report.html", "csv": "report.csv"}[fmt], None
    why = to_pdf(folder / "report.html", folder / "report.pdf")
    if why:
        return folder / "report.html", "%s, so the HTML page is used instead of a PDF." % why
    return folder / "report.pdf", None


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--week", help="Monday of the report, YYYY-MM-DD (default: the newest)")
    p.add_argument("--format", choices=["pdf", "html", "csv", "md"], default="pdf")
    a = p.parse_args(argv)
    folder = newest(folders.ads(a.client), a.week)
    if not folder or not (folder / "report.html").exists():
        print("No report found. Run report.py first.", file=sys.stderr)
        return 2
    path, note = make_file(folder, a.format)
    if note:
        print(note, file=sys.stderr)
    print("File: %s" % path)
    return 1 if note else 0


if __name__ == "__main__":
    sys.exit(main())
