#!/usr/bin/env python3
"""Set up any advertiser for Meta ads: your own business, or a client with one form.

  intake.py setup --folder DIR --type own|client --name "Business" [--owner NAME] [--result sales]
                  [--max-cost 40] [--competitors "A, B"] [--reason-to-act none] [--brand BRAND_FOLDER]
  intake.py check <folder> [--require-complete]

Client form steps (skipped for your own business):
  intake.py init <client-folder> --key bright-smile --name "Bright Smile Dental"
  intake.py build-form <client-folder> [--offline] [--out DIR]
  intake.py save-test <form-url> --client-folder <client-folder>
  intake.py import-answers <client-folder> <answers.json> [--accept-edits]

The folder holds advertiser.json (or an old client.json): what we know. A client folder also holds
form.config.json (what the form looks like). Standard library only.
Exit codes: 0 fine, 1 a problem (nothing is half written), 2 --require-complete found gaps.
"""
from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import html
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
TEMPLATES = HERE.parent / "templates"
sys.path.insert(0, str(HERE))
import advertiser  # noqa: E402

CLIENT_ONLY = ("The form, the shared folder and the access requests are client steps. This is your own business, "
               "so your setup is done with: intake.py setup --folder <folder> --type own --name \"Your Business\". "
               "Check it with: intake.py check <folder>")
KEY_RX = r"[a-z0-9][a-z0-9-]{1,40}"

BLANK_CLIENT = {
    "client_key": "", "name": "", "website": "",
    "goal": {"result": "", "monthly_target": None},
    "offer": {"what": "", "price": "", "deadline": "", "guarantee": "", "proof": []},
    "budget": {"monthly": None, "approver": ""},
    "economics": {"revenue_per_customer": None, "cost_to_deliver": None, "close_rate": None},
    "rules": [],
    "brand": {"colors": [], "fonts": []},
    "tools": {"website_host": "", "crm": "", "email": "", "domain_manager": ""},
    "access": {
        "ad_account": {"status": "missing", "level": ""},
        "page": {"status": "missing", "level": ""},
        "instagram": {"status": "missing", "level": ""},
        "dataset": {"status": "missing", "level": "", "exists": ""},
        "payment": {"status": "missing", "who_adds": "", "spending_limit": None},
    },
    "drive_folder": "",
    "open_items": [],
}
# Every path the form may read or write. Anything else in a config or an answers file is refused.
ALLOWED_PATHS = {
    "name", "website", "goal.result", "goal.monthly_target", "offer.what", "offer.price", "offer.deadline",
    "offer.guarantee", "offer.proof", "budget.monthly", "budget.approver", "economics.revenue_per_customer",
    "economics.cost_to_deliver", "economics.close_rate", "rules", "brand.colors", "brand.fonts",
    "tools.website_host", "tools.crm", "tools.email", "tools.domain_manager", "access.dataset.exists",
    "access.payment.who_adds", "access.payment.spending_limit", "drive_folder",
}
ASSET_IDS = ("ad_account", "page", "instagram", "dataset")
TYPES = ("text", "textarea", "number", "list", "select")
ACCESS_STATUSES = ("missing", "asked", "client_says_shared", "verified")
FONTS = {
    "system": "system-ui, -apple-system, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
    "serif": "Georgia, 'Times New Roman', serif",
    "rounded": "ui-rounded, 'SF Pro Rounded', 'Nunito', system-ui, sans-serif",
}
HEX = re.compile(r"^#[0-9a-fA-F]{6}$")
ALLOWED_FILE_EXT = ("png", "jpg", "jpeg", "webp", "gif", "pdf", "txt")


class Problem(Exception):
    """A plain-English reason to stop."""


# ---------- small helpers ----------
def get_path(d: dict, path: str):
    cur = d
    for part in path.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return None
        cur = cur[part]
    return cur


def set_path(d: dict, path: str, value) -> None:
    parts = path.split(".")
    if any(p in ("__proto__", "constructor", "prototype", "") for p in parts):
        raise Problem(f"refusing path {path!r}")
    cur = d
    for part in parts[:-1]:
        if not isinstance(cur.get(part), dict):
            cur[part] = {}
        cur = cur[part]
    cur[parts[-1]] = value


def is_present(value) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, dict)):
        return len(value) > 0
    return True


def show(value) -> str:
    if isinstance(value, list):
        return "\n".join(str(v) for v in value)
    return "" if value is None else str(value)


def read_json(path: Path) -> dict:
    try:
        data = json.loads(path.read_text())
    except FileNotFoundError:
        raise Problem(f"{path} does not exist. Run: intake.py init <client-folder> --key KEY --name NAME")
    except ValueError as e:
        raise Problem(f"{path} is not valid JSON ({e}).")
    if not isinstance(data, dict):
        raise Problem(f"{path} must hold a JSON object.")
    return data


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n")
    tmp.replace(path)


