#!/usr/bin/env python3
"""The one rule that judges an ad. The audit, the weekly report and the weekly decisions all carry this same file.

These are our starting rules, not Meta's. T is target_cost_per_result.
  stop    counted spend reached 5 x T + 1.5 x T for each result. At T $20: $100 plus $30 a result.
  wait    under that line, live under 3 days, or edited under 7 days ago. New and edited ads wait even over the line.
          An ad with no result that has spent 2 x T is still a wait, with the words "watch it" in the reason.
  keep    20 results or more, at 1.2 x T or less.
  scale   an ad set with 30 results or more in 28 days, at T or less.
  tired   all 3: frequency of 3 in 7 days, link CTR down 20% from the first week, cost up 25% on the prior 14 days.
Every number comes from `rules` in kpis.json.

Why 5 x T and not 2 or 3: in a test of 200,000 made-up ads checked every day for 28 days, stopping at no result after
2 x T stopped 14 of every 100 good ads, and after 3 x T stopped 5 of every 100 good ads but only 22 of every 100 ads
that cost double. This line stops under 5 of every 100 good ads and 79 of every 100 that cost double.
"""
from __future__ import annotations

import re
from datetime import date, timedelta

DEFAULTS = {"stop_base_multiple": 5, "stop_per_result_multiple": 1.5, "watch_multiple": 2,
            "min_days": 3, "ignore_recent_days": 2,
            "keep_min_results": 20, "keep_multiple": 1.2, "scale_min_results": 30, "scale_window_days": 28,
            "scale_step_pct": 20, "scale_every_days": 7,
            "fatigue_frequency": 3, "fatigue_ctr_drop_pct": 20, "fatigue_cost_rise_pct": 25}
OLD_KEYS = ("min_results", "min_results_to_scale", "stop_spend_multiple")
SALES_IGNORE_DAYS = 3  # a sale shows up later than a lead
EDIT_WAIT_DAYS = 7     # an edit can send Meta back to learning
DEFAULT_SOURCE = "our default (estimate)"


def old_keys_message(rules):
    """Why a file made for the old rules is refused, or None."""
    old = [k for k in OLD_KEYS if k in rules]
    return ("kpis.json holds old rules (%s). The stop rule changed. Run jah-ads-kpis again to write the new ones."
            % ", ".join(old)) if old else None


def load_rules(kpis):
    """(rules, where each one came from, None), or (None, None, why). Old or bad rules are refused, never guessed."""
    given = (kpis or {}).get("rules") or {}
    if not isinstance(given, dict):
        return None, None, "kpis.json: rules must be an object."
    why = old_keys_message(given)
    if why:
        return None, None, why
    rules = dict(DEFAULTS)
    if re.search(r"sale|purchase|order", str((kpis or {}).get("goal_event") or "").lower()):
        rules["ignore_recent_days"] = SALES_IGNORE_DAYS
    for k in DEFAULTS:
        v = given.get(k)
        if v is None:
            continue
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0:
            return None, None, "kpis.json: rules.%s must be a number above 0." % k
        rules[k] = v
    return rules, {k: "kpis.json" if given.get(k) is not None else DEFAULT_SOURCE for k in DEFAULTS}, None


def stop_line(target, results, rules):
    """The spend at which an ad with this many results is stopped."""
    return round(target * (rules["stop_base_multiple"] + rules["stop_per_result_multiple"] * results), 2)


def counted(spend, results, daily, today, rules):
    """(spend, results, note). With daily rows, the newest days are left out of both, because late results are missing."""
    if not daily:
        return spend, results, "totals only, so late results may be missing"
    first_left_out = today - timedelta(days=rules["ignore_recent_days"])
    used = [d for d in daily if date.fromisoformat(d["date"]) < first_left_out]
    seen = [d["results"] for d in used if d.get("results") is not None]
    return (round(sum(d.get("spend") or 0 for d in used), 2), sum(seen) if seen else None,
            "the last %g days are left out" % rules["ignore_recent_days"])


def tired(frequency_7d, ctr_first_week, ctr_now, cost_before, cost_now, rules):
    """(True, False or None, why). None means not enough data. An ad is tired only when all 3 signs are there."""
    ctr_fell = None if not ctr_first_week or ctr_now is None else ctr_now <= ctr_first_week * (1 - rules["fatigue_ctr_drop_pct"] / 100)
    cost_rose = None if not cost_before or cost_now is None else cost_now >= cost_before * (1 + rules["fatigue_cost_rise_pct"] / 100)
    signs = {"frequency": None if frequency_7d is None else frequency_7d >= rules["fatigue_frequency"],
             "link CTR since the first week": ctr_fell, "cost against the prior 14 days": cost_rose}
    if False in signs.values():
        return False, "not tired"
    missing = [k for k, v in signs.items() if v is None]
    if missing:
        return None, "not enough data to call it tired (missing: %s)" % ", ".join(missing)
    return True, "each person saw it %.3g times in 7 days, link CTR fell from %.3g%% to %.3g%%, and cost per result rose from $%.2f to $%.2f" % (
        frequency_7d, ctr_first_week, ctr_now, cost_before, cost_now)


def judge(spend, results, target, rules, days_live=None, days_since_edit=None, level="ad", is_tired=False, campaign_budget=False):
    """(call, why). The call is stop, wait, keep, scale or tired. `level` is ad, ad set or campaign."""
    if spend is None or results is None:
        return "wait", "no data for spend or results, so no verdict"
    if not target:
        return "wait", "no target cost, so no verdict"
    so_far = "$%s spent on %g results" % ("{:,.2f}".format(spend), results)
    if days_live is not None and days_live < rules["min_days"]:
        return "wait", "live %d days, our rule waits %g (%s)" % (days_live, rules["min_days"], so_far)
    if days_since_edit is not None and days_since_edit < EDIT_WAIT_DAYS:
        return "wait", "edited %d days ago, our rule waits %d (%s)" % (days_since_edit, EDIT_WAIT_DAYS, so_far)
    if level == "ad set" and campaign_budget:
        return "wait", "the budget is on the campaign, so judge the campaign and not this ad set alone (%s)" % so_far
    line = stop_line(target, results, rules)
    line_words = "the stop line of $%s" % "{:,.2f}".format(line)
    if spend >= line:
        return "stop", "%s, at or over %s" % (so_far, line_words)
    if is_tired:
        return "tired", "people are tired of it (%s)" % so_far
    cost = spend / results if results else None
    each = "$%s per result on %g results" % ("{:,.2f}".format(cost), results) if results else so_far
    if level == "ad set" and results >= rules["scale_min_results"] and cost <= target:
        return "scale", "%s, at or under the target of $%s" % (each, "{:,.2f}".format(target))
    keep_at = round(target * rules["keep_multiple"], 2)
    if results >= rules["keep_min_results"] and cost <= keep_at + 1e-9:
        return "keep", "%s, at or under the keep line of $%s" % (each, "{:,.2f}".format(keep_at))
    watch = ""
    if not results and spend >= target * rules["watch_multiple"]:
        watch = ". Watch it: over %g x target with no result yet" % rules["watch_multiple"]
    return "wait", "%s, under %s%s. Keep needs %g results at $%s or less" % (
        each, line_words, watch, rules["keep_min_results"], "{:,.2f}".format(keep_at))
