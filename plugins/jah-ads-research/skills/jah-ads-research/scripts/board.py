#!/usr/bin/env python3
"""The picture board and the pick hand-off. Standard library only.

  board   take the IMAGE ads (or the VIDEO ads with --video) from ads-raw.json, keep the top 3 per competitor
          by days running (ties: more copies), save each picture under board/ and write board.html and board.md.
          Near-identical copies of one ad are grouped as one card (many copies is a sign the advertiser backs it).
          Ads running under MIN_DAYS days go in a separate "too new" list, never in the winners.
  pick    write one picked ad to picked.md: the ad the user wants theirs to be like, and why

adlib.py runs both commands. The download function is passed in, so tests never touch the network.
"""
from __future__ import annotations

import base64
import html
import json
import re
import shutil
import sys
import urllib.parse
import urllib.request
from datetime import date
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

TOP_PER_COMPETITOR = 3
MIN_DAYS = 14                 # under this many days an ad is "too new": not enough time to say it was kept running
MAX_CARDS = 30                # the most winner cards on one board (the read cap)
MAX_TOO_NEW = 12              # the most "too new" cards listed
NEAR_SAME = 0.85              # share of words two post texts share to count as copies of one ad
TEXT_CHARS = 300
DO_NOT_COPY = ("their logo, brand name, faces and people, exact words and headline, numbers, prices, claims, "
               "reviews and product shots. Take the structure only")
MAX_PICTURE_BYTES = 15 * 1024 * 1024
EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".gif")

Fetch = Callable[[str], bytes]


class BoardError(Exception):
    """A plain-words problem with the board or a pick."""


def default_fetch(url: str) -> bytes:
    """Download one picture. Raises on any problem; the board lists the link instead."""
    if not url.lower().startswith(("https://", "http://")):
        raise BoardError("not a web address")
    req = urllib.request.Request(url, headers={"User-Agent": "jah-ads-research/1.2"})
    with urllib.request.urlopen(req, timeout=60) as r:
        data = r.read(MAX_PICTURE_BYTES + 1)
    if len(data) > MAX_PICTURE_BYTES:
        raise BoardError("picture is over 15 MB")
    return data


# ---------- which ads go on the board ----------

def _first_card(ad: dict) -> dict | None:
    cards = [m for m in (ad.get("media") or []) if m.get("card")]
    return min(cards, key=lambda m: m["card"]) if cards else None


def kind_of(ad: dict) -> str:
    """'image', 'video' or '' (not on a board). A carousel counts by its first card."""
    fmt = str(ad.get("format") or "").lower()
    if fmt in ("static", "image"):
        return "image"
    if fmt == "video":
        return "video"
    if fmt == "carousel":
        first = _first_card(ad)
        if first is None:
            return "image"          # a carousel copied by hand has no media list: its first card is a picture to open
        return "video" if first.get("type") == "video" else "image"
    return ""


def picture_url(ad: dict, kind: str) -> str:
    """The web address of the picture to save: the first image, or a video's thumbnail. '' when there is none."""
    media = ad.get("media") or []
    if str(ad.get("format")).lower() == "carousel":
        first = _first_card(ad)
        if first:
            return str(first.get("thumb") or "") if first.get("type") == "video" else str(first.get("url") or "")
    for m in media:
        if kind == "image" and m.get("type") == "image" and m.get("url"):
            return str(m["url"])
        if kind == "video" and m.get("type") == "video" and m.get("thumb"):
            return str(m["thumb"])
    return ""


def _days(ad: dict, today: date) -> int | None:
    sd = ad.get("start_date")
    if not sd:
        return None
    try:
        return max((today - date.fromisoformat(str(sd))).days, 0)
    except ValueError:
        return None


def _norm(s) -> str:
    return re.sub(r"\W+", " ", str(s or "").lower()).strip()


def _near(a: str, b: str) -> bool:
    if a == b:
        return True
    sa, sb = set(a.split()), set(b.split())
    return bool(sa and sb) and len(sa & sb) / len(sa | sb) >= NEAR_SAME


