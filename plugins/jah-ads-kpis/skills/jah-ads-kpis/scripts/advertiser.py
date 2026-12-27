#!/usr/bin/env python3
"""The one place every ad skill reads an advertiser's facts from.

An advertiser is whoever the ads are for: your own business or a client. The skills hold the method.
The facts live in the advertiser's own folder:

  advertiser.json   the facts file (type: own | client). An old client.json still works.
  reference/        fact sheets a person keeps current (offer.md, customer.md, voice.md, config.md, brand/)
  rules.md          this advertiser's own ad rules. They beat the defaults in ad_defaults.json.

Two folder layouts are read:
  staged  marketing/ads/ with 1-research, 2-creative, 3-launches, 4-reports (new folders)
  flat    everything next to client.json (folders made before advertiser.json existed)

Use it from a skill script:
  import advertiser
  ws = advertiser.locate(folder)          # where things are
  adv = advertiser.load(folder)           # the facts, in the old client.json shape plus new keys
  rules = advertiser.rules(ws)            # rules.md switches and text
  d = advertiser.defaults(ws)             # defaults with this advertiser's overrides applied
  p = ws.file("brief.json")               # the right home for a file in either layout

Commands:
  python3 advertiser.py show  --folder DIR
  python3 advertiser.py init  --folder DIR --type own --name "My Business"
  python3 advertiser.py build --folder DIR [--brand BRAND_FOLDER] [--type own|client] [--name NAME] [--force [--fresh]]

This file is a generated copy. Edit shared/advertiser.py in the jahvis-skills repo, then run
tools/sync_shared.py. Standard library only.
"""
from __future__ import annotations

import argparse
import datetime as _dt
import json
import os
import re
import sys
from dataclasses import dataclass
from pathlib import Path

SCHEMA = 1
TYPES = ("own", "client")
FACT_FILES = ("advertiser.json", "client.json")
STAGES = ("1-research", "2-creative", "3-launches", "4-reports")
REFERENCE_SHEETS = ("client.md", "customer.md", "offer.md", "voice.md", "config.md")
BRAND_SHEETS = {"offer": ("OFFER.md", "offer.md"), "proof": ("PROOF.md", "proof.md"), "voice": ("VOICE.md", "voice.md"),
                "customer": ("AUDIENCE.md", "audience.md", "customer.md"), "design": ("DESIGN.md", "design.md")}
DATED = re.compile(r"^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*$")
HEX = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")

# Where a file lives in the staged layout. The key is the path a flat folder uses. "<batch>" is the
# newest dated folder in 2-creative (or the one named by --batch or the ADS_BATCH setting).
STAGED_HOMES = (
    ("research.md", "1-research/research.md"),
    ("research/", "1-research/"),
    ("picked.md", "1-research/picked.md"),
    ("kpis.json", "1-research/kpis.json"),
    ("kpis.md", "1-research/kpis.md"),
    ("reference/", "1-research/account/"),
    ("ad-strategy-reference.md", "1-research/ad-strategy-reference.md"),
    ("brief.json", "2-creative/<batch>/brief.json"),
    ("brief.md", "2-creative/<batch>/brief.md"),
    ("brand/references/", "2-creative/_photos/"),
    ("brand/photos/", "2-creative/_photos/"),
    ("brand/", "<reference>/brand/"),
    ("creative/prompts/", "2-creative/<batch>/prompts/"),
    ("creative/final/", "2-creative/<batch>/final/"),
    ("creative/", "2-creative/<batch>/drafts/"),
    ("video/", "2-creative/<batch>/video/"),
    ("plan/", "2-creative/<batch>/plan/"),
    ("landing/", "2-creative/<batch>/landing/"),
    ("launch-sheet.json", "3-launches/launch-sheet.json"),
    ("launch/", "3-launches/"),
    ("tracking/", "3-launches/tracking/"),
    ("change-log.md", "4-reports/change-log.md"),
    ("decisions/", "4-reports/decisions/"),
    ("delivery.json", "4-reports/delivery.json"),
    ("customer-records.csv", "4-reports/customer-records.csv"),
    ("reports/", "4-reports/"),
)
ROOT_FILES = ("rules.md", "winners.md", "advertiser.json", "client.json")  # the only files that sit in a staged ads folder itself

BLANK = {
    "schema": SCHEMA, "type": "own", "key": "", "name": "", "website": "",
    "business_type": "", "audience": "", "awareness": "",
    "goal": {"result": "", "monthly_target": None},
    "offer": {"what": "", "result": "", "price": "", "billing": "", "deadline": "", "reason_to_act": "", "guarantee": "", "proof": []},
    "economics": {"revenue_per_customer": None, "cost_to_deliver": None, "close_rate": None,
                  "price_per_month": None, "months_kept": None, "max_cost_per_result": None},
    "budget": {"monthly": None, "approver": ""},
    "rules": [],
    "brand": {"colors": [], "fonts": [], "logo": "", "logo_light": "", "design": {}},
    "people": [],
    "references": {"photos": "", "screens": "", "notes": ""},
    "competitors": [],
    "winners": [],
    "tools": {}, "access": {}, "open_items": [], "facts": [],
    "sources": {},
}

