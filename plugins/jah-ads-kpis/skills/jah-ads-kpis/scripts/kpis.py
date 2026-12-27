#!/usr/bin/env python3
"""Work out KPI targets for one advertiser (your own business or a client). Standard library only.

Commands (run inside the advertiser's folder, or pass --folder):
  math           Show the most you can pay per result, with every step.
  add-benchmark  Save one published benchmark. Refuses one with no source or year.
  build          Write kpis.json and kpis.md, then check them.

Three kinds of business, picked from the facts:
  lead        a lead or a call comes first, then some become customers (close rate needed)
  direct      the result IS the sale: a store or a one-time product (no close rate)
  membership  a monthly membership or subscription: the customer is worth price a month x months kept

Reads:  advertiser.json (or an old client.json), reference/numbers.json (optional), research/benchmarks.json (optional)
Writes: research/benchmarks.json (add-benchmark), kpis.json and kpis.md (build)
In a staged folder these files live in 1-research/ (the shared advertiser.py finds them).
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402
import validate_kpis as V  # noqa: E402

FACTS = "advertiser.json (or an old client.json)"

DEFAULT_RULES = {  # T is target_cost_per_result
    "stop_base_multiple": 5,          # stop an ad at 5 x T ...
    "stop_per_result_multiple": 1.5,  # ... plus 1.5 x T for each result it got
    "min_days": 3,                    # never judge an ad before it ran this many full days
    "ignore_recent_days": 2,          # leave these out of spend and results, because late results are missing
    "keep_min_results": 20,
    "keep_multiple": 1.2,             # keep at 1.2 x T or less
    "scale_min_results": 30,          # counted on the ad set
    "scale_window_days": 28,
    "scale_step_pct": 20,
    "scale_every_days": 7,
    "fatigue_frequency": 3,           # in the last 7 days
    "fatigue_ctr_drop_pct": 20,       # against the ad's first week
    "fatigue_cost_rise_pct": 25,      # against the prior 14 days
    "watch_multiple": 2,              # 0 results after 2 x T: still a wait, but watch it
}
PROMISING_RESULTS, PROMISING_DAYS = 3, 7  # a label in kpis.md, not a rule: leave a promising ad alone
RULE_WHY = {
    "stop_base_multiple": "Stop an ad at 5 times the target with 0 results. In our simulation (200,000 ads per case, checked daily for 28 days) this line wrongly stopped 4.5% of good ads and caught 79% of ads that really cost double. Stopping at 2 times wrongly stopped 13.6% of good ads; at 3 times, 5.0%, and it caught only 22% of the bad ones.",
    "stop_per_result_multiple": "Each result buys the ad more room: 1.5 times the target on top of the stop line for every result, so an ad that is getting results is not cut too soon.",
    "min_days": "Never judge an ad that has run under 3 full days. Meta shows it to different people on different days, so a good or bad start can be luck.",
    "ignore_recent_days": "Leave the newest 2 days out of spend and results (3 for sales), because some results show up late. So a verdict is never made on today.",
    "watch_multiple": "An ad with 0 results that has spent 2 times the target is still a wait, under the stop line, but watch it and get a new ad ready.",
    "keep_min_results": "Keep an ad for good once it has 20 results ...",
    "keep_multiple": "... at 1.2 times the target or less. A little over the target is fine while it proves itself.",
    "scale_min_results": "Raise an ad set's budget only after 30 results in 28 days at or under the target.",
    "scale_window_days": "28 days is long enough to see a real pattern, short enough to still be true.",
    "scale_step_pct": "Raise a budget 20 percent at most at a time. A big jump can send Meta back to learning.",
    "scale_every_days": "Wait 7 days between raises, so each raise is judged on a full week.",
    "fatigue_frequency": "A tired ad shows all 3 signs: people saw it 3 times or more in 7 days ...",
    "fatigue_ctr_drop_pct": "... its link click rate is down 20 percent or more from its first week ...",
    "fatigue_cost_rise_pct": "... and its cost per result is up 25 percent or more on the 14 days before.",
}
SALES_IGNORE_DAYS = 3  # a sale shows up later than a lead
LEARNING_RESULTS = 50  # Meta: results an ad set needs in a week to leave the learning phase. Not our rule.
TARGET_SHARE = 0.5  # target = half of the most you can pay. Our rule.
LEARNING_URL = "https://www.facebook.com/business/help/112167992830700"
EDITS_URL = "https://www.facebook.com/business/help/316478108955072"

RESULT_WORD = {"lead": "lead", "call": "booked call", "sale": "sale"}
BENCH_METRIC_FOR = {"lead": ("cost_per_lead",), "call": ("cost_per_call", "cost_per_booked_call"),
                    "sale": ("cost_per_sale", "cost_per_purchase")}
OWN_MAP = {  # numbers.json key -> (metric, unit)
    "cost_per_result": ("cost_per_result", "usd"),
    "link_ctr_pct": ("link_ctr", "percent"),
    "cost_per_link_click": ("cost_per_link_click", "usd"),
    "cpm": ("cpm", "usd"),
    "frequency": ("frequency", "ratio"),
    "click_to_result_pct": ("click_to_result_rate", "percent"),
}


class Fail(Exception):
    pass


def money(x: float) -> str:
    return f"${x:,.2f}" if x != int(x) else f"${int(x):,}"


def to_num(v, label: str) -> float:
    if isinstance(v, bool):
        raise Fail(f"{label} must be a number")
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        s = re.sub(r"[,$\s]", "", v)
        pct = s.endswith("%")
        s = s.rstrip("%")
        try:
            return float(s) / (100 if pct else 1)
        except ValueError:
            pass
    raise Fail(f"{label} is missing or not a number (got {v!r}). Ask for the real number and fill it in {FACTS}. Never guess it")


def load_json(path: Path, what: str, required=True):
    if not path.exists():
        if required:
            raise Fail(f"{what} not found at {path}")
        return None
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"{what} is not valid JSON: {e}")


def goal_event_from(client: dict, override: str | None) -> str:
    if override:
        if override not in V.GOAL_EVENTS:
            raise Fail(f"--goal-event must be one of {', '.join(V.GOAL_EVENTS)}")
        return override
    text = str((client.get("goal") or {}).get("result") or "").lower()
    if re.search(r"\bcall|phone|appointment|consult|book", text):
        return "call"
    if re.search(r"trial", text):
        return "lead"  # a free trial comes first, then some pay
    if re.search(r"sale|purchase|order|buy|customer|checkout", text):
        return "sale"
    if re.search(r"lead|form|sign.?up|account|quote|enquir|inquir", text):
        return "lead"
    if re.search(r"join|member|subscri|enrol", text):
        return "sale"  # a paid join is the sale
    if not text and business_kind(client, "sale") in ("membership", "direct"):
        return "sale"  # no goal written, but the offer is sold straight from the ad
    raise Fail("cannot tell if the goal is leads, calls or sales from goal.result. Pass --goal-event lead|call|sale")


def chance_of_zero(spend: float, cost_per_result: float) -> float:
    """Percent chance an ad with this true cost per result still shows 0 results after this spend (Poisson, our math)."""
    return 100 * math.exp(-spend / cost_per_result)


def _billing(client: dict) -> str:
    return re.sub(r"[\s-]+", "_", str((client.get("offer") or {}).get("billing") or "").strip().lower())


def _blank(v) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def business_kind(client: dict, goal_event: str) -> str:
    """lead, direct or membership, from the facts. A lead or call goal on a one-time offer stays a lead business."""
    e = client.get("economics") or {}
    billing = _billing(client)
    if billing in ("monthly", "subscription", "recurring", "membership") or not _blank(e.get("price_per_month")):
        return "membership"
    if goal_event == "sale":
        return "direct"
    return "lead"


def _rate(v, label: str) -> float:
    r = to_num(v, label)
    r = r / 100 if r > 1 else r  # 25 means 25 percent
    if not 0 < r <= 1:
        raise Fail(f"{label} must be above 0 and at most 100 percent")
    return r


def _price(client: dict) -> tuple[float, str]:
    """The money one sale brings in: revenue_per_customer, else the price in offer.price."""
    e, o = client.get("economics") or {}, client.get("offer") or {}
    if not _blank(e.get("revenue_per_customer")):
        return to_num(e["revenue_per_customer"], "economics.revenue_per_customer"), "revenue per customer"
    m = re.search(r"\$?\s?(\d[\d,]*(?:\.\d+)?)", str(o.get("price") or ""))
    if m:
        return float(m.group(1).replace(",", "")), "price"
    raise Fail(f"no price found. Fill economics.revenue_per_customer or offer.price in {FACTS} with what one sale brings in")


def _money_in(client: dict, kind: str, goal_event: str, months_floor: bool) -> dict:
    """What one customer is worth, the steps that show it, and the rate from result to customer."""
    e = client.get("economics") or {}
    if kind == "membership":
        if not _blank(e.get("price_per_month")):
            ppm = to_num(e["price_per_month"], "economics.price_per_month")
        else:
            ppm, _ = _price(client)
        estimate = False
        if _blank(e.get("months_kept")):
            if not months_floor:
                raise Fail(f"economics.months_kept is blank: how many months does a member stay, on average? Ask for the real number "
                           f"(from your billing records) and fill it in {FACTS}. It is never guessed. To see the math at 1 month as a "
                           "floor, clearly marked ESTIMATE, run again with --one-month-floor")
            months, estimate = 1.0, True
        else:
            months = to_num(e["months_kept"], "economics.months_kept")
        if ppm <= 0 or months <= 0:
            raise Fail("economics.price_per_month and economics.months_kept must be above 0")
        monthly_cost = None if _blank(e.get("cost_to_deliver")) else to_num(e["cost_to_deliver"], "economics.cost_to_deliver")
        if monthly_cost is not None and monthly_cost < 0:
            raise Fail("economics.cost_to_deliver cannot be negative")
        rev = round(ppm * months, 2)
        cost = round((monthly_cost or 0) * months, 2)
        tag = " [ESTIMATE: 1 month is a floor, not a measured number]" if estimate else ""
        steps = [f"Price {money(ppm)} a month x {months:g} month(s) kept = {money(rev)} per member{tag}."]
        if monthly_cost is not None:
            steps.append(f"Cost to deliver {money(monthly_cost)} a month x {months:g} month(s) = {money(cost)}.")
        else:
            steps.append("No monthly cost to deliver was given, so nothing is taken off.")
        info = {"price_per_month": ppm, "months_kept": months, "estimate": estimate}
    else:
        rev, label = _price(client)
        cost = to_num(e.get("cost_to_deliver"), "economics.cost_to_deliver")
        if cost < 0:
            raise Fail("economics.cost_to_deliver cannot be negative")
        steps = [f"{label.capitalize()} {money(rev)} minus cost to deliver {money(cost)}"]
        info = {"price_per_month": None, "months_kept": None, "estimate": False}
    if rev <= 0:
        raise Fail("the money one customer brings in must be above 0")
    close, rate_label = None, ""
    if kind == "lead":
        close, rate_label = _rate(e.get("close_rate"), "economics.close_rate"), "close rate"
    elif goal_event in ("lead", "call"):
        # a lead or a free trial comes first, then some of them pay
        raw = e.get("trial_to_paid_rate") if not _blank(e.get("trial_to_paid_rate")) else e.get("close_rate")
        if _blank(raw):
            raise Fail(f"the result is a lead or a free trial, so we need economics.trial_to_paid_rate: out of 100 trials or leads, "
                       f"how many pay? Ask for the real number and fill it in {FACTS}. Never guess it")
        close, rate_label = _rate(raw, "economics.trial_to_paid_rate"), "trial-to-paid rate"
    return {"rev": rev, "cost": cost, "steps": steps, "close": close, "rate_label": rate_label, **info}


def work_out(client: dict, goal_event: str, target_share: float = TARGET_SHARE, qualified_rate=None, months_floor: bool = False) -> dict:
    e = client.get("economics") or {}
    kind = business_kind(client, goal_event)
    got = _money_in(client, kind, goal_event, months_floor)
    rev, cost, close = got["rev"], got["cost"], got["close"]
    profit = round(rev - cost, 2)
    if profit <= 0:
        raise Fail(f"profit per customer is {money(profit)}. The business loses money on every customer, so no ad cost works. Fix the price or the cost to deliver first")
    factor = close if close is not None else 1.0
    max_cust = round(profit, 2)
    target_cust = round(profit * target_share, 2)
    word = RESULT_WORD[goal_event]
    steps = list(got["steps"])
    if kind == "membership":
        steps.append(f"{money(rev)} minus {money(cost)} = profit per member {money(profit)}.")
    else:
        steps[0] += f" = profit per customer {money(profit)}."
    steps += [
        f"The most you can pay to win one customer and break even: {money(max_cust)}.",
        f"Our target is {int(target_share * 100)} percent of that: {money(target_cust)} per customer.",
    ]
    if kind == "direct":
        steps.append(f"The result is the sale itself, so no close rate is used: the most per {word} is {money(max_cust)}.")
    elif kind == "membership" and close is None:
        steps.append(f"A paid join is the result, so no close rate is used: the most per join is {money(max_cust)}.")
    if close is not None:
        steps.append(f"Only {close * 100:g} of every 100 {word}s become paying customers ({got['rate_label']} {close * 100:g}%).")
        steps.append(f"So the most you can pay per {word} = {money(max_cust)} x {close:g} = {money(round(max_cust * factor, 2))}.")
        steps.append(f"Target per {word} = {money(target_cust)} x {close:g} = {money(round(target_cust * factor, 2))}.")
    max_res, target_res = round(max_cust * factor, 2), round(target_cust * factor, 2)
    given = None if _blank(e.get("max_cost_per_result")) else to_num(e["max_cost_per_result"], "economics.max_cost_per_result")
    used = "math"
    if given is not None and given > 0:
        if given < max_res:
            used = "advertiser"
            steps.append(f"You set the most you will pay per result at {money(given)} (economics.max_cost_per_result). That is lower than "
                         f"the math ({money(max_res)}), so {money(given)} is used. Target = {money(given)} x {target_share:g} = {money(round(given * target_share, 2))}.")
            max_res, target_res = round(given, 2), round(given * target_share, 2)
        else:
            steps.append(f"You set the most you will pay per result at {money(given)} (economics.max_cost_per_result). The math gives "
                         f"{money(max_res)}, which is lower, so the math is used.")
    break_even_roas = round(rev / profit, 2)
    steps.append(f"Break-even ROAS = {money(rev)} / {money(profit)} = {break_even_roas:g}. Each $1 of ads must bring in {money(break_even_roas)} of sales just to pay for itself.")
    q, max_q, target_q = None, None, None
    raw_q = qualified_rate if qualified_rate is not None else e.get("qualified_rate")
    if raw_q not in (None, "") and goal_event == "lead" and close is not None:
        q = to_num(raw_q, "economics.qualified_rate")
        q = q / 100 if q > 1 else q
        if not 0 < q <= 1:
            raise Fail("economics.qualified_rate must be above 0 and at most 100 percent")
        if q < close:
            raise Fail(f"economics.qualified_rate ({q * 100:g}%) is lower than close_rate ({close * 100:g}%). Both count out of ALL leads, and every customer was a qualified lead first. Check the two numbers again")
        max_q, target_q = round(max_cust * close / q, 2), round(target_cust * close / q, 2)
        steps.append(f"{q * 100:g} of every 100 leads are qualified (a real buyer, by the business's own test). So the most you can pay per qualified lead = {money(round(max_cust * close, 2))} / {q:g} = {money(max_q)}.")
    return {
        "break_even_roas": break_even_roas, "qualified_rate": q, "max_cost_per_qualified_lead": max_q,
        "target_cost_per_qualified_lead": target_q,
        "goal_event": goal_event, "business_kind": kind, "profit_per_customer": round(profit, 2), "close_rate": close,
        "value_per_customer": round(rev, 2), "price_per_month": got["price_per_month"], "months_kept": got["months_kept"],
        "estimate": got["estimate"], "max_cost_source": used, "advertiser_max_cost_per_result": given,
        "max_cost_per_customer": max_cust, "target_cost_per_customer": target_cust,
        "max_cost_per_result": max_res, "target_cost_per_result": target_res,
        "steps": steps,
    }


ACCOUNT_NAME = re.compile(r"(^|_)(account|total|totals|overall|summary)(_|$)")
ROW_NAME = re.compile(r"((top|best|by|all|active)_)*(ads?|ad_?sets?|campaigns?|items|rows|country|countries|placements?)")
ROW_ID_KEYS = ("ad", "ad_id", "ad_name", "ad_set", "adset", "adset_id", "adset_name", "campaign", "campaign_id", "campaign_name")
PART_NAME = re.compile(r"(^|_|:)(one|top|best|worst|sample|some|example)(_|:|$)")  # a list of some ads, or one ad alone: never the whole account
PART_WHY = ("numbers.json lists only some of the ads (a top ads list or one ad alone), not the whole account, "
            "so no account number is taken from it")
ROW_ORDER = ("campaign", "ad_set", "adset", "ad", "item", "row")  # use one list only: ads and campaigns count the same money


def _get(node: dict, *names: str) -> float | None:
    """The first of these keys that holds a real number."""
    return next((node[n] for n in names if V.is_num(node.get(n))), None)


def _spend(node: dict) -> float | None:
    return _get(node, "spend", "total_spend")


def _results(node: dict) -> float | None:
    return _get(node, "results", "total_results")


def _has_numbers(node: dict) -> bool:
    """True when the object is meant to hold ad numbers, even if they came back empty (null)."""
    flat = {k for k, v in node.items() if not isinstance(v, (dict, list))}
    return bool(flat & set(OWN_MAP)) or {"spend", "results"} <= flat or {"total_spend", "total_results"} <= flat


def _is_row(node: dict) -> bool:
    """Looser than _has_numbers: an ad with a spend and no results is still an ad, so it must not be skipped."""
    return _has_numbers(node) or any(k in node and not isinstance(node[k], (dict, list)) for k in ("spend", "results"))


def _is_total_row(node: dict) -> bool:
    return any(str(node.get(k, "")).strip().lower() in ("account", "total", "totals") for k in ("level", "type", "name"))


def _is_one_ad(name: str, node: dict) -> bool:
    if ACCOUNT_NAME.search(name):
        return False
    single = ROW_NAME.fullmatch(name) and not name.endswith("s")
    return bool(single) or any(isinstance(node.get(k), (str, int)) for k in ROW_ID_KEYS)


def _rows_in(items: list, depth: int = 0) -> list[dict]:
    """Every ad or campaign in a list. An item with no numbers of its own (a campaign that only holds ads) is opened."""
    rows = []
    for item in items:
        if isinstance(item, dict) and _has_numbers(item):
            rows.append(item)
        elif isinstance(item, dict):
            inside = [r for v in item.values() if isinstance(v, list) and depth < 3 for r in _rows_in(v, depth + 1)]
            rows += inside or ([item] if _is_row(item) else [])
    return rows


def _collect(numbers) -> tuple[list[tuple[str, dict]], list[tuple[str, list[dict]]]]:
    """Walk the file up to 3 levels deep: (objects that hold account numbers, groups of per-ad or per-campaign rows)."""
    totals, groups, queue = [], [], [("", numbers, 0, False)]
    while queue:
        name, node, depth, part = queue.pop(0)
        part = part or bool(PART_NAME.search(name))  # everything under "top_ads" is still only some of the ads, whatever it is called inside
        tag = ("some:" + name) if part else name
        if isinstance(node, dict) and ROW_NAME.fullmatch(name) and not _has_numbers(node):
            named = [v for v in node.values() if isinstance(v, dict) and _is_row(v)]
            if named:  # {"ads": {"Ad A": {...}, "Ad B": {...}}}
                groups.append((tag, named))
                continue
        if isinstance(node, list):
            rows = _rows_in(node)
            if not part:
                totals += [("total", r) for r in rows if _is_total_row(r)]
            rows = [r for r in rows if not _is_total_row(r)]
            if rows:
                groups.append((tag, rows))
        elif isinstance(node, dict):
            if _has_numbers(node):
                if part or _is_one_ad(name, node):
                    groups.append(("one:" + name, [node]))  # one ad, or numbers for some of the ads: never the account
                    continue
                totals.append((name, node))
            if depth < 3:
                queue += [(str(k).lower(), v, depth + 1, part) for k, v in node.items() if isinstance(v, (dict, list))]
    return totals, groups


def _add_up(rows: list[dict]) -> dict:
    """One account object from many rows: add the counts, then divide. Never an average of the rows' own costs."""
    if len(rows) == 1:
        return {**rows[0], "rows": 1}  # say it came from 1 row, so nobody reads one ad as a checked account total

    def total(*names: str) -> float | None:
        vals = [_get(r, *names) for r in rows]
        return None if any(v is None for v in vals) else sum(vals)

    def ratio(top: float | None, under: float | None, times: int = 1) -> float | None:
        return round(top / under * times, 2) if top is not None and under else None

    spend, results = total("spend", "total_spend"), total("results", "total_results")
    clicks, views = total("link_clicks", "inline_link_clicks"), total("impressions")
    return {"spend": spend, "results": results, "rows": len(rows), "link_ctr_pct": ratio(clicks, views, 100),
            "cost_per_link_click": ratio(spend, clicks), "cpm": ratio(spend, views, 1000),
            "click_to_result_pct": ratio(results, clicks, 100)}