def coerce(q: dict, value):
    """Turn an answer into the type the question wants. Raises Problem when it does not fit."""
    t = q["type"]
    if t == "number":
        if isinstance(value, bool):
            raise Problem(f"{q['path']}: a number is needed")
        if isinstance(value, (int, float)):
            return value
        text = str(value).strip().replace(",", "").lstrip("$")
        try:
            n = float(text)
        except ValueError:
            raise Problem(f"{q['path']}: {value!r} is not a number")
        return int(n) if n == int(n) else n
    if t == "list":
        items = value if isinstance(value, list) else str(value).splitlines()
        return [str(i).strip() for i in items if str(i).strip()]
    text = str(value).strip()
    if t == "select" and text not in q.get("options", []):
        raise Problem(f"{q['path']}: {text!r} is not one of {q.get('options')}")
    return text


# ---------- config ----------
def load_config(folder: Path) -> dict:
    cfg = read_json(folder / "form.config.json")
    errors = validate_config(cfg, folder)
    if errors:
        raise Problem("form.config.json is not valid:\n- " + "\n- ".join(errors))
    return cfg


def all_questions(cfg: dict) -> list[dict]:
    qs = [dict(q) for q in cfg["questions"]]
    for step in cfg.get("payment_steps", []):
        if step.get("field"):
            f = dict(step["field"])
            f.update(required=False, inline=step["id"])
            qs.append(f)
    return qs


def validate_config(cfg: dict, folder: Path) -> list[str]:
    errs: list[str] = []
    agency = cfg.get("agency") or {}
    if not re.fullmatch(r"\d{8,20}", str(agency.get("portfolio_id", ""))) or set(str(agency.get("portfolio_id"))) == {"0"}:
        errs.append("agency.portfolio_id must be your real business portfolio ID (digits only). Find it in Meta: Settings > Business portfolio info")
    if not str(agency.get("name", "")).strip():
        errs.append("agency.name is empty")
    colors = (cfg.get("brand") or {}).get("colors") or {}
    for k in ("primary", "accent", "background", "text"):
        if not HEX.match(str(colors.get(k, ""))):
            errs.append(f"brand.colors.{k} must look like #1d4ed8")
    if (cfg.get("brand") or {}).get("font", "system") not in FONTS:
        errs.append("brand.font must be one of: " + ", ".join(FONTS))
    logo = str((cfg.get("brand") or {}).get("logo", ""))
    if logo and not logo.startswith("https://") and not (folder / logo).is_file():
        errs.append(f"brand.logo {logo!r} is not a file in the client folder or an https address")
    ep = str((cfg.get("submit") or {}).get("endpoint", ""))
    if not (ep.startswith("/") or ep.startswith("https://")):
        errs.append("submit.endpoint must start with / or https://")
    seen = set()
    qs = cfg.get("questions")
    if not isinstance(qs, list) or not qs:
        errs.append("questions is empty. A form with no questions would ask nothing.")
        qs = []
    for q in all_questions(cfg) if qs else []:
        p = q.get("path")
        if p not in ALLOWED_PATHS:
            errs.append(f"question path {p!r} is not one the form may fill (see ALLOWED_PATHS in intake.py)")
        if p in seen:
            errs.append(f"question {p!r} appears twice")
        seen.add(p)
        if q.get("type") not in TYPES:
            errs.append(f"{p}: type must be one of {', '.join(TYPES)}")
        if not str(q.get("label", "")).strip():
            errs.append(f"{p}: label is empty")
        if q.get("type") == "select" and not q.get("options"):
            errs.append(f"{p}: a select needs options")
    steps = cfg.get("access_steps")
    ids = [s.get("id") for s in steps] if isinstance(steps, list) else []
    if sorted(ids) != sorted(ASSET_IDS):
        errs.append("access_steps must list all 4 assets: " + ", ".join(ASSET_IDS) + ". Sharing only the Page is the usual mistake.")
    lim = cfg.get("limits") or {}
    for k in ("max_files", "max_file_kb", "max_field_chars", "max_note_chars", "max_links"):
        if not isinstance(lim.get(k), int) or lim[k] < 0:
            errs.append(f"limits.{k} must be a whole number")
    if isinstance(lim.get("max_file_kb"), int) and isinstance(lim.get("max_files"), int):
        # base64 adds a third. The platform's request limit is 4.5 MB.
        if lim["max_files"] * lim["max_file_kb"] * 1024 * 4 / 3 > 4_000_000:
            errs.append("max_files x max_file_kb is too big for one request (4.5 MB limit on Vercel). Put big files in the Drive folder.")
    return errs


# ---------- the facts file: advertiser.json (or an old client.json) ----------
def client_key(d: dict) -> str:
    """The short name. advertiser.json calls it key, an old client.json calls it client_key."""
    return str(d.get("client_key") or d.get("key") or "")


def validate_client(d: dict, file_name: str = "client.json") -> list[str]:
    errs = []
    if not client_key(d).strip():
        errs.append("client_key (or key) is required")
    if not isinstance(d.get("name"), str) or not d["name"].strip():
        errs.append("name is required")
    if client_key(d) and not re.fullmatch(KEY_RX, client_key(d)):
        errs.append("client_key must be lowercase letters, numbers and dashes")
    for k in BLANK_CLIENT:
        if k not in d and k != "client_key":  # the short name is checked above, under either name
            errs.append(f"{file_name} is missing the key {k!r}")
    acc = d.get("access")
    if isinstance(acc, dict):
        for a in ASSET_IDS:
            st = (acc.get(a) or {}).get("status")
            if st not in ACCESS_STATUSES:
                errs.append(f"access.{a}.status must be one of {', '.join(ACCESS_STATUSES)}")
    drive = d.get("drive_folder")
    if drive and not str(drive).startswith("https://"):
        errs.append("drive_folder must be an https link")
    for i, it in enumerate(d.get("open_items") or []):
        if not isinstance(it, dict) or not it.get("question"):
            errs.append(f"open_items[{i}] needs a question")
    return errs


