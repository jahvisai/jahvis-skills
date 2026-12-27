#!/usr/bin/env python3
"""Weekly ad decisions from files you already have. Offline: it never calls Meta and changes nothing.

  python3 optimize.py --folder .                 # write decisions/YYYY-MM-DD.md (--client . works the same)
  python3 optimize.py --folder . --check         # fail if the newest decisions file still has [[WRITE: ...]] gaps

Works for your own business or a client. Reads: reports/*/numbers.json (made by the weekly report skill), kpis.json,
change-log.md, advertiser.json (or an old client.json, optional), rules.md (optional, "Price in ideas: no").
In a staged folder the reports are in 4-reports/ and kpis.json is in 1-research/: the shared advertiser.py finds them.
When the goal is sales and the reports hold purchase value, return on ad spend (ROAS) is shown beside cost per result.
Writes: decisions/YYYY-MM-DD.md. Each ad becomes keep, fix, stop or too early, with the number behind the call, what
broke (price to be seen, link clicks, page opening, form, follow-up) and the LEVEL to change: the ad, the ad set, a new
campaign, the page or form, the follow-up, or nothing.
Budget moves and pauses are written as jah-meta commands for a person to approve. Nothing is run.
Exit codes: 0 written (or check passed), 1 no usable report or a gap remains, 2 missing or bad kpis.json.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ad_rules  # noqa: E402
import advertiser  # noqa: E402

NO = "not returned"  # a number Meta did not send is never shown as 0
GAP = "[[WRITE:"
BROKE_PCT = 25             # our rule: a step "broke" when it made results this much dearer than before
MIN_IMPRESSIONS = 1000     # a price per 1,000 views needs at least this many views on both sides
MIN_EXPECTED = 30          # a click or page rate is compared only when at least this many were expected
MIN_EXPECTED_RESULTS = 10  # a page or form rate is compared only when at least this many results were expected
MIN_PAGE_VIEWS = 100       # this many page views with 0 results points at the page, not at one ad
BATCH_DAYS = 7             # our rule: one batch of new ads a week
META_RESULTS = 50          # Meta: about 50 results in the week after the last significant edit
EDIT_WAIT_DAYS = ad_rules.EDIT_WAIT_DAYS  # our rule, from Meta's "about 50 results in the week after the last significant edit"
MAX_REPORT_AGE_DAYS = 14
EDIT_WORDS = ("budget", "audience", "targeting", "creative", "pause", "paused", "optimization", "event", "bid", "schedule", "new ad", "added")
LAUNCH_WORDS = ("launch", "went live", "turned on", "unpaused", "activated", "published", "live")
BATCH_WORDS = ("new ad", "added ad", "added 2", "added two", "launched")
LEVELS = {"ad": "change the ad", "ad set": "change the ad set", "campaign": "start a new campaign",
          "page": "fix the page or form", "follow-up": "fix the follow-up", "none": "leave it"}
LEARNING = {"LEARNING": "learning", "FAIL": "learning limited", "SUCCESS": "out of learning"}
STEPS = [("cpm", "price to be seen (CPM)"), ("ctr", "link clicks (link CTR)"), ("lpv", "page opening (landing page view rate)"),
         ("conv", "page or form (conversion rate)")]
LEVEL_OF_STEP = {"cpm": "ad set", "ctr": "ad", "lpv": "page", "conv": "page"}
VARIABLES = [("hook", "the first line the person reads"), ("visual", "the picture, or the first 3 seconds of video"),
             ("offer line", "the line that says what they get")]


def load_json(p: Path):
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def all_reports(client: Path):
    """Every saved weekly report, newest first."""
    out = []
    for f in sorted(advertiser.locate(client).dir("reports").glob("*/numbers.json")):
        d = load_json(f)
        if d and d.get("week") and "ads" in d:
            out.append(d)
    return sorted(out, key=lambda d: d["week"]["start"], reverse=True)


def load_reports(client: Path, keep: int):
    out = all_reports(client)
    # a gap in the reports must not pull in old weeks: only weeks inside the window count
    first = (date.fromisoformat(out[0]["week"]["end"]) - timedelta(days=7 * keep - 1)).isoformat() if out else ""
    return [d for d in out if d["week"]["start"] >= first]


def load_kpis(client: Path):
    k = load_json(advertiser.locate(client).file("kpis.json"))
    if not k:
        return None, "kpis.json is missing or not valid JSON."
    if not k.get("goal_event"):
        return None, "kpis.json has no goal_event."
    if k.get("max_cost_per_result") is None or k.get("target_cost_per_result") is None:
        return None, "kpis.json needs target_cost_per_result and max_cost_per_result: every call compares against them."
    rules, sources, why = ad_rules.load_rules(k)
    if why:
        return None, why
    cfg = {**rules, "rules": rules, "goal": k["goal_event"], "target": float(k["target_cost_per_result"]), "max": float(k["max_cost_per_result"]),
           "max_customer": k.get("max_cost_per_customer"), "max_qualified": k.get("max_cost_per_qualified_lead"), "sources": sources,
           "break_even_roas": k.get("break_even_roas")}
    for key in ("scale_step_pct", "scale_every_days"):  # no default: a wrong guess here spends money
        cfg[key] = (k.get("rules") or {}).get(key)
    return cfg, None


def parse_changes(path: Path):
    """[(date, text)] for each dated line, and how many lines were not understood."""
    rows, odd = [], 0
    if not path.exists():
        return rows, odd
    for line in path.read_text().splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        mt = re.match(r"^\W*(\d{4}-\d{2}-\d{2})\W+(.*)$", line.strip())
        if not mt:
            odd += 1
            continue
        try:
            rows.append((date.fromisoformat(mt.group(1)), mt.group(2).lower()))
        except ValueError:
            odd += 1
    return rows, odd


def mentions(text, *names):
    return any(n and str(n).lower() in text for n in names)


def last_change(changes, words, *names):
    hits = [d for d, t in changes if mentions(t, *names) and any(w in t for w in words)]
    return max(hits) if hits else None


def money(v, cur="USD"):
    return NO if v is None else ("$%s" % "{:,.2f}".format(v) if cur == "USD" else "{:,.2f} {}".format(v, cur))


COUNTS = ("spend", "impressions", "link_clicks", "landing_page_views", "results", "purchase_value")


def add_up(rows):
    """Sum of each count. A count nobody reported stays None, never 0."""
    out = {}
    for k in COUNTS:
        seen = [r.get(k) for r in rows if r.get(k) is not None]
        out[k] = sum(seen) if seen else None
    return out


def merge(reports, field, id_key, name_keys):
    """Add up each ad (or ad set) over the reports given, newest first, and keep the newest week and the weeks before apart."""
    found = {}
    for i, rep in enumerate(reports):
        for a in rep.get(field, []):
            g = found.setdefault(a[id_key], {**{k: a.get(k) for k in name_keys}, "newest": a, "rows": []})
            g["rows"].append((i, a))
    for g in found.values():
        total = add_up([a for _, a in g["rows"]])
        g.update(spend=total["spend"] or 0.0, results=total["results"], weeks=len(g["rows"]), total=total,
                 now=add_up([a for i, a in g["rows"] if i == 0]), before=add_up([a for i, a in g["rows"] if i > 0]))
        g["cpr"] = round(g["spend"] / g["results"], 2) if g["results"] else None
    return found


def rates(c):
    """The 4 steps between money and a result. cost per result = CPM / (1000 x link CTR x page rate x conversion)."""
    div = lambda a, b: a / b if a is not None and b else None
    seen = c["landing_page_views"]
    return {"cpm": div((c["spend"] or 0) * 1000, c["impressions"]), "ctr": div(c["link_clicks"], c["impressions"]),
            "lpv": div(seen, c["link_clicks"]), "conv": div(c["results"], seen if seen else c["link_clicks"]),
            "conv_from": "pages" if seen else "clicks"}


def diagnose(now, before):
    """Compare two periods step by step, in order. The cause is the step that made results dearest; a tie goes to the
    earlier step. A step with too little data is named as such and never blamed."""
    a, b = rates(now), rates(before)
    base = now["landing_page_views"] if a["conv_from"] == "pages" else now["link_clicks"]
    enough = {"cpm": (now["impressions"] or 0) >= MIN_IMPRESSIONS and (before["impressions"] or 0) >= MIN_IMPRESSIONS,
              "ctr": (now["impressions"] or 0) * (b["ctr"] or 0) >= MIN_EXPECTED,
              "lpv": (now["link_clicks"] or 0) * (b["lpv"] or 0) >= MIN_EXPECTED,
              "conv": a["conv_from"] == b["conv_from"] and (base or 0) * (b["conv"] or 0) >= MIN_EXPECTED_RESULTS}
    steps = []
    for key, name in STEPS:
        x, y = a[key], b[key]
        ok = enough[key] and x is not None and bool(y)
        times = None
        if ok:
            times = x / y if key == "cpm" else (y / x if x else float("inf"))
        steps.append({"key": key, "name": name, "now": x, "before": y, "times": times,
                      "state": "not enough data" if not ok else ("worse" if times >= 1 + BROKE_PCT / 100 else "fine")})
    worse = [s for s in steps if s["state"] == "worse"]
    return {"steps": steps, "cause": max(worse, key=lambda s: s["times"]) if worse else None}


def show(key, v):
    return NO if v is None else (money(v) if key == "cpm" else "%.3g%%" % (v * 100))


def cause_words(d):
    s = d["cause"]
    return "%s went from %s to %s" % (s["name"], show(s["key"], s["before"]), show(s["key"], s["now"]))


def tier(results, cfg):
    """How much a number of results can prove. Our tiers, not Meta's."""
    if results is None:
        return NO
    if results < cfg["keep_min_results"]:
        return "not enough to keep or scale"
    if results < cfg["scale_min_results"]:
        return "enough to keep, not enough to scale"
    return "enough to scale"