def _account_cost(node: dict) -> float | None:
    """Account spend divided by account results. The file's own cost per result is used only when it lacks those two."""
    spend, results = _spend(node), _results(node)
    if spend is not None and results is not None:
        return round(spend / results, 2) if spend > 0 and results > 0 else None
    return _get(node, "cost_per_result")


def find_own(numbers) -> tuple[dict, str | None]:
    """The whole account's numbers: an account total when there is one, else the ads or campaigns added up."""
    totals, groups = _collect(numbers)
    cost_keys = ("cost_per_result", "results", "total_results")
    totals = sorted(totals, key=lambda t: (not ACCOUNT_NAME.search(t[0]), not any(k in t[1] for k in cost_keys)))
    level = lambda g: next((i for i, word in enumerate(ROW_ORDER) if word in g[0]), len(ROW_ORDER))
    part = [g for g in groups if PART_NAME.search(g[0])]
    groups = sorted((g for g in groups if g not in part), key=lambda g: (-min(len(g[1]), 2), level(g)))
    added = _add_up(groups[0][1]) if groups else {}  # only a list that covers the account: top ads or one ad alone would understate it
    if not totals and not added:
        return {}, (PART_WHY if part else "no account numbers found in reference/numbers.json")
    node = dict(totals[0][1]) if totals else dict(added)
    if totals and _account_cost(node) is None and _account_cost(added) is not None and not any(k in node for k in cost_keys):
        node.update({k: added[k] for k in ("spend", "results", "rows", "cost_per_result") if k in added})
    node["cost_per_result"] = _account_cost(node)
    return node, None


