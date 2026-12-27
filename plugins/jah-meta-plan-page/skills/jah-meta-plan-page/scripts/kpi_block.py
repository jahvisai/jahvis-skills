"""The KPI section in plain words: each number, our target, the average elsewhere, when we step in, the money math, and the rules.

Everything comes from kpis.json and the facts (advertiser.json, or an old client.json). Nothing is invented: with no number, the cell says so.
"""
import re

# key: (name, plain meaning). Order is the order on the page.
METRICS = {
    "cpl": ("Cost per lead", "What we pay in ads for 1 sent form. A lead is 1 person who gave us their details."),
    "customer": ("Cost per new customer", "What we pay in ads to win 1 real customer. This number matters most."),
    "cpc": ("Cost per click", "What we pay each time 1 person taps the ad."),
    "ctr": ("Click rate", "Out of 100 times the ad is shown, how many get a tap. Low means the picture or words are not working."),
    "cpm": ("Cost per 1,000 views", "What it costs to show the ad 1,000 times. It helps us see why other costs moved."),
    "cvr": ("Page sign-up rate", "Out of 100 people who open the page, how many send the form. Low means the page is the problem, not the ad."),
    "roas": ("Sales per ad dollar", "Sales divided by ad money. 2 means $2 in sales for each $1 of ads."),
}
# When a supporting number is worse than it should be, this is where we look.
LOOK = {"cpc": "we try a new picture or first line", "ctr": "we try a new picture or first line", "cpm": "we check who sees the ad",
        "cvr": "we fix the page before the ad", "roas": "we check the offer and the follow-up"}


def metric_key(name):
    n = str(name).lower().replace("_", " ")
    for key, pat in (("cpl", r"per lead|\bcpl\b"), ("customer", r"per (new )?(customer|purchase|sale|client|acquisition)|\bcpa\b|\bcac\b"),
                     ("cpc", r"per (link )?click|\bcpc\b"), ("ctr", r"click.?through|click rate|\bctr\b"), ("cpm", r"1,?000|thousand|\bcpm\b"),
                     ("cvr", r"conversion rate|sign.?up rate|\bcvr\b"), ("roas", r"\broas\b|return on ad|sales per")):
        if re.search(pat, n):
            return key
    return ""


def num(v):
    """A number from 30, "30", "$1,200" or "20 new bookings". None when there is none."""
    if isinstance(v, bool) or v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"\d[\d,]*(?:\.\d+)?", str(v))
    return float(m.group().replace(",", "")) if m else None


def money(v):
    n = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    if n is None:
        try:
            n = float(v)
        except (TypeError, ValueError):
            return "not set" if v in (None, "") else str(v)
    return f"${n:,.2f}".replace(".00", "")


def value(b):
    unit = str(b.get("unit", "")).strip()
    if unit.lower() in ("usd", "$", "dollars", "us dollars"):
        return money(b["value"])
    if unit.lower() in ("percent", "%", "pct"):
        return f"{b['value']}%"
    return f"{b['value']} {unit}".strip()


def result_key(kpi):
    g = str(kpi["goal_event"]).lower()
    return "customer" if re.search(r"purchase|sale|customer", g) else "cpl" if re.search(r"lead|form|book", g) else ""


def close_rate(client, kpi):
    r = num((client.get("economics") or {}).get("close_rate"))
    r = num(kpi.get("close_rate")) if r is None else r
    if r is not None and r > 1:
        r /= 100
    return r if r and 0 < r <= 1 else None


def number_rows(client, kpi):
    """[number, what it means, our target, average elsewhere, when we step in]"""
    rules, target, most = kpi["rules"], kpi["target_cost_per_result"], kpi["max_cost_per_result"]
    main = result_key(kpi)
    avg, aim = {}, {}
    for b in kpi["benchmarks"]:
        k = metric_key(b["metric"])
        if b["kind"] == "benchmark":
            avg.setdefault(k, f"{value(b)} ({b['year']})")
        else:
            aim.setdefault(k, f"{value(b)} ({'measured in your account' if b['kind'] == 'own' else 'estimate'})")
    none = "No fair average found yet"
    name, means = METRICS.get(main, ("Cost per result", "What we pay in ads for 1 result you care about."))
    rows = [[name, means, f"{money(target)} or less", avg.get(main, none) if main else none,
             f"An ad spent {stop_words(kpi)} with 0 results. Each result adds {money(round(num(target) * rules['stop_per_result_multiple'], 2))}" if num(target) is not None else f"An ad spent {stop_words(kpi)}"]]
    rate = close_rate(client, kpi)
    if main != "customer" and rate and num(target) is not None and num(most) is not None:
        n, m = METRICS["customer"]
        rows.append([n, m, f"{money(round(num(target) / rate))} or less (estimate)", avg.get("customer", none), f"Over {money(round(num(most) / rate))} each"])
    for k in ("cpc", "ctr", "cpm", "cvr", "roas"):
        if k in avg or k in aim:
            n, m = METRICS[k]
            rows.append([n, m, aim.get(k, "No target of its own. It explains the cost above"), avg.get(k, none),
                         f"When the cost above is too high and this number is why, {LOOK[k]}"])
    rows.append(["Times each person saw the ad", "The average number of times 1 person has seen the same ad. Too many and people stop looking.",
                 f"Under {rules['fatigue_frequency']:g} in 7 days", none, f"At {rules['fatigue_frequency']:g}, if clicks fell and the cost rose too: we make a new picture"])
    return rows


