"""Open an advertiser's ads folder for the landing page scripts. Standard library only.

The advertiser is whoever the ads are for: your own business, a student project or a client. The facts come from
advertiser.json first, then an old client.json (through the shared loader in advertiser.py). Work files are found in
either layout: an old flat folder (everything side by side) or a staged one (1-research, 2-creative, 3-launches).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

NO_FACTS = ("No advertiser.json (or old client.json) in {where}. Make one with the jah-meta-client-intake skill "
            "(it sets up your own business too), or: python3 scripts/advertiser.py init --folder . --type own --name \"Your Business\"")


def open_folder(folder, required: bool = True):
    """Returns (ws, facts). facts is the old client.json shape plus the new keys. Blanks when not required and missing."""
    ws = advertiser.locate(folder)
    if not ws.facts_file:
        if required:
            raise advertiser.AdvertiserError(NO_FACTS.format(where=ws.ads))
        return ws, advertiser.load(ws, required=False)
    try:
        return ws, advertiser.load(ws)
    except advertiser.AdvertiserError:
        # An old client.json may use "type" for the kind of business ("dental practice"). Keep it working:
        # read that word as business_type and load again.
        raw = json.loads(ws.facts_file.read_text())
        if isinstance(raw, dict) and raw.get("type") not in advertiser.TYPES and isinstance(raw.get("type"), str):
            raw = dict(raw, business_type=raw.get("business_type") or raw["type"])
            raw.pop("type")
            adv = advertiser.normalize(raw, ws.facts_kind)
            adv["_source"] = ws.facts_kind
            return ws, adv
        raise


def business_words(facts: dict) -> str:
    """The words that say what kind of business this is, lower case."""
    parts = [facts.get(k, "") for k in ("industry", "business_type", "category")]
    return " ".join(dict.fromkeys(str(p) for p in parts if p)).lower()


def env_file(ws) -> Path:
    """The .env with META_PIXEL_ID: the ads folder first, then the work folder above it."""
    for d in (ws.ads, ws.root, ws.start):
        f = Path(d) / ".env"
        if f.exists():
            return f
    return ws.ads / ".env"