def facts_file(folder: Path) -> Path:
    """advertiser.json first, then an old client.json, found the way every ad skill finds it."""
    ws = advertiser.locate(folder)
    if ws.facts_file:
        return ws.facts_file
    return Path(folder) / "client.json"


def home(folder: Path) -> Path:
    """The folder that holds the facts file. form.config.json, intake/ and .env sit next to it."""
    return facts_file(folder).parent


def load_facts(folder: Path) -> dict:
    """The facts, read through the shared loader (both file names work). Raises Problem in plain words."""
    ws = advertiser.locate(folder)
    if not ws.facts_file:
        raise Problem(f"No advertiser.json (or old client.json) in {folder}. Run: intake.py setup --folder {folder} --type own --name \"Your Business\" "
                      "(or --type client for a client)")
    try:
        return advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        raise Problem(str(e))


def is_own_folder(folder: Path) -> bool:
    ws = advertiser.locate(folder)
    if not ws.facts_file:
        return False
    try:
        return advertiser.is_own(advertiser.load(ws))
    except advertiser.AdvertiserError:
        return False


def load_client(folder: Path) -> dict:
    """The client form's facts. Read through advertiser.load (both file names work), returned as the file holds them,
    so import-answers writes back the same shape to the same file."""
    path = facts_file(folder)
    if path.exists():
        load_facts(folder)
    d = read_json(path)
    errs = validate_client(d, path.name)
    if errs:
        raise Problem(f"{path.name} is not valid:\n- " + "\n- ".join(errs))
    return d


# ---------- commands ----------
def fill_missing(d: dict, blank: dict) -> dict:
    """A copy of d with every key of blank that d lacks. A filled value is never touched."""
    out = copy.deepcopy(d)
    for k, v in blank.items():
        if k not in out:
            out[k] = copy.deepcopy(v)
        elif isinstance(v, dict) and isinstance(out[k], dict):
            out[k] = fill_missing(out[k], v)
    return out


def client_facts(key: str, name: str) -> dict:
    """A new client's advertiser.json: type client, the shared keys, plus every key the form fills."""
    d = fill_missing(copy.deepcopy(advertiser.BLANK), BLANK_CLIENT)
    d.update(type="client", key=key, client_key=key, name=name)
    return d


def add_form_files(folder: Path) -> list[str]:
    """form.config.json (from the template, never overwritten), a .gitignore that lists .env, and intake/."""
    made = []
    if not (folder / "form.config.json").exists():
        cfg = json.loads((TEMPLATES / "form.config.json").read_text())
        cfg.pop("_help", None)
        cfg["brand"]["business_name"] = cfg["agency"]["name"]
        write_json(folder / "form.config.json", cfg)
        made.append("form.config.json")
    gi = folder / ".gitignore"
    text = gi.read_text() if gi.exists() else ""
    if not re.search(r"^\.env\s*$", text, re.M):
        gi.write_text(text + ("" if text.endswith("\n") or not text else "\n") + ".env\n")
        made.append(".gitignore (lists .env)")
    (folder / "intake").mkdir(exist_ok=True)
    return made


def cmd_init(a) -> int:
    folder = Path(a.folder)
    if not re.fullmatch(KEY_RX, a.key):
        raise Problem("--key must be lowercase letters, numbers and dashes, for example bright-smile")
    for name in advertiser.FACT_FILES:
        if (folder / name).exists():
            raise Problem(f"{folder / name} already exists. Not overwriting it.")
    target = folder / "advertiser.json"
    write_json(target, client_facts(a.key, a.name))
    if not (folder / "rules.md").exists():
        (folder / "rules.md").write_text(advertiser.RULES_TEMPLATE)
    add_form_files(folder)
    print(f"Made {target} (type: client), rules.md, form.config.json and .gitignore (lists .env).")
    print("Next: put your own business name, portfolio ID and colors in form.config.json, fill advertiser.json with what you know,")
    print(f"then run: intake.py check {folder}")
    return 0


# ----- setup: the first step for any advertiser -----
BLANK_CHECKS = (("name", lambda d: d["name"]), ("business_type", lambda d: d["business_type"]), ("audience", lambda d: d["audience"]),
                ("goal.result", lambda d: d["goal"]["result"]), ("offer.what", lambda d: d["offer"]["what"]),
                ("offer.price", lambda d: d["offer"]["price"]), ("offer.proof", lambda d: d["offer"]["proof"]),
                ("economics.max_cost_per_result", lambda d: d["economics"]["max_cost_per_result"]),
                ("competitors", lambda d: d["competitors"]), ("people", lambda d: d["people"]), ("brand.colors", lambda d: d["brand"]["colors"]))