RULES_TEMPLATE = """# This advertiser's own ad rules

These rules beat the ad skills' defaults. A skill says which set it used.

## Always

## Never

## AI pictures

- People made from their reference photos: yes
- Children: no
- Written OK on file before any real person is shown: no
- Product only from a real photo of it: no
- Where a real photo is required:
- What must be checked against the real thing:

## Defaults changed

Write a line only to change a default, for example "- Headline max characters: 60".

## Claims and proof

## Who approves, and how
"""

# rules.md lines the scripts can read. Label start (lower case) -> key.
AI_SWITCHES = (
    ("people made from", "ai_people"),
    ("children", "ai_children"),
    ("written ok on file", "consent_required"),
    ("written consent", "consent_required"),
    ("product only from a real photo", "product_real_photo_only"),
)
AI_DEFAULTS = {"ai_people": True, "ai_children": False, "consent_required": False, "product_real_photo_only": False}
DEFAULT_OVERRIDES = (
    (re.compile(r"headline max(?:imum)? char\w*", re.I), "headline_max_chars", int),
    (re.compile(r"headline warn(?:ing)? char\w*", re.I), "headline_warn_chars", int),
    (re.compile(r"(?:on[- ]image|picture) (?:max )?words", re.I), "on_image_max_words", int),
    (re.compile(r"reading (?:level|grade)", re.I), "reading_grade", int),
    (re.compile(r"hype words allowed", re.I), "hype_words_allowed", "yesno"),
    (re.compile(r"dashes allowed", re.I), "dashes_allowed", "yesno"),
    (re.compile(r"price in (?:new )?ideas", re.I), "price_in_ideas", "yesno"),
)


class AdvertiserError(Exception):
    """A plain-words problem with the advertiser's files."""


@dataclass(frozen=True)
class Workspace:
    start: Path
    ads: Path
    root: Path
    layout: str                 # "staged" or "flat"
    facts_file: Path | None
    facts_kind: str             # "advertiser.json", "client.json" or ""
    reference: Path | None
    brand_folder: Path | None
    batch_name: str = ""

    def batch(self, create: bool = False, name: str = "") -> Path:
        """The dated folder for one batch of creative (staged layout only)."""
        base = self.ads / "2-creative"
        want = name or self.batch_name or os.environ.get("ADS_BATCH", "")
        if want:
            if not DATED.match(want):
                raise AdvertiserError(f"batch name {want!r} must look like 2026-01-31-short-name")
            d = base / want
        else:
            found = sorted(p for p in base.glob("*") if p.is_dir() and DATED.match(p.name)) if base.is_dir() else []
            d = found[-1] if found else base / (_dt.date.today().isoformat() + "-batch")
        if create:
            d.mkdir(parents=True, exist_ok=True)
        return d

    def file(self, rel: str, create_parent: bool = False) -> Path:
        """The home of a file. Give the flat path (for example "brief.json" or "creative/settings.json")."""
        rel = str(rel).replace("\\", "/")
        while rel.startswith("./"):
            rel = rel[2:]
        out = self.ads / rel
        if self.layout == "staged":
            for old, new in STAGED_HOMES:
                if rel == old.rstrip("/") or rel == old or (old.endswith("/") and rel.startswith(old)):
                    rest = rel[len(old):] if old.endswith("/") and rel.startswith(old) else ""
                    target = new
                    if "<batch>" in target:
                        target = target.replace("2-creative/<batch>", str(self.batch().relative_to(self.ads)))
                    if target.startswith("<reference>"):
                        base = self.reference or (self.root / "reference")
                        if not self.reference and self.brand_folder:
                            out = self.brand_folder / rest if rest else self.brand_folder
                            break
                        out = base / target[len("<reference>/"):] / rest if rest else base / target[len("<reference>/"):].rstrip("/")
                    else:
                        out = self.ads / (target + rest) if rest else self.ads / target.rstrip("/")
                    break
        if create_parent:
            out.parent.mkdir(parents=True, exist_ok=True)
        return out

    def dir(self, rel: str, create: bool = False) -> Path:
        d = self.file(rel.rstrip("/") + "/x").parent
        if create:
            d.mkdir(parents=True, exist_ok=True)
        return d

    @property
    def rules_file(self) -> Path:
        return self.ads / "rules.md"

    @property
    def winners_file(self) -> Path:
        return self.ads / "winners.md"

    @property
    def picked_file(self) -> Path:
        return self.file("picked.md") if self.layout == "staged" else self.ads / "research" / "picked.md"


# ---------- finding things ----------
def _has_facts(d: Path) -> str:
    for name in FACT_FILES:
        if (d / name).is_file():
            return name
    return ""


def _is_staged(d: Path) -> bool:
    return any((d / s).is_dir() for s in STAGES[:2])


def _pointer(md: Path) -> Path | None:
    """A reference.md that says the facts live somewhere else: POINTER: ... `path`."""
    if not md.is_file():
        return None
    m = re.search(r"POINTER:[^\n`]*`([^`\n]+)`", md.read_text(errors="ignore"))
    if not m:
        return None
    p = Path(os.path.expanduser(m.group(1).strip()))
    if not p.is_absolute():
        p = (md.parent / p).resolve()
    return p if p.is_dir() else None


