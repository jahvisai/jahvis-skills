#!/usr/bin/env python3
"""Spend by country and by placement, when Meta sent that breakdown, and spend outside the countries you named.

Read only. Standard library only. A breakdown Meta did not send is "not returned", never 0.
The countries you sell to come from kpis.json "countries", then advertiser.json "countries" (or targeting.countries),
as 2-letter codes like ["US", "CA"]. With none named, the split is shown and nothing is flagged.
"""
from __future__ import annotations

import json

NR = "not returned"
COUNTRY = ("country",)
PLACEMENT = ("publisher_platform", "platform_position")


def _num(x):
    try:
        return None if x in (None, "") else float(x)
    except (TypeError, ValueError):
        return None


def queries(time_range: str) -> dict:
    """The two extra GET reads: key -> insights parameters. Account level, so no level is passed."""
    return {"ins_country": dict(fields="spend,impressions", breakdowns=",".join(COUNTRY), time_range=time_range, limit=500),
            "ins_placement": dict(fields="spend,impressions", breakdowns=",".join(PLACEMENT), time_range=time_range, limit=500)}


def pull(api, act: str, time_range: str) -> dict:
    return {k: api.get(act + "/insights", **q) for k, q in queries(time_range).items()}


def named_countries(kpis: dict | None, adv: dict | None) -> list:
    for src in ((kpis or {}).get("countries"), (adv or {}).get("countries"), ((adv or {}).get("targeting") or {}).get("countries")):
        if isinstance(src, str):
            src = [x for x in src.replace(";", ",").split(",")]
        if isinstance(src, list) and src:
            return sorted({str(x).strip().upper() for x in src if str(x).strip()})
    return []


def _split(read, keys) -> list | None:
    """[(label, spend)] biggest first, or None when the read failed or the rows carry no breakdown."""
    if not isinstance(read, dict) or "error" in read or not isinstance(read.get("data"), list):
        return None
    rows = [r for r in read["data"] if isinstance(r, dict) and all(k in r for k in keys)]
    if not rows:
        return None
    out: dict = {}
    for r in rows:
        label = " ".join(str(r[k]) for k in keys).replace("_", " ")
        s = _num(r.get("spend"))
        if s is not None:
            out[label] = round(out.get(label, 0.0) + s, 2)
    return sorted(out.items(), key=lambda kv: -kv[1])


def summarize(raw: dict, named: list) -> dict:
    countries, placements = _split(raw.get("ins_country"), COUNTRY), _split(raw.get("ins_placement"), PLACEMENT)
    outside = [{"country": c, "spend": s} for c, s in (countries or []) if named and c.upper() not in named and s > 0]
    return {"named_countries": named, "by_country": [{"country": c, "spend": s} for c, s in countries] if countries is not None else None,
            "by_placement": [{"placement": p, "spend": s} for p, s in placements] if placements is not None else None,
            "outside_named": outside, "outside_spend": round(sum(o["spend"] for o in outside), 2) if outside else 0.0 if countries is not None and named else None}


def lines(b: dict, money) -> list:
    """Plain lines for a report or an audit."""
    out = []
    if b["by_country"] is None:
        out.append("Spend by country: %s." % NR)
    else:
        total = sum(x["spend"] for x in b["by_country"]) or 0
        out.append("Spend by country: " + ", ".join("%s %s" % (x["country"], money(x["spend"])) for x in b["by_country"][:8]) + ".")
        if not b["named_countries"]:
            out.append("No countries are named in kpis.json or advertiser.json (\"countries\": [\"US\"]), so no spend is flagged.")
        elif b["outside_named"]:
            pct = round(b["outside_spend"] / total * 100) if total else 0
            out.append("WARNING: %s (%d%% of spend) went to countries you did not name (%s). Check the ad sets' locations." % (
                money(b["outside_spend"]), pct, ", ".join(o["country"] for o in b["outside_named"])))
        else:
            out.append("All spend went to the countries you named (%s)." % ", ".join(b["named_countries"]))
    if b["by_placement"] is None:
        out.append("Spend by placement: %s." % NR)
    else:
        out.append("Spend by placement: " + ", ".join("%s %s" % (x["placement"], money(x["spend"])) for x in b["by_placement"][:8]) + ".")
    return out


if __name__ == "__main__":
    print(json.dumps(summarize({}, []), indent=1))