def still_blank(adv: dict) -> list[str]:
    """The facts still empty, in the shared loader's normalized shape."""
    return [label for label, get in BLANK_CHECKS if get(adv) in ("", None, [], {})]


def split_list(text: str) -> list[str]:
    return [p.strip() for p in re.split(r"[,\n]", text or "") if p.strip()]


def setup_answers(a) -> dict:
    """Only the flags that were passed. Nothing here is a guess."""
    ans: dict = {}
    if a.name:
        ans["name"] = a.name.strip()
    if a.result:
        ans["goal.result"] = a.result.strip()
    if a.max_cost is not None:
        if a.max_cost <= 0:
            raise Problem("--max-cost must be a number over 0, for example 40")
        ans["economics.max_cost_per_result"] = int(a.max_cost) if a.max_cost == int(a.max_cost) else a.max_cost
    if a.competitors:
        ans["competitors"] = split_list(a.competitors)
    if a.reason_to_act is not None:
        r = a.reason_to_act.strip()
        ans["offer.reason_to_act"] = "" if r.lower().strip(". ") in ("none", "no", "") else r
    if a.owner:
        ans["owner"] = a.owner.strip()
    return ans


def apply_answers(raw: dict, kind: str, ans: dict) -> dict:
    """A copy of the facts with the passed answers on top. Lists only gain items. Blank fields stay blank."""
    d = copy.deepcopy(raw)
    d["type"] = kind
    for path, value in ans.items():
        if path == "competitors":
            have = [str(c) for c in d.get("competitors") or []]
            d["competitors"] = have + [c for c in value if c not in have]
        elif path == "owner":
            people = [p for p in d.get("people") or []]
            if not any(advertiser._slug(p.get("name", "") if isinstance(p, dict) else p) == advertiser._slug(value) for p in people):
                people.append({"name": value, "role": "founder", "is_owner": True, "may_appear": True})
            d["people"] = people
            set_path(d, "budget.approver", value)
        else:
            set_path(d, path, value)
    if not client_key(d) and d.get("name"):
        d["key"] = advertiser._slug(d["name"])[:41].strip("-")
    return d


def source_files(ws) -> list[str]:
    """The fact sheets this folder points at, so the skill reads them to fill the blanks."""
    out = []
    if ws.reference:
        out += [str(ws.reference / n) for n in advertiser.REFERENCE_SHEETS if (ws.reference / n).is_file()]
    if ws.brand_folder:
        for names in advertiser.BRAND_SHEETS.values():
            out += [str(ws.brand_folder / n) for n in names[:1] if (ws.brand_folder / n).is_file()]
            out += [str(ws.brand_folder / n) for n in names[1:] if (ws.brand_folder / n).is_file() and not (ws.brand_folder / names[0]).is_file()]
    return out


def cmd_setup(a) -> int:
    folder = Path(a.folder).expanduser()
    ans = setup_answers(a)
    brand = Path(a.brand).expanduser().resolve() if a.brand else None
    if brand is not None and not brand.is_dir():
        raise Problem(f"--brand {a.brand} is not a folder. Give the folder that holds your brand files (OFFER.md, DESIGN.md and so on).")
    ws = advertiser.locate(folder)
    made: list[str] = []
    if ws.facts_kind == "client.json":
        # An old folder keeps its client.json. The answers go into it, nothing else is moved.
        if not ws.rules_file.exists():
            ws.rules_file.write_text(advertiser.RULES_TEMPLATE)
            made.append("rules.md")
    else:
        if not ws.facts_file and not ans.get("name"):
            raise Problem("--name is needed the first time, for example --name \"Your Business\"")
        try:
            made += advertiser.init(folder, a.type, ans.get("name", ""))
        except advertiser.AdvertiserError as e:
            raise Problem(str(e))
        ws = advertiser.locate(folder)
    path = ws.facts_file
    raw = read_json(path)
    write_json(path, apply_answers(raw, a.type, ans))
    built = ""
    if path.name == "advertiser.json" and (brand or ws.reference or ws.brand_folder):
        try:
            advertiser.build(ws.ads, brand, a.type, ans.get("name", ""), force=True)
            built = str(brand or ws.reference or ws.brand_folder)
        except advertiser.AdvertiserError as e:
            print(f"Could not read the brand files: {e}")
        write_json(path, apply_answers(read_json(path), a.type, ans))  # the answers you gave win over the files
        ws = advertiser.locate(folder)
    if a.type == "client":
        if path.name == "advertiser.json":
            write_json(path, fill_missing(read_json(path), BLANK_CLIENT))
        made += add_form_files(path.parent)
    adv = load_facts(path.parent)
    print(f"Set up {adv['name'] or '(no name yet)'} (type: {adv['type']}) in {path}")
    if made:
        print("Made: " + ", ".join(made))
    if ans:
        print("Saved your answers: " + ", ".join(k for k in ans))
    if built:
        print(f"Read the brand files in {built}: colors, fonts, design rules, price and proof lines where they were clear.")
    blank = still_blank(adv)
    if blank:
        print("Still blank: " + ", ".join(blank))
        files = source_files(ws)
        if files:
            print("Read these files and fill the blanks in " + path.name + ". Never guess a fact:")
            for f in files:
                print(f"  {f}")
        else:
            print(f"Fill these in {path.name} from what the person tells you or a file they point to. Never guess a fact. "
                  "Leave a field empty when nobody knows it.")
    print(f"Your own rules go in {ws.rules_file}. They beat the skill defaults.")
    if a.type == "own":
        print("Setup is done. No form, no shared folder, no access requests and no agency ID are needed for your own business.")
        print(f"Check it any time: intake.py check {path.parent}")
    else:
        print("Next, the client steps: put your name, portfolio ID and colors in form.config.json, then run")
        print(f"  intake.py check {path.parent}")
        print(f"  intake.py build-form {path.parent} [--offline]   (send it, then)   intake.py import-answers {path.parent} answers.json")
    return 0