def _group(rows: list[dict]) -> list[dict]:
    """Join near-identical ads of one advertiser into one card: the longest-running one, with the copies of the group."""
    rows = sorted(rows, key=lambda r: (-r["days_running"], -r["copies"], r["ad_id"]))
    groups: list[dict] = []
    for r in rows:
        key = _norm(r["text"] + " " + r["headline"])
        g = next((g for g in groups if g["advertiser"] == r["advertiser"] and key and _near(g["_key"], key)), None)
        if g is None:
            groups.append({**r, "_key": key, "same_ads": [r["ad_id"]], "_copies": [r["copies"]]})
        else:
            g["same_ads"].append(r["ad_id"])
            g["_copies"].append(r["copies"])
    out = []
    for g in groups:
        n = len(g["same_ads"])
        copies = max(max(g["_copies"]), n)
        out.append({k: v for k, v in g.items() if not k.startswith("_")} | {"copies": copies, "grouped": n})
    return out


def _top_each(rows: list[dict], top: int, cap: int) -> list[dict]:
    rows = sorted(rows, key=lambda r: (-r["days_running"], -r["copies"], r["advertiser"], r["ad_id"]))
    out, count = [], {}
    for r in rows:
        n = count.get(r["advertiser"], 0)
        if n < top and len(out) < cap:
            out.append(r)
            count[r["advertiser"]] = n + 1
    return out


def candidates(ads: list[dict], today: date, kind: str = "image", top: int = TOP_PER_COMPETITOR,
               max_cards: int = MAX_CARDS) -> tuple[list[dict], list[dict], int]:
    """(winners, too_new, ads read). One kind only. Winners: top N per competitor by days running, then copies,
    after near-identical copies are grouped. Ads under MIN_DAYS days are listed apart as too new."""
    rows = []
    for x in ads:
        if kind_of(x) != kind:
            continue
        days = _days(x, today)
        if days is None:
            continue
        rows.append({"ad_id": str(x.get("ad_archive_id") or ""), "advertiser": x.get("competitor") or x.get("page_name") or "",
                     "tier": x.get("tier") or "", "format": x.get("format") or kind, "kind": kind, "days_running": days,
                     "copies": max(int(x.get("copies") or 1), 1), "text": str(x.get("primary_text") or "")[:TEXT_CHARS],
                     "headline": x.get("headline") or "", "link": x.get("ad_library_url") or "",
                     "picture_url": picture_url(x, kind), "picture": "", "picture_problem": ""})
    grouped = _group(rows)
    old = [r for r in grouped if r["days_running"] >= MIN_DAYS]
    new = [r for r in grouped if r["days_running"] < MIN_DAYS]
    return _top_each(old, top, max_cards), _top_each(new, top, MAX_TOO_NEW), len(rows)


# ---------- saving pictures and writing the board ----------

def _ext(url: str) -> str:
    path = urllib.parse.urlparse(url).path.lower()
    for e in EXTENSIONS:
        if path.endswith(e):
            return ".jpg" if e == ".jpeg" else e
    return ".jpg"


def _safe(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "-", s).strip("-")[:40] or "ad"


def save_pictures(rows: list[dict], folder: Path, fetch: Fetch, prefix: str = "") -> list[dict]:
    """Save each picture under folder. A picture that cannot be saved is kept as a link and the run goes on."""
    folder.mkdir(parents=True, exist_ok=True)
    out = []
    for n, r in enumerate(rows, 1):
        r = dict(r)
        if not r["picture_url"]:
            r["picture_problem"] = "no picture address saved for this ad: open the Ad Library link"
            out.append(r)
            continue
        dest = folder / f"{prefix}{n:02d}-{_safe(r['ad_id'])}{_ext(r['picture_url'])}"
        try:
            data = fetch(r["picture_url"])
            if not data:
                raise BoardError("the download was empty")
            dest.write_bytes(data)
            r["picture"] = dest.name
        except Exception as e:  # noqa: BLE001  any download problem: keep the link, keep going
            r["picture_problem"] = f"could not save the picture ({type(e).__name__}): open the link"
        out.append(r)
    return out


def _data_uri(path: Path) -> str:
    kind = {".png": "png", ".webp": "webp", ".gif": "gif"}.get(path.suffix.lower(), "jpeg")
    return f"data:image/{kind};base64," + base64.b64encode(path.read_bytes()).decode()


