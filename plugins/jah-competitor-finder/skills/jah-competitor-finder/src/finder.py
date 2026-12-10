#!/usr/bin/env python3
"""
finder.py: AI-assisted competitor discovery -> Supabase public.accounts.

Finds NEW competitors in your niche, dedupes them against the
accounts you already track, lets you approve who gets added, and inserts the
approved ones. The accounts table then tells a scraper who to pull.

Flow:
  read existing accounts (handles) for dedupe
  -> discover candidates from a pluggable source:
       web   : Tavily / SerpAPI web search (or print queries for Claude WebSearch)
       ig    : ScrapeCreators related/suggested profiles for each seed
       coc   : "competitor-of-competitor", @mentions pulled from captions you
               already scraped into competitor_content
  -> normalize + dedupe (drop handles you track, drop self/seeds, collapse dupes)
  -> classify each direct vs cross_niche (keyword overlap; default direct)
  -> PRINT a numbered candidate table for human approval (no silent inserts)
  -> insert only --approve handles (ON CONFLICT DO NOTHING)

Secrets (all from ~/.env, never printed):
  SUPABASE_PROJECT_URL + SUPABASE_SERVICE_ROLE_KEY (required for dedupe + insert).
  Optional: TAVILY_API_KEY or SERPAPI_KEY (web source),
            SCRAPECREATORS_API_KEY (ig source).

Usage:
  python3 finder.py --niche "AI automation" --seeds creator_one --dry-run
  python3 finder.py --niche "AI automation" --source ig --seeds creator_one,creator_two
  python3 finder.py --niche "AI automation" --approve creator_three,creator_four   # inserts

Killswitch: COMPETITOR_FINDER_DISABLED=1
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional

FINDER_SOURCE = "finder"


# ---------- env ----------
def load_env() -> None:
    p = os.path.expanduser("~/.env")
    if not os.path.exists(p):
        return
    for line in open(p):
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()

SUPA_URL = os.environ.get("SUPABASE_PROJECT_URL", "").rstrip("/")
SUPA_KEY = os.environ.get("SUPABASE_SERVICE_ROLE_KEY", "")
TAVILY_KEY = os.environ.get("TAVILY_API_KEY", "")
SERP_KEY = os.environ.get("SERPAPI_KEY", "")
SC_KEY = os.environ.get("SCRAPECREATORS_API_KEY", "")
SC_BASE = "https://api.scrapecreators.com"


# ---------- http ----------
def http_json(url: str, method: str = "GET", body: Any = None,
              headers: Optional[dict] = None, timeout: int = 60) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read().decode()
            return json.loads(raw) if raw else None
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"HTTP {e.code} {url.split('?')[0]}: {e.read().decode()[:200]}")


def supa_headers(extra: Optional[dict] = None) -> dict:
    h = {"apikey": SUPA_KEY, "Authorization": f"Bearer {SUPA_KEY}"}
    if extra:
        h.update(extra)
    return h


def norm_handle(h: Optional[str]) -> Optional[str]:
    if not h:
        return None
    h = h.strip().lstrip("@").rstrip("/").lower()
    # keep only plausible IG handles
    if not re.fullmatch(r"[a-z0-9._]{2,30}", h or ""):
        return None
    # strip obvious non-accounts
    if h in {"p", "reel", "reels", "explore", "stories", "tv"}:
        return None
    return h or None


# ---------- existing accounts (dedupe) ----------
def fetch_existing() -> set[str]:
    url = f"{SUPA_URL}/accounts?select=handle"
    rows = http_json(url, headers=supa_headers()) or []
    return {norm_handle(r["handle"]) for r in rows if norm_handle(r.get("handle"))}


# ---------- candidate extraction ----------
_HANDLE_RE = re.compile(r"instagram\.com/([A-Za-z0-9._]{2,30})", re.I)
_AT_RE = re.compile(r"@([A-Za-z0-9._]{2,30})")


def extract_handles(text: str) -> list[str]:
    out: list[str] = []
    for m in _HANDLE_RE.findall(text or ""):
        n = norm_handle(m)
        if n:
            out.append(n)
    for m in _AT_RE.findall(text or ""):
        n = norm_handle(m)
        if n:
            out.append(n)
    return out


# ---------- discovery sources ----------
def web_queries(niche: str) -> list[str]:
    return [
        f"best {niche} creators instagram",
        f"top {niche} instagram accounts to follow",
        f"{niche} influencers instagram 2026",
    ]


def discover_web(niche: str, dry_run: bool) -> list[dict]:
    """Tavily/SerpAPI web search -> candidate handles. Degrades gracefully."""
    queries = web_queries(niche)
    cands: list[dict] = []
    if TAVILY_KEY:
        for q in queries:
            try:
                resp = http_json("https://api.tavily.com/search", "POST",
                                 {"api_key": TAVILY_KEY, "query": q,
                                  "max_results": 8, "include_answer": False})
            except Exception as e:
                print(f"   tavily failed for '{q}': {str(e)[:80]}", flush=True)
                continue
            for r in (resp or {}).get("results", []):
                blob = f"{r.get('url','')} {r.get('content','')} {r.get('title','')}"
                for h in extract_handles(blob):
                    cands.append({"handle": h, "why": f"web: {q}", "source": "web"})
    elif SERP_KEY:
        for q in queries:
            try:
                resp = http_json(
                    "https://serpapi.com/search.json?"
                    + urllib.parse.urlencode({"q": q, "api_key": SERP_KEY, "num": 10}))
            except Exception as e:
                print(f"   serpapi failed for '{q}': {str(e)[:80]}", flush=True)
                continue
            blob = json.dumps(resp or {})
            for h in extract_handles(blob):
                cands.append({"handle": h, "why": f"web: {q}", "source": "web"})
    else:
        print("   web source has no TAVILY_API_KEY / SERPAPI_KEY.")
        print("   Run these in Claude with WebSearch, then re-run with --approve:")
        for q in queries:
            print(f"     - {q}")
    return cands


def discover_ig(seeds: list[str]) -> list[dict]:
    cands: list[dict] = []
    if not SC_KEY:
        print("   ig source needs SCRAPECREATORS_API_KEY in ~/.env.")
        return cands
    for seed in seeds:
        url = (f"{SC_BASE}/v1/instagram/profile?handle={urllib.parse.quote(seed)}"
               f"&related=true")
        try:
            resp = http_json(url, headers={"x-api-key": SC_KEY})
        except Exception as e:
            print(f"   @{seed}: ig related failed ({str(e)[:70]})", flush=True)
            continue
        for h in extract_handles(json.dumps(resp or {})):
            if h != seed:
                cands.append({"handle": h, "why": f"related to @{seed}", "source": "ig"})
    return cands


def discover_coc(seeds: list[str]) -> list[dict]:
    """Competitor-of-competitor: @mentions in captions you already scraped."""
    cands: list[dict] = []
    if not SUPA_URL or not SUPA_KEY:
        return cands
    sel = "select=handle,caption&limit=2000"
    flt = ""
    if seeds:
        quoted = ",".join('"' + s + '"' for s in seeds)
        flt = f"&handle=in.({quoted})"
    try:
        rows = http_json(f"{SUPA_URL}/competitor_content?{sel}{flt}",
                         headers=supa_headers()) or []
    except Exception as e:
        print(f"   coc source: competitor_content read failed ({str(e)[:70]})")
        return cands
    for r in rows:
        for h in extract_handles(r.get("caption") or ""):
            cands.append({"handle": h, "why": f"mentioned by @{r.get('handle')}",
                          "source": "coc"})
    return cands


# ---------- classify ----------
def classify(cand: dict, niche_tokens: set[str]) -> str:
    blob = (cand.get("why") or "").lower()
    hits = sum(1 for t in niche_tokens if t and t in blob)
    return "direct" if hits else "direct"  # default direct; cross_niche set via --relation


# ---------- insert ----------
def insert_accounts(handles: list[str], niche: str, relation: str,
                    why_by: dict[str, str]) -> int:
    endpoint = f"{SUPA_URL}/accounts?on_conflict=handle,platform"
    headers = supa_headers({"Prefer": "resolution=ignore-duplicates,return=minimal"})
    rows = [{
        "handle": h, "account_type": "competitor", "platform": "instagram",
        "category": niche, "niche_relation": relation,
        "notes": (why_by.get(h, "") + f" [{FINDER_SOURCE}]").strip(),
    } for h in handles]
    if not rows:
        return 0
    http_json(endpoint, "POST", rows, headers)
    return len(rows)


# ---------- main ----------
def main() -> None:
    ap = argparse.ArgumentParser(description="Discover competitors -> accounts table")
    ap.add_argument("--niche", help="your niche, e.g. 'AI automation'")
    ap.add_argument("--seeds", help="comma list of handles you already watch")
    ap.add_argument("--source", choices=["web", "ig", "coc"], default="web")
    ap.add_argument("--relation", choices=["direct", "cross_niche", "auto"], default="auto")
    ap.add_argument("--max-candidates", type=int, default=12)
    ap.add_argument("--approve", help="comma list (or 'all') of handles to insert")
    ap.add_argument("--dry-run", action="store_true", help="discover + show, never write")
    args = ap.parse_args()

    if os.environ.get("COMPETITOR_FINDER_DISABLED") == "1":
        print("COMPETITOR_FINDER_DISABLED=1. Exiting.")
        return

    will_write = bool(args.approve) and not args.dry_run
    # Supabase creds required for dedupe + insert; optional in a keyless dry-run.
    if will_write or (not args.dry_run):
        for name, val in (("SUPABASE_PROJECT_URL", SUPA_URL), ("SUPABASE_SERVICE_ROLE_KEY", SUPA_KEY)):
            if not val:
                sys.exit(f"Missing {name} (expected in ~/.env)")

    seeds = [norm_handle(s) for s in (args.seeds or "").split(",") if norm_handle(s)]
    niche = args.niche or ""
    if not niche and args.source == "web":
        sys.exit("--niche is required for the web source")

    existing: set[str] = set()
    if SUPA_URL and SUPA_KEY:
        try:
            existing = fetch_existing()
        except Exception as e:
            print(f"(could not read existing accounts for dedupe: {str(e)[:70]})")
    existing |= set(seeds)

    print(f"Discovering competitors via '{args.source}' for niche: {niche or '(n/a)'}", flush=True)
    if args.source == "web":
        raw = discover_web(niche, args.dry_run)
    elif args.source == "ig":
        raw = discover_ig(seeds)
    else:
        raw = discover_coc(seeds)

    # normalize + dedupe (collapse duplicates, keep richest 'why')
    by_handle: dict[str, dict] = {}
    for c in raw:
        h = norm_handle(c.get("handle"))
        if not h or h in existing:
            continue
        if h not in by_handle or len(c.get("why", "")) > len(by_handle[h].get("why", "")):
            by_handle[h] = {**c, "handle": h}
    cands = list(by_handle.values())[: args.max_candidates]

    if not cands:
        print("\nNo new candidates found. Try another --source, add --seeds, "
              "or run the printed web searches in Claude and re-run with --approve.")
        return

    niche_tokens = {t for t in re.split(r"[^a-z0-9]+", niche.lower()) if len(t) > 2}
    for c in cands:
        c["relation"] = (args.relation if args.relation != "auto"
                         else classify(c, niche_tokens))

    print(f"\n{len(cands)} candidate(s) (deduped against {len(existing)} known):\n")
    print(f"  {'#':<3}{'handle':<24}{'relation':<12}{'source':<7}why")
    for i, c in enumerate(cands, 1):
        print(f"  {i:<3}@{c['handle']:<23}{c['relation']:<12}{c['source']:<7}{c['why'][:50]}")

    why_by = {c["handle"]: c["why"] for c in cands}
    rel_by = {c["handle"]: c["relation"] for c in cands}

    if args.dry_run or not args.approve:
        print("\n(dry run. Re-run with --approve h1,h2  or  --approve all  to insert)")
        return

    if args.approve.strip().lower() == "all":
        approved = [c["handle"] for c in cands]
    else:
        want = {norm_handle(h) for h in args.approve.split(",")}
        approved = [c["handle"] for c in cands if c["handle"] in want]
    if not approved:
        print("\nNothing matched --approve.")
        return

    # group inserts by relation so each row carries its own classification
    added = 0
    for rel in ("direct", "cross_niche"):
        batch = [h for h in approved if rel_by.get(h) == rel]
        if batch:
            added += insert_accounts(batch, niche, rel, why_by)
            for h in batch:
                print(f"   Added @{h} ({rel})")
    print(f"\nAdded {added} competitor(s) to accounts.")


if __name__ == "__main__":
    main()