def missing_cost(numbers) -> str | None:
    """A plain line when the account's own cost per result cannot be worked out. Never 0 and never a guess."""
    if numbers is None:
        return None
    node, why = find_own(numbers)
    if node.get("cost_per_result") is not None:
        return None
    if why == PART_WHY:
        return "Your own cost per result: not returned. " + PART_WHY[0].upper() + PART_WHY[1:] + "."
    if _results(node) == 0:
        return "Your own cost per result: not returned. The account shows 0 results, so there is no cost to work out yet."
    return "Your own cost per result: not returned. numbers.json does not give both the spend and the results for the whole account."


def own_entries(numbers, today: date) -> tuple[list[dict], str]:
    if numbers is None:
        return [], "reference/numbers.json is not there yet: no account numbers used"
    node, why = find_own(numbers)
    if why:
        return [], why
    year = today.year
    for k in ("period_end", "until", "to", "date", "pulled"):
        m = re.match(r"(\d{4})", str(numbers.get(k, ""))) if isinstance(numbers, dict) else None
        if m:
            year = int(m.group(1))
            break
    results = _results(node)
    note = f"{int(results)} results in the period" if results else None
    if note and V.is_num(node.get("rows")):
        note += (f", added up from {node['rows']} rows" if node["rows"] != 1
                 else ", from the 1 ad or campaign in the file: check that it is the whole account")
    out = []
    for key, (metric, unit) in OWN_MAP.items():
        v = node.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            row = {"metric": metric, "value": v, "unit": unit, "source": "reference/numbers.json",
                   "year": year, "kind": "own"}
            if note:
                row["note"] = note
            out.append(row)
    return out, f"{len(out)} account numbers used" if out else "numbers.json had no usable fields"


