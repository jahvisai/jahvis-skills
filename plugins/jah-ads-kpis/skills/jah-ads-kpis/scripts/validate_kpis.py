#!/usr/bin/env python3
"""Check a kpis.json file. Exit 0 = valid, 1 = at least one error.

A warning never fails the check unless you pass --strict.

Usage:
  python3 validate_kpis.py kpis.json
  python3 validate_kpis.py kpis.json --today 2026-12-19 --strict
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

GOAL_EVENTS = ("lead", "call", "sale")
KINDS = ("benchmark", "own", "estimate")
UNITS = ("usd", "percent", "count", "ratio")
RULE_KEYS = ("stop_base_multiple", "stop_per_result_multiple", "min_days", "ignore_recent_days", "keep_min_results", "keep_multiple",
             "scale_min_results", "scale_window_days", "scale_step_pct", "scale_every_days",
             "fatigue_frequency", "fatigue_ctr_drop_pct", "fatigue_cost_rise_pct")
OLD_RULE_KEYS = ("min_results", "min_results_to_scale", "stop_spend_multiple")  # the stop rule before 2026-12-20. A file with one is refused
OPTIONAL_KEYS = ("break_even_roas", "qualified_rate", "target_cost_per_qualified_lead", "max_cost_per_qualified_lead",
                 "value_per_customer", "price_per_month", "months_kept", "advertiser_max_cost_per_result", "close_rate")
OPTIONAL_RULE_KEYS = ("watch_multiple",)  # newer rules: checked when present, an older file without them still passes
BUSINESS_KINDS = ("lead", "direct", "membership")  # lead: close rate used; direct and membership: the result is the sale
MAX_AGE_MONTHS = 18
URL_RE = re.compile(r"^https?://[^\s]+\.[^\s]+$")


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def parse_when(text, year: int) -> date:
    """Published date if given (YYYY-MM-DD or YYYY-MM), else July 1 of the year."""
    if isinstance(text, str):
        m = re.match(r"^(\d{4})-(\d{2})(?:-(\d{2}))?$", text.strip())
        if m:
            try:
                return date(int(m.group(1)), int(m.group(2)), int(m.group(3) or 1))
            except ValueError:
                pass
    return date(year, 7, 1)


def months_between(a: date, b: date) -> int:
    return (b.year - a.year) * 12 + (b.month - a.month) - (1 if b.day < a.day else 0)


def check_benchmark(b: dict, today: date) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for one benchmarks[] entry."""
    errs: list[str] = []
    warns: list[str] = []
    if not isinstance(b, dict):
        return ["entry is not an object"], []
    name = b.get("metric") or "?"
    if not str(b.get("metric") or "").strip():
        errs.append("metric is missing")
    if not is_num(b.get("value")) or b.get("value") < 0:
        errs.append(f"{name}: value must be a number, 0 or more")
    if b.get("unit") not in UNITS:
        errs.append(f"{name}: unit must be one of {', '.join(UNITS)}")
    kind = b.get("kind")
    if kind not in KINDS:
        errs.append(f"{name}: kind must be one of {', '.join(KINDS)}")
    src = str(b.get("source") or "").strip()
    if not src:
        errs.append(f"{name}: no source. A number with no source is refused")
    year = b.get("year")
    if not isinstance(year, int) or isinstance(year, bool) or not (2000 <= year <= today.year):
        errs.append(f"{name}: year is missing or not a real year (got {year!r}). A number with no year is refused")
        year = None
    if kind == "benchmark":
        if src and not URL_RE.match(src):
            errs.append(f"{name}: a benchmark source must be the web address of the published data set")
        if not str(b.get("measured") or "").strip():
            errs.append(f"{name}: say what it measured (for example 'median cost per lead, leads campaigns, dentists, US')")
        sample = str(b.get("sample") or "").strip()
        if not sample:
            errs.append(f"{name}: no sample. Write how many campaigns or advertisers it covers, or 'not stated'")
        elif sample.lower().startswith("not stated"):
            warns.append(f"{name}: the source does not state its sample size. Treat it as a rough guide")
        if year:
            when = parse_when(b.get("published"), year)
            age = months_between(when, today)
            if age > MAX_AGE_MONTHS:
                warns.append(f"{name}: about {age} months old (limit {MAX_AGE_MONTHS}). Look for a newer edition")
    return errs, warns