def money_rows(client, kpi):
    """Question and answer pairs, or [] when the facts do not have the 3 numbers."""
    e = client.get("economics") or {}
    earn, cost, rate = num(e.get("revenue_per_customer")), num(e.get("cost_to_deliver")), close_rate(client, kpi)
    target, most = num(kpi["target_cost_per_result"]), num(kpi["max_cost_per_result"])
    if earn is None or cost is None or not rate or target is None or most is None:
        return []
    profit, one = earn - cost, METRICS[result_key(kpi)][0].replace("Cost per ", "") if result_key(kpi) else "result"
    rows = [["What does 1 new customer leave you, before ads?", f"{money(earn)} they pay, less {money(cost)} it costs you to serve them. That leaves {money(profit)}."]]
    each = profit
    if result_key(kpi) != "customer":
        each = profit * rate
        rows.append([f"How many {one}s become customers?", f"About {rate * 10:g} in 10."])
        rows.append([f"What is 1 {one} worth to you?", f"About {money(round(each, 2))}. That is {money(profit)} times {rate:g}."])
    rows.append([f"What do we aim to pay for 1 {one}?", f"{money(target)}. That would leave you about {money(round(each - target, 2))}." if each > target
                 else f"{money(target)}. That is more than 1 {one} earns on the first sale, so this plan needs repeat sales to pay back."])
    rows.append([f"What is the most we pay for 1 {one}?", f"{money(most)}." + (f" Above {money(round(each, 2))} you would lose money." if each >= most else
                 f" You break even at {money(round(each, 2))}, so near this limit the first sale loses money.")])
    budget = num((client.get("budget") or {}).get("monthly"))
    if budget and target:
        rows.append(["What could the monthly budget bring?", f"{money(budget)} at {money(target)} each is about {budget / target:,.0f} {one}s a month (estimate)."])
    return rows


def stop_words(kpi, results=0):
    """The spend at which an ad with this many results is turned off, as money or in words when the target is not a number."""
    r, target = kpi["rules"], num(kpi["target_cost_per_result"])
    if target is None:
        return f"{r['stop_base_multiple']:g} times the target, plus {r['stop_per_result_multiple']:g} times the target for each result"
    return money(round(target * (r["stop_base_multiple"] + r["stop_per_result_multiple"] * results), 2))


def rule_rows(client, kpi):
    """[rule, what happens, why]"""
    r, target = kpi["rules"], kpi["target_cost_per_result"]
    t = num(target)
    example = f" With 2 results, that is {stop_words(kpi, 2)}." if t is not None else ""
    keep_at = money(round(t * r["keep_multiple"], 2)) if t is not None else f"{r['keep_multiple']:g} times the target"
    return [
        ["Turn an ad off", f"Start with {r['stop_base_multiple']:g} times our target. Add {r['stop_per_result_multiple']:g} times our target for each result so far. If the ad has spent that much, we turn it off.",
         f"With 0 results, that is {stop_words(kpi)}.{example}" if t is not None else "The money works harder in another ad."],
        ["Wait", f"The ad spent less than that, or ran for less than {r['min_days']:g} full days: we let it run.", "1 or 2 results can be luck."],
        ["Keep an ad", f"{r['keep_min_results']:g} or more results at {keep_at} or less each: we keep it running.", "That is enough results to trust the cost."],
        ["Spend more on an ad set", f"{r['scale_min_results']:g} or more results in the last {r['scale_window_days']:g} days at {money(target)} or less each: we raise its budget {r['scale_step_pct']:g}%, then wait {r['scale_every_days']:g} days.", "An ad set is a group of ads that share 1 budget. More money needs more proof."],
        ["Replace a worn-out ad", f"All 3 are true: each person saw it {r['fatigue_frequency']:g} times in 7 days, clicks fell {r['fatigue_ctr_drop_pct']:g}% from its first week, and the cost went up {r['fatigue_cost_rise_pct']:g}%. We make a new picture.", "People stop noticing it."],
        ["Pause everything", "The form or the tracking breaks: we pause every ad the same day.", "We would pay for visits we cannot count."],
    ]


def who_decides(client):
    who = (client.get("budget") or {}).get("approver") or "You"
    return f"We turn ads off. {who} {'approve' if who == 'You' else 'approves'} any extra money."