def reality_check(w: dict, bms: list[dict], own: list[dict], client: dict) -> list[str]:
    lines = []
    ev = w["goal_event"]
    word = RESULT_WORD[ev]
    for b in bms:
        if b.get("kind") == "benchmark" and b.get("metric") in BENCH_METRIC_FOR[ev] and b.get("unit") == "usd":
            val, label = b["value"], b.get("segment") or "all industries"
            if w["max_cost_per_result"] < val * 0.5:
                lines.append(f"WARNING: the most you can pay per {word} ({money(w['max_cost_per_result'])}) is under half of what similar advertisers paid ({money(val)}, {label}, {b['year']}). Ads will probably not reach it. Raise the price, cut the cost to deliver, or fix the offer first.")
            elif w["max_cost_per_result"] < val:
                lines.append(f"Tight: the most you can pay per {word} ({money(w['max_cost_per_result'])}) is below what similar advertisers paid ({money(val)}, {label}, {b['year']}). Expect to need a strong offer.")
            else:
                lines.append(f"OK: the most you can pay per {word} ({money(w['max_cost_per_result'])}) is above what similar advertisers paid ({money(val)}, {label}, {b['year']}). There is room.")
    for o in own:
        if o["metric"] == "cost_per_result":
            if o["value"] > w["max_cost_per_result"]:
                lines.append(f"WARNING: your own cost per result was {money(o['value'])}, above the most you can pay ({money(w['max_cost_per_result'])}). Today's ads lose money.")
            elif o["value"] > w["target_cost_per_result"]:
                lines.append(f"Your own cost per result was {money(o['value'])}: under the most you can pay, above the target ({money(w['target_cost_per_result'])}).")
            else:
                lines.append(f"Your own cost per result was {money(o['value'])}: at or below the target ({money(w['target_cost_per_result'])}).")
    bud = to_num((client.get("budget") or {}).get("monthly"), "budget.monthly") if (client.get("budget") or {}).get("monthly") not in (None, "") else None
    if bud:
        got = bud / w["target_cost_per_result"]
        goal = (client.get("goal") or {}).get("monthly_target")
        lines.append(f"At the target cost, a budget of {money(bud)} a month buys about {got:.0f} {word}s a month (estimate).")
        try:
            g = to_num(goal, "goal.monthly_target")
            if got < g:
                lines.append(f"WARNING: the goal is {g:g} {word}s a month. The budget buys about {got:.0f} at the target cost. Raise the budget, lower the goal, or accept a higher cost.")
        except Fail:
            pass
        weekly = bud / 30 * 7 / w["target_cost_per_result"]
        if weekly < LEARNING_RESULTS:
            lines.append(f"Meta's learning phase needs about {LEARNING_RESULTS} results in a week. This budget gives about {weekly:.0f} (estimate). Run one ad set, not several. Meta may call it learning limited. Meta says that is not a penalty.")
    return lines


