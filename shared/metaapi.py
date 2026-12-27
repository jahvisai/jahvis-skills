"""Read-only client for the Meta Marketing API (Graph API).

It can only send GET requests. It has no function that creates, changes or deletes anything.
The access token goes in a request header, never in the web address, and is never printed.

Settings (in the client's .env file, or in the environment):
  META_ACCESS_TOKEN   required
  META_AD_ACCOUNT_ID  required, starts with act_
  META_APP_SECRET     optional: adds Meta's appsecret_proof (a hash, not the secret) if your app requires it
  META_API_VERSION    optional, default below
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DEFAULT_VERSION = "v25.0"  # a setting: if calls fail with a version error, change it here (or set META_API_VERSION)
RETRY_CODES = {1, 2, 4, 17, 32, 613, 80000, 80004}  # Meta's temporary and rate-limit error codes
MAX_PAGES = 100

# Words people use for the result they care about -> the action type Meta records in "actions".
# One action type per goal, never a sum, so the same lead is not counted twice.
GOAL_ACTIONS = {
    "lead": "lead", "leads": "lead",
    "purchase": "purchase", "purchases": "purchase", "sale": "purchase", "sales": "purchase",
    "registration": "complete_registration", "complete_registration": "complete_registration",
    "message": "onsite_conversion.messaging_conversation_started_7d",
    "messages": "onsite_conversion.messaging_conversation_started_7d",
    "conversation": "onsite_conversion.messaging_conversation_started_7d",
    "link_click": "link_click", "landing_page_view": "landing_page_view",
    "schedule": "schedule", "contact": "contact", "subscribe": "subscribe",
    "add_to_cart": "add_to_cart", "booking": "schedule", "appointment": "schedule",
}


def read_env(folder: Path) -> dict:
    """KEY=VALUE lines from folder/.env, then the environment for anything missing."""
    out: dict = {}
    path = Path(folder) / ".env"
    if path.exists():
        for line in path.read_text().splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    for k in ("META_ACCESS_TOKEN", "META_AD_ACCOUNT_ID", "META_APP_SECRET", "META_API_VERSION"):
        if not out.get(k) and os.environ.get(k):
            out[k] = os.environ[k]
    return out


class MetaReadOnly:
    def __init__(self, token: str, version: str = DEFAULT_VERSION, secret: str = "", opener=None, sleep=time.sleep):
        self._token, self._secret = token, secret
        self.base = f"https://graph.facebook.com/{version}/"
        self._open = opener or urllib.request.urlopen
        self._sleep = sleep

    def _scrub(self, text: str) -> str:
        for s in (self._token, self._secret):
            if s:
                text = text.replace(s, "[hidden]")
        return text

    def _once(self, path: str, params: dict) -> dict:
        query = dict(params)
        if self._secret:
            query["appsecret_proof"] = hmac.new(self._secret.encode(), self._token.encode(), hashlib.sha256).hexdigest()
        url = self.base + path.lstrip("/") + "?" + urllib.parse.urlencode(query)
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + self._token}, method="GET")
        err: dict = {}
        for attempt in range(4):
            try:
                with self._open(req, timeout=90) as r:
                    return json.load(r)
            except urllib.error.HTTPError as e:
                try:
                    raw = json.loads(e.read().decode()).get("error", {})
                except ValueError:
                    raw = {"message": f"HTTP {e.code}"}
                err = {"code": raw.get("code"), "message": self._scrub(str(raw.get("message", "")))[:300]}
                if raw.get("code") not in RETRY_CODES:
                    break
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                err = {"code": None, "message": self._scrub(str(e))[:300]}
            self._sleep(2 ** attempt)
        return {"error": err}

    def get(self, path: str, **params) -> dict:
        """GET a path. Lists are followed page by page with Meta's 'after' cursor (never its 'next' link,
        which carries the token in the web address). Returns {"data": [...]}, a single object, or {"error": {...}}."""
        rows: list = []
        for _ in range(MAX_PAGES):
            data = self._once(path, params)
            if "error" in data:
                return {"error": data["error"], "data": rows} if rows else data
            if not isinstance(data.get("data"), list):
                return data
            rows += data["data"]
            after = ((data.get("paging") or {}).get("cursors") or {}).get("after")
            if not (data.get("paging") or {}).get("next") or not after:
                return {"data": rows}
            params = {**params, "after": after}
        return {"data": rows, "capped": True}


def rows(d) -> list:
    return d.get("data", []) if isinstance(d, dict) and isinstance(d.get("data"), list) else []


def failed(d) -> bool:
    return not isinstance(d, dict) or "error" in d


def num(x):
    """A number, or None when the value is missing. Missing is never turned into 0."""
    if x is None or x == "":
        return None
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def action_value(row: dict, action_type: str):
    """Count of one action type in an insights row. None if the row has no actions list at all."""
    acts = row.get("actions")
    if acts is None:
        return None
    return sum(num(a.get("value")) or 0.0 for a in acts if a.get("action_type") == action_type)


def goal_action(text):
    """(action_type, how) for the result the client cares about. (None, why) when no goal is set."""
    if not text:
        return None, "no goal event set"
    key = str(text).strip().lower().replace(" ", "_").replace("-", "_")
    if key in GOAL_ACTIONS:
        return GOAL_ACTIONS[key], f"goal event '{text}'"
    return str(text).strip(), f"goal event '{text}' used as the raw Meta action type"


def account_today(tz_name):
    """Today's date in the ad account's own time zone (Meta reports by that zone). Falls back to UTC, and says so."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tz_name)).date(), True
    except Exception:  # unknown or missing zone name
        return datetime.now(timezone.utc).date(), False


def day(d: date, back: int = 0) -> str:
    return (d - timedelta(days=back)).isoformat()


def load_json(path: Path, default=None):
    p = Path(path)
    if not p.exists():
        return default
    try:
        return json.loads(p.read_text())
    except ValueError as e:
        raise SystemExit(f"{p} is not valid JSON: {e}")