def latest_day(*days):
    return max([d for d in days if d], default=None)


def day_of(text):
    return date.fromisoformat(text) if text else None


def first_week_ctr(ad_id, created, reports):
    """Link CTR in the saved report closest to the ad's first 7 days, or None when that week was never saved."""
    if not created:
        return None
    born = date.fromisoformat(created)
    for rep in reports:
        if abs((date.fromisoformat(rep["week"]["start"]) - born).days) <= 3:
            for a in rep["ads"]:
                if a["ad_id"] == ad_id:
                    return ctr_of(a)
    return None


def ctr_of(a):
    if a.get("link_clicks") is not None and a.get("impressions"):
        return a["link_clicks"] / a["impressions"] * 100
    return a.get("link_ctr_pct")


def tired_check(a, cfg, reports):
    """(True, False or None, why) for one ad: the newest week against its first week and the 14 days before."""
    newest = date.fromisoformat(reports[0]["week"]["start"])
    before = [x for i, x in a["rows"] if i > 0 and (newest - date.fromisoformat(reports[i]["week"]["start"])).days <= 14]
    spend, results = add_up(before)["spend"], add_up(before)["results"]
    cost_before = spend / results if len(before) == 2 and spend is not None and results else None
    now = a["newest"]
    cost_now = now["spend"] / now["results"] if now.get("results") and now.get("spend") is not None else None
    return ad_rules.tired(now.get("frequency"), a.get("first_week_ctr"), ctr_of(now), cost_before, cost_now, cfg["rules"])