def split_questions(client: dict, cfg: dict):
    known, asked = [], []
    for q in all_questions(cfg):
        v = get_path(client, q["path"])
        (known if is_present(v) else asked).append((q, v))
    return known, asked


def check_own(folder: Path, require_complete: bool) -> int:
    """An own-business folder: advertiser.json only. No form, no agency ID, no access list."""
    adv = load_facts(folder)
    ws = advertiser.locate(folder)
    if not str(adv.get("name") or "").strip():
        raise Problem(f"{ws.facts_kind}: name is empty. Run: intake.py setup --folder {folder} --type own --name \"Your Business\"")
    r = advertiser.rules(ws, adv)
    d = advertiser.defaults(ws, adv)
    print(f"Advertiser: {adv['name']} ({adv['key']}), type own: your own business, you approve your own ads")
    print(f"Facts file: {ws.facts_file}")
    print(f"Rules: {r['source']} ({len(r['lines'])} line(s)). Defaults used: {d['_used']}")
    people = ", ".join(p["name"] for p in adv["people"] if p["may_appear"]) or "nobody listed yet"
    print(f"May appear in a picture: {people}")
    print(f"Reason to act now: {adv['offer'].get('reason_to_act') or 'none, and none is invented'}")
    blank = still_blank(adv)
    print(f"Still blank: {', '.join(blank) if blank else 'nothing'}")
    if require_complete and blank:
        print(f"{len(blank)} facts still blank.")
        return 2
    print(f"OK: {ws.facts_kind} is valid. No form, agency ID or access requests are needed for your own business.")
    return 0


def cmd_check(a) -> int:
    folder = Path(a.folder)
    if is_own_folder(folder):
        return check_own(folder, a.require_complete)
    client = load_client(folder)
    cfg = load_config(home(folder))
    known, asked = split_questions(client, cfg)
    print(f"Client: {client['name']} ({client_key(client)})")
    print(f"Known, shown for Approve or Suggest an edit: {len(known)}")
    for q, v in known:
        print(f"  have     {q['path']}: {q['label']}")
    print(f"Missing, the form will ask: {len(asked)}")
    for q, _ in asked:
        print(f"  {'REQUIRED' if q.get('required') else 'optional':8} {q['path']}: {q['label']}")
    print("Access to ask for:")
    for s in cfg["access_steps"]:
        st = (client["access"].get(s["id"]) or {}).get("status", "missing")
        print(f"  {st:18} {s['id']}")
    print(f"Open items: {len(client['open_items'])}")
    for it in client["open_items"]:
        print(f"  [{it.get('owner', '?')}] {it['question']}")
    if not (known or asked):
        raise Problem("The form would have no questions at all. Check form.config.json.")
    gaps = [q for q, _ in asked if q.get("required")]
    if a.require_complete and gaps:
        print(f"{len(gaps)} required answers still missing.")
        return 2
    print(f"OK: {facts_file(folder).name} and form.config.json are valid.")
    return 0


# ----- form build -----
def js_safe(obj) -> str:
    """JSON that cannot close a script tag or break a line, so a client's text can never run as code."""
    s = json.dumps(obj, ensure_ascii=False)
    for ch, rep in (("<", "\\u003c"), (">", "\\u003e"), ("&", "\\u0026"), ("\u2028", "\\u2028"), ("\u2029", "\\u2029")):
        s = s.replace(ch, rep)
    return s


def luminance(hex_color: str) -> float:
    r, g, b = (int(hex_color[i:i + 2], 16) / 255 for i in (1, 3, 5))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def on_color(hex_color: str) -> str:
    return "#ffffff" if luminance(hex_color) < 0.35 else "#0f172a"


def logo_src(cfg: dict, folder: Path) -> str:
    logo = str(cfg["brand"].get("logo", ""))
    if not logo:
        return ""
    if logo.startswith("https://"):
        return logo
    path = folder / logo
    kind = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp", ".svg": "image/svg+xml"}.get(path.suffix.lower())
    if not kind:
        raise Problem("brand.logo must be a png, jpg, webp or svg file")
    raw = path.read_bytes()
    if len(raw) > 300_000:
        raise Problem("brand.logo is over 300 KB. Shrink it so the form stays small.")
    return f"data:{kind};base64," + base64.b64encode(raw).decode()


