#!/usr/bin/env python3
"""Check an ad package and turn it into PAUSED draft commands for the jah-meta skill.

  ad_package.py validate PACKAGE [--folder DIR]
  ad_package.py fill-ads PACKAGE --folder DIR --url URL --campaign-slug SLUG --adset-slug SLUG
  ad_package.py commands PACKAGE --folder DIR [--out DIR]
  ad_package.py account-check PACKAGE --folder DIR --account act_123
  ad_package.py record PACKAGE --folder DIR --level ad --name NAME (--id META_ID | --not-created)

DIR is the advertiser's ads folder: your own business or a client. It holds advertiser.json (or an old client.json),
in the staged layout (1-research, 2-creative, 3-launches) or an old flat folder. --client DIR still works.
PACKAGE is launch/ad-package.json (3-launches/ad-package.json in a staged folder). `validate` exits 1 on any error.
`commands` validates first, then writes draft-commands.json and draft-commands.md in the launch folder. Every create
command carries --status PAUSED. Nothing here runs a command, calls Meta, or can produce a command that turns an ad on.
Headline length, dash and hype checks use ad_defaults.json, changed by the advertiser's rules.md.

What the build record promises, and what it does not:
- Every printed command carries `--account act_...`, the one ad account every source agrees on (the package, the .env,
  the launch sheet, advertiser.json, the build record). Any two that disagree stop the run.
- Before `commands` prints a create, it writes that object into launch/build-record.json as "sent, no id yet", under a
  lock file. A second run while the lock is held stops. A later run that finds a "sent, no id yet" entry prints no create
  at all: it prints the jah-meta read command to look the object up by its exact name, and waits until you record the
  id found (`record --id`) or mark it `--not-created`.
- It checks its own record before a retry. It cannot see inside Meta by itself, and it cannot stop a create run by hand
  outside these commands.
"""
import argparse
import json
import os
import re
import shlex
import sys
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

OBJECTIVES = ["OUTCOME_AWARENESS", "OUTCOME_ENGAGEMENT", "OUTCOME_LEADS", "OUTCOME_SALES", "OUTCOME_TRAFFIC", "OUTCOME_APP_PROMOTION"]
SPECIAL = ["EMPLOYMENT", "HOUSING", "CREDIT", "ISSUES_ELECTIONS_POLITICS", "ONLINE_GAMBLING_AND_GAMING", "FINANCIAL_PRODUCTS_SERVICES"]
DECISIONS = ["fits_existing_ad_set", "new_ad_set", "new_campaign"]
CTAS = ["APPLY_NOW", "BOOK_TRAVEL", "BUY_NOW", "CONTACT_US", "DOWNLOAD", "GET_OFFER", "GET_QUOTE", "LEARN_MORE", "NO_BUTTON", "OPEN_LINK",
        "SHOP_NOW", "SIGN_UP", "SUBSCRIBE", "WATCH_MORE"]
GOALS = ["LANDING_PAGE_VIEWS", "LEAD_GENERATION", "LINK_CLICKS", "OFFSITE_CONVERSIONS", "REACH", "IMPRESSIONS", "THRUPLAY", "VALUE"]
EVENTS = ["LEAD", "PURCHASE", "COMPLETE_REGISTRATION", "SCHEDULE", "CONTACT", "SUBMIT_APPLICATION", "START_TRIAL", "SUBSCRIBE", "ADD_TO_CART", "INITIATED_CHECKOUT", "OTHER"]
CTA_LABELS = {"BOOK_NOW": "BOOK_TRAVEL"}  # Meta's "Book Now" button is BOOK_TRAVEL in the CLI
UTM_KEYS = ["source", "medium", "campaign", "term", "content"]
LEARNING_RESULTS_PER_WEEK = 50  # Meta's learning phase needs about 50 results in a week. Check Meta's current page.
SAFE_WORD = re.compile(r"^[\w .,:;!?'/&%$()+\-|#@]+$")
# What a recorded yes can cover. Switching ads on is never in this list: it is its own named yes, in jah-meta.
YES_SHEET_ONLY = "build sheet only"
YES_BUILD_OFF = "build, switched off"
YES_COVERS = (YES_SHEET_ONLY, YES_BUILD_OFF)
ADS_PER_AD_SET = (3, 5)  # one ad set per angle, 3 to 5 ads in it. Outside that is a note, not a fail.
RECORD = "launch/build-record.json"
ISO_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2})?([+-]\d{2}:?\d{2}|Z)?$")
COUNTRY = re.compile(r"^[A-Z]{2}$")
BILLING = ["APP_INSTALLS", "CLICKS", "IMPRESSIONS", "LINK_CLICKS", "PAGE_LIKES", "POST_ENGAGEMENT", "THRUPLAY"]  # meta ads adset create --help
META_ID = re.compile(r"^\d{5,25}$")
DIGITS = re.compile(r"^\d{1,25}$")
ACCOUNT = re.compile(r"^act_\d{5,25}$")
PLACEHOLDERS = ("<CAMPAIGN_ID>", "<ADSET_ID>", "<CREATIVE_ID>")
SHELL_OPERATOR = re.compile(r"^[;&|<>()`]+$")
PENDING = "sent, no id yet"
RECORD_KEYS = {"campaign": "campaign", "ad_set": "ad_set", "ad set": "ad_set", "creative": "creatives", "ad": "ads"}
LIST_RESOURCE = {"campaign": "campaign", "ad_set": "adset", "creatives": "creative", "ads": "ad"}


class Busy(Exception):
    """Another run holds the build record lock."""


def cta_value(label):
    """Accepts 'Book Now', 'BOOK_NOW' or the CLI value 'BOOK_TRAVEL' and returns the CLI value (or None)."""
    v = str(label or "").strip().upper().replace(" ", "_")
    v = CTA_LABELS.get(v, v)
    return v if v in CTAS else None