def call_for(a, cfg, today, changes):
    """(call, number behind it, rule used). The shared rule decides. Its "wait" is called "too early" in the file."""
    name = a["ad"]
    launched = last_change(changes, LAUNCH_WORDS, a["ad_id"], name)
    live_since = latest_day(launched, day_of(a.get("created")))
    edit = latest_day(last_change(changes, EDIT_WORDS, a["ad_id"], name, a["ad_set_id"], a["ad_set"]), day_of(a.get("set_edit")))
    days = [x.get("daily") for _, x in a["rows"]]
    spend, results, late = ad_rules.counted(a["spend"], a["results"], sum(days, []) if all(days) else None, today, cfg["rules"])
    is_tired, why_tired = a["tired"]
    call, why = ad_rules.judge(spend, results, cfg["target"], cfg["rules"], days_live=(today - live_since).days if live_since else None,
                               days_since_edit=(today - edit).days if edit else None, is_tired=bool(is_tired))
    if call == "tired":
        return "fix", "tired: %s" % why_tired, "kpis fatigue rules"
    if is_tired is None and call != "stop":
        why += ". Tired or not: %s" % why_tired
    return {"wait": "too early"}.get(call, call), why + ("" if late.startswith("totals") else " (%s)" % late), "kpis rules"


def set_is_tired(ads_in_set):
    """The whole ad set is tired when the tired ads took at least half of last week's spend."""
    total = sum(a["newest"].get("spend") or 0 for a in ads_in_set)
    return bool(total) and sum(a["newest"].get("spend") or 0 for a in ads_in_set if a["tired"][0]) >= total / 2


def judge_set(s, cfg, today, changes, tracking_warning):
    """(level key, reason, diagnosis) for one ad set: which level to change, or nothing."""
    d = diagnose(s["now"], s["before"])
    week, status = s["now"], s["newest"].get("learning_status")
    cost = week["spend"] / week["results"] if week["results"] else None
    if tracking_warning:
        return "page", "Meta counted 0 results in two weeks. Test the form and the tracking before you change any ad", d
    if s["results"] == 0 and (s["total"]["landing_page_views"] or 0) >= MIN_PAGE_VIEWS:
        return "page", "%g people saw the page open and 0 became a result, on every ad. Send the form yourself on a phone" % s["total"]["landing_page_views"], d
    edit = s["last_edit"]
    if edit and (today - edit).days < EDIT_WAIT_DAYS:
        return "none", "changed on %s. Wait until %s before you judge it" % (edit, edit + timedelta(days=EDIT_WAIT_DAYS)), d
    if status == "LEARNING":
        return "none", "Meta is still learning how to deliver it. Results move around until that ends", d
    if week["results"] is None:
        return "none", "no result counts, so no verdict", d
    bad = cost > cfg["target"] if cost is not None else (week["spend"] or 0) >= cfg["max"]
    if not bad:
        note = ". Meta calls it learning limited, which is not a penalty. Judge it by its cost" if status == "FAIL" else ""
        if cost is None:
            return "none", "%s spent and 0 results last week. One result may cost up to %s, so it is too early" % (money(week["spend"]), money(cfg["max"])), d
        return "none", "%s per result last week, at or under the target of %s%s" % (money(cost), money(cfg["target"]), note), d
    said = "0 results last week on %s" % money(week["spend"]) if cost is None else "%s per result last week, above the target of %s" % (money(cost), money(cfg["target"]))
    if s["tired"]:
        return "ad", "%s, and people are tired of these ads: seen too often, fewer clicks than in the first week, and a higher cost. Make new ones first" % said, d
    if d["cause"]:
        advice = {"cpm": "Meta charges more to show the ads. Widen the audience or the placements. A busy season does this too, so if it only rose last week you may wait one more week",
                  "ctr": "fewer people click. Make new ads with a new hook or picture",
                  "lpv": "people click but the page does not open. Check the page speed and the pixel on a phone",
                  "conv": "people reach the page but fewer finish. Check the form on a phone, then make it shorter or clearer"}
        return LEVEL_OF_STEP[d["cause"]["key"]], "%s. %s: %s" % (said, cause_words(d), advice[d["cause"]["key"]]), d
    if status == "FAIL" and s["cpr"] and s["cpr"] > cfg["target"]:
        return "ad set", "%s, and Meta calls it learning limited. Join ad sets, widen the audience, raise the budget, or pick an event that happens more often" % said, d
    if (s["results"] or 0) < cfg["keep_min_results"]:
        return "none", "%s, but only %g results in all. Wait for %g" % (said, s["results"] or 0, cfg["keep_min_results"]), d
    return "ad", "%s, and no single step broke. A new ad is the cheapest thing to test" % said, d


