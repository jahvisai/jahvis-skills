#!/usr/bin/env python3
"""jah-video-ads: the per-advertiser choices, in one place.

Every advertiser decides for themselves who may appear and whether children may be shown. Those choices live in the
advertiser's own files (advertiser.json people, rules.md), never in this skill. This file reads them for the other scripts:

  * people: a real person may appear when listed in advertiser.json "people" with may_appear (no permission file needed,
    unless the advertiser's rules.md asks for one). An invented person is never shown as the real founder, a customer or a reviewer.
  * children: off by default. The advertiser's rules.md switches it on with "- Children: yes" under "## AI pictures".
  * reference photos: the staged photos folder (2-creative/_photos/), or brand/references/ and the old brand/photos/ in a flat folder.
  * competitor ads are studied in words only: a file from the research folder is never sent to a model as a reference.
  * the picked winner an idea learns from (picked.md, written by the research skill).
Standard library only.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

PHOTO_EXT = {".jpg", ".jpeg", ".png", ".webp"}
CHILD_WORDS = re.compile(r"\b(child|children|kid|kids|baby|babies|toddler|toddlers|minor|minors|teen|teens|teenager|teenagers|boy|boys|girl|girls)\b", re.I)
CHILDREN_LINE = '"- Children: yes" under "## AI pictures" in rules.md'
CONSENT_LINE = '"- Written OK on file before any real person is shown: yes"'
LIST_YOURSELF = ('To be in your own ads, list yourself once in advertiser.json: "people": [{"name": "Your Name", "is_owner": true, '
                 '"may_appear": true, "references": ["2-creative/_photos/you-1.jpg"]}]')
INVENTED_LIKENESS = ("synthetic", "made-up", "made_up", "invented", "ai", "stock")
POSED_AS_REAL = ("founder", "owner", "staff", "team", "employee", "doctor", "customer", "client", "patient", "reviewer", "member", "student")
PERSON_TRIES = 2     # tries for a picture of a real person: after two misses, better reference photos, not more rolls


class PickError(Exception):
    """The idea does not learn from a picked video winner."""


def context(folder: Path | str) -> tuple[advertiser.Workspace, dict]:
    """The advertiser's folder and facts. Never raises: a folder with no facts file gives blanks (old behaviour)."""
    ws = advertiser.locate(folder)
    try:
        adv = advertiser.load(ws, required=False)
    except advertiser.AdvertiserError:
        adv = advertiser.normalize({}, "advertiser.json")
    return ws, adv


def ai_switches(folder: Path | str) -> dict:
    ws, adv = context(folder)
    return advertiser.rules(ws, adv)["ai"]


# ---------- children ----------

def child_problem(text: str, folder: Path | str) -> str:
    """'' when the words are fine. Children are this advertiser's choice: off unless rules.md switches them on."""
    if not text or not CHILD_WORDS.search(str(text)):
        return ""
    if ai_switches(folder).get("ai_children"):
        return ""
    return ("it shows a child or minor, and this advertiser's rules allow no children (the default). "
            f"If you sell for kids and want them shown, add the line {CHILDREN_LINE}. Otherwise remove the words")


# ---------- reference photos ----------

def photo_dirs(ws: advertiser.Workspace) -> list[Path]:
    """Where reference photos live. Staged: 2-creative/_photos/. Flat: brand/references/ and the old brand/photos/."""
    if ws.layout == "staged":
        return [ws.dir("brand/references")]
    return [ws.ads / "brand" / "references", ws.ads / "brand" / "photos"]


def photos(ws: advertiser.Workspace) -> list[Path]:
    out: list[Path] = []
    for d in photo_dirs(ws):
        if d.is_dir():
            out += sorted(p for p in d.iterdir() if p.suffix.lower() in PHOTO_EXT)
    return out


def photos_label(ws: advertiser.Workspace) -> str:
    return " or ".join(str(d.relative_to(ws.ads)) + "/" for d in photo_dirs(ws))


def competitor_ref_problem(folder: Path | str, refs: list[str], base: Path | None = None) -> str:
    """'' when no reference is a competitor's file. Anything under the research folder is someone else's ad: describe it in words."""
    ws, _ = context(folder)
    research = [ws.dir("research").resolve(), (ws.ads / "research").resolve(), (ws.ads / "1-research").resolve()]
    base = Path(base) if base else Path(folder)
    for rf in refs or []:
        p = (base / rf).resolve()
        if any(p == d or d in p.parents for d in research):
            return (f"{rf} is in the research folder, so it is a competitor's ad. A competitor's picture or video is never sent to a model. "
                    "Describe its structure in words (shape, where the hook sits, where the person or product sits, pacing, background) "
                    "and use your own photos as the reference")
    return ""


# ---------- people ----------

