#!/usr/bin/env python3
"""Pull and rank competitor ads from the Meta Ad Library. Standard library only.

Two ways in:
  Paid, fast:  ScrapeCreators (needs SCRAPECREATORS_API_KEY in .env). balance, find-page, plan, pull
               Optional backup: Apify (APIFY_API_TOKEN in .env). It runs only when a rule in SKILL.md says so.
  Free, slow:  copy ads by hand from the Meta Ad Library into a paste sheet. paste-sheet, import-manual

Then for both:  rank  (writes research/ranked.json and prints the top ads)

Run inside the client folder (or pass --dir). The key is read from .env or the environment.
It goes in a request header only and is never printed.

Exit codes of pull: 0 = complete. 3 = partial: the ads it got are saved, some are missing. 2 = needs --confirm. 1 = failed.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

API = "https://api.scrapecreators.com"
KEY_NAME = "SCRAPECREATORS_API_KEY"
DEFAULT_MAX_PAGES = 5
DEFAULT_RESERVE = 20          # credits always left in the account
ADS_PER_CALL = 30             # what one call returned when we tested (2026-12-19). A guess for the plan only.
BACKUP_KEY = "APIFY_API_TOKEN"
APIFY = "https://api.apify.com/v2"
ACTOR = "curious_coder~facebook-ads-library-scraper"
BACKUP_MAX_USD = 0.25         # the most one backup run may cost. Apify stops the run there.
BACKUP_USD_PER_AD = 0.00075   # the actor's listed price, 2026-12-19
BACKUP_WAIT_SECONDS = 900
MAX_EMPTY_PAGES = 3           # one empty page is normal. This many in a row is not.
MAX_BAD_SHARE = 0.2           # over 20% of ads with no date, or no text and no media
PARTIAL = 3
TIERS = ("direct", "adjacent", "outside")
CSV_COLUMNS = ["advertiser", "page_id", "ad_library_id", "start_date", "format", "primary_text", "headline",
               "cta", "landing_url", "copies", "ad_library_url", "tier", "notes"]


class Fail(Exception):
    pass


class SourceDown(Fail):
    """ScrapeCreators cannot answer. This is a reason to try the backup."""


class BadRequest(Fail):
    """ScrapeCreators says the request is wrong. The backup would fail too, so nothing else is tried."""


# ---------- key and network ----------

def env_value(d: Path, name: str) -> str:
    value = os.environ.get(name, "").strip()
    env = d / ".env"
    if not value and env.exists():
        for line in env.read_text().splitlines():
            m = re.match(rf"^\s*(?:export\s+)?{name}\s*=\s*(.*)$", line)
            if m:
                value = m.group(1).strip().strip("'\"")
    return value


def read_key(d: Path) -> str:
    key = env_value(d, KEY_NAME)
    if not key:
        raise Fail(f"{KEY_NAME} was not found in {d / '.env'} or the environment. Add the line {KEY_NAME}=... to .env (never paste the key in chat). "
                   "No key? Use the free route: paste-sheet, then import-manual.")
    return key


def call(url: str, headers: dict, body: dict | None = None, timeout: int = 120) -> tuple[int, object]:
    """One request. Returns (status, data). Status 0 means no answer. Never raises, never prints a header."""
    req = urllib.request.Request(url, headers={"Accept": "application/json", "Content-Type": "application/json", "User-Agent": "jah-ads-research/1.1", **headers},
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return getattr(r, "status", 200), json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, {}
    except (OSError, ValueError):
        return 0, {}


def call_retry(url: str, headers: dict, tries: int = 3) -> tuple[int, object]:
    for i in range(tries):
        status, data = call(url, headers)
        if status not in (0, 429) and status < 500:
            break
        if i < tries - 1:
            time.sleep(2 * (i + 1))
    return status, data


def http_get(path: str, key: str, params: dict | None = None) -> dict:
    """GET one ScrapeCreators endpoint. The key goes in a header, never in the address."""
    url = API + path + ("?" + urllib.parse.urlencode({k: v for k, v in (params or {}).items() if v not in (None, "")}) if params else "")
    status, data = call_retry(url, {"x-api-key": key})
    if status == 200 and isinstance(data, dict):
        return data
    if status == 400:
        raise BadRequest("ScrapeCreators says the request is wrong (400). Check the page ID and the country code.")
    why = {401: "ScrapeCreators refused the key (401). Check the key in .env is the current one",
           402: "ScrapeCreators says out of credits, or this key reached its limit (402)",
           403: "ScrapeCreators blocked the request (403)",
           0: "could not reach ScrapeCreators after 3 tries"}.get(status)
    raise SourceDown(why or f"ScrapeCreators answered HTTP {status}" + (" 3 times" if status == 429 or status >= 500 else ""))


def balance(key: str) -> int:
    d = http_get("/v1/account/credit-balance", key)
    n = d.get("creditCount")
    if not isinstance(n, (int, float)):
        raise SourceDown("the credit balance answer had no creditCount")
    return int(n)


# ---------- the backup: Apify ----------

def apify_left(token: str) -> float | None:
    """Dollars left this month on the Apify account. None = the token was refused or Apify is down."""
    status, d = call_retry(APIFY + "/users/me/limits", {"Authorization": "Bearer " + token})
    try:
        return float(d["data"]["limits"]["maxMonthlyUsageUsd"]) - float(d["data"]["current"]["monthlyUsageUsd"]) if status == 200 else None
    except (KeyError, TypeError, ValueError):
        return None


def apify_pull(token: str, page_id: str, country: str, status: str, max_ads: int) -> tuple[list, str | None]:
    """One capped run for one page. Returns (ads, problem). problem None = it got everything."""
    auth = {"Authorization": "Bearer " + token}
    left = apify_left(token)
    if left is None:
        return [], f"Apify refused the token or is down. Check {BACKUP_KEY}"
    cap = min(BACKUP_MAX_USD, left)
    if cap < 0.05:
        return [], f"the Apify account has ${max(left, 0):.2f} left this month, which is too little for a run"
    library = "https://www.facebook.com/ads/library/?" + urllib.parse.urlencode(
        {"active_status": status.lower(), "ad_type": "all", "country": country, "media_type": "all", "search_type": "page", "view_all_page_id": page_id})
    code, d = call(f"{APIFY}/acts/{ACTOR}/runs?waitForFinish=60&maxTotalChargeUsd={cap:.2f}", auth, {"urls": [{"url": library}], "count": max_ads, "scrapeAdDetails": False})
    run = d.get("data") if isinstance(d, dict) else None
    if code not in (200, 201) or not run:
        return [], f"Apify did not start the run (status {code})"
    began = time.time()
    while run.get("status") in ("READY", "RUNNING") and time.time() - began < BACKUP_WAIT_SECONDS:
        _, d = call_retry(f"{APIFY}/actor-runs/{run['id']}?waitForFinish=60", auth)
        run = (d.get("data") if isinstance(d, dict) else None) or run
    code, ads = call_retry(f"{APIFY}/datasets/{run['defaultDatasetId']}/items?clean=true", auth)
    ads = [x for x in ads if isinstance(x, dict) and x.get("ad_archive_id")] if isinstance(ads, list) else []
    if code != 200 or run.get("status") != "SUCCEEDED":
        return ads, f"the Apify run ended as {run.get('status')} with {len(ads)} ads"
    if len(ads) >= max_ads:
        return ads, f"the Apify run reached the limit of {max_ads} ads"
    if len(ads) * BACKUP_USD_PER_AD >= cap * 0.95:
        return ads, f"the Apify run reached its ${cap:.2f} spending cap"
    return ads, None


# ---------- files ----------

def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
    tmp.replace(path)


def load_competitors(d: Path) -> list[dict]:
    p = d / "research" / "competitors.json"
    if not p.exists():
        raise Fail(f"{p} not found. Make it first: a list of {{\"name\", \"page_id\", \"tier\"}} (tier: {', '.join(TIERS)}).")
    try:
        rows = json.loads(p.read_text())
    except json.JSONDecodeError as e:
        raise Fail(f"{p} is not valid JSON: {e}")
    if not isinstance(rows, list) or not rows:
        raise Fail(f"{p} has no competitors. 0 competitors is a failure, not a pass.")
    seen = set()
    for r in rows:
        if not isinstance(r, dict) or not str(r.get("name", "")).strip():
            raise Fail("every competitor needs a name")
        pid = str(r.get("page_id", "")).strip()
        if not pid.isdigit():
            raise Fail(f"{r.get('name')}: page_id must be the number from the Ad Library address (view_all_page_id=...). Run find-page to look it up and check it by eye.")
        if r.get("tier", "direct") not in TIERS:
            raise Fail(f"{r.get('name')}: tier must be one of {', '.join(TIERS)}")
        if pid in seen:
            raise Fail(f"page_id {pid} is listed twice")
        seen.add(pid)
        r["page_id"] = pid
        r.setdefault("tier", "direct")
    return rows


# ---------- normalizing ----------

def iso_from_epoch(v) -> str | None:
    if isinstance(v, (int, float)) and v > 0:
        return datetime.fromtimestamp(v, tz=timezone.utc).date().isoformat()
    return None


def card_text(card) -> str:
    b = (card or {}).get("body")
    return str((b.get("text") if isinstance(b, dict) else b) or "").strip()


def usable(row: dict) -> bool:
    return bool(row.get("start_date") and (row.get("primary_text") or row.get("media")))


def normalize(ad: dict, comp: dict, pulled: str, source: str = "scrapecreators") -> dict:
    snap = ad.get("snapshot") or {}
    body = ((snap.get("body") or {}).get("text") or "").strip()
    cards = snap.get("cards") or []
    fmt = str(snap.get("display_format") or "").upper()
    if not body and cards:
        body = card_text(cards[0])
    media = []
    for im in (snap.get("images") or [])[:2]:
        if im.get("original_image_url") or im.get("resized_image_url"):
            media.append({"type": "image", "url": im.get("original_image_url") or im.get("resized_image_url")})
    for vd in (snap.get("videos") or [])[:1]:
        u = vd.get("video_hd_url") or vd.get("video_sd_url")
        if u:
            media.append({"type": "video", "url": u})
    for n, card in enumerate(cards, 1):          # a carousel keeps its pictures and videos inside its cards
        card = card or {}
        u = card.get("video_hd_url") or card.get("video_sd_url")
        img = card.get("original_image_url") or card.get("resized_image_url")
        if u or img:
            media.append({"type": "video" if u else "image", "url": u or img, "card": n})
    aid = str(ad.get("ad_archive_id") or "")
    return {
        "ad_archive_id": aid,
        "competitor": comp["name"], "tier": comp["tier"], "page_id": comp["page_id"],
        "page_name": ad.get("page_name") or snap.get("page_name"),
        "is_active": ad.get("is_active"),
        "start_date": iso_from_epoch(ad.get("start_date")),
        "format": {"IMAGE": "static", "VIDEO": "video", "CAROUSEL": "carousel", "DCO": "dynamic"}.get(fmt, fmt.lower() or "unknown"),
        "primary_text": body,
        "headline": snap.get("title") or (cards[0].get("title") if cards else None),
        "description": snap.get("link_description"),
        "cta": snap.get("cta_text"),
        "landing_url": snap.get("link_url"),
        "card_count": len(cards),
        "copies": ad.get("collation_count") or 1,
        "collation_id": ad.get("collation_id"),
        "platforms": ad.get("publisher_platform") or [],
        "ad_library_url": ad.get("url") or (f"https://www.facebook.com/ads/library/?id={aid}" if aid else None),
        "media": media,
        "source": source, "pulled": pulled,
    }


# ---------- commands: balance, find-page ----------

def cmd_balance(a) -> int:
    d = Path(a.dir)
    token = env_value(d, BACKUP_KEY)
    if token:
        left = apify_left(token)
        print("Apify backup: " + (f"${left:.2f} left this month" if left is not None else f"refused the token or is down. Check {BACKUP_KEY}"))
    else:
        print(f"Apify backup: not set up (no {BACKUP_KEY}). That is fine, it is optional.")
    n = balance(read_key(d))
    print(f"ScrapeCreators credits left: {n}  (this check costs 0 credits)")
    return 0


def cmd_find(a) -> int:
    key = read_key(Path(a.dir))
    d = http_get("/v1/facebook/adLibrary/search/companies", key, {"query": a.query})
    rows = d.get("searchResults") or []
    print(f"Cost: {d.get('credits_charged', 1)} credit. Left: {d.get('credits_remaining')}")
    if not rows:
        print("No pages found. Try the brand's exact Facebook Page name.")
        return 1
    print("CHECK EACH MATCH BY EYE. A name can match the wrong company.")
    for r in rows[:10]:
        print(f"  page_id {r.get('page_id')} | {r.get('name')} | {r.get('category')} | {r.get('likes')} likes | instagram {r.get('ig_username')}")
    return 0


# ---------- plan and pull ----------

def state_path(d: Path) -> Path:
    return d / "research" / ".pull-state.json"


def load_state(d: Path) -> dict:
    p = state_path(d)
    return json.loads(p.read_text()) if p.exists() else {}


def remaining_calls(comps, state, max_pages) -> list[tuple[dict, int]]:
    out = []
    for c in comps:
        s = state.get(c["page_id"], {})
        if s.get("done"):
            continue
        left = max(max_pages - int(s.get("pages", 0)), 0)
        if left:
            out.append((c, left))
    return out


def cmd_plan(a) -> int:
    d = Path(a.dir)
    comps = load_competitors(d)
    todo = remaining_calls(comps, load_state(d), a.max_pages)
    worst = sum(n for _, n in todo)
    key, token = read_key(d), env_value(d, BACKUP_KEY)
    try:
        bal = balance(key)
    except SourceDown as e:
        if not token:
            raise
        print(f"ScrapeCreators: {e}. The backup would pull these.")
        bal = 0
    print(f"Competitors: {len(comps)}   Page cap per competitor: {a.max_pages}   Country: {a.country}   Status: {a.status}")
    for c, n in todo:
        print(f"  {c['name']} ({c['page_id']}, {c['tier']}): up to {n} calls")
    print(f"Most calls this pull can make: {worst} (1 credit each, so up to {worst} credits)")
    print(f"Credits now: {bal}   Kept in reserve: {a.reserve}")
    if worst == 0:
        print("Nothing left to pull. Run rank.")
        return 0
    if token:
        print(f"Backup: Apify, only if ScrapeCreators cannot finish. At most ${BACKUP_MAX_USD:.2f} for each competitor, so up to ${BACKUP_MAX_USD * len(todo):.2f} more.")
    else:
        print(f"Backup: none (no {BACKUP_KEY}). If ScrapeCreators cannot finish, you get a partial result.")
    if bal < worst + a.reserve:
        if not token:
            print(f"NOT ENOUGH CREDITS: need {worst} plus {a.reserve} reserve, have {bal}. Lower --max-pages or add credits.")
            return 1
        print(f"Credits may run out: {worst} plus {a.reserve} reserve needed, {bal} there. The backup takes over at the reserve.")
    print(f"Each call returns up to about {ADS_PER_CALL} ads, so a cap of {a.max_pages} pages gets about {a.max_pages * ADS_PER_CALL} ads per competitor.")
    print(f"Check the cost is fine, then run:  pull --confirm {worst}")
    return 0


class Pull:
    """One pull: the files it fills, the credits left, and which source still works."""

    def __init__(self, a, d: Path, comps: list[dict], state: dict):
        self.a, self.d, self.state = a, d, state
        self.raw_path = d / "research" / "ads-raw.json"
        self.raw = json.loads(self.raw_path.read_text()) if self.raw_path.exists() else {"source": "scrapecreators", "ads": [], "competitors": []}
        self.raw.update({"country": a.country, "status": a.status, "pulled_at": a.today or date.today().isoformat()})
        self.at = {x["ad_archive_id"]: i for i, x in enumerate(self.raw["ads"])}
        self.summary = {x["page_id"]: x for x in self.raw["competitors"] if x["page_id"] in {c["page_id"] for c in comps}}
        self.spent = 0
        self.credits = 0

    def add(self, ads: list, c: dict, source: str) -> None:
        """Join by ad ID. A row we already have stays, unless it is missing its date or content and the new one is not."""
        for ad in ads:
            row = normalize(ad, c, self.raw["pulled_at"], source)
            i = self.at.get(row["ad_archive_id"])
            if not row["ad_archive_id"]:
                continue
            if i is None:
                self.at[row["ad_archive_id"]] = len(self.raw["ads"])
                self.raw["ads"].append(row)
            elif not usable(self.raw["ads"][i]) and usable(row):
                self.raw["ads"][i] = row

    def rows(self, c: dict) -> list[dict]:
        return [x for x in self.raw["ads"] if x["page_id"] == c["page_id"]]

    def save(self, c: dict, complete: bool, why: str) -> None:
        s, rows = self.state[c["page_id"]], self.rows(c)
        self.summary[c["page_id"]] = {"name": c["name"], "page_id": c["page_id"], "tier": c["tier"], "pages_pulled": s["pages"], "ads_saved": len(rows),
                                      "total_reported_by_source": s.get("total_reported"), "complete": complete, "why_not_complete": "" if complete else why,
                                      "sources": sorted({x["source"] for x in rows})}
        self.raw["competitors"] = list(self.summary.values())
        self.raw["source"] = "+".join(sorted({x["source"] for x in self.raw["ads"]})) or "scrapecreators"
        write_json(self.raw_path, self.raw)      # save after every call so a crash loses nothing
        write_json(state_path(self.d), self.state)

    def scrapecreators(self, c: dict, pages: int, key: str) -> str | None:
        """Returns None = complete, "capped" = our own page cap, anything else = why the backup is needed."""
        a, s = self.a, self.state[c["page_id"]]
        for _ in range(pages):
            if self.credits <= a.reserve:
                raise SourceDown(f"ScrapeCreators credits reached the reserve ({self.credits} left, {a.reserve} kept)")
            asked = s.get("cursor")
            got = http_get("/v1/facebook/adLibrary/company/ads", key, {"pageId": c["page_id"], "country": a.country, "status": a.status, "cursor": asked})
            self.spent += 1
            left = got.get("credits_remaining")
            self.credits = left if isinstance(left, (int, float)) else self.credits - 1
            if got.get("success") is False:
                raise SourceDown(f"ScrapeCreators reported a failure: {got.get('message', 'no message')}")
            rows, nxt = got.get("results") or [], got.get("cursor")
            self.add(rows, c, "scrapecreators")
            s.update({"pages": s["pages"] + 1, "cursor": nxt, "empty": 0 if rows else s.get("empty", 0) + 1, "total_reported": got.get("searchResultsCount", s.get("total_reported")), "done": not nxt})
            self.save(c, False, "pull not finished")
            print(f"  {c['name']}: page {s['pages']}, {len(self.rows(c))} ads saved, source says {s.get('total_reported')} in total, credits left {self.credits}")
            if s["done"]:
                break
            if s["empty"] >= MAX_EMPTY_PAGES or nxt == asked:
                n = s["empty"]
                s["empty"] = 0
                return f"ScrapeCreators gave {n} empty pages in a row while it promised more" if n >= MAX_EMPTY_PAGES else "ScrapeCreators gave the same page twice"
        else:
            return "capped"
        rows = self.rows(c)
        if not rows:
            return "ScrapeCreators found 0 ads, so we check once"
        bad = sum(not usable(x) for x in rows)
        if bad / len(rows) > MAX_BAD_SHARE:
            return f"{bad} of {len(rows)} ScrapeCreators ads have no date, or no text and media"
        return None


def cmd_pull(a) -> int:
    d = Path(a.dir)
    comps = load_competitors(d)
    key, token = read_key(d), "" if a.no_backup else env_value(d, BACKUP_KEY)
    state = {} if a.restart else load_state(d)
    todo = remaining_calls(comps, state, a.max_pages)
    worst = sum(n for _, n in todo)
    if worst == 0:
        print("Nothing left to pull under this page cap. Run rank, or raise --max-pages to go deeper.")
        return 0
    if a.confirm != worst:
        print(f"CONFIRM STEP: this pull can make up to {worst} calls (up to {worst} credits). Run plan, say the cost out loud to the person who pays, then pass --confirm {worst}.")
        return 2
    off = None   # why ScrapeCreators is out for the rest of this pull
    bal = 0
    try:
        bal = balance(key)
    except SourceDown as e:
        if not token:
            raise
        off = str(e)
    if off is None and bal <= a.reserve:
        off = f"ScrapeCreators credits are at the reserve ({bal} left, {a.reserve} kept)"
    if not token and bal < worst + a.reserve:
        print(f"NOT ENOUGH CREDITS: need {worst} plus {a.reserve} reserve, have {bal}. Nothing was pulled. No {BACKUP_KEY} in .env, so there is no backup.")
        return 1
    if a.restart:
        state_path(d).unlink(missing_ok=True)
        (d / "research" / "ads-raw.json").unlink(missing_ok=True)
    p = Pull(a, d, comps, state)
    p.credits = bal
    partial = []
    for c, pages in todo:
        state.setdefault(c["page_id"], {"pages": 0, "cursor": None, "done": False})
        why = off
        if why is None:
            try:
                why = p.scrapecreators(c, pages, key)
            except BadRequest as e:
                raise Fail(f"{c['name']}: {e} The backup was not tried, because it would fail too. Ads pulled before this are saved.")
            except SourceDown as e:
                why = off = str(e)
        if why == "capped":
            s = state[c["page_id"]]
            why = f"stopped at your page cap of {a.max_pages} with {len(p.rows(c))} of about {s.get('total_reported')} ads. Raise --max-pages and run pull again to resume"
        elif why is not None and token:
            print(f"  {c['name']}: {why}. Trying the Apify backup (at most ${BACKUP_MAX_USD:.2f}).")
            before = len(p.rows(c))
            ads, problem = apify_pull(token, c["page_id"], a.country, a.status, max(a.max_pages * ADS_PER_CALL, ADS_PER_CALL))
            p.add(ads, c, "apify")
            print(f"  {c['name']}: the backup returned {len(ads)} ads, {len(p.rows(c)) - before} of them new")
            why = f"{why}; then {problem}" if problem else None
            if problem is None:
                state[c["page_id"]]["done"] = True
        elif why is not None:
            why += f". No {BACKUP_KEY} in .env, so there was no backup" if not a.no_backup else ". The backup is switched off (--no-backup)"
        p.save(c, why is None, why or "")
        if why is not None:
            partial.append(f"{c['name']}: {why}.")
        elif not p.rows(c):
            print(f"  {c['name']}: 0 ads from both sources. Check the page ID and the country before you believe it.")
    n = len(p.raw["ads"])
    print(f"{n} ads in {p.raw_path}. ScrapeCreators credits used this run: {p.spent}.")
    if not n:
        for line in partial:
            print("NOTE " + line)
        print("0 ads. That is a failure, not a pass.")
        return 1
    if partial:
        print("PARTIAL RESULT: the ads above are saved, but some are missing. Never read a missing ad as \"they turned it off\".")
        for line in partial:
            print("NOTE " + line)
        return PARTIAL
    print("Done. Complete.")
    return 0


# ---------- manual route ----------

def cmd_sheet(a) -> int:
    p = Path(a.dir) / "research" / "manual-ads.csv"
    if p.exists() and not a.force:
        print(f"{p} already exists. Not overwritten. Use --force to start over.")
        return 1
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="") as f:
        csv.writer(f).writerow(CSV_COLUMNS)
    print(f"Made {p}. One row per ad. start_date is YYYY-MM-DD. format is static, video or carousel. copies is 1 unless the Ad Library says several ads share the same creative and text. tier is direct, adjacent or outside.")
    return 0


def cmd_import(a) -> int:
    d = Path(a.dir)
    p = d / "research" / "manual-ads.csv"
    if not p.exists():
        raise Fail(f"{p} not found. Run paste-sheet first.")
    ads, problems = [], []
    with p.open(newline="") as f:
        for i, r in enumerate(csv.DictReader(f), start=2):
            if not any((v or "").strip() for v in r.values()):
                continue
            try:
                sd = date.fromisoformat((r.get("start_date") or "").strip()).isoformat()
            except ValueError:
                problems.append(f"row {i}: start_date must be YYYY-MM-DD (got {r.get('start_date')!r})")
                continue
            if not (r.get("advertiser") or "").strip() or not (r.get("primary_text") or "").strip():
                problems.append(f"row {i}: advertiser and primary_text are required")
                continue
            tier = (r.get("tier") or "direct").strip().lower()
            if tier not in TIERS:
                problems.append(f"row {i}: tier must be one of {', '.join(TIERS)}")
                continue
            try:
                copies = max(int((r.get("copies") or "1").strip() or 1), 1)
            except ValueError:
                problems.append(f"row {i}: copies must be a whole number")
                continue
            aid = (r.get("ad_library_id") or "").strip() or "manual-" + hashlib.sha1((r["advertiser"] + r["primary_text"]).encode()).hexdigest()[:10]
            ads.append({"ad_archive_id": aid, "competitor": r["advertiser"].strip(), "tier": tier, "page_id": (r.get("page_id") or "").strip(),
                        "page_name": r["advertiser"].strip(), "is_active": True, "start_date": sd,
                        "format": (r.get("format") or "unknown").strip().lower(), "primary_text": r["primary_text"].strip(),
                        "headline": (r.get("headline") or "").strip() or None, "description": None, "cta": (r.get("cta") or "").strip() or None,
                        "landing_url": (r.get("landing_url") or "").strip() or None, "card_count": 0, "copies": copies, "collation_id": None,
                        "platforms": [], "ad_library_url": (r.get("ad_library_url") or "").strip() or None, "media": [],
                        "source": "manual", "pulled": a.today or date.today().isoformat(), "notes": (r.get("notes") or "").strip()})
    for pr in problems:
        print("PROBLEM " + pr)
    if not ads:
        print("0 usable rows. That is a failure, not a pass.")
        return 1
    names = sorted({x["competitor"] for x in ads})
    write_json(d / "research" / "ads-raw.json", {"source": "manual", "pulled_at": a.today or date.today().isoformat(), "country": None, "status": "ACTIVE",
               "competitors": [{"name": n, "ads_saved": sum(1 for x in ads if x["competitor"] == n), "complete": None} for n in names], "ads": ads})
    print(f"Imported {len(ads)} ads from {len(names)} advertisers into research/ads-raw.json" + (f". {len(problems)} rows skipped." if problems else "."))
    return 1 if problems else 0


# ---------- rank ----------

def norm_text(s: str) -> str:
    return re.sub(r"\W+", " ", (s or "").lower()).strip()


def rank_ads(ads: list[dict], today: date) -> tuple[list[dict], dict]:
    groups: dict[tuple, int] = {}
    for x in ads:
        groups[(x["competitor"], norm_text(x.get("primary_text")), norm_text(x.get("headline")))] = \
            groups.get((x["competitor"], norm_text(x.get("primary_text")), norm_text(x.get("headline"))), 0) + 1
    rows, no_date = [], 0
    for x in ads:
        sd = x.get("start_date")
        if not sd:
            no_date += 1
            continue
        days = (today - date.fromisoformat(sd)).days
        same = groups[(x["competitor"], norm_text(x.get("primary_text")), norm_text(x.get("headline")))]
        r = {k: x.get(k) for k in ("ad_archive_id", "competitor", "tier", "format", "start_date", "primary_text", "headline", "cta",
                                  "landing_url", "ad_library_url", "source")}
        r.update({"template_text": "{{" in (x.get("primary_text") or ""), "days_running": max(days, 0), "copies": max(int(x.get("copies") or 1), same), "same_text_in_pull": same,
                  "run_band": "long (90+ days)" if days >= 90 else "medium (30 to 89 days)" if days >= 30 else "new (under 30 days)",
                  "evidence": "days_running and copies are read from the Ad Library (VERIFIED). Whether the ad makes money is NOT known (ESTIMATE only)."})
        rows.append(r)
    rows.sort(key=lambda r: (-r["days_running"], -r["copies"], r["competitor"]))
    stats = {"ads_in": len(ads), "ranked": len(rows), "no_start_date": no_date}
    return rows, stats


def cmd_rank(a) -> int:
    d = Path(a.dir)
    p = d / "research" / "ads-raw.json"
    if not p.exists():
        raise Fail(f"{p} not found. Run pull (paid) or import-manual (free) first.")
    raw = json.loads(p.read_text())
    ads = raw.get("ads") or []
    if not ads:
        print("0 ads in ads-raw.json. That is a failure, not a pass.")
        return 1
    today = date.fromisoformat(a.today) if a.today else date.today()
    rows, stats = rank_ads(ads, today)
    if a.min_days:
        rows = [r for r in rows if r["days_running"] >= a.min_days]
    if not rows:
        print(f"No ads with a start date{' and ' + str(a.min_days) + '+ days running' if a.min_days else ''}. {stats['no_start_date']} had no start date.")
        return 1
    fmts = {}
    for r in rows:
        fmts[r["format"]] = fmts.get(r["format"], 0) + 1
    write_json(d / "research" / "ranked.json", {"ranked_on": today.isoformat(), "stats": stats, "formats": fmts, "ads": rows})
    print(f"Ranked {len(rows)} ads (of {stats['ads_in']} pulled; {stats['no_start_date']} had no start date). Formats: {fmts}")
    tpl = sum(1 for r in rows if r["template_text"])
    if tpl:
        print(f"NOTE {tpl} ads are catalog templates (text like {{{{product.name}}}}). Open them in the Ad Library to read the real ad before you break one down.")
    print("Days running means the advertiser kept paying to run it. It does not prove the ad makes money.")
    for i, r in enumerate(rows[:a.top], 1):
        print(f"{i:>2}. {r['days_running']:>4} days | {r['copies']} copies | {r['format']:<8} | {r['competitor']} | ID {r['ad_archive_id']} | {(r['headline'] or r['primary_text'] or '')[:60]}")
    return 0


# ---------- cli ----------

def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, today=True):
        p.add_argument("--dir", default=".", help="client folder (default: here)")
        if today:
            p.add_argument("--today", help="YYYY-MM-DD, for tests")

    def pullopts(p):
        p.add_argument("--max-pages", type=int, default=DEFAULT_MAX_PAGES, help=f"page cap per competitor (default {DEFAULT_MAX_PAGES}); 1 call = 1 credit")
        p.add_argument("--country", default="US", help="two-letter country code (default US)")
        p.add_argument("--status", default="ACTIVE", choices=["ACTIVE", "INACTIVE", "ALL"])
        p.add_argument("--reserve", type=int, default=DEFAULT_RESERVE, help="credits to always leave in the account")

    common(sub.add_parser("balance", help="show credits left (0 credits)"), today=False)
    f = sub.add_parser("find-page", help="look up a page id by name (1 credit)")
    common(f, today=False)
    f.add_argument("--query", required=True)
    pl = sub.add_parser("plan", help="show the most credits a pull can use, and check the balance")
    common(pl)
    pullopts(pl)
    pu = sub.add_parser("pull", help="pull ads (needs --confirm N from plan)")
    common(pu)
    pullopts(pu)
    pu.add_argument("--confirm", type=int, default=None, help="the number plan printed")
    pu.add_argument("--no-backup", action="store_true", help="never use Apify, even when its token is in .env")
    pu.add_argument("--restart", action="store_true", help="delete saved progress and ads-raw.json first")
    ps = sub.add_parser("paste-sheet", help="make the free paste sheet")
    common(ps)
    ps.add_argument("--force", action="store_true")
    common(sub.add_parser("import-manual", help="turn the paste sheet into ads-raw.json"))
    r = sub.add_parser("rank", help="rank ads by days running and copies")
    common(r)
    r.add_argument("--top", type=int, default=12)
    r.add_argument("--min-days", type=int, default=0, help="drop ads running fewer days than this")
    a = ap.parse_args(argv)
    try:
        return {"balance": cmd_balance, "find-page": cmd_find, "plan": cmd_plan, "pull": cmd_pull, "paste-sheet": cmd_sheet,
                "import-manual": cmd_import, "rank": cmd_rank}[a.cmd](a)
    except Fail as e:
        print(f"ERROR {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