def _find_reference(ads: Path, root: Path, facts: dict) -> tuple[Path | None, Path | None]:
    """Returns (reference folder, brand folder). A brand folder holds OFFER.md, PROOF.md, DESIGN.md and so on."""
    src = (facts.get("sources") or {}) if isinstance(facts, dict) else {}
    brand = None
    for key in ("brand_folder", "reference"):
        v = src.get(key)
        if v:
            p = Path(os.path.expanduser(str(v)))
            p = p if p.is_absolute() else (ads / p).resolve()
            if p.is_dir():
                if key == "brand_folder":
                    brand = p
                else:
                    return p, brand
    for base in (ads, ads.parent, root):
        d = base / "reference"
        if d.is_dir() and (any((d / n).is_file() for n in REFERENCE_SHEETS) or (d / "brand").is_dir()):
            return d, brand
        ptr = _pointer(base / "reference.md")
        if ptr:
            return None, brand or ptr
    return None, brand


def locate(folder: str | Path, batch: str = "") -> Workspace:
    """Work out where this advertiser's files are. Never raises for a missing file: check facts_kind."""
    start = Path(folder).expanduser().resolve()
    inside = [start / "marketing" / "ads"]                          # a work folder was passed
    if start.name == "marketing" and _is_staged(start / "ads"):     # the marketing folder itself was passed
        inside.append(start / "ads")
    above = list(start.parents)[:3]                                 # a folder inside the ads folder was passed
    cands = inside + [start] + above
    ads = None
    for name in FACT_FILES:
        ads = next((c for c in cands if (c / name).is_file()), None)
        if ads:
            break
    if ads is None:
        ads = next((c for c in inside if c.is_dir()), None) or next((c for c in above if _is_staged(c)), start)
    root = ads.parent.parent if ads.name == "ads" and ads.parent.name == "marketing" else ads
    kind = _has_facts(ads)
    facts_file = ads / kind if kind else None
    raw = {}
    if facts_file:
        try:
            raw = json.loads(facts_file.read_text())
        except (OSError, ValueError):
            raw = {}
    reference, brand = _find_reference(ads, root, raw if isinstance(raw, dict) else {})
    return Workspace(start=start, ads=ads, root=root, layout="staged" if _is_staged(ads) else "flat", facts_file=facts_file,
                     facts_kind=kind, reference=reference, brand_folder=brand, batch_name=batch)


# ---------- the facts ----------
def _merge(base: dict, over: dict) -> dict:
    out = dict(base)
    for k, v in over.items():
        if isinstance(v, dict) and isinstance(out.get(k), dict):
            out[k] = _merge(out[k], v)
        else:
            out[k] = v
    return out


def _slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")


def normalize(raw: dict, kind: str = "advertiser.json") -> dict:
    """Fill the blanks so every skill can read the same keys. An old client.json counts as type client."""
    if not isinstance(raw, dict):
        raise AdvertiserError(f"{kind} must be a JSON object")
    adv = _merge(json.loads(json.dumps(BLANK)), raw)
    if "type" not in raw:
        adv["type"] = "client" if kind == "client.json" else "own"
    elif kind == "client.json" and isinstance(raw["type"], str) and raw["type"] not in TYPES:
        # Some old client.json files used "type" for the kind of business ("dental practice"). Keep them working.
        adv["business_type"] = raw.get("business_type") or raw["type"]
        adv["type"] = "client"
    if adv["type"] not in TYPES:
        raise AdvertiserError(f"{kind}: type must be one of {', '.join(TYPES)} (got {adv['type']!r})")
    key = raw.get("key") or raw.get("client_key") or _slug(adv.get("name") or "")
    adv["key"] = adv["client_key"] = key
    if not adv.get("business_type"):
        adv["business_type"] = raw.get("industry") or raw.get("category") or ""
    adv["industry"] = adv["business_type"]
    people = []
    for p in adv.get("people") or []:
        if isinstance(p, str):
            p = {"name": p}
        if isinstance(p, dict) and str(p.get("name", "")).strip():
            people.append({"name": str(p["name"]).strip(), "role": str(p.get("role", "")), "may_appear": p.get("may_appear", True) is not False,
                           "is_owner": bool(p.get("is_owner")), "references": list(p.get("references") or []),
                           "identity_asset": str(p.get("identity_asset", "")), "ai_ok": p.get("ai_ok", True) is not False})
    adv["people"] = people
    return adv


def load(folder: str | Path | Workspace, required: bool = True) -> dict:
    """The advertiser's facts. advertiser.json first, then an old client.json. Adds "_source"."""
    ws = folder if isinstance(folder, Workspace) else locate(folder)
    if not ws.facts_file:
        if required:
            raise AdvertiserError(
                f"No advertiser.json (or old client.json) found in {ws.ads}. Make one: "
                "python3 advertiser.py init --folder . --type own --name \"Your Business\"")
        adv = normalize({}, "advertiser.json")
        adv["_source"] = ""
        return adv
    try:
        raw = json.loads(ws.facts_file.read_text())
    except ValueError as e:
        raise AdvertiserError(f"{ws.facts_file.name} is not valid JSON: {e}") from e
    adv = normalize(raw, ws.facts_kind)
    adv["_source"] = ws.facts_kind
    return adv


def is_own(adv: dict) -> bool:
    return adv.get("type") == "own"


def approver(adv: dict) -> str:
    """Who says yes to an ad. For your own business that is you."""
    name = str((adv.get("budget") or {}).get("approver") or "").strip()
    if name:
        return name
    return "you" if is_own(adv) else "the client"