def load(path):
    try:
        return json.loads(Path(path).read_text())
    except (OSError, ValueError) as e:
        sys.exit(f"cannot read {path}: {e}")


def find_status(node, trail=""):
    """Every 'status' anywhere in the package, so an ACTIVE cannot hide in a corner."""
    found = []
    if isinstance(node, dict):
        for k, v in node.items():
            if str(k).lower() in ("status", "initial_status", "effective_status") and isinstance(v, str):
                found.append((f"{trail}.{k}".lstrip("."), v))
            found += find_status(v, f"{trail}.{k}")
    elif isinstance(node, list):
        for i, v in enumerate(node):
            found += find_status(v, f"{trail}[{i}]")
    return found


def workspace(folder):
    """The advertiser's ads folder in either layout, or None when no folder was given."""
    if isinstance(folder, advertiser.Workspace):
        return folder
    return advertiser.locate(folder) if folder else None


def facts(ws):
    """advertiser.json (or an old client.json). Blanks when there is none, so a bare folder still validates."""
    if ws is None:
        return advertiser.normalize({}, "advertiser.json")
    try:
        return advertiser.load(ws, required=False)
    except advertiser.AdvertiserError:
        return advertiser.normalize({}, "advertiser.json")


def settings(ws, adv):
    """The defaults with this advertiser's rules.md changes applied."""
    return advertiser.defaults(ws, adv) if ws is not None else advertiser.defaults()


def who_approves(adv):
    """A plain phrase for the yes the go-live step needs."""
    name = advertiser.approver(adv)
    return "you say yes, in this chat" if name == "you" else f"{name} says yes"


def env_files(ws):
    if ws is None:
        return []
    out = []
    for d in (ws.ads, ws.root, ws.start):
        f = Path(d) / ".env"
        if f not in out:
            out.append(f)
    return out


def norm_account(value):
    v = str(value or "").strip()
    if not v:
        return ""
    return v if v.startswith("act_") else "act_" + v


def env_ids(ws):
    """The 3 id names this script reads from the .env files of the ads folder. Never a token."""
    want = {"META_PAGE_ID": "page_id", "META_PIXEL_ID": "pixel_id", "META_AD_ACCOUNT_ID": "ad_account_id"}
    out = {}
    for env in env_files(ws):
        if not env.exists():
            continue
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            if k.strip() in want and v.strip() and not out.get(want[k.strip()]):
                out[want[k.strip()]] = v.strip().strip('"').strip("'")
    return out


def account_sources(pkg, ws, adv):
    """Every place an ad account id is written down: the package, the .env, a launch sheet that names one,
    advertiser.json (or client.json) and the build record."""
    found = []
    got = norm_account((pkg.get("ids") or {}).get("ad_account_id"))
    if got:
        found.append(("ad-package.json ids.ad_account_id", got))
    for env in env_files(ws):
        if not env.exists():
            continue
        for line in env.read_text().splitlines():
            k, _, v = line.partition("=")
            got = norm_account(v.strip().strip('"').strip("'")) if k.strip() == "META_AD_ACCOUNT_ID" else ""
            if got:
                found.append((f"META_AD_ACCOUNT_ID in {env}", got))
    if ws is not None:
        sheet = ws.file("launch-sheet.json")
        if sheet.exists():
            try:
                data = json.loads(sheet.read_text())
            except ValueError:
                data = None
            if isinstance(data, dict):
                for where, val in (("launch-sheet.json ad_account_id", data.get("ad_account_id")),
                                   ("launch-sheet.json ids.ad_account_id", (data.get("ids") or {}).get("ad_account_id"))):
                    if norm_account(val):
                        found.append((where, norm_account(val)))
    src = adv.get("_source") or "advertiser.json"
    acc = (adv.get("access") or {}).get("ad_account") or {}
    for where, val in (("ad_account_id", adv.get("ad_account_id")), ("ids.ad_account_id", (adv.get("ids") or {}).get("ad_account_id")),
                       ("access.ad_account.id", acc.get("id") if isinstance(acc, dict) else "")):
        if norm_account(val):
            found.append((f"{src} {where}", norm_account(val)))
    if ws is not None:
        got = norm_account(read_record(ws).get("ad_account_id"))
        if got:
            found.append(("build-record.json", got))
    return found


def account_problem(pkg, ws, adv, live=""):
    """A plain sentence when the ad account ids disagree (or none is named). Empty when they all match."""
    found = account_sources(pkg, ws, adv)
    if live:
        found.append(("the account jah-meta is about to use", norm_account(live)))
    if not any(w.startswith(("ad-package.json", "META_AD_ACCOUNT_ID")) for w, _ in found):
        return ("ids.ad_account_id is missing from the package (and there is no META_AD_ACCOUNT_ID in .env). "
                "Write the ad account id (act_ and the number) so every build checks it is the same account")
    ids = sorted({v for _, v in found})
    if len(ids) > 1:
        return "ad account mismatch, so nothing is built: " + "; ".join(f"{w} says {v}" for w, v in found) + ". Fix the wrong one first"
    if not ACCOUNT.match(ids[0]):
        return f"ad account {ids[0]!r} is not act_ and a number"
    return ""


def checked_account(pkg, ws, adv):
    """The one ad account every source agrees on. Stops when they disagree or none is named."""
    problem = account_problem(pkg, ws, adv)
    if problem:
        raise SystemExit("STOP: " + problem)
    return account_sources(pkg, ws, adv)[0][1]


def record_file(ws):
    return ws.file(RECORD) if ws is not None else None


def read_record(ws):
    """The build record: Meta ids of what was already built from this package, and what was sent with no id yet."""
    f = record_file(ws)
    if f is None or not f.exists():
        return {"campaign": {}, "ad_set": {}, "creatives": {}, "ads": {}}
    data = json.loads(f.read_text())
    for k in ("campaign", "ad_set", "creatives", "ads"):
        data.setdefault(k, {})
    return data