def start_rules(goal_event: str | None) -> dict:
    """The skill's own starting rules for this goal."""
    return {**DEFAULT_RULES, "ignore_recent_days": SALES_IGNORE_DAYS} if goal_event == "sale" else dict(DEFAULT_RULES)


def merge_rules(old_kpis, goal_event: str) -> tuple[dict, dict, list[str]]:
    """(rules, the kept hand edits, lines to print). A rule edited in kpis.json beats the starting rule."""
    start = start_rules(goal_event)
    old_kpis = old_kpis if isinstance(old_kpis, dict) else {}
    old = old_kpis.get("rules")
    if not isinstance(old, dict):
        return start, {}, []
    before = start_rules(old_kpis.get("goal_event"))  # what the last build wrote, so a changed goal is not taken for an edit
    kept, lines = {}, []
    gone = [key for key in old if key in V.OLD_RULE_KEYS]
    if gone:  # only the old rules go. Every other rule you edited is still judged on its own, below.
        lines.append("Dropped the old kind of rule (%s): the stop rule works a new way now, so the new starting stop rule is used. "
                     "Your other rules are kept." % ", ".join(gone))
    for key, value in old.items():
        if key in gone or value == before.get(key) or value == start.get(key):
            continue
        if not V.is_num(value) or value <= 0:
            lines.append(f"Did not keep your rule {key} = {value!r}: it must be a number above 0. The starting rule is used.")
            continue
        kept[key] = value
        was = f"the starting rule is {start[key]:g}" if key in start else "a rule you added"
        lines.append(f"Kept your rule: {key} = {value:g} ({was}).")
    if kept:
        lines.append("To go back to the starting rules, build again with --reset-rules.")
    return {**start, **kept}, kept, lines