def ad_level(call, a, set_call, d_ad, worn):
    """Which level one ad's problem sits on. The page and the audience are shared, so they are blamed only when the whole ad set shows it."""
    if call in ("keep", "too early"):
        return "none", ""
    level, _, d_set = set_call
    if worn:
        return "ad", "people have seen it too often"
    if level == "page":
        return "page", "every ad in this ad set has the same problem, so this ad is not the cause"
    if d_set["cause"] and d_set["cause"]["key"] == "cpm" and level == "ad set":
        return "ad set", "the whole ad set pays more to be seen"
    if d_ad["cause"]:
        return "ad", cause_words(d_ad) + ", on this ad and not on the whole ad set" if d_ad["cause"]["key"] != "ctr" else cause_words(d_ad)
    return "ad", "no single step broke, so test a different idea"


def after_the_lead(reports, cfg):
    """(level, reason) from the advertiser's own list: were the leads real buyers, and did they become customers?"""
    recs = [(r.get("client_records") or r.get("records") or {}, r["meta"].get("spend") or 0) for r in reports]
    cust = [(c["customers"], c.get("count") or 0, sp) for c, sp in recs if c.get("customers") is not None]
    qual = [(c["qualified"], c.get("count") or 0, sp) for c, sp in recs if c.get("qualified") is not None]
    if not cust and not qual:
        return "none", "no data. Add `qualified` and `customer` columns (yes or no) to customer-records.csv to see this step"
    said = []
    if qual:
        n, leads, sp = (sum(x) for x in zip(*qual))
        cost = sp / n if n else None
        said.append("%d of %d leads were real buyers (%s each)" % (n, leads, money(cost)))
        if cfg["max_qualified"] and leads >= cfg["keep_min_results"] and (sp if cost is None else cost) > cfg["max_qualified"]:
            return "page", "%s. The most you can pay is %s. Add one sorting question to the form, and say in the ad who it is for" % (said[0], money(cfg["max_qualified"]))
    if cust:
        n, leads, sp = (sum(x) for x in zip(*cust))
        cost = sp / n if n else None
        said.append("%d of %d leads became customers (%s each)" % (n, leads, money(cost)))
        if cfg["max_customer"] and leads >= cfg["scale_min_results"] and (cost is None or cost > cfg["max_customer"]):
            return "follow-up", "%s. The most you can pay is %s. Check how fast each lead gets a call, and how many tries. Sales can come weeks later, so check with whoever handles the leads first" % ("; ".join(said), money(cfg["max_customer"]))
    return "none", "; ".join(said) + ". No problem found here yet"


def roas_of(value, spend):
    return round(value / spend, 2) if value is not None and spend else None


def roas_view(reports, cfg, ads):
    """Return on ad spend (sales value / ad spend) for a sales goal, judged beside cost per result. None for other goals."""
    if cfg["goal"] != "sale":
        return None
    values = [r["meta"].get("purchase_value") for r in reports]
    seen = [v for v in values if v is not None]
    be = cfg.get("break_even_roas")
    if not seen:
        return {"total": None, "break_even": be, "ads": {}, "lines": [
            "Purchase value is missing from the reports, so return on ad spend cannot be read. The calls use cost per result only. "
            "Send value and currency with each Purchase event (the tracking check tests it), then run the weekly report again."]}
    spend = sum((r["meta"].get("spend") or 0) for r, v in zip(reports, values) if v is not None)
    total = roas_of(sum(seen), spend)
    lines = ["Return on ad spend (ROAS: sales value divided by ad spend) over %d report(s): %s." % (len(seen), NO if total is None else "%g" % total)]
    if len(seen) < len(values):
        lines.append("%d report(s) had no purchase value and are left out of ROAS." % (len(values) - len(seen)))
    if be and total is not None:
        lines.append("Break-even ROAS from kpis.json is %g: %s." % (be, "above it, the ads pay for themselves" if total >= be else
                                                                  "under it, the sales do not yet pay for the ads, whatever the cost per result says"))
    elif total is not None:
        lines.append("kpis.json has no break_even_roas, so ROAS is shown but not judged. Run the KPI skill again to add it.")
    per_ad = {i: roas_of(a["total"].get("purchase_value"), a["spend"]) for i, a in ads.items()}
    return {"total": total, "break_even": be, "ads": per_ad, "lines": lines}


