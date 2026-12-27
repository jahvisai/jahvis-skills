#!/usr/bin/env python3
"""Where the weekly report's files live, in an old flat folder or a staged one. Standard library only.

A flat folder keeps everything next to client.json (reports/, kpis.json, delivery.json). A staged folder keeps the
reports in 4-reports/ and kpis.json in 1-research/. The shared advertiser.py knows both; this file only asks it.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

FACTS = "advertiser.json (or an old client.json)"


def ads(folder) -> Path:
    """The ads folder for whatever folder was passed (the work folder, the ads folder, or a folder inside it)."""
    return advertiser.locate(folder).ads


def place(folder, rel: str) -> Path:
    """The home of one file, given its flat path, for example "kpis.json" or "change-log.md"."""
    return advertiser.locate(folder).file(rel)


def reports(folder) -> Path:
    """reports/ in a flat folder, 4-reports/ in a staged one."""
    return advertiser.locate(folder).dir("reports")


def facts(folder) -> dict:
    """The advertiser's facts, or {} when there is no facts file or it cannot be read."""
    try:
        adv = advertiser.load(advertiser.locate(folder), required=False)
    except advertiser.AdvertiserError:
        return {}
    return adv if adv.get("_source") else {}


def is_own(folder) -> bool:
    adv = facts(folder)
    return bool(adv) and advertiser.is_own(adv)


def env_folder(folder) -> Path:
    """The first of: the folder given, the ads folder, the work folder above it, that holds a .env file."""
    ws = advertiser.locate(folder)
    for d in (ws.start, ws.ads, ws.root):
        if (d / ".env").is_file():
            return d
    return Path(folder)