def may_appear(adv: dict, name: str) -> dict | None:
    """The person entry for a name the advertiser put forward, or None. Strangers and public figures are never listed."""
    want = _slug(name)
    for p in adv.get("people") or []:
        if _slug(p["name"]) == want and p.get("may_appear"):
            return p
    return None


def reference_texts(ws: Workspace) -> dict:
    """Fact sheet name -> text, from reference/ and from a brand folder. Used to trace every claim to a source."""
    out: dict = {}
    if ws.reference:
        for n in REFERENCE_SHEETS:
            p = ws.reference / n
            if p.is_file():
                out[n[:-3]] = p.read_text(errors="ignore")
    if ws.brand_folder:
        for key, names in BRAND_SHEETS.items():
            for n in names:
                p = ws.brand_folder / n
                if p.is_file():
                    out.setdefault(key, p.read_text(errors="ignore"))
                    break
    return out


def claim_pool(ws: Workspace, adv: dict) -> str:
    """Every word a claim may come from: the offer and proof in the facts file, plus the offer and proof sheets."""
    o = adv.get("offer") or {}
    parts = [str(o.get(k) or "") for k in ("what", "result", "price", "deadline", "reason_to_act", "guarantee")]
    parts += [str(p) for p in (o.get("proof") or [])] + [str(f) for f in (adv.get("facts") or [])]
    texts = reference_texts(ws)
    parts += [texts.get(k, "") for k in ("offer", "proof")]
    return " ".join(parts).lower().replace(",", "")


# ---------- picked.md: the ads we want ours to be like ----------
PICK_FIELDS = ("ad_id", "advertiser", "format", "days_running", "copies", "picture", "link", "why", "look",
               "do_not_copy")
DO_NOT_COPY = "their logo, name, faces, exact words, numbers, claims and product shots"
PICKED_HEAD = ("# Picked ads\n\nThe ads we want ours to be like. One block per pick. Every ad idea names the pick it learns from.\n"
               "Add a pick by hand or with the research skill. \"look\" says what the picture is, in your own words:\n"
               "its shape, where the hook sits, where the person or product sits, how much of it is text, the background.\n"
               "We learn from how a pick is built. We never copy it, and its picture is never sent to an image tool.\n")


def format_pick(pick: dict) -> str:
    """One pick as a block of picked.md."""
    lines = [f"## {pick['id']}"]
    pick = {**pick, "do_not_copy": pick.get("do_not_copy") or DO_NOT_COPY}
    for k in PICK_FIELDS:
        v = pick.get(k)
        if v not in (None, ""):
            lines.append(f"- {k}: {v}")
    return "\n".join(lines) + "\n"


def picks(ws: Workspace) -> list[dict]:
    """The picks in picked.md, in order. Each has id plus the PICK_FIELDS that were filled. [] when there is no file."""
    f = ws.picked_file
    if not f.is_file():
        return []
    out: list[dict] = []
    cur: dict | None = None
    for line in f.read_text(errors="ignore").splitlines():
        m = re.match(r"^##\s+(\S.*?)\s*$", line)
        if m:
            cur = {"id": _slug(m.group(1))}
            out.append(cur)
            continue
        m = re.match(r"^\s*[-*]\s+([a-z_]+)\s*:\s*(.*?)\s*$", line)
        if m and cur is not None and m.group(1) in PICK_FIELDS and m.group(2):
            cur[m.group(1)] = m.group(2)
    return [p for p in out if p.get("id") and (p.get("ad_id") or p.get("picture") or p.get("link") or p.get("why"))]


def find_pick(ws: Workspace, learns_from) -> dict | None:
    """The pick an idea's learns_from points at, or None. learns_from may hold pick (the id), ad_id or ad_archive_id."""
    if not isinstance(learns_from, dict):
        return None
    want_id = _slug(str(learns_from.get("pick") or ""))
    want_ad = str(learns_from.get("ad_id") or learns_from.get("ad_archive_id") or "").strip()
    for p in picks(ws):
        if (want_id and p["id"] == want_id) or (want_ad and str(p.get("ad_id", "")).strip() == want_ad):
            return p
    return None


# ---------- rules.md and the defaults ----------
def _yes(text: str) -> bool | None:
    m = re.match(r"\s*(yes|no|on|off|true|false)\b", text.strip(), re.I)
    if not m:
        return None
    return m.group(1).lower() in ("yes", "on", "true")


def rules(ws: Workspace, adv: dict | None = None) -> dict:
    """This advertiser's own rules: the rules.md text, its bullet lines, the AI picture switches and any changed defaults."""
    text = ws.rules_file.read_text(errors="ignore") if ws.rules_file.is_file() else ""
    lines = [m.group(1).strip() for m in re.finditer(r"^\s*[-*]\s+(.+)$", text, re.M)]
    if adv is None and ws.facts_file:
        try:
            adv = load(ws)
        except AdvertiserError:
            adv = None
    listed = [str(r) for r in ((adv or {}).get("rules") or [])]
    ai = dict(AI_DEFAULTS)
    overrides: dict = {}
    for ln in lines:
        if ":" not in ln:
            continue
        label, value = ln.split(":", 1)
        low = label.strip().lower()
        for start, key in AI_SWITCHES:
            if low.startswith(start):
                v = _yes(value)
                if v is not None:
                    ai[key] = v
        for rx, key, kind in DEFAULT_OVERRIDES:
            if rx.search(label):
                if kind == "yesno":
                    v = _yes(value)
                    if v is not None:
                        overrides[key] = v
                else:
                    m = re.search(r"-?\d+(?:\.\d+)?", value)
                    if m:
                        overrides[key] = kind(float(m.group(0))) if kind is int else float(m.group(0))
    plain = [ln for ln in lines if not re.match(r"[^:]{3,60}:\s*$", ln)]
    return {"source": "rules.md" if text.strip() else ("advertiser.json" if listed else "none"), "text": text,
            "lines": plain + [r for r in listed if r not in plain], "ai": ai, "overrides": overrides}