def _cards_html(rows: list[dict], pics: Path) -> str:
    e = html.escape
    cards = []
    for r in rows:
        if r["picture"]:
            img = f'<img src="{_data_uri(pics / r["picture"])}" alt="ad picture">'
        else:
            img = f'<div class="nopic">{e(r["picture_problem"] or "no picture")}' + (
                f'<br><a href="{e(r["picture_url"])}" rel="noopener noreferrer">picture link</a>' if r["picture_url"] else "") + "</div>"
        link = f'<a href="{e(r["link"])}" rel="noopener noreferrer">Ad Library</a>' if r["link"] else "no Ad Library link saved"
        cards.append(
            f'<div class="card">{img}<div class="meta"><b>{e(r["advertiser"])}</b> ({e(r["tier"] or "competitor")})<br>'
            f'{r["days_running"]} days running | {r["copies"]} copies | {e(r["format"])}'
            + (f'<br>{r["grouped"]} near-identical ads grouped here' if r.get("grouped", 1) > 1 else "") + '<br>'
            f'ID {e(r["ad_id"])} | {link}</div><p>{e(r["text"])}</p></div>')
    return "\n".join(cards)


def board_html(rows: list[dict], pics: Path, title: str, kind: str, too_new: list[dict] | None = None) -> str:
    e = html.escape
    too_new = too_new or []
    what = "image ads" if kind == "image" else "video ads (thumbnail or link)"
    new_part = (f'<h2>Too new ({len(too_new)})</h2><p>Running under {MIN_DAYS} days: too soon to say the advertiser kept it on. '
                f'Not winners yet, shown so you know they exist.</p><div class="grid">{_cards_html(too_new, pics)}</div>') if too_new else ""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<style>
