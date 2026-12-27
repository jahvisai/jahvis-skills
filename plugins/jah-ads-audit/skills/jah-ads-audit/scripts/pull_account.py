#!/usr/bin/env python3
"""Read a Meta ad account. GET requests only: this script cannot change anything in Meta.

  python3 pull_account.py --folder .                 # reads .env, prints what it can read (--client . works the same)
  python3 pull_account.py --folder . --out raw/      # also saves each read as a JSON file in raw/

Needs META_ACCESS_TOKEN and META_AD_ACCOUNT_ID in a .env file (the folder you pass, the ads folder or the work folder
above it) or in the environment. Keys are never printed.
Exit codes: 0 all core reads worked, 1 a core read failed, 2 missing key or bad arguments.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402
import breakdowns  # noqa: E402
import metaapi as m  # noqa: E402

CORE = ("account", "campaigns", "adsets", "ads", "ins_30d_ad")
INS_FIELDS = ("campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,spend,impressions,reach,frequency,"
              "inline_link_clicks,inline_link_click_ctr,cpm,actions,date_start,date_stop")


def pull(api: m.MetaReadOnly, act: str, today, days: int = 30) -> dict:
    """Every read the audit needs. `today` is the date in the ad account's time zone; windows end yesterday."""
    rng = lambda a, b: json.dumps({"since": m.day(today, a), "until": m.day(today, b)})
    ins = lambda tr: dict(level="ad", fields=INS_FIELDS, time_range=tr, limit=200)
    raw = {
        "account": api.get(act, fields="id,name,account_status,disable_reason,currency,timezone_name,amount_spent,"
                                      "spend_cap,created_time,funding_source,business{id,name}"),
        "campaigns": api.get(act + "/campaigns", limit=200, fields="id,name,status,effective_status,objective,"
                             "daily_budget,lifetime_budget,created_time,start_time,stop_time"),
        "adsets": api.get(act + "/adsets", limit=200, fields="id,name,campaign_id,status,effective_status,"
                          "optimization_goal,daily_budget,lifetime_budget,learning_stage_info,promoted_object,"
                          "attribution_spec,end_time,created_time,issues_info,targeting"),
        "ads": api.get(act + "/ads", limit=200, fields="id,name,adset_id,campaign_id,status,effective_status,"
                       "created_time,issues_info"),
        "pixels": api.get(act + "/adspixels", fields="id,name,last_fired_time,creation_time"),
        "audiences": api.get(act + "/customaudiences", limit=200, fields="id,subtype"),
        "saved_audiences": api.get(act + "/saved_audiences", limit=200, fields="id"),
        "pages": api.get(act + "/promote_pages", fields="id,name", limit=50),
        "activities": api.get(act + "/activities", limit=200, fields="event_time,event_type,application_name",
                              since=m.day(today, 30), until=m.day(today, -1)),
        "ins_30d_ad": api.get(act + "/insights", **ins(rng(days, 1))),
        "ins_last7_ad": api.get(act + "/insights", **ins(rng(7, 1))),
        "ins_last14_ad": api.get(act + "/insights", **ins(rng(14, 1))),
        "ins_prev14_ad": api.get(act + "/insights", **ins(rng(28, 15))),
        "dates": {"today": m.day(today), "window_days": days,
                  "window": [m.day(today, days), m.day(today, 1)],
                  "last7": [m.day(today, 7), m.day(today, 1)], "last14": [m.day(today, 14), m.day(today, 1)], "prev14": [m.day(today, 28), m.day(today, 15)]},
    }
    raw.update(breakdowns.pull(api, act, rng(days, 1)))  # spend by country and by placement; a failed read is "not returned"
    pixel_events = {}
    for p in m.rows(raw["pixels"])[:3]:
        pixel_events[p["id"]] = api.get(p["id"] + "/stats", aggregation="event",
                                        start_time=str(int(_epoch(today, 7))))
    raw["pixel_events"] = pixel_events
    ids = sorted(interest_names(m.rows(raw["adsets"])))
    if ids:  # Meta says which interests are no longer valid (retired)
        raw["interest_check"] = api.get("search", type="adinterestvalid", interest_fbid_list=json.dumps(ids[:500]))
    return raw


def interest_names(adsets) -> dict:
    """Interest id -> name for every interest an ad set targets."""
    seen = {}
    for s in adsets:
        t = s.get("targeting") or {}
        for block in (t.get("flexible_spec") or []) + [t]:
            for i in block.get("interests") or []:
                if isinstance(i, dict) and i.get("id"):
                    seen[str(i["id"])] = i.get("name") or str(i["id"])
    return seen


def _epoch(today, back):
    from datetime import datetime, timezone, timedelta
    d = datetime(today.year, today.month, today.day, tzinfo=timezone.utc) - timedelta(days=back)
    return d.timestamp()


def env_folder(folder) -> Path:
    """The first of: the folder given, the ads folder, the work folder above it, that holds a .env. Else the folder given."""
    ws = advertiser.locate(folder)
    for d in (ws.start, ws.ads, ws.root):
        if (d / ".env").is_file():
            return d
    return Path(folder)


def connect(client: Path):
    env = m.read_env(client)
    token, acct = env.get("META_ACCESS_TOKEN"), env.get("META_AD_ACCOUNT_ID")
    if not token or not acct:
        print("META_ACCESS_TOKEN and META_AD_ACCOUNT_ID must both be set in .env (names only shown, never values).",
              file=sys.stderr)
        return None, None
    act = acct if acct.startswith("act_") else "act_" + acct
    api = m.MetaReadOnly(token, env.get("META_API_VERSION") or m.DEFAULT_VERSION, env.get("META_APP_SECRET", ""))
    return api, act


def pull_for_client(client: Path, days: int = 30):
    api, act = connect(client)
    if not api:
        return None
    first = api.get(act, fields="timezone_name")
    tz = first.get("timezone_name") if isinstance(first, dict) else None
    today, known = m.account_today(tz)
    raw = pull(api, act, today, days)
    raw["dates"]["timezone"] = tz if known else "UTC (the account time zone could not be read)"
    return raw


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the ads folder (default: this folder)")
    p.add_argument("--out", help="save each read as a JSON file in this folder")
    p.add_argument("--days", type=int, default=30, help="days of delivery to read (default 30)")
    a = p.parse_args(argv)
    raw = pull_for_client(env_folder(a.client), a.days)
    if raw is None:
        return 2
    bad = [k for k in CORE if m.failed(raw[k])]
    if a.out:
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        for k, v in raw.items():
            (out / f"{k}.json").write_text(json.dumps(v, indent=1))
    for k in CORE:
        print(f"{k}: {'FAILED ' + str(raw[k].get('error')) if k in bad else str(len(m.rows(raw[k]))) + ' rows' if k != 'account' else 'ok'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