def defaults_file() -> Path:
    return Path(__file__).resolve().parent / "ad_defaults.json"


def defaults(ws: Workspace | None = None, adv: dict | None = None) -> dict:
    """The labelled defaults with this advertiser's changes on top. "_used" says which set won, in plain words."""
    raw = json.loads(defaults_file().read_text())
    out = {k: v["value"] for k, v in raw.items() if isinstance(v, dict) and "value" in v}
    changed = []
    if ws is not None:
        r = rules(ws, adv)
        for k, v in r["overrides"].items():
            if k in out and out[k] != v:
                changed.append(k)
            out[k] = v
        out["_rules_source"] = r["source"]
    out["_changed"] = changed
    out["_used"] = ("this advertiser's rules.md changed: " + ", ".join(changed)) if changed else "the skill defaults (ad_defaults.json), no changes in rules.md"
    return out


# ---------- building advertiser.json ----------
def _sections(md: str) -> dict:
    """Heading (lower case) -> the text under it."""
    out: dict = {}
    cur = "_top"
    for line in md.splitlines():
        m = re.match(r"^#{1,4}\s+(.+?)\s*$", line)
        if m:
            cur = m.group(1).strip().lower()
            out.setdefault(cur, [])
        else:
            out.setdefault(cur, []).append(line)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def _find(secs: dict, *starts: str) -> str:
    for k, v in secs.items():
        if any(k.startswith(s) for s in starts):
            return v
    return ""


def _bullets(text: str) -> list[str]:
    got = [m.group(1).strip() for m in re.finditer(r"^\s*[-*]\s+(.+)$", text, re.M)]
    if not got:
        got = [ln.strip() for ln in text.splitlines() if ln.strip()]
    return [g for g in got if g and not g.lower().startswith(("each line:", "real events", "updated:"))]


def _first_line(text: str) -> str:
    for ln in text.splitlines():
        ln = ln.strip().lstrip("-* ").strip()
        if ln and not ln.lower().startswith("updated:"):
            return ln
    return ""


def _front_matter(md: str) -> dict:
    """A small reader for the top block of a DESIGN.md: up to three levels of key: value. No YAML library needed."""
    m = re.match(r"^---\n(.*?)\n---", md, re.S)
    out: dict = {}
    if not m:
        return out
    group = sub = None
    child = 0                      # how far the lines right under the open group are indented
    for line in m.group(1).splitlines():
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue
        indent = len(line) - len(line.lstrip())
        k, v = line.strip().split(":", 1)
        v = v.strip().strip('"').strip("'")
        if indent == 0:
            group = sub = None
            child = 0
            if v:
                out[k] = v
            else:
                group = k
                out[group] = {}
        elif group is None or v.startswith("{"):
            continue
        elif not child or indent <= child:          # second level
            child = indent
            sub = None
            if v:
                out[group][k] = v
            else:                                   # a third level opens, such as typography: page-title:
                sub = k
                out[group][sub] = {}
        elif sub is not None and v:                 # third level
            out[group][sub][k] = v
    return out


def lum(hex_color: str) -> float:
    h = hex_color.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _pick(d: dict, *names: str) -> str:
    for n in names:
        v = d.get(n)
        if isinstance(v, str) and HEX.fullmatch(v.strip()):
            return v.strip()
    return ""


# The names a brand file may give each color job. A color under any other name is not placed: its job is never guessed.
PALETTE_NAMES = {"background": ("canvas", "background", "bg", "ground", "page"), "surface": ("surface", "panel"),
                 "text": ("text", "ink", "foreground"), "primary": ("hero", "primary", "brand", "action"),
                 "headline": ("hero-tint", "headline", "hero", "primary"), "accent": ("accent", "secondary"),
                 "on_primary": ("on-hero", "on-primary")}


def _palette(colors: dict) -> dict:
    pal = {job: _pick(colors, *names) for job, names in PALETTE_NAMES.items()}
    return {k: v for k, v in pal.items() if v}


def _family(stack: str) -> str:
    """The first font named in a CSS font list: "'DM Sans',Arial,sans-serif" gives DM Sans."""
    first = str(stack).split(",")[0].strip().strip("'\"").strip()
    return "" if first.lower() in ("", "inherit", "sans-serif", "serif", "monospace", "system-ui") else first


def _typography_fonts(typo: dict) -> dict:
    """Fonts from a typography block, each under the brand file's own label (page-title, body, button and so on)."""
    out = {}
    for label, spec in typo.items():
        fam = _family(spec.get("fontFamily") or spec.get("font-family") or "") if isinstance(spec, dict) else ""
        if fam:
            out[label] = fam
    return out


