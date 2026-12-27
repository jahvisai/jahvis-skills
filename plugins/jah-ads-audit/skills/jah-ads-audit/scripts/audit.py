#!/usr/bin/env python3
"""Audit a Meta ad account from read-only data and write the audit files.

  python3 audit.py --folder .                      # pull now (GET only), then write the files (--client . works the same)
  python3 audit.py --folder . --raw raw/           # use data saved by pull_account.py --out raw/

Works for your own business or a client. Writes, inside the ads folder (in a staged folder, 1-research/account/):
  reference/audit-YYYY-MM-DD.md   the readable audit
  reference/numbers.json          every number, with a number Meta did not return as null ("not returned")
  reference/ad-strategy-reference.md (in a staged folder, 1-research/ad-strategy-reference.md)
Reads (all optional): kpis.json, advertiser.json (or an old client.json). Nothing is changed in Meta.
Exit codes: 0 audit written, 1 a core read failed (nothing written), 2 missing key, old rules in kpis.json or bad arguments.
Honesty rules: missing is "no data", never 0. Too little spend means "wait", never a verdict. Results are counted by one
event: the goal event from --goal-event, kpis.json (goal_event) or the facts file (goal.result).
Spend by country and by placement is shown when Meta sends it, and spend outside the countries named in kpis.json or
advertiser.json ("countries") is flagged.
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ad_rules  # noqa: E402
import advertiser  # noqa: E402
import breakdowns  # noqa: E402
import metaapi as m  # noqa: E402
import pull_account as pa  # noqa: E402

NO = "no data"        # a verdict or a section with nothing to judge
NR = "not returned"   # a number Meta did not send. Never shown as 0
ACCOUNT_STATUS = {1: "active", 2: "disabled", 3: "unsettled (a payment is due)", 7: "in risk review",
                  8: "settling a payment", 9: "in a grace period", 100: "pending closure", 101: "closed"}
WEBSITE_GOALS = {"lead", "purchase", "complete_registration", "schedule", "contact", "subscribe", "add_to_cart"}
PIXEL_EVENT = {"lead": "Lead", "purchase": "Purchase", "complete_registration": "CompleteRegistration",
               "schedule": "Schedule", "contact": "Contact", "subscribe": "Subscribe", "add_to_cart": "AddToCart"}
# Meta's custom_event_type name for each goal action
EVENT_TYPE = {k: v.upper() if k != "complete_registration" else "COMPLETE_REGISTRATION"
              for k, v in PIXEL_EVENT.items()}
EVENT_TYPE["add_to_cart"] = "ADD_TO_CART"
WEAK_GOALS = {"REACH", "IMPRESSIONS", "LINK_CLICKS", "LANDING_PAGE_VIEWS", "POST_ENGAGEMENT", "THRUPLAY"}
EXPECTED_OBJECTIVE = {"lead": "OUTCOME_LEADS", "purchase": "OUTCOME_SALES", "link_click": "OUTCOME_TRAFFIC",
                      "landing_page_view": "OUTCOME_TRAFFIC"}
ISSUE_STATUSES = {"DISAPPROVED", "WITH_ISSUES"}
GONE = {"DELETED", "ARCHIVED"}
WEEKLY_RESULTS = 50  # Meta's learning phase idea: about 50 results in a week
MIN_IMPRESSIONS = 1000
SEV = {"high": 0, "medium": 1, "low": 2}

CANNOT_SEE = [
    "Whether the leads or sales are real: only your own customer records show that.",
    "Your website and landing page: speed, wording, whether the form works. A tracking test covers the form path.",
    "Whether the Conversions API (the server copy of your events) is sending: check Events Manager.",
    "Event match quality and domain verification: both live in Events Manager and Business Settings.",
    "Who has access to the account, and what Account Quality says about policy problems: check Business Settings.",
    "Which attribution setting Meta counts results with: the audit lists what each ad set stores. Confirm it in Ads Manager.",
    "Anything older than 37 months, and anything the access key is not allowed to read (listed under Read errors).",
    "Creative quality: whether an ad is good. The audit only sees how it delivered.",
]


def facts(client: Path) -> dict:
    """advertiser.json (or an old client.json), or {} when there is none or it cannot be read."""
    try:
        return advertiser.load(advertiser.locate(client), required=False)
    except advertiser.AdvertiserError:
        return {}


def load_cfg(client: Path, goal_arg, target_arg=None):
    kpis = m.load_json(advertiser.locate(client).file("kpis.json"), {}) or {}
    info = facts(client)
    goal_text = goal_arg or kpis.get("goal_event") or (info.get("goal") or {}).get("result")
    rules, sources, why = ad_rules.load_rules({**kpis, "goal_event": goal_text})
    if why:
        return {"error": why}
    return {
        "goal_text": goal_text,
        "rules": rules, "rules_from": sources,
        "target": target_arg if target_arg is not None else kpis.get("target_cost_per_result"), "max_cost": kpis.get("max_cost_per_result"),
        "kpis_found": bool(kpis),
        "own": bool(info.get("_source")) and advertiser.is_own(info),
        "countries": breakdowns.named_countries(kpis, info),
    }


def cents(v):
    n = m.num(v)
    return None if n is None else round(n / 100, 2)


def row_stats(row, action):
    """One insights row -> numbers. None when the base is missing or zero."""
    spend, imp = m.num(row.get("spend")), m.num(row.get("impressions"))
    clicks = m.num(row.get("inline_link_clicks"))
    res = m.action_value(row, action) if action else None
    return {"spend": spend, "impressions": imp, "frequency": m.num(row.get("frequency")), "results": res,
            "link_clicks": clicks,
            "link_ctr_pct": round(clicks / imp * 100, 2) if clicks is not None and imp else None,
            "cost_per_result": round(spend / res, 2) if spend is not None and res else None}


def days_between(first, today_iso):
    return (date.fromisoformat(today_iso) - date.fromisoformat(first[:10])).days if first else None


def judge(spend, results, target, rules, days_live=None, days_since_edit=None, target_is_own_average=False):
    """(call, why) for one ad, by the shared rule. Never guesses: "no data" and "no target set" are answers too."""
    if results is None:
        return "no data", "results are no data"
    if target is None or (target_is_own_average and results):
        return "no target set", "kpis.json has no target_cost_per_result"
    return ad_rules.judge(spend, results, target, rules, days_live=days_live, days_since_edit=days_since_edit)


def group(rows_, key_fields, action):
    """Sum insights rows by id. Frequency cannot be added, so it is left out at group level."""
    g = defaultdict(lambda: {"spend": 0.0, "impressions": 0.0, "results": None, "name": None, "n": 0})
    for r in rows_:
        a = g[r.get(key_fields[0])]
        a["name"], a["n"] = r.get(key_fields[1]), a["n"] + 1
        a["spend"] += m.num(r.get("spend")) or 0.0
        a["impressions"] += m.num(r.get("impressions")) or 0.0
        v = m.action_value(r, action) if action else None
        if v is not None:
            a["results"] = (a["results"] or 0.0) + v
    return g


class Findings:
    def __init__(self):
        self.items = []

    def add(self, fid, section, sev, title, evidence, fix, owner, minutes, spend=None):
        self.items.append({"id": fid, "section": section, "severity": sev, "title": title, "evidence": evidence,
                           "fix": fix, "owner": owner, "minutes": minutes, "minutes_kind": "estimate",
                           "spend_involved": spend})

    def ranked(self):
        order = sorted(self.items, key=lambda f: (SEV[f["severity"]], -(f["spend_involved"] or 0)))
        for i, f in enumerate(order, 1):
            f["rank"] = i
        return order


def analyze(raw: dict, cfg: dict, today_iso: str) -> dict:
    F = Findings()
    errors = {k: v["error"] for k, v in raw.items() if isinstance(v, dict) and "error" in v}
    action, how = m.goal_action(cfg["goal_text"])
    acct = raw["account"] if not m.failed(raw["account"]) else {}
    camps, sets, ads = (m.rows(raw[k]) for k in ("campaigns", "adsets", "ads"))
    ok = lambda k: not m.failed(raw.get(k))
    ins30 = m.rows(raw["ins_30d_ad"])
    empty = ok("campaigns") and not camps and ok("adsets") and not sets and ok("ads") and not ads
    cur = acct.get("currency") or ""

    # ---- 1. Setup
    status = acct.get("account_status")
    cap_raw = m.num(acct.get("spend_cap"))
    setup = {"account_id": acct.get("id"), "name": acct.get("name"), "currency": acct.get("currency"),
             "timezone": acct.get("timezone_name"), "status_code": status,
             "status": ACCOUNT_STATUS.get(status, "code %s" % status) if status is not None else NO,
             "payment_method_listed": (bool(acct.get("funding_source")) if ok("account") else None),
             "spend_cap": cents(cap_raw) if (cap_raw or 0) > 0 else None,
             "amount_spent": cents(acct.get("amount_spent")),
             "pages_connected": (len(m.rows(raw["pages"])) if ok("pages") else None),
             "changes_last_30d": (len(m.rows(raw["activities"])) if ok("activities") else None),
             "change_types": dict(Counter(a.get("event_type") for a in m.rows(raw.get("activities", {}))).most_common(8))}
    if ok("account"):
        if status != 1:
            F.add("S1", "setup", "high", "Account is not active: %s" % setup["status"],
                  "account_status %s, disable_reason %s" % (status, acct.get("disable_reason")),
                  "Open Ads Manager > Account Quality and Billing and clear what Meta lists.", "You", 20)
        if not acct.get("funding_source"):
            F.add("S2", "setup", "medium", "Meta did not list a payment method on this account",
                  "funding_source is empty (an access key without billing rights can also show this)",
                  "Open Billing in Ads Manager. If no card is there, add one: ads cannot run without it.", "Client", 10)
        cap, spent = setup["spend_cap"], setup["amount_spent"]
        if cap is None:
            F.add("S3", "setup", "low", "No account spending limit is set",
                  "spend_cap is 0 or empty", "Optional safety net: set a lifetime limit in Billing settings.", "You", 5)
        elif spent is not None and spent >= 0.8 * cap:
            F.add("S4", "setup", "medium", "%d%% of the spending limit is used" % round(spent / cap * 100),
                  "spent %s of %s %s" % (spent, cap, cur), "Raise the limit or ads stop at the cap.", "Client", 10)
    if ok("pages") and not m.rows(raw["pages"]):
        F.add("S5", "setup", "medium", "No Facebook Page is available to advertise from",
              "promote_pages returned nothing", "Share a Page with the ad account in Business Settings.", "Client", 15)

    # ---- 2. Tracking
    pixels = m.rows(raw["pixels"]) if ok("pixels") else None
    events = {}
    for pid, d in (raw.get("pixel_events") or {}).items():
        if m.failed(d):
            events[pid] = None
            continue
        c = Counter()
        for h in m.rows(d):
            for e in h.get("data", []):
                c[e.get("value")] += int(e.get("count") or 0)
        events[pid] = dict(c)
    seen = set()
    for c in events.values():
        seen |= set((c or {}).keys())
    readable = events and not all(v is None for v in events.values())
    tracking = {"pixels": None if pixels is None else [
        {"id": p.get("id"), "name": p.get("name"), "last_fired": p.get("last_fired_time")} for p in pixels],
        "events_last_7d": dict(sum((Counter(v or {}) for v in events.values()), Counter())) if readable else None,
        "goal_action": action, "goal_source": how,
        "ad_set_event_types": dict(Counter((s.get("promoted_object") or {}).get("custom_event_type")
                                           for s in sets if (s.get("promoted_object") or {}).get("custom_event_type"))),
        "attribution_settings": dict(Counter(json.dumps(s.get("attribution_spec"), sort_keys=True)
                                             for s in sets if s.get("attribution_spec")))}
    uses_pixel_events = any((s.get("promoted_object") or {}).get("pixel_id") for s in sets)
    active_sets = [s for s in sets if s.get("effective_status") == "ACTIVE"]
    if pixels is not None and not pixels:
        sev = "high" if uses_pixel_events or (action in WEBSITE_GOALS and active_sets) else "medium"
        F.add("T1", "tracking", sev, "This ad account has no pixel", "adspixels returned nothing",
              "Create the pixel and install it. Not needed for Instant Form or message goals, needed for website goals.",
              "You", 45)
    for p in pixels or []:
        lf = p.get("last_fired_time")
        if not lf:
            F.add("T2", "tracking", "high" if active_sets else "medium", "Pixel '%s' has never fired" % p.get("name"),
                  "last_fired_time is empty",
                  "Install the pixel on the site, then reload a page and check Events Manager.", "You", 30)
        elif lf[:10] < m.day(date.fromisoformat(today_iso), 7) and active_sets:
            F.add("T2", "tracking", "high", "Pixel '%s' last fired %s, over 7 days ago" % (p.get("name"), lf[:10]),
                  "last_fired_time %s" % lf, "The site tag may have been removed. Test it, then fix.", "You", 30)
    if action in WEBSITE_GOALS and pixels and readable:
        want = PIXEL_EVENT[action]
        if want not in seen:
            F.add("T3", "tracking", "high", "The goal event '%s' was not seen by the pixel in the last 7 days" % want,
                  "events seen: %s" % (", ".join(sorted(x for x in seen if x)) or "none"),
                  "Run a tracking test (one real test lead) before spending more. Results below cannot be trusted.",
                  "You", 60)
    if action in EVENT_TYPE:
        wrong = [s for s in active_sets if (s.get("promoted_object") or {}).get("custom_event_type")
                 not in (None, EVENT_TYPE[action])]
        if wrong:
            F.add("T4", "tracking", "medium", "%d active ad set(s) optimize for a different event than the goal" % len(wrong),
                  "; ".join("%s: %s" % (s.get("name"), s["promoted_object"]["custom_event_type"]) for s in wrong[:5]),
                  "Make a new ad set that optimizes for %s (do not edit the live one)." % EVENT_TYPE[action], "You", 20)
    if len(tracking["attribution_settings"]) > 1:
        F.add("T5", "tracking", "low", "Ad sets use different attribution settings",
              "%d different settings" % len(tracking["attribution_settings"]),
              "Results are not like for like across these ad sets. Confirm in Ads Manager.", "You", 10)

    # ---- 3. Structure
    delivered_camp = {r.get("campaign_id") for r in ins30 if (m.num(r.get("impressions")) or 0) > 0}
    structure = {"campaigns": len(camps) if ok("campaigns") else None, "ad_sets": len(sets) if ok("adsets") else None,
                 "ads": len(ads) if ok("ads") else None,
                 "campaign_status": dict(Counter(c.get("effective_status") for c in camps)),
                 "ad_set_status": dict(Counter(s.get("effective_status") for s in sets)),
                 "ad_status": dict(Counter(a.get("effective_status") for a in ads)),
                 "objectives": dict(Counter(c.get("objective") for c in camps)),
                 "newest_ad": max([a.get("created_time", "")[:10] for a in ads], default=None) or None}
    if ok("campaigns") and ok("ins_30d_ad"):
        idle = [c for c in camps if c.get("effective_status") == "ACTIVE" and c.get("id") not in delivered_camp]
        structure["active_without_delivery"] = [c.get("name") for c in idle]
        if idle:
            F.add("C1", "structure", "medium", "%d active campaign(s) delivered nothing in the window" % len(idle),
                  ", ".join(c.get("name", "?") for c in idle[:5]),
                  "Check start dates, budgets and approval. Pause the ones you no longer want.", "You", 15)
    exp = EXPECTED_OBJECTIVE.get(action)
    if exp:
        spendy = {r.get("campaign_id") for r in ins30 if (m.num(r.get("spend")) or 0) > 0}
        off = [c for c in camps if c.get("id") in spendy and c.get("objective") not in (None, exp)]
        if off:
            F.add("C2", "structure", "medium", "%d campaign(s) that spent do not use the %s objective" % (len(off), exp),
                  ", ".join("%s (%s)" % (c.get("name"), c.get("objective")) for c in off[:5]),
                  "Meta optimizes for the campaign objective. Build a new campaign for the goal.", "You", 30)
    if action in WEBSITE_GOALS:
        weak = [s for s in active_sets if s.get("optimization_goal") in WEAK_GOALS]
        if weak:
            F.add("C3", "structure", "medium", "%d active ad set(s) optimize for clicks or reach, not the goal" % len(weak),
                  ", ".join("%s (%s)" % (s.get("name"), s.get("optimization_goal")) for s in weak[:5]),
                  "Click-optimized ads find people who click, not people who become leads. Rebuild for the goal event.",
                  "You", 30)
    if exp and ok("campaigns") and camps:
        aimed = [c for c in camps if c.get("objective") == exp]
        structure["campaigns_aimed_at_goal"] = len(aimed)
        if not aimed:
            F.add("C5", "structure", "high", "0 of %d campaigns use the %s objective, the one that fits the goal" % (len(camps), exp),
                  "objectives in the account: %s" % (", ".join("%s %s" % kv for kv in structure["objectives"].items()) or "none"),
                  "Meta finds people for the campaign objective, so none of these campaigns look for your goal. "
                  "Build one new campaign with the %s objective, paused until you check it." % exp, "You", 30)
    used = pa.interest_names(sets)
    chk = raw.get("interest_check")
    structure["retired_interests"] = [] if not used else (None if chk is None or m.failed(chk) else sorted(
        used.get(str(i.get("id")), str(i.get("name") or i.get("id"))) for i in m.rows(chk) if i.get("valid") is False))
    dead = {str(i.get("id")) for i in m.rows(chk)} if used and chk and not m.failed(chk) else set()
    dead = {d for d in dead if any(str(i.get("id")) == d and i.get("valid") is False for i in m.rows(chk))}
    if dead:
        hit = [x for x in sets if x.get("effective_status") not in GONE and dead & set(pa.interest_names([x]))]
        structure["ad_sets_using_retired_interests"] = len(hit)
        if hit:
            F.add("C6", "structure", "medium", "%d ad set(s) target interests Meta has retired" % len(hit),
                  "retired: %s" % ", ".join(structure["retired_interests"][:6]),
                  "Retired interests stop reaching anyone. Make a new ad set without them (do not edit a live one).",
                  "You", 20)
    aud_rows = m.rows(raw["audiences"]) if ok("audiences") and "audiences" in raw else None
    saved = len(m.rows(raw["saved_audiences"])) if ok("saved_audiences") and "saved_audiences" in raw else None
    structure["audiences"] = None if aud_rows is None else {
        "custom": sum(1 for x in aud_rows if x.get("subtype") != "LOOKALIKE"),
        "lookalike": sum(1 for x in aud_rows if x.get("subtype") == "LOOKALIKE"), "saved": saved,
        "ad_sets_excluding_someone": sum(1 for x in sets if (x.get("targeting") or {}).get("excluded_custom_audiences"))}
    if aud_rows is not None and not aud_rows and saved == 0:
        F.add("C7", "structure", "medium", "No custom, lookalike or saved audiences in the account",
              "customaudiences and saved_audiences both returned nothing",
              "Without them you cannot leave out current customers or show ads again to people who visited. "
              "Upload a customer list and make a website visitors audience.", "You", 30)
    live_ads = Counter(a.get("adset_id") for a in ads if a.get("effective_status") == "ACTIVE")
    single = [s for s in active_sets if live_ads.get(s.get("id")) == 1]
    structure["ad_sets_with_one_live_ad"] = len(single)
    if single:
        F.add("C4", "structure", "low", "%d active ad set(s) have only one live ad" % len(single),
              ", ".join(s.get("name", "?") for s in single[:5]),
              "Our rule of thumb: give Meta a few different ads to choose from (a new angle, not a small tweak).",
              "You", 30)

    # ---- 4. Spend with no results
    win = "%s to %s" % tuple(raw["dates"]["window"])
    total_res = None
    if action and ins30:
        vals = [m.action_value(r, action) for r in ins30]
        total_res = None if all(v is None for v in vals) else sum(v or 0 for v in vals)
    total_spend = round(sum(m.num(r.get("spend")) or 0 for r in ins30), 2) if ok("ins_30d_ad") else None
    rules = cfg["rules"]
    ref, ref_from = cfg["target"], "target_cost_per_result in kpis.json"
    if ref is None and total_res and total_res >= rules["keep_min_results"] and total_spend:
        ref, ref_from = round(total_spend / total_res, 2), "this account's own average cost per result"
    spend_sec = {"window": win, "total_spend": total_spend, "total_results": total_res, "goal_action": action,
                 "reference_cost": ref, "stop_line": ad_rules.stop_line(ref, 0, rules) if ref is not None else None,
                  "reference_from": ref_from if ref is not None else None, "items": [],
                 "results_note": None, "spent_on_ads_with_no_results": None}
    if not action:
        spend_sec["results_note"] = "No goal event is set, so results are no data. Set goal_event in kpis.json."
    elif ok("ins_30d_ad") and ins30 and total_res is None:
        spend_sec["results_note"] = "Meta returned no action counts at all."
    elif ok("ins_30d_ad") and ins30 and total_res == 0:
        total_res = None  # event never recorded: cannot tell "no one converted" from "tracking is off"
        spend_sec["total_results"] = None
        spend_sec["results_note"] = ("The event '%s' was recorded 0 times in the whole account. That is either no "
                                     "conversions or no tracking. Results are treated as no data until tracking is proven." % action)
    if ok("ins_30d_ad") and ins30:
        spent_nothing = 0.0
        made = {a.get("id"): a.get("created_time") for a in ads}
        edits = {s.get("id"): m.num((s.get("learning_stage_info") or {}).get("last_sig_edit_ts")) for s in sets}
        for r in sorted(ins30, key=lambda r: -(m.num(r.get("spend")) or 0)):
            st = row_stats(r, action)
            res = st["results"] if total_res is not None else None
            edit = edits.get(r.get("adset_id"))
            v, why = judge(st["spend"], res, ref, rules, days_between(made.get(r.get("ad_id")), today_iso),
                           days_between(datetime.fromtimestamp(edit, timezone.utc).date().isoformat(), today_iso) if edit else None,
                           cfg["target"] is None)
            spend_sec["items"].append({"ad_id": r.get("ad_id"), "ad": r.get("ad_name"), "ad_set": r.get("adset_name"),
                                       "campaign": r.get("campaign_name"), "spend": st["spend"], "results": res,
                                       "cost_per_result": st["cost_per_result"] if res else None, "verdict": v, "why": why})
            if v == "stop" and res == 0:
                spent_nothing += st["spend"] or 0
        if total_res is not None:
            spend_sec["spent_on_ads_with_no_results"] = round(spent_nothing, 2)
        bad = [i for i in spend_sec["items"] if i["verdict"] == "stop" and i["results"] == 0]
        if bad:
            F.add("P1", "spend", "high", "%d ad(s) spent %.2f %s with no results" % (len(bad), spent_nothing, cur),
                  "each spent at least %g (%g x %s); window %s; late results may be missing" % (spend_sec["stop_line"], rules["stop_base_multiple"], spend_sec["reference_from"], win),
                  "Pause these after checking tracking works (see Tracking). Do not delete them: keep the record.",
                  "You", 15, spent_nothing)
        over = [i for i in spend_sec["items"] if i["verdict"] == "stop" and i["results"]]
        if over:
            F.add("P2", "spend", "medium", "%d ad(s) with results spent past their stop line" % len(over),
                  "; ".join("%s: %s" % (i["ad"], i["why"]) for i in over[:5]) + "; late results may be missing",
                  "Pause or replace them.", "You", 15,
                  sum(i["spend"] or 0 for i in over))

    # ---- 5. Ad fatigue
    last = {r.get("ad_id"): r for r in m.rows(raw["ins_last14_ad"])}
    prev = {r.get("ad_id"): r for r in m.rows(raw["ins_prev14_ad"])}
    week = {r.get("ad_id"): m.num(r.get("frequency")) for r in m.rows(raw.get("ins_last7_ad"))}
    fat = []
    thr = rules["fatigue_frequency"]
    if ok("ins_last14_ad"):
        for aid, r in last.items():
            a = row_stats(r, action)
            b = row_stats(prev[aid], action) if aid in prev else None
            entry = {"ad_id": aid, "ad": r.get("ad_name"), "frequency_7d": week.get(aid), "frequency_14d": a["frequency"],
                     "link_ctr_now": a["link_ctr_pct"], "link_ctr_before": b["link_ctr_pct"] if b else None,
                     "cost_per_result_now": a["cost_per_result"], "cost_per_result_before": b["cost_per_result"] if b else None}
            if (a["impressions"] or 0) < MIN_IMPRESSIONS:
                entry["verdict"] = "no verdict (under %d impressions)" % MIN_IMPRESSIONS
            else:
                # the audit reads 28 days, so it never sees the ad's first week and cannot call an ad tired by itself
                is_tired, why = ad_rules.tired(week.get(aid), None, a["link_ctr_pct"], entry["cost_per_result_before"],
                                               entry["cost_per_result_now"], rules)
                entry["verdict"] = "no data" if week.get(aid) is None else ("not tired" if is_tired is False else why)
            fat.append(entry)
        maybe = [e for e in fat if e["verdict"].startswith("not enough data")]
        if maybe:
            F.add("A1", "fatigue", "low", "%d ad(s) may be getting tired. There is not enough data to say" % len(maybe),
                  "; ".join("%s: frequency %s in the last 7 days" % (e["ad"], e["frequency_7d"]) for e in maybe[:5]),
                  "Save the weekly report each week. The weekly decisions then compare the link CTR with the ad's first week.", "You", 10)
    fatigue = {"frequency_limit": thr, "limit_from": cfg["rules_from"]["fatigue_frequency"],
               "compare": "last 14 days against the 14 days before", "ads": fat}

    # ---- 6. Delivery limits
    delivery = {"learning_limited_ad_sets": [], "ad_sets_with_issues": [], "ads_with_issues": [], "budget_checks": [], "planned_budget_checks": []}
    for s in sets:
        st = (s.get("learning_stage_info") or {}).get("status")
        if st == "FAIL" and s.get("effective_status") == "ACTIVE":
            delivery["learning_limited_ad_sets"].append(s.get("name"))
        if s.get("effective_status") in ISSUE_STATUSES or s.get("issues_info"):
            delivery["ad_sets_with_issues"].append(s.get("name"))
    for a in ads:
        if a.get("effective_status") in ISSUE_STATUSES or a.get("issues_info"):
            delivery["ads_with_issues"].append({"ad": a.get("name"), "status": a.get("effective_status")})
    if delivery["learning_limited_ad_sets"]:
        F.add("D1", "delivery", "medium", "%d ad set(s) are learning limited" % len(delivery["learning_limited_ad_sets"]),
              ", ".join(delivery["learning_limited_ad_sets"][:5]),
              "Meta says an ad set is learning limited when it is unlikely to get about 50 results in the week after "
              "its last significant edit, and that this is not a penalty. Fewer ad sets, a bigger budget, a wider audience or an event that happens more often help.", "You", 30)
    if delivery["ads_with_issues"]:
        F.add("D2", "delivery", "high", "%d ad(s) are disapproved or have issues" % len(delivery["ads_with_issues"]),
              ", ".join("%s (%s)" % (x["ad"], x["status"]) for x in delivery["ads_with_issues"][:5]),
              "Open the ad in Ads Manager, read Meta's reason, edit or replace it.", "You", 20)
    by_set = group(ins30, ("adset_id", "adset_name"), action)
    if total_res is not None:
        for s in active_sets:
            b = cents(s.get("daily_budget"))
            g = by_set.get(s.get("id"))
            if b is None or not g or g["results"] is None or g["results"] < rules["keep_min_results"] or not g["spend"]:
                delivery["budget_checks"].append({"ad_set": s.get("name"), "daily_budget": b,
                                                  "verdict": "no verdict (budget not set on the ad set, or too few results)"})
                continue
            cpr = g["spend"] / g["results"]
            need = round(cpr * 50 / 7, 2)  # our math from Meta's 'about 50 results in a week'
            delivery["budget_checks"].append({"ad_set": s.get("name"), "daily_budget": b, "cost_per_result": round(cpr, 2),
                                              "daily_budget_for_50_a_week": need,
                                              "verdict": "enough" if b >= need else "too small"})
        small = [c for c in delivery["budget_checks"] if c["verdict"] == "too small"]
        if small:
            F.add("D3", "delivery", "low", "%d ad set budget(s) are too small to reach 50 results a week" % len(small),
                  "; ".join("%s: %s a day, needs %s" % (c["ad_set"], c["daily_budget"], c["daily_budget_for_50_a_week"])
                            for c in small[:4]),
                  "Our math: cost per result x 50 / 7. Raise the budget, or run fewer ad sets.", "Client", 10)

    tgt = cfg["target"]
    delivery["planned_budget_target"] = tgt
    if tgt and ok("adsets") and sets:
        need = round(tgt * WEEKLY_RESULTS / 7, 2)  # our math: target x 50 / 7
        cbudget = {c.get("id"): cents(c.get("daily_budget")) for c in camps}
        for x in sets:
            if x.get("effective_status") in GONE:
                continue
            b = cents(x.get("daily_budget")) or cbudget.get(x.get("campaign_id"))
            if b is None:
                continue
            delivery["planned_budget_checks"].append({"ad_set": x.get("name"), "daily_budget": b,
                                                      "needed_for_50_a_week": need,
                                                      "verdict": "enough" if b >= need else "too small"})
        small = [c for c in delivery["planned_budget_checks"] if c["verdict"] == "too small"]
        if small:
            F.add("D4", "delivery", "medium", "%d ad set(s) have a daily budget too small for about 50 results a week" % len(small),
                  "at a target of %g per result you need about %g a day; %s" % (tgt, need, "; ".join(
                      "%s: %g a day" % (c["ad_set"], c["daily_budget"]) for c in small[:4])),
                  "Our math: target x 50 / 7. Raise the budget, or put the money into fewer ad sets.", "Client", 10)
    if empty:
        F.add("N1", "setup", "low", "The account has no campaigns, ad sets or ads yet",
              "campaigns, ad sets and ads all returned empty",
              "This is a setup-only audit. Fix the setup and tracking items, then build the first campaign (paused).",
              "You", 5)

    split = breakdowns.summarize(raw, cfg.get("countries") or [])
    if split["outside_named"]:
        F.add("D9", "delivery", "medium", "Spend went to countries you did not name",
              ", ".join("%s %s" % (o["country"], money(o["spend"], cur)) for o in split["outside_named"]),
              "Open each ad set's Locations and remove the countries you do not sell to.", "You", 10, split["outside_spend"])

    def status_of(sec, have_data):
        fs = [f for f in F.items if f["section"] == sec]
        if not have_data:
            return NO
        if any(f["severity"] in ("high", "medium") for f in fs):
            return "needs fixing"
        return "minor items only" if fs else "no problems found"
    have = {"setup": ok("account"), "tracking": ok("pixels"), "structure": ok("campaigns") and not empty,
            "spend": ok("ins_30d_ad") and bool(ins30), "fatigue": ok("ins_last14_ad") and bool(last),
            "delivery": ok("adsets") and not empty}
    statuses = {k: ("not applicable (no campaigns yet)" if empty and k in ("structure", "spend", "fatigue", "delivery")
                    else status_of(k, v)) for k, v in have.items()}
    return {"generated": today_iso, "empty_account": empty,
            "goal": {"text": cfg["goal_text"], "action_type": action, "how": how},
            "rules": {"whose": "our starting rules, not Meta's", **rules, "rules_from": cfg["rules_from"],
                      "target_cost_per_result": cfg["target"], "max_cost_per_result": cfg["max_cost"],
                      "kpis_found": cfg["kpis_found"]},
            "dates": raw["dates"], "setup": setup, "tracking": tracking, "structure": structure,
            "spend": spend_sec, "fatigue": fatigue, "delivery": delivery, "section_status": statuses,
            "spend_split": split,
            "fix_list": [dict(f, owner="You") if cfg.get("own") and f["owner"] == "Client" else f for f in F.ranked()],
            "read_errors": errors, "cannot_see": CANNOT_SEE}


def money(v, cur=""):
    return NR if v is None else ("%s %s" % ("{:,.2f}".format(v), cur)).strip()


def tally(d):
    return ", ".join("%s %s" % (k, v) for k, v in d.items()) or NR


def count(v):
    return NR if v is None else "%g" % v


def to_markdown(n: dict) -> str:
    a, cur = n["setup"], n["setup"].get("currency") or ""
    L = ["# Ad account audit, %s" % n["generated"], "",
         "Account: %s (%s). Time zone: %s. Window: %s to %s." % (
             a.get("name") or NR, a.get("account_id") or NR, n["dates"].get("timezone") or NR,
             n["dates"]["window"][0], n["dates"]["window"][1]), "",
         "Read this first: **no data** means the audit could not see it. It never means zero. "
         "An ad that is under its stop line gets **wait**, not a verdict.", ""]
    g = n["goal"]
    L += ["Result counted: **%s** (%s)." % (g["action_type"] or NR, g["how"]), ""]
    if n["empty_account"]:
        L += ["**This account has no campaigns yet, so this is a setup check only.**", ""]
    ru = n["rules"]
    L += ["Rules used in this audit (**our starting rules, not Meta's**): stop an ad when it spent %g x the target plus %g x the target for each "
          "result. Wait until it ran %g days, and 7 days after an edit. Keep it at %g results or more, at %g x the target or less. Raise an ad set at "
          "%g results in %g days, at or under target." % (
              ru["stop_base_multiple"], ru["stop_per_result_multiple"], ru["min_days"], ru["keep_min_results"], ru["keep_multiple"],
              ru["scale_min_results"], ru["scale_window_days"]), "",
          "The audit uses totals for the window, so late results may be missing.", ""]
    names = {"setup": "Setup", "tracking": "Tracking", "structure": "Structure", "spend": "Spend with no results",
             "fatigue": "Ad fatigue", "delivery": "Delivery limits"}
    L += ["## Status by section", ""] + ["- **%s:** %s" % (names[k], v) for k, v in n["section_status"].items()] + [""]
    L += ["## 1. Setup", "", "- Status: %s" % a["status"],
          "- Payment method listed: %s" % (NR if a["payment_method_listed"] is None else a["payment_method_listed"]),
          "- Spending limit: %s; spent so far: %s" % (money(a["spend_cap"], cur) if a["spend_cap"] else "none set",
                                                      money(a["amount_spent"], cur)),
          "- Pages available to advertise from: %s" % (NR if a["pages_connected"] is None else a["pages_connected"]),
          "- Changes in the account history, last 30 days: %s" % (NR if a["changes_last_30d"] is None else a["changes_last_30d"]),
          ""]
    t = n["tracking"]
    L += ["## 2. Tracking", ""]
    if t["pixels"] is None:
        L += ["- Pixels: %s" % NR]
    elif not t["pixels"]:
        L += ["- Pixels: none on this account"]
    else:
        L += ["- Pixel %s: last fired %s" % (p["name"], p["last_fired"] or "never") for p in t["pixels"]]
    ev = t["events_last_7d"]
    L += ["- Events seen in the last 7 days: %s" % (NR if ev is None else (", ".join("%s %s" % kv for kv in ev.items()) or "none")),
          "- Event the ad sets optimize for: %s" % (", ".join(t["ad_set_event_types"]) or NR),
          "- Attribution settings stored on ad sets: %s. Confirm in Ads Manager." % (len(t["attribution_settings"]) or NR), ""]
    s = n["structure"]
    L += ["## 3. Structure", "",
          "- Campaigns: %s, ad sets: %s, ads: %s" % tuple(NR if s[k] is None else s[k] for k in ("campaigns", "ad_sets", "ads")),
          "- Campaign status: %s" % tally(s["campaign_status"]), "- Objectives: %s" % tally(s["objectives"]),
          "- Newest ad made: %s" % (s["newest_ad"] or NR),
          "- Campaigns aimed at the goal: %s" % (NR if s.get("campaigns_aimed_at_goal") is None else s["campaigns_aimed_at_goal"]),
          "- Retired interests in use: %s" % (NR if s.get("retired_interests") is None else (", ".join(s["retired_interests"]) or "none")),
          "- Audiences: %s" % (NR if not s.get("audiences") else "%(custom)d custom, %(lookalike)d lookalike, %(saved)s saved; "
                               "%(ad_sets_excluding_someone)d ad set(s) leave someone out" % s["audiences"]), ""]
    sp = n["spend"]
    L += ["## 4. Spend with no results", "",
          "- Total spend in the window: %s; results counted: %s" % (
              money(sp["total_spend"], cur) if sp["items"] else "none (nothing delivered)", count(sp["total_results"]))]
    if sp.get("results_note"):
        L += ["- Note: %s" % sp["results_note"]]
    if sp.get("spent_on_ads_with_no_results") is not None:
        L += ["- Spent on ads with no results: %s (real spend; each ad spent at least %g, which is %g x %s)" % (
            money(sp["spent_on_ads_with_no_results"], cur), sp["stop_line"], n["rules"]["stop_base_multiple"], sp["reference_from"])]
    L += ["- %s: spend %s, results %s, **%s** (%s)" % (i["ad"], money(i["spend"]), count(i["results"]), i["verdict"], i["why"])
          for i in sp["items"][:10]]
    L += ["", "## 5. Ad fatigue", "",
          "Rule: an ad is tired when all 3 are true. Frequency of %s or more in the last 7 days (%s), link CTR down %g%% or more from its first "
          "week, and cost per result up %g%% or more on the 14 days before. The audit does not read the first week, so it never calls an ad tired by itself." % (
              n["fatigue"]["frequency_limit"], n["fatigue"]["limit_from"], n["rules"]["fatigue_ctr_drop_pct"], n["rules"]["fatigue_cost_rise_pct"])]
    L += ["- %s: frequency %s in 7 days, %s" % (e["ad"], count(e["frequency_7d"]), e["verdict"]) for e in n["fatigue"]["ads"][:10]] or ["- " + NR]
    d = n["delivery"]
    L += ["", "## 6. Delivery limits", "",
          "- Learning limited ad sets: %s" % (", ".join(d["learning_limited_ad_sets"]) or "none"),
          "- Ads disapproved or with issues: %d" % len(d["ads_with_issues"])]
    L += ["- Budget for 50 results a week, %s: %s" % (b["ad_set"], b["verdict"]) for b in d["budget_checks"][:6]]
    if d.get("planned_budget_target") is None:
        L += ["- Planned budget check: no target set (add target_cost_per_result to kpis.json or pass --target)"]
    L += ["- Planned budget, %s: %g a day, %s" % (b["ad_set"], b["daily_budget"], b["verdict"]) for b in d["planned_budget_checks"][:6]]
    L += ["", "## 7. Spend by country and placement", ""] + ["- " + x for x in breakdowns.lines(
        n.get("spend_split") or breakdowns.summarize({}, []), lambda v: money(v, a.get("currency") or ""))]
    L += ["", "## Ranked fix list", "", "Minutes are our estimates for one person who knows the account.", ""]
    if n["fix_list"]:
        L += ["%d. **%s** (%s). Evidence: %s. Fix: %s Owner: %s. About %d minutes (estimate)." % (
            f["rank"], f["title"], f["severity"], f["evidence"], f["fix"], f["owner"], f["minutes"]) for f in n["fix_list"]]
    else:
        L += ["No fixes found in what the audit could see. Read the next section."]
    L += ["", "## What this audit cannot see", ""] + ["- " + c for c in n["cannot_see"]]
    if n["read_errors"]:
        L += ["", "## Read errors", ""] + ["- %s: %s" % (k, v.get("message")) for k, v in n["read_errors"].items()]
    return "\n".join(L) + "\n"


NOTES = "## Your notes (kept between runs)"


def to_strategy(n: dict, old: str = "") -> str:
    """The file later ad skills read. Rewritten each run; the notes section is kept."""
    a, cur = n["setup"], n["setup"].get("currency") or ""
    sp, s = n["spend"], n["structure"]
    keep = [i for i in sp["items"] if i["verdict"] in ("keep", "scale")]
    stop = [i for i in sp["items"] if i["verdict"] == "stop"]
    L = ["# Ad strategy reference", "", "Updated by jah-ads-audit on %s. Read this before making or changing ads." % n["generated"], "",
         "## Account snapshot", "",
         "- Account: %s, status %s, currency %s" % (a.get("name") or NR, a["status"], cur or NR),
         "- Goal counted: %s. Target cost per result: %s" % (n["goal"]["action_type"] or NR, n["rules"]["target_cost_per_result"] or NR),
         "- Campaigns %s, ad sets %s, ads %s. Objectives: %s" % (s["campaigns"], s["ad_sets"], s["ads"], tally(s["objectives"])),
         "- Spend %s to %s: %s, results %s" % (n["dates"]["window"][0], n["dates"]["window"][1],
                                                money(sp["total_spend"], cur), count(sp["total_results"])), "",
         "## What works", ""]
    L += ["- %s (%s): %s results at %s each" % (i["ad"], i["ad_set"], count(i["results"]), money(i["cost_per_result"], cur))
          for i in keep[:8]] or ["- Nothing proven yet: no ad has enough results at or under target."]
    L += ["", "## What does not work", ""]
    L += ["- %s: spent %s, %s results (%s)" % (i["ad"], money(i["spend"], cur), count(i["results"]), i["why"]) for i in stop[:8]]
    L += ["- %s" % f["title"] for f in n["fix_list"] if f["section"] == "structure" and f["severity"] == "high"]
    if L[-1] == "":
        L += ["- Nothing flagged in this run."]
    L += ["", "## Open gaps", ""]
    L += ["- [ ] %s. Owner: %s. About %d minutes (estimate)." % (f["title"], f["owner"], f["minutes"]) for f in n["fix_list"]] or ["- None found."]
    L += ["- [ ] Check what the audit cannot see (see the audit file). Owner: You."]
    notes = old.split(NOTES, 1)[1].strip() if NOTES in old else "Write your own notes here. The audit keeps them."
    return "\n".join(L + ["", NOTES, "", notes]) + "\n"


def run(raw: dict, client: Path, goal_arg=None, target_arg=None):
    bad = [k for k in pa.CORE if m.failed(raw.get(k))]
    if bad:
        for k in bad:
            err = raw[k].get("error") if isinstance(raw.get(k), dict) else raw.get(k)
            print("CORE READ FAILED %s: %s" % (k, err), file=sys.stderr)
        print("Nothing was written: an audit built on a failed read would be a guess.", file=sys.stderr)
        return 1, None
    cfg = load_cfg(client, goal_arg, target_arg)
    if cfg.get("error"):
        print(cfg["error"] + " Nothing was written.", file=sys.stderr)
        return 2, None
    n = analyze(raw, cfg, raw["dates"]["today"])
    ws = advertiser.locate(client)
    ws.file("reference/numbers.json", create_parent=True).write_text(json.dumps(n, indent=1))
    ws.file("reference/audit-%s.md" % n["generated"]).write_text(to_markdown(n))
    path = ws.file("ad-strategy-reference.md" if ws.layout == "staged" else "reference/ad-strategy-reference.md", create_parent=True)
    path.write_text(to_strategy(n, path.read_text() if path.exists() else ""))
    return 0, n


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--raw", help="folder saved by pull_account.py --out; skips the pull")
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--goal-event", help="result to count, for example lead (overrides kpis.json)")
    p.add_argument("--target", type=float, help="target cost per result (overrides kpis.json)")
    a = p.parse_args(argv)
    client = Path(a.client)
    why = load_cfg(client, a.goal_event).get("error")
    if why:  # checked before the pull, so nobody waits for a run that cannot finish
        print(why + " Nothing was written.", file=sys.stderr)
        return 2
    if a.raw:
        raw = {f.stem: json.loads(f.read_text()) for f in Path(a.raw).glob("*.json")}
        if "dates" not in raw:
            print("The raw folder has no dates.json", file=sys.stderr)
            return 2
    else:
        raw = pa.pull_for_client(pa.env_folder(client), a.days)
        if raw is None:
            return 2
    code, n = run(raw, client, a.goal_event, a.target)
    if n:
        ws = advertiser.locate(client)
        print("Wrote %s and %s (%d fixes). Sections: %s" % (
            ws.file("reference/audit-%s.md" % n["generated"]), ws.file("reference/numbers.json"), len(n["fix_list"]), n["section_status"]))
    return code


if __name__ == "__main__":
    sys.exit(main())