def form_data(client: dict, cfg: dict, folder: Path, offline: bool) -> dict:
    known, asked = split_questions(client, cfg)

    def item(q, v):
        out = {k: q[k] for k in ("path", "label", "help", "type", "options", "placeholder", "inline") if k in q}
        out["required"] = bool(q.get("required"))
        if v is not None and is_present(v):
            out["value"] = v
        return out

    drive = client.get("drive_folder") or ""
    return {
        "mode": "offline" if offline else "online",
        "endpoint": cfg["submit"]["endpoint"],
        "access_code": bool(cfg["submit"].get("access_code", True)) and not offline,
        "client": {"key": client_key(client), "name": client["name"]},
        "brand": {"name": cfg["brand"]["business_name"], "logo": logo_src(cfg, folder)},
        "agency": {"name": cfg["agency"]["name"], "portfolio_id": str(cfg["agency"]["portfolio_id"]),
                   "send_to": cfg["agency"].get("send_to", "")},
        "text": cfg["text"],
        "drive": {"url": drive, "label": cfg["drive"]["label"], "note": cfg["drive"]["note"]},
        "known": [item(q, v) for q, v in known],
        "asked": [item(q, v) for q, v in asked],
        "access_steps": cfg["access_steps"],
        "payment_steps": cfg["payment_steps"],
        "limits": cfg["limits"],
    }


def server_spec(client: dict, cfg: dict) -> dict:
    known, asked = split_questions(client, cfg)
    qs = {q["path"]: {k: q[k] for k in ("type", "options") if k in q} for q, _ in known + asked}
    return {
        "clientKey": client_key(client),
        "fields": qs,
        "known": [q["path"] for q, _ in known],
        "required": [q["path"] for q, _ in asked if q.get("required")],
        "steps": [s["id"] for s in cfg["access_steps"]] + [s["id"] for s in cfg["payment_steps"]],
        "limits": {
            "maxFiles": cfg["limits"]["max_files"], "maxFileBytes": cfg["limits"]["max_file_kb"] * 1024,
            "maxFieldChars": cfg["limits"]["max_field_chars"], "maxNoteChars": cfg["limits"]["max_note_chars"],
            "maxLinks": cfg["limits"]["max_links"], "maxBodyBytes": 4_000_000,
        },
        "allowedExtensions": list(ALLOWED_FILE_EXT),
    }


def refuse_own(folder: Path) -> None:
    if is_own_folder(folder):
        raise Problem(CLIENT_ONLY)


def cmd_build(a) -> int:
    refuse_own(Path(a.folder))
    folder = home(Path(a.folder))
    client = load_client(folder)
    cfg = load_config(folder)
    cfg["text"] = {k: str(v) for k, v in cfg["text"].items()}
    out = Path(a.out) if a.out else folder / "intake" / ("form-offline" if a.offline else "form")
    data = form_data(client, cfg, folder, a.offline)
    c = cfg["brand"]["colors"]
    page = (TEMPLATES / "form.html").read_text()
    repl = {
        "__TITLE__": html.escape(f"{cfg['text']['title']} | {cfg['brand']['business_name']}", quote=True),
        "__PRIMARY__": c["primary"], "__ON_PRIMARY__": on_color(c["primary"]), "__ACCENT__": c["accent"],
        "__BG__": c["background"], "__TEXT__": c["text"],
        "__FONT__": FONTS[cfg["brand"].get("font", "system")],
        "__DATA__": js_safe(data),
    }
    for k, v in repl.items():
        page = page.replace(k, v)
    out.mkdir(parents=True, exist_ok=True)
    (out / "index.html").write_text(page)
    made = ["index.html"]
    if not a.offline:
        (out / "api").mkdir(exist_ok=True)
        (out / "lib").mkdir(exist_ok=True)
        (out / "api" / "submit.js").write_text((TEMPLATES / "api" / "submit.js").read_text())
        (out / "lib" / "notify.js").write_text((TEMPLATES / "lib" / "notify.js").read_text())
        (out / "lib" / "spec.js").write_text("// Written by intake.py build-form. Do not edit.\nexport default " + js_safe(server_spec(client, cfg)) + ";\n")
        for name in ("package.json", "vercel.json"):
            (out / name).write_text((TEMPLATES / name).read_text())
        (out / ".gitignore").write_text(".vercel\nnode_modules\n.env*\n")
        made += ["api/submit.js", "lib/notify.js", "lib/spec.js", "package.json", "vercel.json", ".gitignore"]
    print(f"Built {out} ({', '.join(made)})")
    print(f"  asks {len(data['asked'])} questions, shows {len(data['known'])} known items for Approve or Suggest an edit")
    if a.offline:
        print(f"  Open it: open {out / 'index.html'}   (no hosting needed; answers download as JSON)")
    else:
        print("  Next: see the README, 'Put it online'. Then run save-test before you send the link.")
    return 0