def tokens_from_file(path: Path) -> tuple[dict, dict]:
    """(colors, fonts) from a tokens.json. Reads color.<name> and font.<name>, each a plain value or an object with
    light, value or $value (and name for a font). Anything else is left alone."""
    try:
        d = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}, {}
    if not isinstance(d, dict):
        return {}, {}

    def first(v, *fields: str) -> str:
        if isinstance(v, str):
            return v
        if isinstance(v, dict):
            return next((v[f] for f in fields if isinstance(v.get(f), str)), "")
        return ""

    def groups(*names: str):
        for n in names:
            if isinstance(d.get(n), dict):
                yield from d[n].items()

    colors, fonts = {}, {}
    for k, v in groups("color", "colors"):
        hexv = first(v, "light", "value", "$value", "hex").strip()
        if HEX.fullmatch(hexv):
            colors.setdefault(k, hexv)
    for k, v in groups("font", "fonts", "fontFamily"):
        fam = _family(first(v, "value", "$value", "fontFamily")) or (str(v.get("name") or "") if isinstance(v, dict) else "")
        if fam:
            fonts.setdefault(k, fam)
    return colors, fonts


def design_from_folder(brand: Path) -> dict:
    """Full design rules from a brand folder: palette, fonts by job, headline color rules and the light or dark mode.

    Reads DESIGN.md (its top block), then tokens.json for what DESIGN.md did not give, or brand.json when there is
    no DESIGN.md. A color whose name does not say its job is not placed, and a missing color or font stays blank.
    """
    design: dict = {}
    dm = next((brand / n for n in BRAND_SHEETS["design"] if (brand / n).is_file()), None)
    bj = brand / "brand.json"
    tj = brand / "tokens.json"
    tok_colors, tok_fonts = tokens_from_file(tj) if tj.is_file() else ({}, {})
    if dm or tok_colors or tok_fonts:
        text = dm.read_text(errors="ignore") if dm else ""
        fm = _front_matter(text)
        colors = fm.get("colors") if isinstance(fm.get("colors"), dict) else {}
        colors = {**tok_colors, **{k: v for k, v in colors.items() if isinstance(v, str)}}     # DESIGN.md wins
        fonts = fm.get("fonts") if isinstance(fm.get("fonts"), dict) else {}
        fonts = {k: v for k, v in fonts.items() if isinstance(v, str)}
        if not fonts:
            fonts = _typography_fonts(fm.get("typography") if isinstance(fm.get("typography"), dict) else {}) or tok_fonts
        pal = _palette(colors)
        if pal:
            design["palette"] = pal
        if fonts:
            design["fonts"] = {k: v for k, v in fonts.items() if v}
        if pal.get("background"):
            design["mode"] = "dark" if lum(pal["background"]) < 0.2 else "light"
        head: dict = {}
        if pal.get("headline"):
            head["colors"] = sorted({c for c in (pal.get("headline"), pal.get("primary")) if c})
        never = [c for c in (_pick(colors, "accent"), _pick(colors, "accent-text")) if c]
        secs = _sections(text)
        never_text = _bullets(_find(secs, "never"))
        if never and re.search(r"gold|accent[^.\n]*headline|never highlights a headline", text, re.I):
            head["never_colors"] = never
        if head:
            design["headline"] = head
        light = fm.get("colors-light") if isinstance(fm.get("colors-light"), dict) else {}
        if design.get("mode") == "dark" and re.search(r"always dark|dark is the default|cream", text, re.I):
            banned = sorted({v for v in (_pick(light, "canvas"), _pick(light, "surface"), _pick(light, "surface-raised")) if v})
            if banned:
                design["banned_backgrounds"] = banned
        if never_text:
            design["never"] = never_text[:20]
        design["source"] = " + ".join(n for n in (dm.name if dm else "", tj.name if (tok_colors or tok_fonts) else "") if n)
    elif bj.is_file():
        try:
            d = json.loads(bj.read_text())
        except ValueError:
            d = {}
        colors = d.get("colors") if isinstance(d.get("colors"), dict) else {}
        pal = {"background": _pick(colors, "bg", "background"), "text": _pick(colors, "ink", "text"),
               "primary": _pick(colors, "primary"), "accent": _pick(colors, "accent")}
        pal = {k: v for k, v in pal.items() if v}
        if pal:
            design["palette"] = pal
        if d.get("font"):
            design["fonts"] = {"headline": d["font"], "body": d["font"]}
        design["source"] = bj.name
    return design


def portable(path: str | Path) -> str:
    """A path safe to save in a file other people get: under the home folder it starts with ~/ and never names the user."""
    p = Path(os.path.expanduser(str(path)))
    for home in dict.fromkeys((Path.home(), Path.home().resolve())):
        for cand in dict.fromkeys((p, p.resolve())):
            try:
                rel = cand.relative_to(home)
            except ValueError:
                continue
            return "~" if str(rel) == "." else "~/" + rel.as_posix()
    return str(p)


def _money(text: str):
    m = re.search(r"\$\s?(\d[\d,]*(?:\.\d+)?)", text or "")
    return float(m.group(1).replace(",", "")) if m else None