def validate(k: dict, today: date) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    if not isinstance(k, dict) or not k:
        return ["kpis.json is empty or not an object"], []
    for key in ("goal_event", "target_cost_per_result", "max_cost_per_result", "benchmarks", "rules"):
        if key not in k:
            errs.append(f"missing key: {key}")
    if k.get("goal_event") not in GOAL_EVENTS:
        errs.append(f"goal_event must be one of {', '.join(GOAL_EVENTS)}")
    t, m = k.get("target_cost_per_result"), k.get("max_cost_per_result")
    if not is_num(t) or t <= 0:
        errs.append("target_cost_per_result must be a number above 0")
    if not is_num(m) or m <= 0:
        errs.append("max_cost_per_result must be a number above 0")
    if is_num(t) and is_num(m) and t > m:
        errs.append("target_cost_per_result is higher than max_cost_per_result")
    rules = k.get("rules")
    if isinstance(rules, dict):
        old = [key for key in OLD_RULE_KEYS if key in rules]
        if old:
            errs.append(f"rules holds old keys ({', '.join(old)}). The stop rule changed. Run jah-ads-kpis again to write the new rules")
        for key in RULE_KEYS:
            if not is_num(rules.get(key)) or rules.get(key) <= 0:
                errs.append(f"rules.{key} must be a number above 0")
        for key in OPTIONAL_RULE_KEYS:
            if key in rules and (not is_num(rules[key]) or rules[key] <= 0):
                errs.append(f"rules.{key} must be a number above 0")
        if is_num(rules.get("watch_multiple")) and is_num(rules.get("stop_base_multiple")) and rules["watch_multiple"] >= rules["stop_base_multiple"]:
            warns.append("rules.watch_multiple is at or above stop_base_multiple, so the watch line never shows before the stop line")
        if is_num(rules.get("scale_min_results")) and is_num(rules.get("keep_min_results")) and rules["scale_min_results"] < rules["keep_min_results"]:
            errs.append("rules.scale_min_results is lower than keep_min_results. Scaling needs more proof than keeping")
        if is_num(rules.get("scale_every_days")) and rules["scale_every_days"] < 7:
            warns.append("rules.scale_every_days is under 7, so two raises can land inside one learning week. Our starting rule is 7")
        if is_num(rules.get("scale_step_pct")) and rules["scale_step_pct"] > 30:
            warns.append("rules.scale_step_pct above 30 can restart Meta's learning. Our default is 20")
        if is_num(rules.get("stop_base_multiple")) and rules["stop_base_multiple"] < 1:
            errs.append("rules.stop_base_multiple under 1 would stop an ad before it spent the target for one result")
    elif "rules" in k:
        errs.append("rules must be an object")
    for key in OPTIONAL_KEYS:
        if k.get(key) is not None and (not is_num(k[key]) or k[key] <= 0):
            errs.append(f"{key} must be a number above 0, or null")
    kind = k.get("business_kind")
    if kind is not None and kind not in BUSINESS_KINDS:
        errs.append(f"business_kind must be one of {', '.join(BUSINESS_KINDS)}")
    if kind == "lead" and k.get("goal_event") in ("lead", "call") and not is_num(k.get("close_rate")):
        errs.append("a lead business needs close_rate: how many of 100 leads become customers")
    if k.get("estimate") is True:
        warns.append("these targets use an ESTIMATE (a 1 month floor for months kept). Fill the real number and build again")
    if k.get("max_cost_source") not in (None, "math", "advertiser"):
        errs.append("max_cost_source must be math or advertiser")
    bms = k.get("benchmarks")
    if isinstance(bms, list):
        if not bms:
            warns.append("benchmarks is empty: the targets rest on the business's own money only, with no outside check")
        for b in bms:
            e, w = check_benchmark(b, today)
            errs += e
            warns += w
    elif "benchmarks" in k:
        errs.append("benchmarks must be a list")
    return errs, warns


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Check a kpis.json file against the contract.")
    ap.add_argument("kpis", help="path to kpis.json")
    ap.add_argument("--today", help="YYYY-MM-DD, for tests")
    ap.add_argument("--strict", action="store_true", help="a warning also fails")
    a = ap.parse_args(argv)
    today = date.fromisoformat(a.today) if a.today else date.today()
    p = Path(a.kpis)
    if not p.exists():
        print(f"ERROR no file at {p}")
        return 1
    try:
        k = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        print(f"ERROR not valid JSON: {e}")
        return 1
    errs, warns = validate(k, today)
    for w in warns:
        print("WARN  " + w)
    for e in errs:
        print("ERROR " + e)
    n = len(k.get("benchmarks", [])) if isinstance(k, dict) and isinstance(k.get("benchmarks"), list) else 0
    print(f"{n} benchmark entries checked, {len(errs)} errors, {len(warns)} warnings")
    return 1 if errs or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
