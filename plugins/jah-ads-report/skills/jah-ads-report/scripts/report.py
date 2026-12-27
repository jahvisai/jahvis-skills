#!/usr/bin/env python3
"""Weekly ads report: pull last week from Meta (GET only), count it, write the files. Never sends anything.

  python3 report.py --folder .                              # last full Monday to Sunday (--client . works the same)
  python3 report.py --folder . --records customer-records.csv
  python3 report.py --folder . --my-count 11                # your own count of results this week, set beside Meta's
  python3 report.py --folder . --week-start 2026-12-07      # a past week (must be a Monday)
  python3 report.py --folder . --redraw                     # no pull: rebuild the newest report from its numbers.json

Works for your own business or a client. Reads, in the ads folder: .env (META_ACCESS_TOKEN, META_AD_ACCOUNT_ID; or in the work
folder above it), kpis.json (goal_event required; optional "countries" and "my_weekly_counts"), advertiser.json (or an
old client.json, optional, for the name), change-log.md (optional), customer-records.csv (optional), delivery.json
(optional, for the look), reports/YYYY-MM-DD/next-week.txt (optional, your own plan for next week, one line each).
In a staged folder the reports go in 4-reports/ and kpis.json is read from 1-research/.
Writes reports/YYYY-MM-DD/numbers.json, report.md, report.html, report.csv and email-draft.txt, where the date is
the Monday the week starts. Sending is a separate script: deliver.py.

The script makes every number and the whole report. If the pull fails it writes nothing and exits 1.
Exit codes: 0 written, 1 pull failed (nothing written), 2 missing key, missing or old kpis.json, or bad arguments.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ad_rules  # noqa: E402
import breakdowns  # noqa: E402
import folders  # noqa: E402
import metaapi as m  # noqa: E402
import render  # noqa: E402
from render import label, money, span_of, unit  # noqa: E402

NO = "no data"        # your own records, when there is no file or no row for the week
NR = "not returned"   # a number Meta did not send. Never shown as 0
WEEK_MIN_RESULTS = 10               # our rule: fewer results than this in a week and the week is not compared with the target
LATE = "Counts are full-week totals, so late results may be missing."
HISTORY_WEEKS = 6                   # how many weeks the trend shows
LEARNING_WORDS = {"LEARNING": "learning", "SUCCESS": "out of learning", "FAIL": "learning limited"}
MAX_WORDS = 150
FIELDS = ("campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,spend,impressions,reach,frequency,"
          "inline_link_clicks,actions,action_values,video_thruplay_watched_actions")
SET_FIELDS = "adset_id,reach,frequency,attribution_setting"
YES = {"yes", "y", "true", "1", "x"}


def week_bounds(today: date, week_start: date | None = None):
    """The last full Monday to Sunday before `today` (in the account's time zone), and the week before it."""
    if week_start:
        if week_start.weekday() != 0:
            raise ValueError("--week-start must be a Monday, and %s is a %s" % (week_start, week_start.strftime("%A")))
        start = week_start
    else:
        this_monday = today - timedelta(days=today.weekday())
        start = this_monday - timedelta(days=7)
    end = start + timedelta(days=6)
    return (start, end), (start - timedelta(days=7), start - timedelta(days=1))


def read_records(path: Path, start: date, end: date, ad_names: set):
    """Customer records CSV: one row per customer. Needs a `date` column; an `ad` column is optional."""
    out = {"file": path.name, "count": None, "rows_in_file": 0, "rows_skipped": 0, "latest_date": None, "by_ad": {},
           "qualified": None, "customers": None, "note": None}
    with path.open(newline="", encoding="utf-8-sig") as f:
        rd = csv.DictReader(f)
        cols = {(c or "").strip().lower(): c for c in (rd.fieldnames or [])}
        if "date" not in cols:
            out["note"] = "The file has no 'date' column, so it cannot be counted."
            return out
        adcol = cols.get("ad") or cols.get("utm_content")
        qcol, ccol = cols.get("qualified"), cols.get("customer")
        n, qual, cust, latest, first = 0, 0, 0, None, None
        for row in rd:
            out["rows_in_file"] += 1
            raw = (row.get(cols["date"]) or "").strip()[:10]
            try:
                d = date.fromisoformat(raw)
            except ValueError:
                out["rows_skipped"] += 1
                continue
            latest = max(latest, d) if latest else d
            first = min(first, d) if first else d
            if start <= d <= end:
                n += 1
                qual += bool(qcol) and (row.get(qcol) or "").strip().lower() in YES
                cust += bool(ccol) and (row.get(ccol) or "").strip().lower() in YES
                if adcol and (row.get(adcol) or "").strip():
                    key = row[adcol].strip()
                    out["by_ad"][key] = out["by_ad"].get(key, 0) + 1
    out["latest_date"] = latest.isoformat() if latest else None
    if not latest:
        out["note"] = "The file has no usable dates, so it cannot be counted."
    elif latest < start:
        out["note"] = "The newest record is %s, before this week, so this week's count is no data." % latest
    elif first > end:
        out["note"] = "The first record is %s, after this week, so this week's count is no data." % first
    else:
        out["count"] = n
        out["qualified"], out["customers"] = (qual if qcol else None), (cust if ccol else None)
    return out


def ratio(a, b, times=1.0):
    """a / b, or None when either is missing or b is 0. A rate we cannot see is never 0."""
    return round(a / b * times, 2) if a is not None and b else None


def add(values):
    """A sum that stays None when nothing was seen at all."""
    seen = [v for v in values if v is not None]
    return round(sum(seen), 2) if seen else None


def some_action(row, action_type, field="actions"):
    """Like action_value, but None when Meta did not list this action. Not listed can mean "not measured"."""
    for a in row.get(field) or []:
        if a.get("action_type") == action_type:
            return m.num(a.get("value"))
    return None


def base_counts(row, action):
    """The raw counts of one insights row."""
    plays = some_action(row, "video_view")  # Meta counts a video_view at 3 seconds
    return {"spend": m.num(row.get("spend")), "impressions": m.num(row.get("impressions")),
            "link_clicks": m.num(row.get("inline_link_clicks")), "results": m.action_value(row, action),
            "landing_page_views": some_action(row, "landing_page_view"), "video_3s_plays": plays,
            "thruplays": add([m.num(x.get("value")) for x in row.get("video_thruplay_watched_actions") or []]),
            "purchase_value": some_action(row, "purchase", "action_values"),
            # video rates only mean something against the views of VIDEO ads, so those views are kept apart
            "video_impressions": m.num(row.get("impressions")) if plays is not None else None}


def with_rates(c):
    """Counts plus the rates a person reads. Every rate is None when it cannot be worked out."""
    lpv = c["landing_page_views"]
    return {**c, "cost_per_result": ratio(c["spend"], c["results"]), "cpm": ratio(c["spend"], c["impressions"], 1000),
            "link_ctr_pct": ratio(c["link_clicks"], c["impressions"], 100),
            "cost_per_link_click": ratio(c["spend"], c["link_clicks"]),
            "lpv_rate_pct": ratio(lpv, c["link_clicks"], 100),
            "conversion_rate_pct": ratio(c["results"], lpv or c["link_clicks"], 100),
            "conversion_counted_from": "landing page views" if lpv else ("link clicks" if c["link_clicks"] else None),
            "hook_rate_pct": ratio(c["video_3s_plays"], c["video_impressions"], 100),
            "hold_rate_pct": ratio(c["thruplays"], c["video_3s_plays"], 100),
            "roas": ratio(c["purchase_value"], c["spend"])}


def total_counts(rows_, action):
    parts = [base_counts(r, action) for r in rows_]
    return with_rates({k: add([p[k] for p in parts]) for k in base_counts({}, action)})


def ad_stats(row, action):
    return {**with_rates(base_counts(row, action)), "reach": m.num(row.get("reach")), "frequency": m.num(row.get("frequency"))}


def edit_day(info):
    """The day of the last significant edit, when Meta sends it with the learning status."""
    ts = m.num((info or {}).get("last_sig_edit_ts"))
    return datetime.fromtimestamp(ts, timezone.utc).date().isoformat() if ts else None


def build_numbers(raw: dict, cfg: dict, week, prior, records, change_lines, today):
    action, how = m.goal_action(cfg["goal_text"])
    acct = raw["account"]
    ad_meta = {a["id"]: a for a in m.rows(raw["ads"])}
    set_meta = {s["id"]: s for s in m.rows(raw["adsets"])}
    this_rows, prev_rows = m.rows(raw["ins_week"]), m.rows(raw["ins_prior"])
    prev_by = {r["ad_id"]: ad_stats(r, action) for r in prev_rows}

    def total(rows_):
        if not rows_:
            return {**total_counts([], action), "spend": 0.0, "results": 0.0, "no_delivery": True}
        t = total_counts(rows_, action)
        return {**t, "spend": t["spend"] or 0.0, "no_delivery": False}

    set_ins = {r.get("adset_id"): r for r in m.rows(raw.get("ins_sets"))}
    everyone = (m.rows(raw.get("ins_account")) or [{}])[0]
    t_now, t_prev = total(this_rows), total(prev_rows)
    ads = []
    for r in sorted(this_rows, key=lambda r: -(m.num(r.get("spend")) or 0)):
        s, a_id = ad_stats(r, action), r["ad_id"]
        meta, p = ad_meta.get(a_id, {}), prev_by.get(a_id)
        ads.append({"ad_id": a_id, "ad": r.get("ad_name"), "ad_set_id": r.get("adset_id"), "ad_set": r.get("adset_name"),
                    "campaign_id": r.get("campaign_id"), "campaign": r.get("campaign_name"),
                    "status": meta.get("effective_status"), "created": (meta.get("created_time") or "")[:10] or None,
                    **s, "prior": p, "client_count": (records["by_ad"].get(r.get("ad_name"), 0)
                                                      if records["count"] is not None and records["by_ad"] else None)})
    sets = []
    for sid, sm in set_meta.items():
        rows_ = [r for r in this_rows if r.get("adset_id") == sid]
        if not rows_:
            continue
        t = total(rows_)
        sets.append({"ad_set_id": sid, "ad_set": sm.get("name"), "status": sm.get("effective_status"),
                     "daily_budget": (m.num(sm.get("daily_budget")) / 100 if m.num(sm.get("daily_budget")) else None),
                     "learning_status": (sm.get("learning_stage_info") or {}).get("status"),
                     "learning_in_words": LEARNING_WORDS.get((sm.get("learning_stage_info") or {}).get("status")),
                     "last_significant_edit": edit_day(sm.get("learning_stage_info")),
                     "reach": m.num(set_ins.get(sid, {}).get("reach")),
                     "frequency": m.num(set_ins.get(sid, {}).get("frequency")),
                     "attribution_setting": set_ins.get(sid, {}).get("attribution_setting"),
                     **{k: v for k, v in t.items() if k != "no_delivery"}})
    min_res = WEEK_MIN_RESULTS
    res = t_now["results"]
    if res is None:
        verdict = "no data"
    elif res < min_res:
        verdict = "no verdict (only %g results, needs %g)" % (res, min_res)
    elif t_now["cost_per_result"] is None or (cfg["target"] is None and cfg["max_cost"] is None):
        verdict = "no target set"
    elif cfg["target"] is not None and t_now["cost_per_result"] <= cfg["target"]:
        verdict = "within target"
    elif cfg["max_cost"] is not None and t_now["cost_per_result"] > cfg["max_cost"]:
        verdict = "over the maximum"
    else:
        verdict = "above target"
    client_n = records["count"]
    meta_n = res
    gap = (meta_n - client_n) if (meta_n is not None and client_n is not None) else None
    tracking_warning = None
    if (t_now["spend"] or 0) > 0 and (t_prev["spend"] or 0) > 0 and res == 0 and t_prev["results"] == 0:
        tracking_warning = ("Meta recorded no %s events in two weeks while spending. Check tracking before judging the ads." % action)
    n = {
        "generated": today.isoformat(),
        "week": {"start": week[0].isoformat(), "end": week[1].isoformat(), "timezone": raw["dates"]["timezone"]},
        "prior_week": {"start": prior[0].isoformat(), "end": prior[1].isoformat()},
        "account": {"id": acct.get("id"), "name": acct.get("name"), "currency": acct.get("currency")},
        "goal": {"text": cfg["goal_text"], "action_type": action, "how": how},
        "rules": {**cfg["rules"], "rules_from": cfg["rules_from"],
                  "target_cost_per_result": cfg["target"], "max_cost_per_result": cfg["max_cost"]},
        "meta": {**t_now, "reach": m.num(everyone.get("reach")), "frequency": m.num(everyone.get("frequency")),
                 "verdict": verdict, "tracking_warning": tracking_warning},
        "prior": t_prev,
        "client_records": {"count": client_n, "own_count_from": records.get("own_count_from"),
                           "qualified": records.get("qualified"), "customers": records.get("customers"),
                           "cost_per_qualified_lead": ratio(t_now["spend"], records.get("qualified")),
                           "cost_per_customer": ratio(t_now["spend"], records.get("customers")), "file": records["file"], "note": records["note"],
                           "latest_record": records["latest_date"], "rows_skipped": records["rows_skipped"]},
        "gap": gap, "ads": ads, "ad_sets": sets, "changes_this_week": change_lines,
        "optional_reads_failed": [k for k in OPTIONAL if m.failed(raw.get(k))]}
    return n


def ads_so_far(n, older):
    """This week's ads added up with the saved reports of the 3 weeks before, each with its call by the shared rule."""
    today, ru = date.fromisoformat(n["generated"]), n["rules"]
    edits = {s["ad_set_id"]: s.get("last_significant_edit") for s in n["ad_sets"]}
    ago = lambda day: (today - date.fromisoformat(day)).days if day else None
    first = (date.fromisoformat(n["week"]["start"]) - timedelta(days=21)).isoformat()
    weeks = [n] + [x for x in older if x["week"]["start"] >= first]
    out = []
    for a in n["ads"]:
        same = [b for x in weeks for b in x["ads"] if b["ad_id"] == a["ad_id"]]
        spend, res = add([b["spend"] for b in same]), add([b["results"] for b in same])
        call, why = ad_rules.judge(spend, res, ru["target_cost_per_result"], ru, ago(a.get("created")), ago(edits.get(a["ad_set_id"])))
        out.append({"ad_id": a["ad_id"], "ad": a["ad"], "spend": spend, "results": res, "cost_per_result": ratio(spend, res),
                    "call": call, "why": why})
    return out, len(weeks)


def best_and_worst(n):
    """Best: the cheapest ad we keep. Worst: the ad furthest past its stop line, or else the dearest ad with enough results."""
    ru, ads = n["rules"], n["ads_last_4_weeks"]
    enough = sorted([a for a in ads if (a["results"] or 0) >= ru["keep_min_results"] and a["cost_per_result"]], key=lambda a: a["cost_per_result"])
    keep = [a for a in enough if a["call"] == "keep"]
    stops = [] if n["meta"]["results"] is None or n["meta"]["tracking_warning"] else [a for a in ads if a["call"] == "stop"]
    past = lambda a: a["spend"] - ad_rules.stop_line(ru["target_cost_per_result"], a["results"], ru)
    worst = max(stops, key=past) if stops else (enough[-1] if len(enough) > 1 else None)

    def pick(a):
        return None if a is None else {k: a[k] for k in ("ad_id", "ad", "spend", "results", "cost_per_result", "call")}
    return pick(keep[0] if keep else None), pick(worst)


def short(name, most=48):
    """Long ad names are cut in a sentence. The full name is in the ad list."""
    name = str(name or NR)
    return name if len(name) <= most else name[:most].rstrip() + "..."


def next_steps(n):
    """What we change next week, from the rules alone. Short, plain, and never a promise about results."""
    me, ru, g, cur = n["meta"], n["rules"], label(n["goal"]["action_type"]), n["account"]["currency"]
    worst, best = n["worst_ad"], n["best_ad"]
    if me["no_delivery"]:
        return ["Find out why no ads ran, then turn them back on."]
    if me["tracking_warning"] or me["results"] is None:
        return ["Test the page, the form and the tracking first. No ad changes until the count is right."]
    out = []
    stop = bool(worst) and worst["call"] == "stop"
    if stop and not worst["results"]:
        out.append('Pause "%s". It spent %s and brought no %s.' % (short(worst["ad"]), money(worst["spend"], cur, True), unit(0, g)))
    elif stop:
        out.append('Pause "%s". It spent %s for %g %s. Our stop line is %s.' % (short(worst["ad"]), money(worst["spend"], cur, True), worst["results"], unit(worst["results"], g),
                   money(ad_rules.stop_line(ru["target_cost_per_result"], worst["results"], ru), cur, True)))
    if best:
        out.append('Keep "%s" running and test one new version of it.' % short(best["ad"]))
        out.append("Add new ads once this week, all together, so Meta only has to relearn once.")
    elif not out:
        out.append("Leave the ads alone. No ad has spent enough to judge yet.")
    else:
        out.append("Leave the other ads alone. None of them has spent enough to judge yet.")
    return out


def trim(text):
    return len(re.findall(r"\S+", text))


def to_report(n: dict, title_name: str | None) -> str:
    cur, g = n["account"]["currency"], label(n["goal"]["action_type"])
    span = span_of(n["week"])
    me = n["meta"]
    head = "# Weekly ads report: %s" % span
    if title_name:
        head += " (%s)" % title_name
    if me["no_delivery"]:
        lead = "**No ads delivered this week.** Spend: %s." % money(0.0, cur)
    elif me["results"] is None:
        lead = "**Results: %s.** Meta sent no %s counts." % (NR, g)
    else:
        lead = "**%g %s this week.**" % (me["results"], unit(me["results"], g))
        if me["verdict"].startswith("no verdict"):
            lead += " Too few to judge: we need %g in a week before calling it good or bad." % WEEK_MIN_RESULTS
        elif me["cost_per_result"] is not None:
            tgt = n["rules"]["target_cost_per_result"]
            lead += " Cost per %s: %s%s." % (g, money(me["cost_per_result"], cur),
                                             (" against a %s target" % money(tgt, cur)) if tgt is not None else "")
    c = n["client_records"]
    if c["count"] is None:
        counts = "- Meta counted %s. Your records: %s (%s)." % (
            NR if me["results"] is None else "%g" % me["results"], NO, (c["note"] or "no file given").rstrip("."))
    else:
        counts = "- Meta counted %s. %s %d.%s" % (
            NR if me["results"] is None else "%g" % me["results"], "Your own count is" if c.get("own_count_from") else "Your records show", c["count"],
            "" if n["gap"] is None else (" Gap: %g." % abs(n["gap"]) if n["gap"] else " They match."))
    lines = [head, "", lead, "", counts]
    if not me["no_delivery"]:
        pr = n["prior"]["spend"]
        lines.append("- Spend: %s (week before: %s)." % (money(me["spend"], cur), money(pr, cur)))
    best = n["best_ad"]
    if best:
        lines.append("- Best ad: %s, %s per %s on %g %s." % (best["ad"], money(best["cost_per_result"], cur), g, best["results"], unit(best["results"], g)))
    elif n["ads"]:
        lines.append("- No single ad is a clear keep yet. That takes %g %s near the target." % (n["rules"]["keep_min_results"], unit(2, g)))
    lines.append("- Next week: %s" % n["next_steps"][0])
    if not me["no_delivery"]:
        lines.append("- " + LATE)
    if me["tracking_warning"]:
        lines.append("- Warning: %s" % me["tracking_warning"])
    split = n.get("spend_split") or {}
    if split.get("outside_named"):
        lines.append("- Warning: %s went to countries you did not name (%s)." % (
            money(split["outside_spend"], cur), ", ".join(o["country"] for o in split["outside_named"])))
    ch = n["changes_this_week"]
    extra = ["- Changed this week: %s" % "; ".join(ch[:3])] if ch else []
    text = "\n".join(lines + extra) + "\n"
    if trim(text) > MAX_WORDS:  # drop the optional line, then the best-ad line, until it fits
        text = "\n".join(lines) + "\n"
    while trim(text) > MAX_WORDS and len(lines) > 5:
        lines.pop()
        text = "\n".join(lines) + "\n"
    return text


def to_email(n: dict, report: str, name: str | None) -> str:
    body = re.sub(r"^# .*\n\n", "", report)
    body = body.replace("**", "")
    return ("DRAFT. NOT SENT. Read it and change any word you like below the subject line.\n"
            "To: \nSubject: Ads report, %s\n\nHi%s,\n\n%s\n%s" % (
                span_of(n["week"]), " " + name if name else "", body, "Thanks,\n"))


def change_lines_for(path: Path, start: date, end: date):
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        mt = re.match(r"^\W*(\d{4}-\d{2}-\d{2})\W+(.*)$", line.strip())
        if mt:
            try:
                if start <= date.fromisoformat(mt.group(1)) <= end:
                    out.append(mt.group(2).strip().strip("|").strip()[:90])
            except ValueError:
                pass
    return out


def load_cfg(client: Path):
    kpis = m.load_json(folders.place(client, "kpis.json"), None)
    if not kpis:
        return None, "kpis.json is missing or empty. Make it with the KPI skill first."
    if not kpis.get("goal_event"):
        return None, "kpis.json has no goal_event. The report counts one result only: set it (for example \"lead\")."
    rules, sources, why = ad_rules.load_rules(kpis)
    if why:
        return None, why
    return {"goal_text": kpis["goal_event"], "target": kpis.get("target_cost_per_result"),
            "max_cost": kpis.get("max_cost_per_result"), "rules": rules, "rules_from": sources,
            "countries": breakdowns.named_countries(kpis, folders.facts(client)),
            "my_counts": kpis.get("my_weekly_counts") if isinstance(kpis.get("my_weekly_counts"), dict) else {}}, None


def pull_all(api, act, week, prior, today):
    tr = lambda p: json.dumps({"since": p[0].isoformat(), "until": p[1].isoformat()})
    ins = lambda p: dict(level="ad", fields=FIELDS, time_range=tr(p), limit=200)
    return {
        "account": api.get(act, fields="id,name,currency,timezone_name,account_status"),
        "ins_week": api.get(act + "/insights", **ins(week)),
        "ins_prior": api.get(act + "/insights", **ins(prior)),
        "ads": api.get(act + "/ads", limit=200, fields="id,name,adset_id,campaign_id,effective_status,created_time"),
        "adsets": api.get(act + "/adsets", limit=200, fields="id,name,effective_status,daily_budget,lifetime_budget,"
                          "learning_stage_info,optimization_goal"),
        # Reach and frequency cannot be added up from ads, so Meta is asked for each level.
        "ins_sets": api.get(act + "/insights", level="adset", fields=SET_FIELDS, time_range=tr(week), limit=200),
        "ins_account": api.get(act + "/insights", level="account", fields="reach,frequency", time_range=tr(week)),
        **breakdowns.pull(api, act, tr(week)),  # spend by country and by placement; a failed read is "not returned"
    }


CORE = ("account", "ins_week", "ins_prior", "ads", "adsets")
OPTIONAL = ("ins_sets", "ins_account")  # a failed read here shows as null, never as 0


def older_reports(client: Path, n: dict):
    """Saved reports from before this week, oldest first. Only the ones that counted the same result."""
    old = [m.load_json(f, {}) for f in sorted(folders.reports(client).glob("????-??-??/numbers.json")) if f.parent.name < n["week"]["start"]]
    return [x for x in old if (x.get("goal") or {}).get("action_type") == n["goal"]["action_type"]]


def history_of(n: dict, same):
    """Cost per result week by week, this week last."""
    return [{"week_start": x["week"]["start"], **{k: x["meta"].get(k) for k in ("spend", "results", "cost_per_result")}}
            for x in same[-(HISTORY_WEEKS - 1):] + [n]]


def write_all(client: Path, folder: Path, n: dict, name):
    """Every file of one report, from one set of numbers."""
    older = older_reports(client, n)
    n["ads_last_4_weeks"], n["weeks_added_up"] = ads_so_far(n, older)
    n["best_ad"], n["worst_ad"] = best_and_worst(n)
    n["next_steps"], n["next_steps_from"] = next_steps(n), "our rules"
    own = folder / "next-week.txt"
    mine = [x.strip(" -*") for x in own.read_text(encoding="utf-8").splitlines() if x.strip(" -*")] if own.exists() else []
    if mine:
        n["next_steps"], n["next_steps_from"] = mine[:3], "next-week.txt"
    n["client_name"], n["history"] = name, history_of(n, older)
    report = to_report(n, name)
    look = (m.load_json(folders.place(client, "delivery.json"), {}) or {}).get("look") or {}
    for file, text in (("numbers.json", json.dumps(n, indent=1)), ("report.md", report), ("email-draft.txt", to_email(n, report, None)),
                       ("report.html", render.to_html(render.public_view(n), look, client)), ("report.csv", render.to_csv(n))):
        render.write_atomic(folder / file, text)


def redraw(client: Path, week):
    """Rebuild the files of one saved report. No pull, so it works offline and changes no number."""
    folder = render.newest(client, week)
    n = m.load_json(folder / "numbers.json") if folder else None
    if not n:
        print("No saved report to redraw. Run report.py without --redraw first.", file=sys.stderr)
        return 2, None
    if "next_steps" not in n or "keep_min_results" not in n["rules"]:
        print("An older version made that report. Run it again with --week-start %s." % folder.name, file=sys.stderr)
        return 2, None
    write_all(client, folder, n, folders.facts(client).get("name"))
    return 0, folder


def own_count(records: dict, given=None, from_kpis=None) -> dict:
    """Your own weekly count of results, set beside Meta's. A records file wins; then --my-count; then kpis.json."""
    if records.get("count") is not None:
        return records
    for value, where in ((given, "your own count, given with --my-count"), (from_kpis, "your own count, from my_weekly_counts in kpis.json")):
        if value is None:
            continue
        try:
            n = float(value)
        except (TypeError, ValueError):
            continue
        if n >= 0:
            return {**records, "count": n, "note": where.capitalize() + ".", "own_count_from": where}
    return records


def run(client: Path, api, act: str, records_path=None, week_start=None, now=None, my_count=None):
    """Returns (exit code, folder written or None). Nothing is written unless every core read worked."""
    cfg, why = load_cfg(client)
    if not cfg:
        print(why, file=sys.stderr)
        return 2, None
    first = api.get(act, fields="timezone_name")
    tz = first.get("timezone_name") if isinstance(first, dict) and "error" not in first else None
    today, known = (now, True) if now else m.account_today(tz)
    try:
        week, prior = week_bounds(today, week_start)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2, None
    raw = pull_all(api, act, week, prior, today)
    bad = [k for k in CORE if m.failed(raw[k])]
    if bad:
        for k in bad:
            print("READ FAILED %s: %s" % (k, raw[k].get("error") if isinstance(raw[k], dict) else raw[k]), file=sys.stderr)
        print("No report was written. A report from a failed pull would be a guess.", file=sys.stderr)
        return 1, None
    raw["dates"] = {"timezone": tz if known and tz else "UTC (the account time zone could not be read)"}
    records = {"file": None, "count": None, "rows_in_file": 0, "rows_skipped": None, "latest_date": None, "by_ad": {},
               "qualified": None, "customers": None, "note": "No customer records file was given."}
    rp = Path(records_path) if records_path else folders.place(client, "customer-records.csv")
    if rp.exists():
        records = read_records(rp, week[0], week[1], {a.get("name") for a in m.rows(raw["ads"])})
    elif records_path:
        print("Customer records file not found: %s" % records_path, file=sys.stderr)
        return 2, None
    records = own_count(records, my_count, cfg["my_counts"].get(week[0].isoformat()))
    info = folders.facts(client)
    n = build_numbers(raw, cfg, week, prior, records, change_lines_for(folders.place(client, "change-log.md"), *week), today)
    n["spend_split"] = breakdowns.summarize(raw, cfg["countries"])
    folder = folders.reports(client) / week[0].isoformat()
    folder.mkdir(parents=True, exist_ok=True)
    write_all(client, folder, n, info.get("name"))
    return 0, folder


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--records", help="customer records CSV (default: customer-records.csv in the ads folder)")
    p.add_argument("--my-count", type=float, help="your own count of results this week (leads, calls or sales you saw), set beside Meta's")
    p.add_argument("--week-start", help="Monday of the week to report, YYYY-MM-DD (default: last full week)")
    p.add_argument("--redraw", action="store_true", help="rebuild the newest report (or --week-start) from its saved numbers. No pull")
    a = p.parse_args(argv)
    client = folders.ads(a.client)
    if a.redraw:
        code, folder = redraw(client, a.week_start)
        if folder:
            print("Redrew %s from its saved numbers. Nothing was sent." % folder)
        return code
    env = m.read_env(folders.env_folder(a.client))
    if not env.get("META_ACCESS_TOKEN") or not env.get("META_AD_ACCOUNT_ID"):
        print("META_ACCESS_TOKEN and META_AD_ACCOUNT_ID must both be set in .env (names only shown, never values).",
              file=sys.stderr)
        return 2
    act = env["META_AD_ACCOUNT_ID"] if env["META_AD_ACCOUNT_ID"].startswith("act_") else "act_" + env["META_AD_ACCOUNT_ID"]
    api = m.MetaReadOnly(env["META_ACCESS_TOKEN"], env.get("META_API_VERSION") or m.DEFAULT_VERSION, env.get("META_APP_SECRET", ""))
    try:
        ws = date.fromisoformat(a.week_start) if a.week_start else None
    except ValueError:
        print("--week-start must look like 2026-12-07", file=sys.stderr)
        return 2
    code, folder = run(client, api, act, a.records, ws, my_count=a.my_count)
    if folder:
        print("Wrote %s/{numbers.json,report.md,report.html,report.csv,email-draft.txt}. Nothing was sent." % folder)
    return code


if __name__ == "__main__":
    sys.exit(main())
