#!/usr/bin/env python3
"""Work out KPI targets for one ad client. Standard library only.

Commands (run inside the client folder, or pass --dir):
  math           Show the most the client can pay per result, with every step.
  add-benchmark  Save one published benchmark. Refuses one with no source or year.
  build          Write kpis.json and kpis.md, then check them.

Reads:  client.json, reference/numbers.json (optional), research/benchmarks.json (optional)
Writes: research/benchmarks.json (add-benchmark), kpis.json and kpis.md (build)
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
import validate_kpis as V  # noqa: E402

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
    raise Fail(f"{label} is missing or not a number (got {v!r}). Ask the client and fill it in client.json")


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
    if re.search(r"sale|purchase|order|buy|customer|checkout", text):
        return "sale"
    if re.search(r"lead|form|sign.?up|account|quote|enquir|inquir", text):
        return "lead"
    raise Fail("cannot tell if the goal is leads, calls or sales from goal.result. Pass --goal-event lead|call|sale")


def chance_of_zero(spend: float, cost_per_result: float) -> float:
    """Percent chance an ad with this true cost per result still shows 0 results after this spend (Poisson, our math)."""
    return 100 * math.exp(-spend / cost_per_result)


def work_out(client: dict, goal_event: str, target_share: float = TARGET_SHARE, qualified_rate=None) -> dict:
    e = client.get("economics") or {}
    rev = to_num(e.get("revenue_per_customer"), "economics.revenue_per_customer")
    cost = to_num(e.get("cost_to_deliver"), "economics.cost_to_deliver")
    close = to_num(e.get("close_rate"), "economics.close_rate")
    if close > 1:
        close = close / 100  # 25 means 25 percent
    if rev <= 0:
        raise Fail("economics.revenue_per_customer must be above 0")
    if cost < 0:
        raise Fail("economics.cost_to_deliver cannot be negative")
    if not 0 < close <= 1:
        raise Fail("economics.close_rate must be above 0 and at most 100 percent")
    profit = rev - cost
    if profit <= 0:
        raise Fail(f"profit per customer is {money(profit)}. The client loses money on every customer, so no ad cost works. Fix the price or the cost to deliver first")
    factor = close if goal_event in ("lead", "call") else 1.0
    max_cust = round(profit, 2)
    target_cust = round(profit * target_share, 2)
    word = RESULT_WORD[goal_event]
    steps = [
        f"Revenue per customer {money(rev)} minus cost to deliver {money(cost)} = profit per customer {money(profit)}.",
        f"The most you can pay to win one customer and break even on the first sale: {money(max_cust)}.",
        f"Our target is {int(target_share * 100)} percent of that: {money(target_cust)} per customer.",
    ]
    if factor < 1:
        steps.append(f"Only {close * 100:g} of every 100 {word}s become customers (close rate {close * 100:g}%).")
        steps.append(f"So the most you can pay per {word} = {money(max_cust)} x {close:g} = {money(round(max_cust * factor, 2))}.")
        steps.append(f"Target per {word} = {money(target_cust)} x {close:g} = {money(round(target_cust * factor, 2))}.")
    break_even_roas = round(rev / profit, 2)
    steps.append(f"Break-even ROAS = {money(rev)} / {money(profit)} = {break_even_roas:g}. Each $1 of ads must bring in {money(break_even_roas)} of sales just to pay for itself.")
    q, max_q, target_q = None, None, None
    raw_q = qualified_rate if qualified_rate is not None else e.get("qualified_rate")
    if raw_q not in (None, "") and goal_event == "lead":
        q = to_num(raw_q, "economics.qualified_rate")
        q = q / 100 if q > 1 else q
        if not 0 < q <= 1:
            raise Fail("economics.qualified_rate must be above 0 and at most 100 percent")
        if q < close:
            raise Fail(f"economics.qualified_rate ({q * 100:g}%) is lower than close_rate ({close * 100:g}%). Both count out of ALL leads, and every customer was a qualified lead first. Check the two numbers with the client")
        max_q, target_q = round(max_cust * close / q, 2), round(target_cust * close / q, 2)
        steps.append(f"{q * 100:g} of every 100 leads are qualified (a real buyer, by the client's own test). So the most you can pay per qualified lead = {money(round(max_cust * close, 2))} / {q:g} = {money(max_q)}.")
    return {
        "break_even_roas": break_even_roas, "qualified_rate": q, "max_cost_per_qualified_lead": max_q,
        "target_cost_per_qualified_lead": target_q,
        "goal_event": goal_event, "profit_per_customer": round(profit, 2), "close_rate": close,
        "max_cost_per_customer": max_cust, "target_cost_per_customer": target_cust,
        "max_cost_per_result": round(max_cust * factor, 2), "target_cost_per_result": round(target_cust * factor, 2),
        "steps": steps,
    }


def find_own(numbers) -> tuple[dict, str | None]:
    """Find the first object (up to 3 levels deep) that holds account numbers."""
    queue = [(numbers, 0)]
    while queue:
        node, depth = queue.pop(0)
        if isinstance(node, dict):
            if any(k in node for k in OWN_MAP):
                return node, None
            if depth < 3:
                queue += [(v, depth + 1) for v in node.values() if isinstance(v, (dict, list))]
        elif isinstance(node, list) and depth < 3:
            queue += [(v, depth + 1) for v in node[:3] if isinstance(v, (dict, list))]
    return {}, "no account numbers found in reference/numbers.json"


def own_entries(numbers, today: date) -> tuple[list[dict], str]:
    if numbers is None:
        return [], "reference/numbers.json is not there yet: no client numbers used"
    node, why = find_own(numbers)
    if why:
        return [], why
    year = today.year
    for k in ("period_end", "until", "to", "date", "pulled"):
        m = re.match(r"(\d{4})", str(numbers.get(k, ""))) if isinstance(numbers, dict) else None
        if m:
            year = int(m.group(1))
            break
    results = node.get("results")
    note = f"{int(results)} results in the period" if isinstance(results, (int, float)) and results else None
    out = []
    for key, (metric, unit) in OWN_MAP.items():
        v = node.get(key)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            row = {"metric": metric, "value": v, "unit": unit, "source": "reference/numbers.json",
                   "year": year, "kind": "own"}
            if note:
                row["note"] = note
            out.append(row)
    return out, f"{len(out)} client numbers used" if out else "numbers.json had no usable fields"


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
                lines.append(f"WARNING: the client's own cost per result was {money(o['value'])}, above the most they can pay ({money(w['max_cost_per_result'])}). Today's ads lose money.")
            elif o["value"] > w["target_cost_per_result"]:
                lines.append(f"The client's own cost per result was {money(o['value'])}: under the most you can pay, above the target ({money(w['target_cost_per_result'])}).")
            else:
                lines.append(f"The client's own cost per result was {money(o['value'])}: at or below the target ({money(w['target_cost_per_result'])}).")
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


WATCH_NAME = {"lead": "cost per lead", "call": "cost per booked call", "sale": "cost per sale"}


def watch_text(w: dict) -> str:
    ev = w["goal_event"]
    return {
        "lead": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. Once the client tells you which leads became customers, switch to cost per customer (target {money(w['target_cost_per_customer'])}, most {money(w['max_cost_per_customer'])}).",
        "call": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. Once you know which calls became customers, switch to cost per customer.",
        "sale": f"target {money(w['target_cost_per_result'])}, most {money(w['max_cost_per_result'])}. A sale is already a customer.",
    }[ev]


def render_md(client: dict, k: dict, w: dict, own: list[dict], bms: list[dict], checks: list[str], notes: list[str], today: date) -> str:
    word = RESULT_WORD[k["goal_event"]]
    r = k["rules"]
    L = []
    a = L.append
    a(f"# KPI targets for {client.get('name', client.get('client_key', 'this client'))}")
    a(f"\nBuilt {today.isoformat()}. A KPI is a number you check to know if your ads are working. Every number below says where it came from: **CLIENT DATA** (measured in the ad account), **BENCHMARK** (published by someone else, with a year) or **ESTIMATE** (our math or our rule, not measured).\n")
    a("## 1. The most you can pay for a result\n")
    a("Start with the client's own money, not an industry average. Averages tell you what others pay. They do not tell you what this business can afford.\n")
    for s in w["steps"]:
        a(f"- {s}")
    a(f"\nExample: you spend {money(k['max_cost_per_result'] * 10)} and get 10 {word}s at exactly the most you can pay ({money(k['max_cost_per_result'])} each). "
      f"That brings in {10 * w['close_rate'] if k['goal_event'] != 'sale' else 10:g} customers and {money(w['profit_per_customer'] * (10 * w['close_rate'] if k['goal_event'] != 'sale' else 10))} of profit before ad costs. The ads cost {money(k['max_cost_per_result'] * 10)}, so you broke even on the first sale. Any cheaper is profit. [ESTIMATE: our math from the client's figures]\n")
    a("## 2. The one number to watch\n")
    a(f"Goal: {k['goal_event']}s. Watch **{WATCH_NAME[k['goal_event']]}**: {watch_text(w)}\n")
    a("Why cost per customer beats cost per lead: a lead is only a name. Ad A brings leads at $10 each, but 2 in 100 buy. That is $500 per customer. Ad B brings leads at $40 each, but 20 in 100 buy. That is $200 per customer. Ad A looks cheaper and costs more. (Example numbers, not this client's.)\n")
    a("## 3. The other numbers, in plain words\n")
    a("These explain why the one number moves. Do not chase them on their own.\n")
    a("- **CTR (click-through rate):** the share of people who saw the ad and tapped it. 1,000 people see it, 20 tap, CTR is 2%. Low CTR means the ad does not stop the scroll.")
    a("- **CPC (cost per click):** what one tap costs. You spend $40, get 20 taps, CPC is $2.")
    a("- **CPM (cost per 1,000 views):** what Meta charges to show the ad 1,000 times. $15 CPM means 1,000 views cost $15. High CPM means a crowded or poorly matched audience.")
    a("- **Click-to-result rate:** of the people who tap, the share who send the form or book. 20 taps and 2 leads is 10%. Low means the page or form is the problem, not the ad.")
    a("- **Frequency:** how many times the average person saw the ad. 3.0 means three times. Rising frequency with a rising cost means the ad is wearing out.")
    a(f"- **ROAS (return on ad spend):** sales divided by ad spend. Spend $100, sell $300, ROAS is 3. This client breaks even on the first sale at **{w['break_even_roas']:g}**. [ESTIMATE: our math]")
    if w["max_cost_per_qualified_lead"]:
        a(f"- **Cost per qualified lead:** spend divided by the leads who pass the client's own test for a real buyer. Target {money(w['target_cost_per_qualified_lead'])}, most {money(w['max_cost_per_qualified_lead'])}. [ESTIMATE: our math from the client's figures]")
    a("\nMeta publishes no good or bad line for CPM, frequency, hook rate, hold rate or landing page views. Compare this client with their own last 28 days.\n")
    if own:
        a("What this client's own account showed:\n")
        for o in own:
            a(f"- **CLIENT DATA** {o['metric'].replace('_', ' ')}: {fmt(o)} ({o['source']}, {o['year']}{', ' + o['note'] if o.get('note') else ''})")
        a("")
    if bms:
        a("What others paid (published data sets):\n")
        for b in bms:
            seg = f", {b['segment']}" if b.get("segment") else ""
            a(f"- **BENCHMARK** {b['metric'].replace('_', ' ')}: {fmt(b)}{seg}. Measured: {b.get('measured', 'not recorded')}. Sample: {b.get('sample', 'not recorded')}. {b['source']} ({b['year']})")
        a("\nA benchmark is a median or an average of other advertisers. Use it as a starting guess. Replace it with the client's own numbers after about 30 days of ads.\n")
    a("## 4. Rules for stop, wait, scale and tired ads\n")
    target = k["target_cost_per_result"]
    base, each = round(r["stop_base_multiple"] * target, 2), round(r["stop_per_result_multiple"] * target, 2)
    a("These are **our starting rules**, not Meta's. We chose them to protect the client's money. Change them when the client's data says so. [ESTIMATE]\n")
    a(f"- **Stop:** start with {r['stop_base_multiple']:g} times your target, which is {money(base)}. Add {r['stop_per_result_multiple']:g} times your target, {money(each)}, for each {word} so far. If the ad has spent that much, turn it off. Example: 2 {word}s gives {money(base)} + {money(2 * each)} = {money(base + 2 * each)}. An ad that truly hits the target would spend {money(base)} with 0 {word}s less than 1% of the time (our math).")
    a(f"- **Wait:** the ad spent less than that, or ran for less than {r['min_days']:g} full days, or was edited in the last 7 days. A cheap start can be luck.")
    a(f"- **Count late results fairly:** leave out the last {r['ignore_recent_days']:g} days, both the spend and the {word}s. Some {word}s show up late.")
    a(f"- **Keep:** {r['keep_min_results']:g} {word}s or more, at {money(round(r['keep_multiple'] * target, 2))} each or less ({r['keep_multiple']:g} times the target).")
    a(f"- **Scale:** raise an ad set's budget by {r['scale_step_pct']:g} percent when it has {r['scale_min_results']:g} {word}s or more in the last {r['scale_window_days']:g} days, at {money(target)} each or less. Then wait {r['scale_every_days']:g} days. Meta says a large budget change may restart learning. It publishes no percentage.")
    a(f"- **Tired ad:** all 3 are true. Each person saw it {r['fatigue_frequency']:g} times or more in 7 days. Link CTR is down {r['fatigue_ctr_drop_pct']:g} percent or more from its first week. The cost per {word} is up {r['fatigue_cost_rise_pct']:g} percent or more on the 14 days before. Then make a new version (copy the ad, change one thing). Never edit the winning ad in place.")
    a("- **Budget on the campaign?** Judge the whole campaign. Do not stop one ad set because of one row.")
    a("- **New ads:** add them in one batch a week. Meta lists a new ad in an ad set as an edit that restarts learning.\n")
    a(f"**Meta's own number:** an ad set usually leaves the learning phase after about {LEARNING_RESULTS} results in the week after its last significant edit. A pause of 7 days or longer also restarts learning.\n")
    a("## 5. Reality check\n")
    for c in checks or ["Nothing to check yet."]:
        a(f"- {c}")
    a("\n## 6. Sources\n")
    a(f"- Meta's learning phase (about 50 results in the week after the last significant edit): {LEARNING_URL} (page read 2026-12-19)")
    a(f"- Meta's list of edits that restart learning: {EDITS_URL} (page read 2026-12-19)")
    a("- Targets: the client's own revenue, cost and close rate in client.json. [ESTIMATE until real customers are counted]")
    for b in bms:
        a(f"- {b['source']} ({b['year']}): {b.get('measured', '')}")
    if not bms:
        a("- No published benchmarks saved. Run `add-benchmark` for each one you find.")
    for n in notes:
        a(f"- Note: {n}")
    return "\n".join(L) + "\n"


def fmt(b: dict) -> str:
    return {"usd": money(b["value"]), "percent": f"{b['value']:g}%", "ratio": f"{b['value']:g}", "count": f"{b['value']:g}"}[b["unit"]]


def cmd_math(a) -> int:
    d = Path(a.dir)
    client = load_json(d / "client.json", "client.json")
    w = work_out(client, goal_event_from(client, a.goal_event), a.target_share, a.qualified_rate)
    print("\n".join(w["steps"]))
    print(f"goal event: {w['goal_event']}")
    print(f"max_cost_per_result: {w['max_cost_per_result']}   target_cost_per_result: {w['target_cost_per_result']}")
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
    path = Path(a.dir) / "research" / "benchmarks.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    cur = json.loads(path.read_text()) if path.exists() else []
    key = lambda x: (x.get("metric"), x.get("source"), x.get("year"), x.get("segment"))
    cur = [x for x in cur if key(x) != key(b)] + [b]
    path.write_text(json.dumps(cur, indent=2) + "\n")
    print(f"Saved {a.metric} = {a.value} ({a.source}, {a.year}). {len(cur)} benchmarks in {path}")
    return 0


def cmd_build(a) -> int:
    d = Path(a.dir)
    today = date.fromisoformat(a.today) if a.today else date.today()
    client = load_json(d / "client.json", "client.json")
    w = work_out(client, goal_event_from(client, a.goal_event), a.target_share, a.qualified_rate)
    numbers = load_json(d / "reference" / "numbers.json", "numbers.json", required=False)
    own, own_note = own_entries(numbers, today)
    bms = load_json(d / "research" / "benchmarks.json", "benchmarks.json", required=False) or []
    notes = [own_note]
    if not bms:
        notes.append("research/benchmarks.json is empty or missing: there is no outside check on these targets")
    rules = dict(DEFAULT_RULES)
    if w["goal_event"] == "sale":
        rules["ignore_recent_days"] = SALES_IGNORE_DAYS
    k = {
        "client_key": client.get("client_key"),
        "built": today.isoformat(),
        "goal_event": w["goal_event"],
        "target_cost_per_result": w["target_cost_per_result"],
        "max_cost_per_result": w["max_cost_per_result"],
        "benchmarks": own + bms,
        "rules": rules,
        "rules_label": "Our starting rules, not Meta's. Change them when the client's own data says so.",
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
    (d / "kpis.json").write_text(json.dumps(k, indent=2) + "\n")
    (d / "kpis.md").write_text(render_md(client, k, w, own, bms, checks, notes, today))
    for c in checks:
        print(c)
    print(f"Wrote {d / 'kpis.json'} and {d / 'kpis.md'} ({own_note})")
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
        p.add_argument("--dir", default=".", help="client folder (default: here)")
        p.add_argument("--today", help="YYYY-MM-DD, for tests")

    m = sub.add_parser("math", help="show the most the client can pay per result")
    common(m)
    m.add_argument("--goal-event", choices=V.GOAL_EVENTS)
    m.add_argument("--target-share", type=float, default=TARGET_SHARE, help="target as a share of the most you can pay (default 0.5)")
    m.add_argument("--qualified-rate", help="share of ALL leads who are real buyers, for example 60%% or 0.6 (default: economics.qualified_rate)")
    b = sub.add_parser("build", help="write kpis.json and kpis.md")
    common(b)
    b.add_argument("--goal-event", choices=V.GOAL_EVENTS)
    b.add_argument("--target-share", type=float, default=TARGET_SHARE)
    b.add_argument("--qualified-rate", help="share of ALL leads who are real buyers (default: economics.qualified_rate)")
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