body{{font-family:system-ui,sans-serif;margin:24px;background:#f6f6f4;color:#1b1b1b}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(260px,1fr));gap:16px}}
.card{{background:#fff;border-radius:10px;padding:12px;box-shadow:0 1px 3px rgba(0,0,0,.12)}}
.card img{{width:100%;border-radius:6px;display:block}}
.nopic{{background:#eee;border-radius:6px;padding:40px 10px;text-align:center;font-size:13px}}
.meta{{font-size:13px;margin:8px 0}} p{{font-size:13px;white-space:pre-wrap}}
</style></head><body>
<h1>{e(title)}</h1>
<p>{len(rows)} {what}: the top {TOP_PER_COMPETITOR} per competitor by days running (ties: more copies), each running at least {MIN_DAYS} days.
Near-identical copies of one ad are grouped as one card: many copies means the advertiser keeps paying to show it.
Days running and copies are VERIFIED from the Ad Library. That an ad makes money is an ESTIMATE: an advertiser can leave an ad on for many reasons.
Pick the ones you want yours to be like, and say why.</p>
<h2>Winners</h2>
<div class="grid">
{_cards_html(rows, pics)}
</div>
{new_part}
</body></html>
"""


def _cards_md(rows: list[dict]) -> list[str]:
    lines = []
    for n, r in enumerate(rows, 1):
        pic = f"board/{r['picture']}" if r["picture"] else (r["picture_problem"] + (f" ({r['picture_url']})" if r["picture_url"] else ""))
        lines += [f"## {n}. {r['advertiser']} | ID {r['ad_id']}",
                  f"- days running: {r['days_running']} | copies: {r['copies']} | format: {r['format']} | tier: {r['tier'] or 'competitor'}",
                  f"- picture: {pic}", f"- Ad Library: {r['link'] or 'no link saved'}",
                  f"- post text (first {TEXT_CHARS} characters): {' '.join(r['text'].split())}"]
        if r.get("grouped", 1) > 1:
            lines.append(f"- near-identical ads grouped here: {r['grouped']} ({', '.join(r.get('same_ads', []))})")
        lines.append("")
    return lines


def board_md(rows: list[dict], title: str, too_new: list[dict] | None = None) -> str:
    lines = [f"# {title}", "", "Days running and copies are VERIFIED. That an ad makes money is an ESTIMATE.",
             f"Winners run at least {MIN_DAYS} days. Near-identical copies are grouped as one card.", "", "## Winners", ""]
    lines += [ln.replace("## ", "### ", 1) if ln.startswith("## ") else ln for ln in _cards_md(rows)]
    if too_new:
        lines += [f"## Too new (running under {MIN_DAYS} days, not winners yet)", ""]
        lines += [ln.replace("## ", "### ", 1) if ln.startswith("## ") else ln for ln in _cards_md(too_new)]
    lines.append("Pick one: python3 scripts/adlib.py pick --ad <ID> --why \"why you want yours to be like it\" --look \"what the picture is\"")
    return "\n".join(lines) + "\n"


def build_board(ws: advertiser.Workspace, today: date, kind: str = "image", fetch: Fetch | None = None,
                top: int = TOP_PER_COMPETITOR, max_cards: int = MAX_CARDS) -> dict:
    """Build the board. Returns {"rows", "too_new", "read", "html", "md", "json"}. Raises BoardError when there is nothing."""
    raw_path = ws.file("research/ads-raw.json")
    if not raw_path.is_file():
        raise BoardError(f"{raw_path} not found. Run pull (paid) or import-manual (free) first.")
    try:
        ads = json.loads(raw_path.read_text()).get("ads") or []
    except ValueError as e:
        raise BoardError(f"{raw_path} is not valid JSON: {e}") from e
    if not ads:
        raise BoardError("0 ads in ads-raw.json. That is a failure, not a pass.")
    rows, too_new, read = candidates(ads, today, kind, top, max_cards)
    if not rows and not too_new:
        raise BoardError(f"0 {kind} ads with a start date in ads-raw.json. "
                         + ("Try the video board (--video) or add image ads by hand with the paste sheet." if kind == "image"
                            else "Try the image board, or add video ads by hand with the paste sheet."))
    research = ws.dir("research", create=True)
    pics = research / "board"
    fetch = fetch or default_fetch
    rows = save_pictures(rows, pics, fetch, prefix="" if kind == "image" else "video-")
    too_new = save_pictures(too_new, pics, fetch, prefix="new-" if kind == "image" else "video-new-")
    stem = "board" if kind == "image" else "board-video"
    title = "Winning image ads to pick from" if kind == "image" else "Winning video ads to pick from"
    paths = {"html": research / f"{stem}.html", "md": research / f"{stem}.md", "json": research / f"{stem}.json"}
    paths["html"].write_text(board_html(rows, pics, title, kind, too_new))
    paths["md"].write_text(board_md(rows, title, too_new))
    paths["json"].write_text(json.dumps({"built": today.isoformat(), "kind": kind, "min_days": MIN_DAYS, "cards": rows,
                                         "too_new": too_new}, indent=1, ensure_ascii=False) + "\n")
    return {"rows": rows, "too_new": too_new, "read": read, **paths}


# ---------- picks ----------

def _one_line(s: str) -> str:
    return " ".join(str(s or "").split())


def _board_card(ws: advertiser.Workspace, ad_id: str) -> dict | None:
    research = ws.dir("research")
    for stem in ("board", "board-video"):
        p = research / f"{stem}.json"
        if p.is_file():
            try:
                data = json.loads(p.read_text())
                for c in (data.get("cards") or []) + (data.get("too_new") or []):
                    if str(c.get("ad_id")) == ad_id:
                        return c
            except ValueError:
                continue
    return None


def _raw_ad(ws: advertiser.Workspace, ad_id: str) -> dict | None:
    p = ws.file("research/ads-raw.json")
    if not p.is_file():
        return None
    try:
        ads = json.loads(p.read_text()).get("ads") or []
    except ValueError:
        return None
    return next((a for a in ads if str(a.get("ad_archive_id")) == ad_id), None)


def next_id(existing: list[dict]) -> str:
    nums = [int(m.group(1)) for p in existing if (m := re.match(r"^pick-(\d+)$", p.get("id", "")))]
    return f"pick-{max(nums, default=0) + 1}"


def _keep_picture(ws: advertiser.Workspace, pick_id: str, pic: str, fetch: Fetch) -> tuple[str, str]:
    """Make sure the pick's picture is saved in the research folder (Meta's picture links expire).
    Returns (picture path or link, warning or '')."""
    if not pic:
        return "", "no picture saved for this pick. Save a screenshot of the ad in the research folder and add its path to picked.md"
    if not pic.lower().startswith(("https://", "http://")):
        local = Path(pic).expanduser() if Path(pic).expanduser().is_absolute() else ws.ads / pic
        if not local.is_file():
            return (Path(pic).name if local.is_absolute() else pic,
                    f"the picture {Path(pic).name} is not in the folder. Save it there so the pick keeps its picture")
        try:  # picked.md never holds a path from the top of the disk: it would break on another computer
            return str(local.resolve().relative_to(ws.ads.resolve())), ""
        except ValueError:
            dest = ws.dir("research", create=True) / "picked" / f"{pick_id}{local.suffix.lower() or '.jpg'}"
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(local, dest)
            return str(dest.relative_to(ws.ads)), ""
    dest = ws.dir("research", create=True) / "picked" / f"{pick_id}{_ext(pic)}"
    try:
        data = fetch(pic)
        if not data:
            raise BoardError("the download was empty")
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
    except Exception as e:  # noqa: BLE001
        return pic, (f"could not save the picture ({type(e).__name__}). Meta's picture links expire: save a screenshot of the ad "
                     "in the research folder and put its path in picked.md")
    try:
        return str(dest.relative_to(ws.ads)), ""
    except ValueError:
        return str(dest), ""


def add_pick(ws: advertiser.Workspace, why: str, look: str = "", ad_id: str = "", own: str = "", today: date | None = None,
             picture: str = "", link: str = "", fmt: str = "", do_not_copy: str = "",
             fetch: Fetch | None = None) -> tuple[dict, list[str]]:
    """Append one pick to picked.md. Refuses an ad already picked. Returns (the pick, warnings)."""
    why = _one_line(why)
    if not why:
        raise BoardError("--why is empty. Write why you want your ad to be like this one, in the user's words.")
    if bool(ad_id) == bool(own):
        raise BoardError("give --ad <ad id> for a competitor ad, or --own \"what it was\" for one of your own past winners (one of the two)")
    existing = advertiser.picks(ws)
    pick: dict = {"id": next_id(existing)}
    if ad_id:
        ad_id = ad_id.strip()
        if any(str(p.get("ad_id", "")).strip() == ad_id for p in existing):
            raise BoardError(f"ad {ad_id} is already picked. pick --list shows the picks.")
        card = _board_card(ws, ad_id)
        raw = _raw_ad(ws, ad_id)
        if not card and not raw:
            raise BoardError(f"ad {ad_id} is not on the board or in ads-raw.json. Copy the ID from board.md.")
        src = card or {}
        days = src.get("days_running")
        if days is None and raw:
            days = _days(raw, today or date.today())
        pic = ""
        if src.get("picture"):
            pic = str(ws.dir("research") / "board" / src["picture"])
            try:
                pic = str(Path(pic).relative_to(ws.ads))
            except ValueError:
                pass
        elif src.get("picture_url"):
            pic = src["picture_url"]
        elif raw:
            k = kind_of(raw) or "image"
            pic = picture_url(raw, k)
        pick.update({"ad_id": ad_id, "advertiser": src.get("advertiser") or (raw or {}).get("competitor") or "",
                     "format": src.get("format") or (raw or {}).get("format") or "", "days_running": days if days is not None else "",
                     "picture": picture or pic, "link": link or src.get("link") or (raw or {}).get("ad_library_url") or ""})
    else:
        what = _one_line(own)
        pick.update({"advertiser": "ours", "format": fmt, "picture": picture, "link": link})
        look = f"{what}. {look}" if look else what
    warns: list[str] = []
    pic, warn = _keep_picture(ws, pick["id"], str(pick.get("picture") or ""), fetch or default_fetch)
    pick["picture"] = pic
    if warn:
        warns.append(warn)
    pick.update({"why": why, "look": _one_line(look), "do_not_copy": _one_line(do_not_copy) or DO_NOT_COPY})
    pick = {k: _one_line(v) if isinstance(v, str) else v for k, v in pick.items()}
    f = ws.picked_file
    f.parent.mkdir(parents=True, exist_ok=True)
    block = advertiser.format_pick(pick)
    if "do_not_copy" not in advertiser.PICK_FIELDS:   # until the loader copy knows the field, keep it in the same block shape
        block = block.rstrip("\n") + f"\n- do_not_copy: {pick['do_not_copy']}\n"
    if f.is_file() and f.read_text().strip():
        text = f.read_text().rstrip("\n") + "\n\n" + block
    else:
        text = advertiser.PICKED_HEAD + "\n" + block
    f.write_text(text)
    return pick, warns


def list_picks(ws: advertiser.Workspace) -> list[str]:
    out = []
    for p in advertiser.picks(ws):
        out.append(f"{p['id']}: {p.get('advertiser', '?')} | ad {p.get('ad_id', '(own)')} | {p.get('days_running', '?')} days | why: {p.get('why', '')}")
    return out