def why_rules(rules: dict, kept: dict, start: dict) -> dict:
    """The reason for each rule. A number the user changed says so, because our reason was for our number."""
    return {key: f"Your own number. Our starting rule is {start[key]:g}." if key in kept else RULE_WHY[key]
            for key in rules if key in RULE_WHY}


KIND_WORDS = {
    "lead": "This is a lead business: a lead or a call comes first, and only some become customers, so the close rate matters.",
    "direct": "This business sells straight from the ad (a store or a one-time product): the result IS the sale, so no close rate is used.",
    "membership": "This is a monthly membership or subscription: a member is worth the price a month times the months they stay.",
}
WATCH_NAME = {"lead": "cost per lead", "call": "cost per booked call", "sale": "cost per sale"}


def watch_text(w: dict) -> str:
    ev = w["goal_event"]
    return {
        "lead": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. Once you know which leads became customers, switch to cost per customer (target {money(w['target_cost_per_customer'])}, most {money(w['max_cost_per_customer'])}).",
        "call": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. Once you know which calls became customers, switch to cost per customer.",
        "sale": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. A sale is already a customer.",
    }[ev]


def render_md(client: dict, k: dict, w: dict, own: list[dict], bms: list[dict], checks: list[str], notes: list[str], today: date) -> str:
    word = RESULT_WORD[k["goal_event"]]
    r = k["rules"]
    L = []
    a = L.append
    a(f"# KPI targets for {client.get('name') or client.get('key') or client.get('client_key') or 'this business'}")
    a(f"\nBuilt {today.isoformat()}. A KPI is a number you check to know if your ads are working. Every number below says where it came from: **ACCOUNT DATA** (measured in your own ad account), **BENCHMARK** (published by someone else, with a year) or **ESTIMATE** (our math or our rule, not measured).\n")
    a("## 1. The most you can pay for a result\n")
    a(f"Start with the business's own money, not an industry average. Averages tell you what others pay. They do not tell you what this business can afford. {KIND_WORDS[w['business_kind']]}\n")
    for s in w["steps"]:
        a(f"- {s}")
    buyers = 10 * w["close_rate"] if w["close_rate"] is not None else 10
    a(f"\nExample: you spend {money(k['max_cost_per_result'] * 10)} and get 10 {word}s at exactly the most you can pay ({money(k['max_cost_per_result'])} each). "
      f"That brings in {buyers:g} paying customers and {money(w['profit_per_customer'] * buyers)} of profit before ad costs. The ads cost {money(k['max_cost_per_result'] * 10)}. "
      f"At the most you can pay you break even or better. Any cheaper is profit. [ESTIMATE: our math from your figures]\n")
    if w.get("estimate"):
        a("**ESTIMATE:** months kept was blank, so this uses 1 month as a floor. Fill economics.months_kept with the real number and build again.\n")
    a("## 2. The one number to watch\n")
    a(f"Goal: {k['goal_event']}s. Watch **{WATCH_NAME[k['goal_event']]}**: {watch_text(w)}\n")
    a("Why cost per customer beats cost per lead: a lead is only a name. Ad A brings leads at $10 each, but 2 in 100 buy. That is $500 per customer. Ad B brings leads at $40 each, but 20 in 100 buy. That is $200 per customer. Ad A looks cheaper and costs more. (Example numbers, not yours.)\n")
    a("## 3. The other numbers, in plain words\n")
    a("These explain why the one number moves. Do not chase them on their own.\n")
    a("- **CTR (click-through rate):** the share of people who saw the ad and tapped it. 1,000 people see it, 20 tap, CTR is 2%. Low CTR means the ad does not stop the scroll.")
    a("- **CPC (cost per click):** what one tap costs. You spend $40, get 20 taps, CPC is $2.")
    a("- **CPM (cost per 1,000 views):** what Meta charges to show the ad 1,000 times. $15 CPM means 1,000 views cost $15. High CPM means a crowded or poorly matched audience.")
    a("- **Click-to-result rate:** of the people who tap, the share who send the form or book. 20 taps and 2 leads is 10%. Low means the page or form is the problem, not the ad.")
    a("- **Frequency:** how many times the average person saw the ad. 3.0 means three times. Rising frequency with a rising cost means the ad is wearing out.")
    a(f"- **ROAS (return on ad spend):** sales divided by ad spend. Spend $100, sell $300, ROAS is 3. This business breaks even at **{w['break_even_roas']:g}**. [ESTIMATE: our math]")
    if w["max_cost_per_qualified_lead"]:
        a(f"- **Cost per qualified lead:** spend divided by the leads who pass your own test for a real buyer. Target {money(w['target_cost_per_qualified_lead'])}, most {money(w['max_cost_per_qualified_lead'])}. [ESTIMATE: our math from your figures]")
    a("\nMeta publishes no good or bad line for CPM, frequency, hook rate, hold rate or landing page views. Compare the account with its own last 28 days.\n")
    if own:
        a("What your own account showed:\n")
        for o in own:
            a(f"- **ACCOUNT DATA** {o['metric'].replace('_', ' ')}: {fmt(o)} ({o['source']}, {o['year']}{', ' + o['note'] if o.get('note') else ''})")
        a("")
    if bms:
        a("What others paid (published data sets):\n")
        for b in bms:
            seg = f", {b['segment']}" if b.get("segment") else ""
            a(f"- **BENCHMARK** {b['metric'].replace('_', ' ')}: {fmt(b)}{seg}. Measured: {b.get('measured', 'not recorded')}. Sample: {b.get('sample', 'not recorded')}. {b['source']} ({b['year']})")
        a("\nA benchmark is a median or an average of other advertisers. Use it as a starting guess. Replace it with your own numbers after about 30 days of ads.\n")
    a("## 4. Rules for stop, wait, scale and tired ads\n")
    target = k["target_cost_per_result"]
    base, each = round(r["stop_base_multiple"] * target, 2), round(r["stop_per_result_multiple"] * target, 2)
    a("These are **our starting rules**, not Meta's. We chose them to protect the ad money. You can change any of them in `kpis.json` (the `rules` block) when your own data says so. [ESTIMATE]\n")
    a(f"- **Stop:** start with {r['stop_base_multiple']:g} times your target, which is {money(base)}. Add {r['stop_per_result_multiple']:g} times your target, {money(each)}, for each {word} so far. If the ad has spent that much, turn it off. Example: 2 {word}s gives {money(base)} + {money(2 * each)} = {money(base + 2 * each)}. An ad that truly hits the target would spend {money(base)} with 0 {word}s only {chance_of_zero(base, target):.2g}% of the time (our math).")
    a(f"- **Watch:** 0 {word}s after {r.get('watch_multiple', 2):g} times your target ({money(round(r.get('watch_multiple', 2) * target, 2))}), but under the stop line. Still a wait. Watch it and get a new ad ready.")
    a(f"- **Wait:** the ad spent less than the stop line, or ran for less than {r['min_days']:g} full days, or was edited in the last 7 days. A cheap start can be luck.")
    a(f"- **Promising:** {PROMISING_RESULTS} {word}s or more in {PROMISING_DAYS} days at {money(target)} each or less. Leave it alone. It is not a winner until it reaches the keep line below.")
    a(f"- **Count late results fairly:** leave out the last {r['ignore_recent_days']:g} days, both the spend and the {word}s. Some {word}s show up late.")
    a(f"- **Keep:** {r['keep_min_results']:g} {word}s or more, at {money(round(r['keep_multiple'] * target, 2))} each or less ({r['keep_multiple']:g} times the target).")
    a(f"- **Scale:** raise an ad set's budget by {r['scale_step_pct']:g} percent when it has {r['scale_min_results']:g} {word}s or more in the last {r['scale_window_days']:g} days, at {money(target)} each or less. Then wait {r['scale_every_days']:g} days. Meta says a large budget change may restart learning. It publishes no percentage.")
    a(f"- **Tired ad:** all 3 are true. Each person saw it {r['fatigue_frequency']:g} times or more in 7 days. Link CTR is down {r['fatigue_ctr_drop_pct']:g} percent or more from its first week. The cost per {word} is up {r['fatigue_cost_rise_pct']:g} percent or more on the 14 days before. Then make a new version (copy the ad, change one thing). Never edit the winning ad in place.")
    a("- **Budget on the campaign?** Judge the whole campaign. Do not stop one ad set because of one row.")
    a("- **New ads:** add them in one batch a week. Meta lists a new ad in an ad set as an edit that restarts learning.\n")
    a(f"**Meta's own number:** an ad set usually leaves the learning phase after about {LEARNING_RESULTS} results in the week after its last significant edit. A pause of 7 days or longer also restarts learning.\n")
    a("Why each rule is set where it is. You can change any number in kpis.json (the rules block):\n")
    for key, why in (k.get("rules_why") or {}).items():
        a(f"- `{key}` = {r.get(key)}: {why}")
    a("")
    a("## 5. Reality check\n")
    for c in checks or ["Nothing to check yet."]:
        a(f"- {c}")
    a("\n## 6. Sources\n")
    a(f"- Meta's learning phase (about 50 results in the week after the last significant edit): {LEARNING_URL} (page read 2026-12-19)")
    a(f"- Meta's list of edits that restart learning: {EDITS_URL} (page read 2026-12-19)")
    a(f"- Targets: your own money figures in {FACTS}. [ESTIMATE until real customers are counted]")
    for b in bms:
        a(f"- {b['source']} ({b['year']}): {b.get('measured', '')}")
    if not bms:
        a("- No published benchmarks saved. Run `add-benchmark` for each one you find.")
    for n in notes:
        a(f"- Note: {n}")
    return "\n".join(L) + "\n"