def build(folder: str | Path, brand: str | Path | None = None, kind: str = "", name: str = "", force: bool = False,
          fresh: bool = False) -> tuple[Path, dict, list[str]]:
    """Make advertiser.json from reference/ fact sheets or a brand folder. Returns (path, facts, still blank).

    It copies what a script can read for sure (colors, fonts, prices in a Price section, proof lines, competitors) and
    lists the rest as still blank. It never guesses a fact. A person or the skill fills the blanks from the same files.

    force: run again over a file that exists. Every field already filled in is kept (offer, competitors, people,
    open_items and the rest); only blanks are filled and new proof lines and competitors are added.
    fresh (with force): start from the fact sheets alone. Everything filled in by hand is dropped.
    """
    ws = locate(folder)
    target = ws.ads / "advertiser.json"
    if fresh and not force:
        raise AdvertiserError("--fresh drops everything filled in by hand, so it also needs --force.")
    if target.exists() and not force:
        raise AdvertiserError(f"{target} already exists. Add --force to run again: fields already filled in are kept and "
                              "only blanks are filled. Add --force --fresh to start over from the fact sheets alone.")
    old = {}
    if ws.facts_file and not fresh:
        try:
            old = json.loads(ws.facts_file.read_text())
        except ValueError:
            old = {}
    adv = _merge(json.loads(json.dumps(BLANK)), old if isinstance(old, dict) else {})
    adv["schema"] = SCHEMA
    adv["type"] = kind or old.get("type") or ("client" if ws.facts_kind == "client.json" else "own")
    if adv["type"] not in TYPES:
        raise AdvertiserError(f"type must be one of {', '.join(TYPES)}")
    brand_dir = Path(os.path.expanduser(str(brand))).resolve() if brand else ws.brand_folder
    if brand and not brand_dir.is_dir():
        raise AdvertiserError(f"brand folder {brand} is not a folder")
    texts: dict = {}
    if ws.reference:
        for n in REFERENCE_SHEETS:
            p = ws.reference / n
            if p.is_file():
                texts[n[:-3]] = p.read_text(errors="ignore")
    if brand_dir:
        for key, names in BRAND_SHEETS.items():
            for n in names:
                if (brand_dir / n).is_file():
                    texts.setdefault(key, (brand_dir / n).read_text(errors="ignore"))
                    adv["sources"][f"{key}_file"] = n
                    break
        adv["sources"]["brand_folder"] = portable(brand_dir)
    if not texts and not brand_dir:
        raise AdvertiserError("Nothing to build from: no reference/ fact sheets and no brand folder. Fill reference/offer.md first, or pass --brand.")
    if name:
        adv["name"] = name
    if not adv["name"]:
        for key in ("client", "offer", "design"):
            m = re.search(r"^name:\s*\"?([^\"\n]+)\"?\s*$", texts.get(key, ""), re.M)
            if m:
                adv["name"] = m.group(1).strip()
                break
    adv["key"] = adv.get("key") or old.get("client_key") or _slug(adv["name"])
    offer = _sections(texts.get("offer", ""))
    o = adv["offer"]
    o["what"] = o["what"] or _first_line(_find(offer, "what they sell", "what we sell", "what i sell"))
    o["result"] = o["result"] or _first_line(_find(offer, "the result"))
    price = _find(offer, "price")
    if price and not o["price"]:
        o["price"] = _first_line(price)
        if re.search(r"/\s?mo\b|a month|per month|monthly", price, re.I):
            o["billing"] = o["billing"] or "monthly"
            if adv["economics"]["price_per_month"] is None:
                adv["economics"]["price_per_month"] = _money(price)
    if not o["guarantee"]:
        o["guarantee"] = _first_line(_find(offer, "guarantee"))
    reasons = [b for b in _bullets(_find(offer, "true reasons to act")) if b.lower().strip(". ") != "none"]
    if reasons and not o["reason_to_act"]:
        o["reason_to_act"] = reasons[0]
    proof = _bullets(_find(offer, "proof we may use", "proof"))
    for p in proof:
        if p not in o["proof"]:
            o["proof"].append(p)
    if not adv["audience"]:
        adv["audience"] = _first_line(_find(offer, "who it is for")) or _first_line(_find(_sections(texts.get("customer", "")), "who they are", "who i serve", "who we serve"))
    cfg = _sections(texts.get("config", ""))
    for ln in _bullets(_find(cfg, "ads")):
        if ":" not in ln:
            continue
        label, value = (x.strip() for x in ln.split(":", 1))
        low = label.lower()
        if not value:
            continue
        if low.startswith("a result is") and not adv["goal"]["result"]:
            adv["goal"]["result"] = value
        elif low.startswith("the most we can pay") and adv["economics"]["max_cost_per_result"] is None:
            adv["economics"]["max_cost_per_result"] = _money(value)
        elif low.startswith("monthly budget") and adv["budget"]["monthly"] is None:
            adv["budget"]["monthly"] = _money(value)
        elif low.startswith("who approves") and not adv["budget"]["approver"]:
            adv["budget"]["approver"] = value
    for c in _bullets(_find(cfg, "competitors")):
        if c and c not in adv["competitors"]:
            adv["competitors"].append(c)
    design_dir = brand_dir if brand_dir and any((brand_dir / n).is_file() for n in BRAND_SHEETS["design"] + ("brand.json", "tokens.json")) else (
        (ws.reference / "brand") if ws.reference and (ws.reference / "brand").is_dir() else None)
    if design_dir:
        design = design_from_folder(design_dir)
        if design:
            adv["brand"]["design"] = _merge(design, adv["brand"].get("design") or {})
            pal = design.get("palette") or {}
            if not adv["brand"]["colors"]:
                adv["brand"]["colors"] = [c for c in (pal.get("primary"), pal.get("accent")) if c]
            if not adv["brand"]["fonts"]:
                adv["brand"]["fonts"] = list(dict.fromkeys((design.get("fonts") or {}).values()))
    if adv["type"] == "own" and not adv["people"]:
        adv["people"] = []
    blank = []
    checks = (("name", adv["name"]), ("business_type", adv["business_type"]), ("audience", adv["audience"]), ("goal.result", adv["goal"]["result"]),
              ("offer.what", o["what"]), ("offer.price", o["price"]), ("offer.proof", o["proof"]),
              ("economics.max_cost_per_result", adv["economics"]["max_cost_per_result"]), ("competitors", adv["competitors"]),
              ("people", adv["people"]), ("brand.colors", adv["brand"]["colors"]))
    for label, v in checks:
        if v in ("", None, [], {}):
            blank.append(label)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(adv, indent=2) + "\n")
    return target, adv, blank