def write_record(ws, data):
    f = record_file(ws)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(data, indent=2) + "\n")
    return f


def entry_id(v):
    """The Meta id in a record entry, or "" (no entry, or sent with no id yet)."""
    return v if isinstance(v, str) and META_ID.match(v) else ""


def is_pending(v):
    return isinstance(v, dict) and v.get("status") == PENDING


def pending(rec):
    """[(record key, name)] of everything sent with no id yet."""
    return [(k, name) for k in ("campaign", "ad_set", "creatives", "ads") for name, v in rec[k].items() if is_pending(v)]


class record_lock:
    """One run at a time on a build record. A second run that cannot take the lock stops."""

    def __init__(self, ws):
        self.path = Path(str(record_file(ws)) + ".lock")
        self.fd = None

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.fd = os.open(str(self.path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise Busy(f"another run is using the build record ({self.path.name} exists). Wait for it. If no other run is going "
                       f"(a run that crashed), delete {self.path} and run again") from None
        os.write(self.fd, str(os.getpid()).encode())
        return self

    def __exit__(self, *exc):
        os.close(self.fd)
        self.path.unlink(missing_ok=True)
        return False


def add_record(ws, level, name, meta_id=None, account="", not_created=False):
    """Save the Meta id of something just built, or mark a "sent, no id yet" entry as not created (so it can be sent again)."""
    key = RECORD_KEYS.get(level)
    if key is None:
        raise SystemExit("RECORD: --level must be campaign, ad_set, creative or ad")
    data = read_record(ws)
    if not_created:
        old = data[key].get(name)
        if entry_id(old):
            raise SystemExit(f"RECORD: {level} {name!r} already has the Meta id {old}. It exists in Meta: do not mark it not created")
        data[key].pop(name, None)
    else:
        if not META_ID.match(str(meta_id or "")):
            raise SystemExit(f"RECORD: {meta_id!r} does not look like a Meta id (digits only)")
        data[key][name] = str(meta_id)
    if account:
        data["ad_account_id"] = norm_account(account)
    return write_record(ws, data)


def lookup_lines(rec, account, package, folder):
    """For each "sent, no id yet" entry: the jah-meta read command that finds it, and the two ways to answer."""
    out = []
    for key, name in pending(rec):
        level = {"creatives": "creative", "ads": "ad"}.get(key, key)
        out += [f"- {level} named exactly {name!r} was sent, but no id was recorded. Look it up:",
                f"    jah-meta --account {q(account)} {LIST_RESOURCE[key]} list --fields id,name,status",
                "  Find the row with that exact name. Then record what you found, one of:",
                f"    python3 ad_package.py record {q(package)} --folder {q(folder)} --level {level} --name {q(name)} --id <the id>",
                f"    python3 ad_package.py record {q(package)} --folder {q(folder)} --level {level} --name {q(name)} --not-created"]
    return out


def read_ids(pkg, client):
    ids = dict(pkg.get("ids") or {})
    for k, v in env_ids(workspace(client)).items():
        if not ids.get(k):
            ids[k] = v
    return ids


def is_preview_picture(path: Path) -> bool:
    """True for a PNG the static ads skill made with render --preview, whatever it is named now. Such a file carries a note
    (a tEXt chunk with the key "preview"). Any other file, or one that cannot be read, is not a preview."""
    try:
        data = Path(path).read_bytes()
    except OSError:
        return False
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        return False
    at = 8
    while at + 8 <= len(data):
        n, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8]
        if kind == b"tEXt" and data[at + 8:at + 8 + n].split(b"\0", 1)[0] == b"preview":
            return True
        at += 12 + n
    return False


def check(pkg, client=None):
    """Returns (errors, warnings). client is the advertiser's ads folder (own business or client), or None."""
    err, warn = [], []
    if not isinstance(pkg, dict):
        return ["the package must be a JSON object"], []
    ws = workspace(client)
    adv = facts(ws)
    d = settings(ws, adv)
    head_max, head_warn = int(d["headline_max_chars"]), int(d["headline_warn_chars"])
    first_chars = int(d.get("primary_text_first_chars", 125))
    hype = [] if d.get("hype_words_allowed") else [str(h).lower() for h in d.get("hype_words") or []]
    base = ws.ads if ws is not None else None
    problem = account_problem(pkg, ws, adv)
    if problem:
        err.append(problem)
    for where, val in find_status(pkg):
        if val.upper() != "PAUSED":
            err.append(f"{where} is {val!r}. Every draft is PAUSED. Turning an ad on is a separate step through jah-meta, with the person's Approve click")
    cats = pkg.get("special_ad_categories")
    if not isinstance(cats, list):
        err.append("special_ad_categories is missing. Ask the person: is this ad about housing, credit, employment, politics, gambling or financial products? Write [] for none")
    else:
        for c in cats:
            if c != "NONE" and c not in SPECIAL:
                err.append(f"special_ad_categories: {c!r} is not one of {', '.join(SPECIAL)}")
    pl = pkg.get("placement") or {}
    if pl.get("decision") not in DECISIONS:
        err.append(f"placement.decision must be one of {', '.join(DECISIONS)}")
    if len(str(pl.get("reason", ""))) < 20:
        err.append("placement.reason: write the reason in a full sentence (at least 20 characters)")
    camp, aset, ads = pkg.get("campaign") or {}, pkg.get("ad_set") or {}, pkg.get("ads") or []
    decision = pl.get("decision")
    if decision == "new_campaign":
        if not camp.get("name"):
            err.append("campaign.name is missing")
        if camp.get("objective") not in OBJECTIVES:
            err.append(f"campaign.objective must be one of {', '.join(OBJECTIVES)}")
        if camp.get("existing_id"):
            err.append("placement says new_campaign but campaign.existing_id is set")
    elif decision in ("new_ad_set", "fits_existing_ad_set") and not camp.get("existing_id"):
        err.append("campaign.existing_id is needed when the ad goes into a campaign that already exists")
    if camp.get("daily_budget_cents") not in (None, "") and aset.get("daily_budget_cents") not in (None, ""):
        err.append("budget is on the campaign AND the ad set. Meta allows one place only")
    if decision == "fits_existing_ad_set":
        if not aset.get("existing_id"):
            err.append("ad_set.existing_id is needed when the ad fits an existing ad set")
    elif decision in ("new_ad_set", "new_campaign"):
        for k in ("name", "optimization_goal", "billing_event"):
            if not aset.get(k):
                err.append(f"ad_set.{k} is missing")
        if aset.get("optimization_goal") and aset["optimization_goal"] not in GOALS:
            err.append(f"ad_set.optimization_goal must be one of {', '.join(GOALS)}")
        if aset.get("optimization_goal") == "OFFSITE_CONVERSIONS" and aset.get("custom_event_type") not in EVENTS:
            err.append(f"ad_set.custom_event_type must be one of {', '.join(EVENTS)} for OFFSITE_CONVERSIONS")
        has_budget = camp.get("daily_budget_cents") or aset.get("daily_budget_cents")
        if not isinstance(has_budget, int) or has_budget <= 0:
            err.append("a daily budget in cents (whole number) is needed, on the campaign or the ad set. 5000 means $50.00")
        countries = aset.get("countries") or []
        excluded = aset.get("excluded_countries") or aset.get("excluded_locations") or []
        if not countries and excluded:
            err.append("ad_set has only countries to leave out. Name the countries the ads run in instead, for example [\"US\", \"CA\"]")
        elif not countries:
            err.append("ad_set.countries is missing, for example [\"US\"]. Name every country: never worldwide")
        elif not isinstance(countries, list) or not all(isinstance(c, str) and COUNTRY.match(c) for c in countries):
            err.append("ad_set.countries must be a list of 2-letter country codes, for example [\"US\", \"CA\"]. Worldwide is not allowed")
        if not ISO_TIME.match(str(aset.get("start_time") or "")):
            err.append("ad_set.start_time is missing. Write when the ad set may start, for example \"2026-01-12T09:00:00-05:00\"")
        if not (ADS_PER_AD_SET[0] <= len(ads) <= ADS_PER_AD_SET[1]):
            warn.append(f"this ad set has {len(ads)} ad(s). The default is one ad set per angle with {ADS_PER_AD_SET[0]} to {ADS_PER_AD_SET[1]} ads. A note, not a fail")
    if camp.get("objective") not in (None, "") and camp.get("objective") not in OBJECTIVES:
        err.append(f"campaign.objective must be one of {', '.join(OBJECTIVES)}")
    if decision in ("new_ad_set", "new_campaign") and aset.get("billing_event") and aset["billing_event"] not in BILLING:
        err.append(f"ad_set.billing_event must be one of {', '.join(BILLING)}")
    if aset.get("custom_event_type") not in (None, "") and aset["custom_event_type"] not in EVENTS:
        err.append(f"ad_set.custom_event_type must be one of {', '.join(EVENTS)}")
    for where, val in (("campaign.existing_id", camp.get("existing_id")), ("ad_set.existing_id", aset.get("existing_id"))):
        if val not in (None, "") and not DIGITS.match(str(val)):
            err.append(f"{where} must be a Meta id (digits only)")
    for where, val in (("campaign.daily_budget_cents", camp.get("daily_budget_cents")), ("ad_set.daily_budget_cents", aset.get("daily_budget_cents"))):
        if val not in (None, "") and (not isinstance(val, int) or isinstance(val, bool)):
            err.append(f"{where} must be a whole number of cents, for example 5000 for $50.00")
    for k in ("page_id", "pixel_id", "instagram_user_id"):
        val = read_ids(pkg, client).get(k)
        if val and not DIGITS.match(str(val)):
            err.append(f"ids.{k} must be digits only")
    if not ads:
        err.append("ads is empty. 0 ads is not a package")
    seen = set()
    for i, ad in enumerate(ads):
        w = f"ads[{i}]"
        name = ad.get("name", "")
        if not name:
            err.append(f"{w}.name is missing")
        if name in seen:
            err.append(f"{w}.name {name!r} is used twice")
        seen.add(name)
        files = ad.get("files") or {}
        main = files.get("video") or files.get("4x5")
        if not main:
            err.append(f"{w}.files needs a 4x5 image (or a video)")
        elif base is not None and not (base / main).is_file():
            err.append(f"{w}: file not found: {main}")
        for size in ("1x1", "9x16"):
            if files.get(size) and base is not None and not (base / files[size]).is_file():
                err.append(f"{w}: file not found: {files[size]}")
        for rel in files.values():
            if base is not None and rel and is_preview_picture(base / rel):
                err.append(f"{w}: {rel} is a preview picture (it carries the PREVIEW mark from the static ads skill). "
                           "A preview is never launched: make the finished picture with a real render first")
        texts = ad.get("primary_texts") or []
        heads = ad.get("headlines") or []
        if not texts or not heads:
            err.append(f"{w} needs at least 1 primary text and 1 headline")
        if len(texts) > 5 or len(heads) > 5 or len(ad.get("descriptions") or []) > 5:
            err.append(f"{w}: Meta allows 5 text options at most")
        for t in texts + heads + (ad.get("descriptions") or []):
            if not d.get("dashes_allowed") and (chr(8212) in t or chr(8211) in t):
                err.append(f"{w}: a dash used as punctuation in {t[:30]!r}. Use a comma, colon or period "
                           "(or add '- Dashes allowed: yes' to rules.md)")
            low = t.lower()
            found = [h for h in hype if re.search(r"(?<![\w-])" + re.escape(h) + r"(?![\w-])", low)]
            if found:
                warn.append(f"{w}: hype word {', '.join(found)} in {t[:30]!r}. Say what the buyer can check instead "
                            "(or add '- Hype words allowed: yes' to rules.md)")
        for t in texts:
            if re.search(r"\bif you\b", t, re.I):
                warn.append(f"{w}: 'if you' hedges in {t[:30]!r}. Say 'when you' about the action the buyer takes (never about their personal situation in health, money or housing ads)")
        for h in heads:
            if len(h) > head_max:
                err.append(f"{w}: headline is {len(h)} characters, over {head_max} (the limit): {h!r}. "
                           "Shorten it, or raise the limit in rules.md ('- Headline max characters: N')")
            elif len(h) > head_warn:
                warn.append(f"{w}: headline is {len(h)} characters. Facebook feed on a phone shows about {head_warn} before it cuts. "
                            f"A note, not a fail: {h!r}")
        for t in texts:
            if len(t) > first_chars:
                warn.append(f"{w}: primary text is {len(t)} characters. Meta cuts long text after about {first_chars} in some placements: put the hook first")
        if cta_value(ad.get("cta")) is None:
            err.append(f"{w}.cta must be one of {', '.join(CTAS)}")
        u = urlparse(ad.get("url", ""))
        if u.scheme != "https" or not u.netloc:
            err.append(f"{w}.url must be an https address")
        utm = ad.get("utm") or {}
        for k in UTM_KEYS:
            if not utm.get(k):
                err.append(f"{w}.utm.{k} is missing (utm_source=meta, utm_medium=paid, utm_campaign, utm_term=ad set, utm_content=ad name)")
        for field in [name] + texts + heads + (ad.get("descriptions") or []) + [str(v) for v in utm.values()]:
            if "\n" in field or "\r" in field:
                err.append(f"{w}: a line break inside a name or text field. Use one line")
    cents = aset.get("daily_budget_cents") or camp.get("daily_budget_cents")
    target = (pkg.get("economics") or {}).get("target_cost_per_result")
    kpis = ws.file("kpis.json") if ws is not None else None
    if target is None and kpis is not None and kpis.exists():
        target = json.loads(kpis.read_text()).get("target_cost_per_result")
    if target is None and ws is not None:
        warn.append("no target cost per result yet (no kpis.json and none in the package), so there is no stop rule for these test ads. "
                    "Run the KPI skill before you spend much, or add economics.target_cost_per_result to the package")
    loss = (pkg.get("economics") or {}).get("weekly_loss_limit")
    if isinstance(cents, int) and isinstance(loss, (int, float)) and loss > 0 and cents / 100 * 7 > loss:
        warn.append(f"${cents / 100:.0f} a day is ${cents / 100 * 7:.0f} a week, more than the ${loss:g} a week the advertiser can afford to lose. "
                    "Work the budget out from that number and divide it across the ad sets")
    if isinstance(cents, int) and isinstance(target, (int, float)) and target > 0 and cents / 100 * 7 < 2 * target:
        warn.append(f"this ad set's week (${cents / 100 * 7:.0f}) is under twice the cost of one result (${target:g}). "
                    "Cut the number of ad sets so each one gets enough money to show a result")
    for i, ad in enumerate(ads):
        rid = ad.get("reuse_creative_id")
        if rid not in (None, "") and not re.fullmatch(r"\d{5,25}", str(rid)):
            err.append(f"ads[{i}].reuse_creative_id must be the winner's Meta creative id (digits only)")
    approval = pkg.get("approval") or {}
    covers = str(approval.get("covers") or "").strip().lower()
    if not covers:
        warn.append(f"no recorded yes yet (approval.covers). Building needs \"{YES_BUILD_OFF}\" written in the package, with who said it and when")
    elif covers not in YES_COVERS:
        err.append(f"approval.covers is {covers!r}. It can only be \"{YES_SHEET_ONLY}\" or \"{YES_BUILD_OFF}\". "
                   "Switching ads on is a separate, named yes in jah-meta, never in this package")
    if isinstance(cents, int) and isinstance(target, (int, float)) and target > 0 and decision != "fits_existing_ad_set":
        weekly = cents / 100 * 7 / target
        if weekly < LEARNING_RESULTS_PER_WEEK:
            warn.append(f"at ${cents / 100:.0f} a day and ${target:g} a result you get about {weekly:.0f} results a week. Meta wants about {LEARNING_RESULTS_PER_WEEK} for the learning phase, so expect 'learning limited'. Do not split into more ad sets to fix it")
    ids = read_ids(pkg, client)
    for k in ("page_id", "pixel_id"):
        if not ids.get(k):
            err.append(f"ids.{k} is missing (put it in the package, or {'META_PAGE_ID' if k == 'page_id' else 'META_PIXEL_ID'} in the .env file in the ads folder)")
    if ws is not None:
        bj = ws.file("brief.json")
        if bj.exists():
            brief = json.loads(bj.read_text())
            os_ = brief.get("offer_score") or {}
            parts = os_.get("parts") or {}
            if parts:
                weak = [k for k, v in parts.items() if not (v or {}).get("score")]
                total = os_.get("total", sum(1 for v in parts.values() if (v or {}).get("score")))
                if total < len(parts):
                    warn.append(f"brief.json offer score is {total} of {len(parts)}. Weakest part: {os_.get('weakest') or ', '.join(weak)}. Better copy does not fix a weak offer: fix it first")
            status = {i.get("id"): i.get("status") for i in brief.get("ideas", [])}
            for i, ad in enumerate(ads):
                if ad.get("idea") not in status:
                    err.append(f"ads[{i}].idea {ad.get('idea')!r} is not an idea id in brief.json")
                elif status[ad["idea"]] != "approved":
                    err.append(f"ads[{i}]: idea {ad['idea']} is {status[ad['idea']]!r} in brief.json. Only approved ideas go in an ad package")
    return err, warn


def q(value):
    return shlex.quote(str(value))


def build_steps(pkg, client):
    """The commands, every one bound to the checked ad account. Skips what the build record says exists."""
    ws = workspace(client)
    ids = read_ids(pkg, client)
    rec = read_record(ws)
    if pending(rec):
        raise SystemExit("STOP: the build record has items sent with no id yet. Look them up and record them first")
    acct = checked_account(pkg, ws, facts(ws))
    head = f"jah-meta --account {q(acct)}"
    camp, aset, ads, pl = pkg["campaign"], pkg["ad_set"], pkg["ads"], pkg["placement"]["decision"]
    cats = [c for c in pkg["special_ad_categories"] if c != "NONE"]
    steps = []
    built_campaign = entry_id(rec["campaign"].get(camp.get("name") or ""))
    built_adset = entry_id(rec["ad_set"].get(aset.get("name") or ""))

    def add(level, cmd, captures="", note="", obj=None):
        steps.append({"n": len(steps) + 1, "level": level, "command": cmd, "captures": captures, "note": note, **({"object": obj} if obj else {})})

    if pl == "new_campaign" and built_campaign:
        campaign_ref = q(built_campaign)
    elif pl == "new_campaign":
        c = [f"{head} campaign create", "--name", q(camp["name"]), "--objective", q(camp["objective"])]
        if camp.get("daily_budget_cents"):
            c += ["--daily-budget", q(int(camp["daily_budget_cents"]))]
        if cats:
            c += ["--special-ad-categories", q(",".join(cats))]
        c += ["--status", "PAUSED"]
        add("campaign", " ".join(c), "CAMPAIGN_ID", "Budget goes on the ad set unless daily_budget_cents is on the campaign." if not camp.get("daily_budget_cents") else "",
            {"level": "campaign", "name": camp["name"]})
        campaign_ref = "<CAMPAIGN_ID>"
    else:
        campaign_ref = q(camp["existing_id"])
    if pl in ("new_campaign", "new_ad_set") and built_adset:
        adset_ref = q(built_adset)
    elif pl in ("new_campaign", "new_ad_set"):
        c = [f"{head} adset create", "--campaign-id", campaign_ref, "--name", q(aset["name"]), "--optimization-goal", q(aset["optimization_goal"]),
             "--billing-event", q(aset["billing_event"])]
        if aset.get("daily_budget_cents"):
            c += ["--daily-budget", q(int(aset["daily_budget_cents"]))]
        if aset.get("optimization_goal") == "OFFSITE_CONVERSIONS":
            c += ["--pixel-id", q(ids["pixel_id"]), "--custom-event-type", q(aset["custom_event_type"])]
        c += ["--targeting-countries", q(",".join(aset["countries"])), "--start-time", q(aset["start_time"])]
        if aset.get("advantage_audience", True):
            c += ["--advantage-audience"]
        c += ["--status", "PAUSED"]
        add("ad set", " ".join(c), "ADSET_ID", "", {"level": "ad_set", "name": aset["name"]})
        adset_ref = "<ADSET_ID>"
    else:
        adset_ref = q(aset["existing_id"])
    manual = []
    domain = urlparse(ads[0]["url"]).netloc
    for a in ads:
        if entry_id(rec["ads"].get(a["name"])):
            continue  # already built: the record holds its Meta id, so a retry makes no second copy
        files = a["files"]
        media = ["--video", q(files["video"])] if files.get("video") else ["--image", q(files["4x5"])]
        url = a["url"]
        tags = "&".join(f"utm_{k}={a['utm'][k]}" for k in UTM_KEYS)
        c = [f"{head} creative create", "--name", q(a["name"]), *media, "--page-id", q(ids["page_id"]), "--body", q(a["primary_texts"][0]),
             "--title", q(a["headlines"][0])]
        if a.get("descriptions"):
            c += ["--description", q(a["descriptions"][0])]
        c += ["--link-url", q(url), "--call-to-action", q(cta_value(a["cta"])), "--url-tags", q(tags)]
        if ids.get("instagram_user_id"):
            c += ["--instagram-user-id", q(ids["instagram_user_id"])]
        c += ["--status", "PAUSED"]
        creative_ref = entry_id(rec["creatives"].get(a["name"])) or a.get("reuse_creative_id") or ""
        if creative_ref:
            creative_ref = q(creative_ref)
        else:
            add("creative", " ".join(c), "CREATIVE_ID", f"One creative per ad: {a['name']}", {"level": "creative", "name": a["name"]})
            creative_ref = "<CREATIVE_ID>"
        ad = [f"{head} ad create", "--adset-id", adset_ref, "--name", q(a["name"]), "--creative-id", creative_ref, "--conversion-domain", q(urlparse(url).netloc or domain),
              "--pixel-id", q(ids["pixel_id"]), "--status", "PAUSED"]
        add("ad", " ".join(ad), "AD_ID", "Use the CREATIVE_ID printed one step above." if creative_ref == "<CREATIVE_ID>" else
            "Reuses an existing creative id, so the ad keeps its likes and comments.", {"level": "ad", "name": a["name"]})
        if files.get("9x16") or files.get("1x1"):
            manual.append(f"{a['name']}: the CLI sends one image per creative (the 4x5). To use the 9x16 for Stories and Reels (and the 1x1 where you want it), open the ad in Ads Manager, Edit, then Placement asset customization, and upload each size.")
        extra = max(len(a["primary_texts"]), len(a["headlines"]), len(a.get("descriptions") or [])) > 1
        if extra:
            manual.append(f"{a['name']}: the CLI sets 1 primary text, 1 headline and 1 description. The other options are in ad-package.json. In Ads Manager, open the ad, Edit, and add them as text options (up to 5 each).")
    add("check", f"{head} ad list {adset_ref}", "", "Read it back. Every ad must show PAUSED. Report the real status to the person.")
    manual.append("In Ads Manager, open the campaign and confirm: status Paused, budget, the special ad category answer, the pixel on the ad set, and the preview of each ad.")
    return steps, manual


def command_words(command):
    """(account, resource, verb, words) of one generated command. Raises SystemExit on a shell operator outside quotes."""
    plain = command
    for ph in PLACEHOLDERS:
        plain = plain.replace(ph, ph.strip("<>"))
    lex = shlex.shlex(plain, posix=True, punctuation_chars=True)
    lex.whitespace_split = True
    tokens = list(lex)
    if any(SHELL_OPERATOR.match(t) for t in tokens) or "\n" in command or "\r" in command:
        raise SystemExit(f"refusing a command with a shell operator or a line break outside quotes: {command[:60]!r}")
    words = shlex.split(command)
    if len(words) < 5 or words[0] != "jah-meta" or words[1] != "--account" or not ACCOUNT.match(words[2]):
        raise SystemExit(f"refusing a command that is not bound to one ad account with --account act_...: {command[:60]!r}")
    return words[2], words[3], words[4], words


def assert_all_paused(steps):
    """Last line of defence: parse every generated command and refuse anything that could be live, unquoted, or for another account."""
    accounts = set()
    for s in steps:
        acct, _, verb, words = command_words(s["command"])
        accounts.add(acct)
        if verb in ("update", "delete"):
            raise SystemExit(f"step {s['n']}: refusing a {verb} command")
        if verb == "create":
            idx = [i for i, w in enumerate(words) if w == "--status"]
            if len(idx) != 1 or idx[0] + 1 >= len(words) or words[idx[0] + 1] != "PAUSED":
                raise SystemExit(f"step {s['n']}: a create command without exactly one --status PAUSED")
        if any(w == "ACTIVE" for w in words):
            raise SystemExit(f"step {s['n']}: an ACTIVE argument in a command")
    if len(accounts) > 1:
        raise SystemExit(f"the commands name more than one ad account: {', '.join(sorted(accounts))}")


def render_md(pkg, steps, manual, adv=None, client=None):
    adv = adv or advertiser.normalize({}, "advertiser.json")
    label = pkg.get("key") or pkg.get("client_key") or adv.get("key") or adv.get("name") or "this advertiser"
    out = [f"# Draft commands for {label} (all PAUSED)", "",
           "**Run each create once, then record its id (`ad_package.py record ... --id`) before the next one.** Never run a create twice: "
           "if a reply is lost, look the item up by its exact name first.", "",
           f"Placement: **{pkg['placement']['decision']}**. {pkg['placement']['reason']}", "",
           f"Ad account: **{norm_account(read_ids(pkg, client).get('ad_account_id')) or 'not named'}**. Every command below carries `--account` with it, so jah-meta "
           "acts on that account only. Before any budget change or switch-on, run `ad_package.py account-check` with the account jah-meta will use.", "",
           "Every create below is already in the build record as \"sent, no id yet\". After each create, record its new id (`ad_package.py record ... --id`). "
           "If a create failed, mark it `--not-created`. Until then, `commands` prints no create again: it prints how to look the item up in Meta by its exact name.", "",
           f"Recorded yes: **{(pkg.get('approval') or {}).get('covers', 'none')}**. It covers building switched off, never switching on.", "",
           "Run each command in order, one at a time, through the jah-meta skill. After each create, copy the new ID into the next command where you see `<CAMPAIGN_ID>`, `<ADSET_ID>` or `<CREATIVE_ID>`.", ""]
    for s in steps:
        out += [f"{s['n']}. {s['level']}" + (f" ({s['note']})" if s["note"] else ""), "", "   ```", f"   {s['command']}", "   ```", ""]
    out += ["## Do these in Ads Manager (the CLI cannot)", ""] + [f"- {m}" for m in manual]
    out += ["", f"Nothing above turns an ad on. To turn it on, use the go-live step with the person's Approve click, after tracking passes and {who_approves(adv)}."]
    return "\n".join(out) + "\n"


def write_blocked(out, pkg, adv, acct, head, lines):
    """Replace both saved drafts with a blocked notice, so an old draft full of creates cannot be followed by mistake."""
    out.mkdir(parents=True, exist_ok=True)
    key = pkg.get("key") or pkg.get("client_key") or adv.get("key")
    (out / "draft-commands.json").write_text(json.dumps({"key": key, "client_key": key, "ad_account_id": acct, "generated": date.today().isoformat(),
                                                          "blocked": head, "lookup": lines, "steps": [], "manual": []}, indent=2) + "\n")
    (out / "draft-commands.md").write_text("# BLOCKED: do not build anything from this file\n\n" + head + "\n\n" + "\n".join(lines) +
                                           "\n\nWhen every item above is recorded, run `ad_package.py commands` again for a new draft.\n")


def ads_from_brief(brief, url, campaign_slug, adset_slug, creative_dir="creative"):
    """One ad per approved idea. Every copy option from brief.json is kept (the CLI sends the first)."""
    ads = []
    for i in brief.get("ideas", []):
        if i.get("status") != "approved":
            continue
        cp = i.get("copy") or {}
        files = {"video": f"{creative_dir}/{i['id']}/video.mp4"} if i.get("format") == "video" else {s: f"{creative_dir}/{i['id']}/{s}.png" for s in ("1x1", "4x5", "9x16")}
        ads.append({"name": f"{i['id']} | {i.get('format', 'static')} | v1", "idea": i["id"], "files": files, "primary_texts": cp.get("primary_texts", []),
                    "headlines": cp.get("headlines", []), "descriptions": cp.get("descriptions", []), "cta": cp.get("cta", ""), "url": url,
                    "utm": {"source": "meta", "medium": "paid", "campaign": campaign_slug, "term": adset_slug, "content": i["id"]}})
    return ads


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    v = sub.add_parser("validate")
    v.add_argument("package")
    v.add_argument("--folder", "--client", dest="client")
    f = sub.add_parser("fill-ads", help="put every approved idea from brief.json into the package's ads list")
    f.add_argument("package")
    f.add_argument("--folder", "--client", dest="client", required=True)
    f.add_argument("--url", required=True)
    f.add_argument("--campaign-slug", required=True)
    f.add_argument("--adset-slug", required=True)
    k = sub.add_parser("account-check", help="stop when the ad account jah-meta will use is not the one in the package")
    k.add_argument("package")
    k.add_argument("--folder", "--client", dest="client", required=True)
    k.add_argument("--account", required=True)
    r = sub.add_parser("record", help="save the Meta id of something just built, so a retry skips it")
    r.add_argument("package")
    r.add_argument("--folder", "--client", dest="client", required=True)
    r.add_argument("--level", required=True, choices=["campaign", "ad_set", "creative", "ad"])
    r.add_argument("--name", required=True)
    who = r.add_mutually_exclusive_group(required=True)
    who.add_argument("--id", dest="meta_id")
    who.add_argument("--not-created", action="store_true", help="the lookup found nothing with that exact name, so it may be sent again")
    c = sub.add_parser("commands")
    c.add_argument("package")
    c.add_argument("--folder", "--client", dest="client", required=True)
    c.add_argument("--out")
    a = ap.parse_args(argv)
    pkg = load(a.package)
    ws = workspace(a.client)
    try:
        adv = advertiser.load(ws, required=False) if ws is not None else facts(None)
    except advertiser.AdvertiserError as e:
        print(f"STOP: {e}")
        return 1
    if a.cmd == "account-check":
        problem = account_problem(pkg, ws, adv, a.account)
        if problem:
            print("ACCOUNT CHECK: STOP. " + problem)
            return 1
        print(f"ACCOUNT CHECK: OK. {norm_account(a.account)} is the account in the package" + (" and in " + adv["_source"] if adv.get("_source") else ""))
        return 0
    if a.cmd == "record":
        problem = account_problem(pkg, ws, adv)
        if problem:
            print("RECORD: STOP. " + problem)
            return 1
        try:
            with record_lock(ws):
                f = add_record(ws, a.level, a.name, a.meta_id, checked_account(pkg, ws, adv), a.not_created)
        except Busy as e:
            print("RECORD: STOP. " + str(e))
            return 1
        print(f"RECORD: {a.level} {a.name!r} " + ("marked not created: commands may send it again" if a.not_created else f"= {a.meta_id}") + f", saved in {f}")
        return 0
    if a.cmd == "fill-ads":
        brief_file = ws.file("brief.json")
        if not brief_file.exists():
            print(f"FILL-ADS: FAIL. No brief.json at {brief_file}. Make the brief first (the brief skill), then run this again")
            return 1
        brief = load(brief_file)
        creative_dir = ws.dir("creative").relative_to(ws.ads).as_posix()
        ads = ads_from_brief(brief, a.url, a.campaign_slug, a.adset_slug, creative_dir)
        if not ads:
            print("FILL-ADS: FAIL. brief.json has 0 approved ideas. Nothing to put in the package")
            return 1
        pkg["ads"] = ads
        Path(a.package).write_text(json.dumps(pkg, indent=2) + "\n")
        print(f"FILL-ADS: {len(ads)} approved ideas written to {a.package}")
        return 0
    err, warn = check(pkg, a.client)
    print("Facts: " + (adv.get("_source") or "none found (no advertiser.json or client.json)") + f". Approver: {advertiser.approver(adv)}.")
    print("Defaults used: " + settings(ws, adv)["_used"])
    for w in warn:
        print("WARN  " + w)
    if err:
        print(f"AD PACKAGE: FAIL ({len(err)} to fix)")
        for e in err:
            print(" - " + e)
        return 1
    if a.cmd == "validate":
        print("AD PACKAGE: PASS")
        return 0
    covers = str((pkg.get("approval") or {}).get("covers") or "").strip().lower()
    if covers != YES_BUILD_OFF:
        print(f"AD PACKAGE: REFUSED. The recorded yes is {covers or 'missing'!r}. Writing build commands needs approval.covers = \"{YES_BUILD_OFF}\" "
              f"from {advertiser.approver(adv)}. Nothing was written")
        return 1
    try:
        with record_lock(ws):
            rec = read_record(ws)
            acct = checked_account(pkg, ws, adv)
            waiting = pending(rec)
            if waiting:
                head = f"{len(waiting)} item(s) were sent before and no id was recorded. No create is printed until each one is looked up in Meta:"
                lines = lookup_lines(rec, acct, a.package, a.client)
                print("AD PACKAGE: STOP. " + head)
                print("\n".join(lines))
                write_blocked(Path(a.out) if a.out else ws.dir("launch"), pkg, adv, acct, head, lines)
                return 1
            steps, manual = build_steps(pkg, a.client)
            assert_all_paused(steps)
            for st in steps:
                obj = st.get("object")
                if obj:
                    rec[RECORD_KEYS[obj["level"]]][obj["name"]] = {"status": PENDING, "since": date.today().isoformat()}
            rec["ad_account_id"] = acct
            write_record(ws, rec)
            out = Path(a.out) if a.out else ws.dir("launch")
            out.mkdir(parents=True, exist_ok=True)
            key = pkg.get("key") or pkg.get("client_key") or adv.get("key")
            (out / "draft-commands.json").write_text(json.dumps({"key": key, "client_key": key, "ad_account_id": acct, "generated": date.today().isoformat(),
                                                                  "steps": steps, "manual": manual}, indent=2) + "\n")
            (out / "draft-commands.md").write_text(render_md(pkg, steps, manual, adv, ws))
    except Busy as e:
        print("AD PACKAGE: STOP. " + str(e))
        return 1
    if not any(st["level"] != "check" for st in steps):
        print(f"AD PACKAGE: PASS. Nothing new to build: every ad is already in the build record. Only the read-back is in {out}/draft-commands.md")
        return 0
    print(f"AD PACKAGE: PASS. {len(steps)} commands, all PAUSED, written to {out}/draft-commands.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