# ----- save test -----
def cmd_save_test(a) -> int:
    refuse_own(Path(a.client_folder))
    folder = home(Path(a.client_folder))
    client = load_client(folder)
    cfg = load_config(folder)
    code = read_env_value(folder, "INTAKE_ACCESS_CODE")
    if cfg["submit"].get("access_code", True) and not code:
        raise Problem("Put INTAKE_ACCESS_CODE=... in the client folder's .env file (the same code you set in Vercel).")
    url = a.url if a.url.endswith(cfg["submit"]["endpoint"]) else a.url.rstrip("/") + cfg["submit"]["endpoint"]
    if not url.startswith(("https://", "http://localhost", "http://127.0.0.1")):
        raise Problem("The form address must start with https:// (or http://localhost for a local test).")
    known, _ = split_questions(client, cfg)
    record = {
        "v": 1, "draft_id": "savetest-" + hashlib.sha256(str(time.time()).encode()).hexdigest()[:12],
        "client_key": client_key(client), "test": True,
        "answers": {}, "reviews": {q["path"]: {"decision": "approve"} for q, _ in known},
        "access": {}, "extra": {"notes": "save test", "links": []}, "files": [],
    }
    for q in all_questions(cfg):
        if q["path"] in [k["path"] for k, _ in known]:
            continue
        record["answers"][q["path"]] = {"number": 1, "select": (q.get("options") or ["x"])[0], "list": ["test"]}.get(q["type"], "test")
    req = urllib.request.Request(url, data=json.dumps(record).encode(), method="POST",
                                 headers={"content-type": "application/json", "x-intake-code": code or ""})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            status, body = r.status, r.read()
    except urllib.error.HTTPError as e:
        status, body = e.code, e.read()
    except OSError as e:
        raise Problem(f"Could not reach the form ({type(e).__name__}). Nothing was saved.")
    try:
        reply = json.loads(body)
    except ValueError:
        reply = {}
    if status == 200 and reply.get("saved") is True and reply.get("ref"):
        print(f"OK: the form saved a test submission (ref {reply['ref']}). Delete it with: vercel blob delete intake/_tests/{reply['ref']}.json --confirm-name intake/_tests/{reply['ref']}.json")
        return 0
    raise Problem(f"The form did NOT save (HTTP {status}: {str(reply.get('error') or body[:120])}). Do not send the link yet.")


def read_env_value(folder: Path, name: str):
    try:
        text = (folder / ".env").read_text()
    except OSError:
        return None
    m = re.search(rf"^[ \t]*(?:export[ \t]+)?{re.escape(name)}[ \t]*=[ \t]*(.*?)[ \t]*$", text, re.M)
    return m.group(1).strip("\"'") if m and m.group(1).strip("\"'") else None


# ----- import answers -----
def safe_name(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9._-]", "_", Path(name).name)[:80]
    return base.lstrip(".") or "file"


def add_open_item(client: dict, question: str, owner: str) -> bool:
    if any(i.get("question") == question for i in client["open_items"]):
        return False
    client["open_items"].append({"question": question, "owner": owner, "due": ""})
    return True


