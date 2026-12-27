"""Where a work file lives, through the shared loader (advertiser.py), so old flat folders and new staged folders both work.

A script names a file by its old flat path ("brief.json", "creative/<idea>/concept.json", "brand/references/x.jpg").
  - In a flat folder (everything next to client.json) the path is unchanged.
  - In a staged folder it is mapped: brand/references/ -> 2-creative/_photos/, creative/ -> 2-creative/<batch>/drafts/,
    launch-sheet.json -> 3-launches/launch-sheet.json, brief.json -> 2-creative/<batch>/brief.json.
Paths saved inside concept.json and likeness.json are relative to the ads folder, so they open the same way later.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

FACTS_NAME = "advertiser.json (or an old client.json)"
RESEARCH_PARTS = ("1-research", "research")


def ws(folder) -> "advertiser.Workspace":
    if isinstance(folder, advertiser.Workspace):
        return folder
    return advertiser.locate(folder)


def ads_dir(folder) -> Path:
    """The ads folder: where advertiser.json (or client.json) sits."""
    return ws(folder).ads


def at(folder, rel: str, create_parent: bool = False) -> Path:
    """The real file for a flat-style path, or for a path saved relative to the ads folder."""
    w = ws(folder)
    rel = str(rel)
    direct = w.ads / rel
    if direct.exists() or w.layout == "flat":
        out = direct
    else:
        out = w.file(rel)
    if create_parent:
        out.parent.mkdir(parents=True, exist_ok=True)
    return out


def rel(folder, path: Path) -> str:
    """A path written relative to the ads folder (what concept.json and the launch sheet store)."""
    return Path(os.path.relpath(Path(path).resolve(), ads_dir(folder).resolve())).as_posix()


def is_research(folder, path) -> bool:
    """True when a file sits in the research folder (competitor ads live there). Those never go to an image model."""
    p = Path(path).resolve()
    base = ads_dir(folder).resolve()
    try:
        parts = p.relative_to(base).parts
    except ValueError:
        return any(x in RESEARCH_PARTS for x in p.parts[-4:-1])
    return bool(parts) and parts[0] in RESEARCH_PARTS


def load(folder, required: bool = True) -> dict:
    """The advertiser's facts: advertiser.json first, then an old client.json."""
    return advertiser.load(ws(folder), required=required)