def init(folder: str | Path, kind: str = "own", name: str = "", staged: bool = True) -> list[str]:
    """Make the ads folder for a new advertiser: the four stage folders, rules.md, winners.md and a blank advertiser.json."""
    if kind not in TYPES:
        raise AdvertiserError(f"type must be one of {', '.join(TYPES)}")
    ws = locate(folder)
    ads = ws.ads
    ads.mkdir(parents=True, exist_ok=True)
    made = []
    if staged and ws.layout != "staged" and not (ads / "client.json").exists():
        for s in STAGES:
            (ads / s).mkdir(exist_ok=True)
            made.append(s + "/")
        (ads / "2-creative" / "_photos").mkdir(exist_ok=True)
    if not (ads / "rules.md").exists():
        (ads / "rules.md").write_text(RULES_TEMPLATE)
        made.append("rules.md")
    if not (ads / "winners.md").exists():
        (ads / "winners.md").write_text("# Ads that worked\n\nOne line per winner: the ad, the result, the date, why it worked.\n")
        made.append("winners.md")
    if not (ads / "advertiser.json").exists():
        adv = json.loads(json.dumps(BLANK))
        adv["type"] = kind
        adv["name"] = name
        adv["key"] = _slug(name)
        if (ads / "client.json").exists():
            try:
                adv = _merge(adv, json.loads((ads / "client.json").read_text()))
                adv["type"] = kind
            except ValueError:
                pass
        (ads / "advertiser.json").write_text(json.dumps(adv, indent=2) + "\n")
        made.append("advertiser.json")
    return made


# ---------- commands ----------
def _show(folder: str) -> int:
    ws = locate(folder)
    print(f"ads folder:  {ws.ads}")
    print(f"layout:      {ws.layout}")
    print(f"facts file:  {ws.facts_kind or 'none yet'}")
    print(f"reference:   {ws.reference or 'none'}")
    print(f"brand folder:{' ' + str(ws.brand_folder) if ws.brand_folder else ' none'}")
    if not ws.facts_file:
        if ws.reference or ws.brand_folder:
            print("Next: python3 advertiser.py build --folder . --type own   (or --type client; it reads the reference or brand folder above)")
        else:
            print("Next: python3 advertiser.py init --folder . --type own --name \"Your Business\"")
        return 1
    adv = load(ws)
    r = rules(ws, adv)
    d = defaults(ws, adv)
    print(f"advertiser:  {adv['name'] or '(no name)'} (type: {adv['type']})")
    print(f"rules:       {r['source']} ({len(r['lines'])} line(s))")
    print(f"defaults:    {d['_used']}")
    ai = r["ai"]
    print("AI pictures: people from reference photos %s, children %s, written OK needed %s, product from a real photo only %s" % tuple(
        "yes" if ai[k] else "no" for k in ("ai_people", "ai_children", "consent_required", "product_real_photo_only")))
    people = ", ".join(p["name"] for p in adv["people"] if p["may_appear"]) or "nobody listed"
    print(f"may appear:  {people}")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Find, make and build an advertiser's facts file.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for cmd, text in (("show", "say what was found"), ("init", "make the ads folder and a blank advertiser.json"),
                      ("build", "build advertiser.json from reference/ or a brand folder")):
        p = sub.add_parser(cmd, help=text)
        p.add_argument("--folder", default=".")
        if cmd != "show":
            p.add_argument("--type", choices=TYPES, default="" if cmd == "build" else "own")
            p.add_argument("--name", default="")
        if cmd == "build":
            p.add_argument("--brand", default="")
            p.add_argument("--force", action="store_true", help="run again over an existing file; filled-in fields are kept")
            p.add_argument("--fresh", action="store_true", help="with --force: start over from the fact sheets, dropping hand-filled fields")
        if cmd == "init":
            p.add_argument("--flat", action="store_true", help="do not make the four stage folders")
    a = ap.parse_args(argv)
    try:
        if a.cmd == "show":
            return _show(a.folder)
        if a.cmd == "init":
            made = init(a.folder, a.type, a.name, staged=not a.flat)
            print("made: " + (", ".join(made) if made else "nothing (all there already)"))
            return 0
        path, adv, blank = build(a.folder, a.brand or None, a.type, a.name, a.force, a.fresh)
        print(f"wrote {path}")
        print(f"type: {adv['type']}   name: {adv['name'] or '(blank)'}")
        if blank:
            print("still blank (read the fact sheets and fill these in, never guess): " + ", ".join(blank))
        return 0
    except AdvertiserError as e:
        print(f"STOP: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