def cmd_import(a) -> int:
    refuse_own(Path(a.folder))
    folder = home(Path(a.folder))
    target = facts_file(folder)
    client = load_client(folder)
    cfg = load_config(folder)
    answers = read_json(Path(a.answers))
    if answers.get("test"):
        raise Problem("That file is a save test, not a client's answers. Nothing imported.")
    if answers.get("client_key") != client_key(client):
        raise Problem(f"These answers are for {answers.get('client_key')!r}, not {client_key(client)!r}. Nothing imported.")
    qmap = {q["path"]: q for q in all_questions(cfg)}
    labels = {p: q["label"] for p, q in qmap.items()}
    new = copy.deepcopy(client)
    filled, edits, approved = [], [], 0
    for path, value in (answers.get("answers") or {}).items():
        q = qmap.get(path)
        if q is None:
            raise Problem(f"The answers file has a field the form never asked: {path!r}. Nothing imported.")
        if show(value).strip() == "":
            continue
        set_path(new, path, coerce(q, value))
        filled.append(path)
    for path, rv in (answers.get("reviews") or {}).items():
        q = qmap.get(path)
        if q is None or not isinstance(rv, dict):
            raise Problem(f"The answers file reviews an item the form never showed: {path!r}. Nothing imported.")
        if rv.get("decision") == "approve":
            approved += 1
        elif rv.get("decision") == "edit" and str(rv.get("suggestion", "")).strip():
            if a.accept_edits:
                set_path(new, path, coerce(q, rv["suggestion"]))
                edits.append((path, "applied"))
            else:
                old = show(get_path(client, path)).replace("\n", "; ")
                add_open_item(new, f"Client suggests changing \"{labels[path]}\" from \"{old}\" to \"{str(rv['suggestion']).strip()[:300]}\". Confirm with the client, then edit {target.name}.", "you")
                edits.append((path, "open item"))
    steps = {s["id"]: s for s in cfg["access_steps"]}
    ticks = answers.get("access") or {}
    for sid, step in steps.items():
        cur = new["access"].setdefault(sid, {"status": "missing", "level": ""})
        if ticks.get(sid) is True and cur.get("status") not in ("verified",):
            cur["status"] = "client_says_shared"
            cur["level"] = step["level"]
        elif cur.get("status") == "missing":
            cur["status"] = "asked"
            add_open_item(new, f"Client has not said they shared the {step['title']} yet. Ask, then check it in Meta.", "client")
    pay = new["access"].setdefault("payment", {"status": "missing"})
    done = [bool(ticks.get(s["id"])) for s in cfg["payment_steps"]]
    pay["status"] = "client_says_done" if done and all(done) else ("partly_done" if any(done) else pay.get("status", "missing"))
    if not all(done):
        add_open_item(new, "Client has not finished the payment method and spending limit steps.", "client")
    extra = answers.get("extra") if isinstance(answers.get("extra"), dict) else {}
    if filled == [] and approved == 0 and not edits and not any(ticks.values()):
        raise Problem("The answers file holds nothing the form can use (0 answers, 0 approvals, 0 ticks). Nothing imported.")
    ref = re.sub(r"[^A-Za-z0-9-]", "", str(answers.get("ref") or answers.get("draft_id") or time.strftime("%Y%m%d-%H%M%S")))[:60] or "answers"
    intake_dir = folder / "intake"
    saved_files = []
    for i, f in enumerate(answers.get("files") or []):
        name = safe_name(str(f.get("name", "file")))
        if name.rsplit(".", 1)[-1].lower() not in ALLOWED_FILE_EXT:
            raise Problem(f"File {name!r} has a type the form does not accept. Nothing imported.")
        try:
            raw = base64.b64decode(f.get("data_b64", ""), validate=True)
        except ValueError:
            raise Problem(f"File {name!r} is not valid. Nothing imported.")
        saved_files.append((intake_dir / "files" / f"{ref}-{i + 1}-{name}", raw))
    # all checks passed: write everything
    write_json(target, new)  # back to the same file: an old client.json stays client.json
    history = dict(answers)
    history["files"] = [{"name": p.name, "bytes": len(r)} for p, r in saved_files]
    write_json(intake_dir / "answers.json", history)
    write_json(intake_dir / "answers-history" / f"{ref}.json", history)
    for p, raw in saved_files:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw)
    notes = str(extra.get("notes", "")).strip()
    links = [str(x) for x in extra.get("links", []) if str(x).strip()]
    if notes or links:
        fence = "~~~~"  # a fenced block, so a client's text is shown as text and never run as markup
        body = f"# Notes from {client['name']} ({ref})\n\n{fence}text\n{notes.replace(fence, '~~~')}\n{fence}\n" + ("\n## Links\n\n" + "\n".join(f"- {x}" for x in links) + "\n" if links else "")
        (intake_dir / "notes.md").write_text(body)
    print(f"Imported {ref}: {len(filled)} new answers, {approved} items approved, {len(edits)} suggested edits "
          f"({', '.join(f'{p}: {how}' for p, how in edits) or 'none'}), {len(saved_files)} files, notes {'yes' if notes else 'no'}.")
    for sid in ASSET_IDS:
        print(f"  access.{sid}: {new['access'][sid]['status']}")
    print("Next: check each shared item in Meta (Business settings), set its status to verified, then run: intake.py check")
    return 0


def main(argv: list[str]) -> int:
    ap = argparse.ArgumentParser(prog="intake.py", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("setup", help="set up any advertiser: your own business (no form) or a client")
    p.add_argument("--folder", required=True, help="the advertiser's folder")
    p.add_argument("--type", required=True, choices=advertiser.TYPES, help="own = your own business, client = a client")
    p.add_argument("--name", default="", help="the business name (needed the first time)")
    p.add_argument("--owner", default="", help="your name: listed in people (may appear in a picture) and as the approver")
    p.add_argument("--result", default="", help="what counts as a result, for example sales, leads, a booked call")
    p.add_argument("--max-cost", type=float, default=None, help="the most you can pay for one result, in dollars")
    p.add_argument("--competitors", default="", help="competitors to study, separated by commas")
    p.add_argument("--reason-to-act", default=None, help="a TRUE reason to act now. The word none stores an empty one")
    p.add_argument("--brand", default="", help="a brand folder (OFFER.md, PROOF.md, DESIGN.md) to read colors, fonts, price and proof from")
    p = sub.add_parser("init", help="client form step: make advertiser.json (type client) and form.config.json")
    p.add_argument("folder"); p.add_argument("--key", required=True); p.add_argument("--name", required=True)
    p = sub.add_parser("check", help="validate the facts (and for a client, the form) and list what is missing")
    p.add_argument("folder"); p.add_argument("--require-complete", action="store_true", help="exit 2 if a required answer is missing")
    p = sub.add_parser("build-form", help="client step: build the form from the facts file + form.config.json")
    p.add_argument("folder"); p.add_argument("--offline", action="store_true", help="one HTML file, answers download as JSON, no hosting")
    p.add_argument("--out", help="where to write it (default: <folder>/intake/form)")
    p = sub.add_parser("save-test", help="send one test answer to the live form and confirm it was saved")
    p.add_argument("url"); p.add_argument("--client-folder", required=True)
    p = sub.add_parser("import-answers", help="client step: merge a client's answers into the facts file")
    p.add_argument("folder"); p.add_argument("answers")
    p.add_argument("--accept-edits", action="store_true", help="apply the client's suggested edits instead of making open items")
    a = ap.parse_args(argv)
    try:
        return {"setup": cmd_setup, "init": cmd_init, "check": cmd_check, "build-form": cmd_build,
                "save-test": cmd_save_test, "import-answers": cmd_import}[a.cmd](a)
    except Problem as e:
        print("intake: " + str(e), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