def fmt(b: dict) -> str:
    return {"usd": money(b["value"]), "percent": f"{b['value']:g}%", "ratio": f"{b['value']:g}", "count": f"{b['value']:g}"}[b["unit"]]


def open_folder(a) -> tuple:
    """(workspace, facts). Reads advertiser.json first, then an old client.json."""
    ws = advertiser.locate(a.dir)
    try:
        adv = advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        raise Fail(f"No {FACTS} found in {ws.ads}. Make one with: python3 scripts/advertiser.py init --folder . --type own "
                   f"--name \"Your Business\" ({e})") from e
    return ws, adv


def work_from(a, adv: dict) -> dict:
    return work_out(adv, goal_event_from(adv, a.goal_event), a.target_share, a.qualified_rate, getattr(a, "one_month_floor", False))


def cmd_math(a) -> int:
    _, adv = open_folder(a)
    w = work_from(a, adv)
    print("\n".join(w["steps"]))
    print(f"business kind: {w['business_kind']}   goal event: {w['goal_event']}")
    print(f"max_cost_per_result: {w['max_cost_per_result']}   target_cost_per_result: {w['target_cost_per_result']}")
    if w["estimate"]:
        print("ESTIMATE: months kept is blank, so 1 month is used as a floor. Ask for the real number.")
    return 0


def cmd_add(a) -> int:
    today = date.fromisoformat(a.today) if a.today else date.today()
    b = {"metric": a.metric, "value": a.value, "unit": a.unit, "source": a.source, "year": a.year, "kind": "benchmark",
         "measured": a.measured, "sample": a.sample}
    for k in ("published", "segment", "retrieved"):
        if getattr(a, k):
            b[k] = getattr(a, k)
    b.setdefault("retrieved", today.isoformat())
    errs, warns = V.check_benchmark(b, today)
    for w in warns:
        print("WARN  " + w)
    if errs:
        for e in errs:
            print("REFUSED " + e)
        print("Nothing was saved.")
        return 1
    path = advertiser.locate(a.dir).file("research/benchmarks.json")
    path.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(path.read_text()) if path.exists() else []
    key = lambda x: (x.get("metric"), x.get("source"), x.get("year"), x.get("segment"))
    cur = [x for x in cur if key(x) != key(b)] + [b]
    path.write_text(json.dumps(cur, indent=2) + "\n")
    print(f"Saved {a.metric} = {a.value} ({a.source}, {a.year}). {len(cur)} benchmarks in {path}")
    return 0