def roas_note(r, i):
    """The ROAS words for one ad, or ''."""
    v = r.get("roas")
    if not v:
        return ""
    x = v["ads"].get(i)
    if x is None:
        return " ROAS: %s." % NO
    be = v["break_even"]
    if be and x < be:
        return " ROAS %g, under the break-even of %g: the sales do not pay for this ad yet." % (x, be)
    return " ROAS %g%s." % (x, " (break-even %g)" % be if be else "")


def budget_moves(set_groups, cfg, today, monthly, set_calls):
    moves, holds = [], []
    total_daily = sum(s["newest"].get("daily_budget") or 0 for s in set_groups.values())
    for sid, s in set_groups.items():
        tag, new_row, week = s["ad_set"], s["newest"], s["now"]
        need = cfg["scale_min_results"]
        if not cfg["scale_step_pct"] or not cfg["scale_every_days"]:
            holds.append((tag, "kpis.json has no scale_step_pct or scale_every_days, so no budget move is proposed"))
        elif new_row.get("daily_budget") is None:
            holds.append((tag, "the budget is not set on this ad set. It may be on the campaign, so judge the campaign and do not stop or raise this ad set alone"))
        elif s["results"] is None or s["results"] < need:
            holds.append((tag, "%s results in the last %d week(s), needs %g in %g days" % (NO if s["results"] is None else "%g" % s["results"], s["weeks"], need, cfg["scale_window_days"])))
        elif s["cpr"] > cfg["target"]:
            holds.append((tag, "cost per result %s is above the target of %s" % (money(s["cpr"]), money(cfg["target"]))))
        elif not week["results"] or week["spend"] / week["results"] > cfg["max"]:
            holds.append((tag, "last week alone was over the maximum of %s" % money(cfg["max"])))
        elif new_row.get("learning_status") == "LEARNING":
            holds.append((tag, "Meta shows it is still learning"))
        elif set_calls[sid][0] in ("page", "ad set"):
            holds.append((tag, "first %s" % LEVELS[set_calls[sid][0]]))
        elif s["last_edit"] and (today - s["last_edit"]).days < cfg["scale_every_days"]:
            holds.append((tag, "last change %s, %d days ago, rule waits %d" % (s["last_edit"], (today - s["last_edit"]).days, cfg["scale_every_days"])))
        else:
            old = new_row["daily_budget"]
            new = round(old * (1 + cfg["scale_step_pct"] / 100.0), 2)
            if monthly and (total_daily - old + new) * 30.4 > monthly:
                holds.append((tag, "the raise would pass the monthly budget of %s" % money(monthly)))
                continue
            moves.append({"ad_set": tag, "ad_set_id": sid, "old": old, "new": new, "cents": int(round(new * 100)),
                          "why": "cost per result %s is within the target of %s on %g results in %d week(s); last change was %s" % (
                              money(s["cpr"]), money(cfg["target"]), s["results"], s["weeks"], s["last_edit"] or "not found in the change log")})
    return moves, holds


def pick_ideas(ads, calls, prior_files):
    keeps = [ads[i] for i, c in calls.items() if c[0] == "keep"]
    pool = keeps or [a for a in ads.values() if a["results"] and a["cpr"]]
    base = min(pool, key=lambda a: (a["cpr"], -a["results"])) if pool else None
    used = []
    for f in prior_files:  # newest first
        used += re.findall(r"Changes only: (hook|visual|offer line)", f.read_text())
    order = sorted(range(len(VARIABLES)), key=lambda i: (used.index(VARIABLES[i][0]) if VARIABLES[i][0] in used else 99), reverse=True)
    return base, [VARIABLES[i] for i in order[:2]]


