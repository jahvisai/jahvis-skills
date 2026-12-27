"""Reads the newest weekly ads report, <client>/reports/latest.json, for the plan page.

No file = no section. A file this page cannot read safely = a list of problems, and the page is not built.
Only the fields the page shows are kept. A missing number stays None, and the page says "no data".
"""
import json
import math
import re

SCHEMA = "ads-report/1"
WHERE = "reports/latest.json"
NUMBERS = ["spend", "spend_before", "results", "results_before", "cost_per_result", "cost_per_result_before", "target_cost", "max_cost",
           "impressions", "reach", "frequency", "link_clicks", "landing_page_views", "cpm", "link_ctr_pct", "cost_per_link_click",
           "lpv_rate_pct", "conversion_rate_pct", "roas", "your_count", "gap", "qualified", "customers", "cost_per_qualified_lead", "cost_per_customer"]
AD_NUMBERS = ["spend", "results", "cost_per_result"]


def read(client, path=None):
    """Returns (report or None, problems). path: the report's home (ws.file("reports/latest.json")), else <client>/reports/latest.json."""
    path = path or client / "reports" / "latest.json"
    if not path.exists():
        return None, []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, OSError) as e:
        return None, [f"{WHERE} is not valid JSON ({e}). Run the weekly report again"]
    if not isinstance(raw, dict) or raw.get("schema") != SCHEMA:
        found = raw.get("schema") if isinstance(raw, dict) else None
        return None, [f"{WHERE}: the schema is {json.dumps(found)}, and this page reads {SCHEMA}. Run the weekly report again, or update this skill"]
    bad = []

    def part(d, key, kind):
        v = d.get(key)
        if isinstance(v, kind):
            return v
        bad.append(f"{WHERE}: {key} must be a {'list' if kind is list else 'group of fields'}")
        return kind()

    def text(d, key, where, required=True):
        v = d.get(key)
        if v is None and not required:
            return None
        if isinstance(v, str) and (v.strip() or not required):
            return v
        bad.append(f"{WHERE}: {where} must be text")
        return ""

    def number(d, key, where):
        v = d.get(key)
        if v is None or (isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)):
            return v
        bad.append(f"{WHERE}: {where} must be a number, or null when there is no data")
        return None

    def rows(key):
        out = []
        for i, row in enumerate(part(raw, key, list)):
            if isinstance(row, dict):
                out.append((f"{key}[{i}]", row))
            else:
                bad.append(f"{WHERE}: {key}[{i}] must be a group of fields")
        return out

    def ad(key):
        if raw.get(key) is None:
            return None
        a = part(raw, key, dict)
        return {"name": text(a, "name", f"{key}.name"), "why": text(a, "why", f"{key}.why", False),
                **{k: number(a, k, f"{key}.{k}") for k in AD_NUMBERS}} if a else None

    week, word, nums = part(raw, "week", dict), part(raw, "result_word", dict), part(raw, "numbers", dict)
    out = {"schema": SCHEMA, "week": {"label": text(week, "label", "week.label")}, "currency": text(raw, "currency", "currency", False),
           "result_word": {k: text(word, k, f"result_word.{k}") for k in ("one", "many")},
           "status": text(raw, "status", "status"), "status_label": text(raw, "status_label", "status_label"), "headline": text(raw, "headline", "headline"),
           "numbers": {k: number(nums, k, f"numbers.{k}") for k in NUMBERS},
           "meanings": [{k: text(r, k, f"{at}.{k}", k == "label") for k in ("label", "value", "meaning", "compare")} for at, r in rows("meanings")],
           "best_ad": ad("best_ad"), "worst_ad": ad("worst_ad"), "next_steps": part(raw, "next_steps", list),
           "history": [{"week_start": text(r, "week_start", f"{at}.week_start"), **{k: number(r, k, f"{at}.{k}") for k in AD_NUMBERS}} for at, r in rows("history")]}
    if not all(isinstance(x, str) for x in out["next_steps"]):
        bad.append(f"{WHERE}: next_steps must be a list of sentences")
    if any(r["week_start"] and not re.fullmatch(r"\d{4}-\d\d-\d\d", r["week_start"]) for r in out["history"]):
        bad.append(f"{WHERE}: history week_start must look like 2026-12-14")
    return (None, bad) if bad else (out, [])