def owner_of(adv: dict) -> dict | None:
    return next((p for p in adv.get("people") or [] if p.get("is_owner") and p.get("may_appear")), None)


def person_problem(folder: Path | str, name: str, permission: str = "", base: Path | None = None, what: str = "a real person",
                   flag: str = "written permission file", ai: bool = True) -> str:
    """'' when this real person may appear. Listed in people with may_appear: yes, no file needed, unless rules.md asks for a
    written OK. Not listed: today's written permission file still works (old folders). Nobody else is shown as a real person."""
    ws, adv = context(folder)
    sw = advertiser.rules(ws, adv)["ai"]
    base = Path(base) if base else Path(folder)
    has_file = bool(permission) and (base / permission).exists()
    listed = advertiser.may_appear(adv, name) if name else None
    if ai and sw.get("ai_people") is False:      # the advertiser-wide rule comes first: no listing and no file overrides it
        return (f"{(listed or {}).get('name') or name or 'This person'} may appear only in real footage: this advertiser's rules.md turns off "
                "AI pictures of people (\"People made from their reference photos: no\"). Use their own clips")
    if listed:
        if ai and listed.get("ai_ok") is False:
            return (f"{listed['name']} may appear only in real footage: advertiser.json says ai_ok false, or rules.md turns off AI pictures "
                    "of people. Use their own clips")
        if sw.get("consent_required") and not has_file:
            return (f"{listed['name']} is listed in people, but this advertiser's rules.md asks for a written OK first ({CONSENT_LINE}). "
                    f"Add the {flag} and point to it")
        return ""
    if has_file:
        return ""
    who = f"'{name}'" if name else what
    msg = (f"{who} is not listed in advertiser.json (or an old client.json) under people with may_appear: true, and there is no {flag}. "
           "List the person, or add the file. Strangers and public figures are never shown as real people")
    if advertiser.is_own(adv) and not adv.get("people"):
        msg += ". " + LIST_YOURSELF
    return msg


def presenter_person(pres: dict, adv: dict) -> str:
    name = str(pres.get("person") or "").strip()
    if not name and pres.get("likeness") == "owner":
        o = owner_of(adv)
        name = o["name"] if o else ""
    return name


def presenter_problems(pres: dict, root: Path, folder: Path | str, fmt: str = "") -> list[str]:
    """Who the presenter is allowed to be. Real people come from the people list; an invented person is never posed as a real one."""
    errs = []
    likeness = str(pres.get("likeness") or "").lower()
    posed = str(pres.get("presented_as") or "").strip().lower()
    if likeness in INVENTED_LIKENESS or not likeness:
        if posed in POSED_AS_REAL:
            errs.append(f"an invented person cannot be presented as the real {posed}. Use a real person listed in people, "
                        "or keep the AI person as a labeled AI presenter who speaks for the business")
        if fmt == "founder-talk":
            errs.append("format founder-talk shows the real founder or team. An invented person cannot stand in for them. "
                        "List the founder in people and use their own clips, or an AI photoshoot made from their reference photos")
    if likeness in ("owner", "staff", "real"):
        _, adv = context(folder)
        p = person_problem(folder, presenter_person(pres, adv), str(pres.get("permission") or ""), root, "a real person as presenter",
                           "written permission file (presenter.permission)")
        if p:
            errs.append(p)
    return errs


# ---------- the picked winner ----------

def learned_pick(ws: advertiser.Workspace, idea: dict) -> dict:
    """The picked VIDEO winner this idea learns from. Raises PickError with a plain message when there is none."""
    try:
        where = ws.picked_file.relative_to(ws.ads)
    except ValueError:
        where = ws.picked_file
    first = ("Pick winners first with the research skill (jah-ads-research), which saves them in "
             f"{where}, then set the idea's learns_from in brief.json to " + '{"pick": "<pick id>"}')
    lf = idea.get("learns_from")
    if isinstance(lf, str):
        lf = {"pick": lf}
    if not isinstance(lf, dict) or not any(str(lf.get(k) or "").strip() for k in ("pick", "ad_id", "ad_archive_id")):
        raise PickError(f"idea '{idea.get('id')}' does not say which picked video ad it learns from (learns_from is empty). " + first)
    p = advertiser.find_pick(ws, lf)
    if not p:
        want = lf.get("pick") or lf.get("ad_id") or lf.get("ad_archive_id")
        have = ", ".join(x["id"] for x in advertiser.picks(ws)) or "none yet"
        raise PickError(f"idea '{idea.get('id')}' learns from '{want}', but no pick in picked.md matches (picks: {have}). " + first)
    if "video" not in str(p.get("format") or "").lower():
        raise PickError(f"the pick '{p['id']}' is a {p.get('format') or 'unmarked'} ad, not a video. A video idea learns from a picked "
                        "video ad (format: video in picked.md). " + first)
    return p