def cmd_build(a) -> int:
    today = date.fromisoformat(a.today) if a.today else date.today()
    ws, client = open_folder(a)
    w = work_from(a, client)
    numbers = load_json(ws.file("reference/numbers.json"), "numbers.json", required=False)
    own, own_note = own_entries(numbers, today)
    bms = load_json(ws.file("research/benchmarks.json"), "benchmarks.json", required=False) or []
    notes = [own_note]
    if not bms:
        notes.append("research/benchmarks.json is empty or missing: there is no outside check on these targets")
    kj, km = ws.file("kpis.json", create_parent=True), ws.file("kpis.md", create_parent=True)
    old_kpis = None if a.reset_rules else load_json(kj, "kpis.json (fix it, or build with --reset-rules to start its rules over)", required=False)
    rules, kept, rule_lines = merge_rules(old_kpis, w["goal_event"])
    print("Defaults used: " + advertiser.defaults(ws, client)["_used"] + ". The stop, wait and scale rules live in kpis.json: change them there.")
    for line in rule_lines:
        print(line)
    k = {
        "client_key": client.get("key") or client.get("client_key"),
        "business_kind": w["business_kind"],
        "value_per_customer": w["value_per_customer"],
        "price_per_month": w["price_per_month"],
        "months_kept": w["months_kept"],
        "estimate": w["estimate"],
        "max_cost_source": w["max_cost_source"],
        "advertiser_max_cost_per_result": w["advertiser_max_cost_per_result"],
        "built": today.isoformat(),
        "goal_event": w["goal_event"],
        "target_cost_per_result": w["target_cost_per_result"],
        "max_cost_per_result": w["max_cost_per_result"],
        "benchmarks": own + bms,
        "rules": rules,
        "rules_label": "Our starting rules, not Meta's. You can change any of them here when your own data says so.",
        "rules_why": why_rules(rules, kept, start_rules(w["goal_event"])),
        "profit_per_customer": w["profit_per_customer"],
        "max_cost_per_customer": w["max_cost_per_customer"],
        "target_cost_per_customer": w["target_cost_per_customer"],
        "close_rate": w["close_rate"],
        "break_even_roas": w["break_even_roas"],
        "qualified_rate": w["qualified_rate"],
        "target_cost_per_qualified_lead": w["target_cost_per_qualified_lead"],
        "max_cost_per_qualified_lead": w["max_cost_per_qualified_lead"],
        "watch_number": watch_text(w),
    }
    checks = reality_check(w, bms, own, client)
    cost_gap = missing_cost(numbers)
    if cost_gap:
        checks.append(cost_gap)
    kj.write_text(json.dumps(k, indent=2) + "\n")
    km.write_text(render_md(client, k, w, own, bms, checks, notes, today))
    for c in checks:
        print(c)
    print(f"Wrote {kj} and {km} ({own_note})")
    errs, warns = V.validate(k, today)
    for x in warns:
        print("WARN  " + x)
    for x in errs:
        print("ERROR " + x)
    return 1 if errs else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--dir", "--folder", "--client", dest="dir", default=".",
                       help="the advertiser's folder, with advertiser.json or an old client.json (default: here)")
        p.add_argument("--today", help="YYYY-MM-DD, for tests")

    m = sub.add_parser("math", help="show the most you can pay per result")
    common(m)
    m.add_argument("--goal-event", choices=V.GOAL_EVENTS)
    m.add_argument("--target-share", type=float, default=TARGET_SHARE, help="target as a share of the most you can pay (default 0.5)")
    m.add_argument("--qualified-rate", help="share of ALL leads who are real buyers, for example 60%% or 0.6 (default: economics.qualified_rate)")
    b = sub.add_parser("build", help="write kpis.json and kpis.md")
    common(b)
    b.add_argument("--goal-event", choices=V.GOAL_EVENTS)
    b.add_argument("--target-share", type=float, default=TARGET_SHARE)
    b.add_argument("--qualified-rate", help="share of ALL leads who are real buyers (default: economics.qualified_rate)")
    b.add_argument("--reset-rules", action="store_true", help="drop the rule numbers you changed in kpis.json and go back to the starting rules")
    for x in (m, b):
        x.add_argument("--one-month-floor", action="store_true",
                       help="a membership with no months_kept: show the math at 1 month, marked ESTIMATE. Never the real answer")
    ab = sub.add_parser("add-benchmark", help="save one published benchmark")
    common(ab)
    ab.add_argument("--metric", required=True, help="for example cost_per_lead, cpc, ctr, cpm, conversion_rate")
    ab.add_argument("--value", required=True, type=float)
    ab.add_argument("--unit", required=True, choices=V.UNITS)
    ab.add_argument("--source", default="", help="web address of the published data set")
    ab.add_argument("--year", type=int, default=None, help="year of the data set")
    ab.add_argument("--measured", default="", help="what it measured, in a sentence")
    ab.add_argument("--sample", default="", help="how many campaigns or advertisers, or 'not stated'")
    ab.add_argument("--published", help="YYYY-MM-DD or YYYY-MM, if the page shows it")
    ab.add_argument("--segment", help="industry or group, for example 'Dentists & Dental Services'")
    ab.add_argument("--retrieved", help="YYYY-MM-DD you read it (default today)")
    a = ap.parse_args(argv)
    try:
        return {"math": cmd_math, "build": cmd_build, "add-benchmark": cmd_add}[a.cmd](a)
    except Fail as e:
        print(f"ERROR {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