def build(client: Path, today: date | None = None, keep_weeks: int | None = None):
    cfg, why = load_kpis(client)
    if not cfg:
        return 2, why, None
    keep_weeks = keep_weeks or max(1, int(cfg["scale_window_days"] // 7))
    reports = load_reports(client, keep_weeks)
    if not reports:
        return 1, "No reports found in reports/*/numbers.json. Run the weekly report first.", None
    latest = reports[0]
    if latest["goal"].get("action_type") is None or latest["account"] is None:
        return 1, "The newest report has no goal event. Run the weekly report again.", None
    from_tz = latest["week"].get("timezone")
    if today is None:
        try:
            from zoneinfo import ZoneInfo
            from datetime import datetime
            today = datetime.now(ZoneInfo(from_tz)).date()
        except Exception:
            today = date.today()
    age = (today - date.fromisoformat(latest["week"]["end"])).days
    if age > MAX_REPORT_AGE_DAYS:
        return 1, "The newest report ends %s, %d days ago. Run the weekly report first: decisions on old numbers are a guess." % (
            latest["week"]["end"], age), None
    same = [r for r in reports if r["goal"].get("action_type") == latest["goal"]["action_type"]]
    skipped = len(reports) - len(same)
    history = [r for r in all_reports(client) if r["goal"].get("action_type") == latest["goal"]["action_type"]]
    ads = merge(same, "ads", "ad_id", ("ad_id", "ad", "ad_set_id", "ad_set", "created", "status"))
    set_groups = {i: s for i, s in merge(same, "ad_sets", "ad_set_id", ("ad_set_id", "ad_set")).items()
                  if s["rows"][0][0] == 0 and s["newest"].get("status") == "ACTIVE"}
    newest_ids = {a["ad_id"] for a in latest["ads"]}
    inactive = [i for i, a in ads.items() if i not in newest_ids or a["newest"].get("status") not in ("ACTIVE", None)]
    ads = {i: a for i, a in ads.items() if i not in inactive}  # paused ads and ads that did not run last week get no call
    ws = advertiser.locate(client)
    changes, odd = parse_changes(ws.file("change-log.md"))
    for i, s in set_groups.items():
        s["last_edit"] = latest_day(last_change(changes, EDIT_WORDS + LAUNCH_WORDS, i, s["ad_set"]), day_of(s["newest"].get("last_significant_edit")))
    for a in ads.values():
        a["set_edit"] = (set_groups.get(a["ad_set_id"], {}).get("newest") or {}).get("last_significant_edit")
        a["first_week_ctr"] = first_week_ctr(a["ad_id"], a.get("created"), history)
        a["tired"] = tired_check(a, cfg, same)
    for i, s in set_groups.items():
        s["tired"] = set_is_tired([a for a in ads.values() if a["ad_set_id"] == i])
    plain = lambda g: str(g or "").strip().lower().replace(" ", "_").rstrip("s")
    made_for = latest["goal"].get("text")
    other_goal = bool(made_for) and plain(made_for) != plain(cfg["goal"])
    warning = latest["meta"].get("tracking_warning")
    set_calls = {i: judge_set(s, cfg, today, changes, warning) for i, s in set_groups.items()}
    calls, levels = {}, {}
    nothing = ("none", "", {"cause": None, "steps": []})
    for i, a in ads.items():
        if other_goal:
            calls[i] = ("too early", "counted for %s, but kpis.json now has targets for %s" % (made_for, cfg["goal"]), "kpis goal_event")
            levels[i] = ("none", "")
            continue
        c, d = call_for(a, cfg, today, changes), diagnose(a["now"], a["before"])
        levels[i] = ad_level(c[0], a, set_calls.get(a["ad_set_id"], nothing), d, c[1].startswith("tired"))
        if c[0] == "stop" and a["results"] and levels[i][0] == "page":
            # the page broke for every ad, so pausing this one would fix nothing
            c = ("fix", c[1] + ". Not paused: the page is the problem. If the form does not work at all, pause the ad set until it does", c[2])
        calls[i] = c
    if other_goal:
        set_calls = {i: ("campaign", "it was built to get %s and kpis.json now asks for %s. Build a new campaign for the new goal, and do not change the old one" % (made_for, cfg["goal"]), s[2])
                     for i, s in set_calls.items()}
    try:
        info = advertiser.load(ws, required=False)
    except advertiser.AdvertiserError:
        info = {}
    monthly = (info.get("budget") or {}).get("monthly")
    dflt = advertiser.defaults(ws, info or None)
    moves, holds = ([], []) if other_goal else budget_moves(set_groups, cfg, today, monthly, set_calls)
    batch = max([d for d, text in changes if any(w in text for w in BATCH_WORDS)], default=None)
    batch_until = batch + timedelta(days=BATCH_DAYS) if batch and (today - batch).days < BATCH_DAYS else None
    dec = ws.dir("decisions")
    prior_files = sorted(dec.glob("*.md"), reverse=True) if dec.exists() else []
    prior_files = [f for f in prior_files if f.stem != today.isoformat()]
    base, variables = pick_ideas(ads, calls, prior_files)
    cur = latest["account"].get("currency") or "USD"
    return 0, None, dict(inactive=len(inactive), cfg=cfg, today=today, reports=same, skipped=skipped, ads=ads, calls=calls, moves=moves, holds=holds,
                         base=base, variables=variables, odd=odd, changes=len(changes), cur=cur, latest=latest,
                         sets=set_groups, set_calls=set_calls, levels=levels, batch_until=batch_until, after=after_the_lead(same, cfg),
                         roas=roas_view(same, cfg, ads), price_ok=bool(dflt.get("price_in_ideas", True)), defaults_used=dflt["_used"],
                         approver=advertiser.approver(info) if info.get("_source") else "you")


def to_markdown(r: dict) -> str:
    cfg, latest, cur = r["cfg"], r["latest"], r["cur"]
    L = ["# Decisions, %s" % r["today"].isoformat(), "",
         "Based on %d weekly report(s), newest week %s to %s; kpis.json; %d change-log line(s). Result counted: **%s**." % (
             len(r["reports"]), latest["week"]["start"], latest["week"]["end"], r["changes"], latest["goal"]["action_type"]), ""]
    if r["skipped"]:
        L += ["%d older report(s) counted a different result and were left out." % r["skipped"], ""]
    if r["inactive"]:
        L += ["%d ad(s) were paused or did not run last week and are left out." % r["inactive"], ""]
    if r["odd"]:
        L += ["%d change-log line(s) did not start with a date and were not used." % r["odd"], ""]
    me = latest["meta"]
    L += ["## Last week", "", "- Spend %s, results %s, cost per result %s (%s)." % (
        money(me["spend"], cur), NO if me["results"] is None else "%g" % me["results"], money(me["cost_per_result"], cur), me["verdict"])]
    if me.get("tracking_warning"):
        L += ["- Warning: %s" % me["tracking_warning"]]
    if r.get("roas"):
        L += ["- %s" % x for x in r["roas"]["lines"]]
    L += ["", "## Ad calls", "", "Each call uses the numbers added up over the reports above. **Too early** means wait: the ad is under its stop line, "
          "or too new to judge. **Change** names the level to work on.", ""]
    if not all(x.get("daily") for a in r["ads"].values() for _, x in a["rows"]):
        L += ["The reports hold week totals, so late results may be missing. Check the newest days before you stop an ad.", ""]
    for c in ("keep", "fix", "stop", "too early"):
        rows = [(i, v) for i, v in r["calls"].items() if v[0] == c]
        L += ["### %s (%d)" % (c.capitalize(), len(rows)), ""]
        for i, v in rows:
            L += ["- **%s** (ad set %s): %s.%s" % (r["ads"][i]["ad"], r["ads"][i]["ad_set"], v[1], roas_note(r, i))]
            level, why_level = r["levels"][i]
            if level != "none":
                L += ["  - Change: **%s**. Why: %s." % (LEVELS[level], why_level)]
        L += [] if rows else ["- none"]
        L += [""]
    L += ["## What to change, by ad set", "",
          "Compares last week with the weeks before, one step at a time. A step broke when it got at least %d%% worse (our rule)." % BROKE_PCT, ""]
    for i, (level, why, d) in r["set_calls"].items():
        s = r["sets"][i]
        status = LEARNING.get(s["newest"].get("learning_status"), NO)
        L += ["- **%s:** **%s**. %s." % (s["ad_set"], LEVELS[level], why[:1].upper() + why[1:]),
              "  - Learning: %s. %s results last week. Meta's line is about %d in the week after the last big edit." % (
                  status, NO if s["now"]["results"] is None else "%g" % s["now"]["results"], META_RESULTS),
              "  - Last big edit: %s." % (s["last_edit"] or NO),
              "  - Proof: %s results in %d week(s), %s." % (NO if s["results"] is None else "%g" % s["results"], s["weeks"], tier(s["results"], cfg))]
        L += ["  - %s: %s, before %s (%s)" % (x["name"][:1].upper() + x["name"][1:], show(x["key"], x["now"]), show(x["key"], x["before"]), x["state"]) for x in d["steps"]]
    L += [] if r["set_calls"] else ["- No live ad set in the newest report."]
    level, why = r["after"]
    L += ["- **After the lead:** **%s**. %s." % (LEVELS[level], why[:1].upper() + why[1:]), ""]
    L += ["## Budget moves", ""]
    if r["moves"]:
        L += ["- **%s:** raise the daily budget from %s to %s (+%s%%, our rule from kpis.json). %s." % (
            m["ad_set"], money(m["old"], cur), money(m["new"], cur), cfg["scale_step_pct"], m["why"]) for m in r["moves"]]
    else:
        L += ["- No budget move this week."]
    L += ["- Held: **%s**, because %s." % h for h in r["holds"]] + [""]
    L += ["## 2 new ad ideas", ""]
    base = r["base"]
    if base:
        L += ["Base: **%s** (%s per result on %g results). Each idea changes one thing and keeps the rest the same." % (
            base["ad"], money(base["cpr"], cur), base["results"]), ""]
    else:
        L += ["No ad has results yet, so there is no winner to copy. Each idea tests one fresh angle from brief.md.", ""]
    if r["batch_until"]:
        L += ["**Hold these until %s.** New ads went in less than %d days ago, and our rule is one batch a week." % (r["batch_until"], BATCH_DAYS), ""]
    else:
        L += ["Add both on the same day, as this week's one batch. Meta lists a new ad in an ad set as an edit that restarts learning [3], "
              "so 2 ads together cost one restart and 2 ads on 2 days cost two. If a budget goes up this week, do it the same day.", ""]
    L += ["Price in ideas: %s. Rules used: %s." % ("allowed" if r.get("price_ok", True) else "not allowed", r.get("defaults_used", "the skill defaults")), ""]
    for n, (var, what) in enumerate(r["variables"], 1):
        L += ["%d. Changes only: %s (%s)" % (n, var, what),
              "   - New version: %s new %s, 12 words or fewer, plain words, %s]]" % (
                  GAP, var, "the price may be shown" if r.get("price_ok", True) else "no price (rules.md says no price in ideas)"),
              "   - Same as the base: everything else.",
              "   - Why this test: %s why this one change could help, from research.md or brief.md]]" % GAP, ""]
    pauses = [(i, v) for i, v in r["calls"].items() if v[0] == "stop"]
    L += ["## Commands for you to approve", "",
          "Nothing below has been run. Who approves: %s. Each change asks for a click in the jah-meta pop-up. Pausing runs straight away, "
          "so check each line first." % (r.get("approver") or "you"), ""]
    if r["moves"] or pauses:
        L += ["```"]
        L += ["jah-meta ad update %s --status PAUSED" % i for i, _ in pauses]
        L += ["jah-meta adset update %s --daily-budget %d" % (m["ad_set_id"], m["cents"]) for m in r["moves"]]
        L += ["```", "", "Budgets are in cents: 6000 means 60.00 a day in a currency with 100 cents. Check yours. Add a line to change-log.md after each change."]
    else:
        L += ["No commands this week."]
    missing = [k for k, v in cfg["sources"].items() if v != "kpis.json" and k not in ("scale_step_pct", "scale_every_days")]
    L += ["", "## Which rules are whose", "",
          "- **Meta says:** an ad set usually leaves the learning phase after about 50 results in the week after its last significant "
          "edit [1]. Learning limited means it is unlikely to get there, and it is not a penalty [2]. These edits restart learning: a "
          "change to targeting, creative, optimization event or bid strategy, a new ad in the ad set, or a pause of 7 days or longer. "
          "A budget change may, depending on its size. Meta publishes no percentage [3].",
          "- **Our starting rules, from kpis.json, not Meta's:** stop an ad when it spent %g times the target plus %g times the target for each result. "
          "Wait until it ran %g days. Keep it at %g results or more, at %g times the target or less. Raise an ad set at %g results in %g days, at or under "
          "target: %s%%, then wait %s days. An ad is tired when all 3 are true: seen %g times in 7 days, link CTR down %g%% from its first week, and cost per "
          "result up %g%% on the 14 days before.%s" % (
              cfg["stop_base_multiple"], cfg["stop_per_result_multiple"], cfg["min_days"], cfg["keep_min_results"], cfg["keep_multiple"],
              cfg["scale_min_results"], cfg["scale_window_days"], cfg["scale_step_pct"] or NO, cfg["scale_every_days"] or NO,
              cfg["fatigue_frequency"], cfg["fatigue_ctr_drop_pct"], cfg["fatigue_cost_rise_pct"],
              " Not in your kpis.json, so our default was used: %s." % ", ".join(missing) if missing else ""),
          "- **Your stop line in money:** %s with 0 results, plus %s for each result. At 2 results that is %s." % (
              money(ad_rules.stop_line(cfg["target"], 0, cfg["rules"]), cur), money(cfg["stop_per_result_multiple"] * cfg["target"], cur),
              money(ad_rules.stop_line(cfg["target"], 2, cfg["rules"]), cur)),
          "- **Ours, built in:** wait %d days after an edit before judging; one batch of new ads a week; a step broke at %d%% "
          "worse; a raise stays inside budget.monthly in advertiser.json (or an old client.json) when one is set." % (EDIT_WAIT_DAYS, BROKE_PCT), "",
          "Sources: [1] https://www.facebook.com/business/help/112167992830700 [2] https://www.facebook.com/business/help/269269737396981 "
          "[3] https://www.facebook.com/business/help/316478108955072", "",
          "## What this cannot see", "",
          "- Whether the results are real customers: check the report's records count.",
          "- Edits made in Ads Manager and never written in change-log.md.",
          "- Ad copy and pictures: ideas need brief.md and research.md, which only Claude reads."]
    return "\n".join(L) + "\n"


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--today", help="date to decide on, YYYY-MM-DD (default: today in the account's time zone)")
    p.add_argument("--weeks", type=int, help="how many weeks back to add up (default: scale_window_days in kpis.json, 28 days)")
    p.add_argument("--check", action="store_true", help="fail if the newest decisions file still has [[WRITE: ...]] gaps")
    a = p.parse_args(argv)
    client = Path(a.client)
    if a.check:
        files = sorted(advertiser.locate(client).dir("decisions").glob("*.md"), reverse=True)
        if not files:
            print("No decisions file found.", file=sys.stderr)
            return 1
        left = files[0].read_text().count(GAP)
        print("%s: %d gap(s) left" % (files[0].name, left))
        return 1 if left else 0
    try:
        today = date.fromisoformat(a.today) if a.today else None
    except ValueError:
        print("--today must look like 2026-12-21", file=sys.stderr)
        return 2
    code, why, r = build(client, today, a.weeks)
    if code:
        print(why, file=sys.stderr)
        print("No decisions file was written.", file=sys.stderr)
        return code
    out = advertiser.locate(client).dir("decisions", create=True)
    path = out / ("%s.md" % r["today"].isoformat())
    path.write_text(to_markdown(r), encoding="utf-8")
    n = {c: sum(1 for v in r["calls"].values() if v[0] == c) for c in ("keep", "fix", "stop", "too early")}
    for i, (level, _, _) in r["set_calls"].items():
        print("%s: %s" % (r["sets"][i]["ad_set"], LEVELS[level]))
    print("Wrote %s: %s, %d budget move(s). Ideas still need their words: Claude fills the [[WRITE: ...]] gaps." % (
        path.name, n, len(r["moves"])))
    print("Price in ideas: %s (%s)." % ("allowed" if r["price_ok"] else "not allowed", r["defaults_used"]))
    if r["roas"]:
        print(" ".join(r["roas"]["lines"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
