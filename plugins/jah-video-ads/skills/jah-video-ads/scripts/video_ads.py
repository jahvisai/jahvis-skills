#!/usr/bin/env python3
"""jah-video-ads: from an approved video idea to a checked, rendered Meta video ad.

Path: choose -> plan -> cost -> stills (made from your reference photos, checked, approved by a person) -> motion
(in code, or an AI clip from an approved still) -> voice -> captions -> render 9x16, 4x5, 1x1 -> checks -> launch row.

Commands:
  choose    --idea ID [--folder DIR]          pick the ad type from the picked video winner, the tool and the price. Spends nothing
  plan      <brief.json> --idea ID [--format F] [--length 6|15|30] [--hooks N]   start video.json
  validate  <video.json>                      honesty, length and approval rules, before anything is built
  cost      <video.json> [--tier ...]         estimate every paid step. Writes estimate.json. Spends nothing
  spend     show | cap N | add ROUTE AMOUNT   the spend ledger (spend.json)
  still     add | make | check | approve | reject | list     stills from reference photos
  clip      make | add | approve              AI clip from an approved still, or register a clip made elsewhere
  presenter <video.json> --still ID --hook H  talking presenter clip (lip sync) from an approved still and the finished voice
  voice     <video.json> --route ...          voice lines, timing, captions timed to words
  cutout    --image F --out F                 product cut-out from a clean studio photo
  build     <video.json>                      write a HyperFrames project per hook and size
  render    <video.json>                      render, mix sound, check. 9x16, 4x5, 1x1, one folder per hook
  check     <video.mp4> --plan qc-plan.json   the checks on one file
  sheet     <video.mp4>                       a contact sheet of frames across the whole video, to open and judge
  launch    <video.json> --folder DIR         add launch-sheet.json rows (approved: false)
  finished  start | approve | verify          use a finished video you already have: frames, transcript, checksum. No spend

Standard library only. Needs ffmpeg and ffprobe, and Node for HyperFrames (npx hyperframes).
Exit code 0 means every check passed. A check that looked at nothing is reported as skipped, never as passed.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import html
import json
import math
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402
import choose  # noqa: E402
import finished  # noqa: E402
import policy  # noqa: E402
import routes  # noqa: E402

HERE = Path(__file__).resolve().parent
SIZES = {"9x16": (1080, 1920), "4x5": (1080, 1350), "1x1": (1080, 1080)}
FPS = 30
MAX_CAP_WORDS = 6
MAX_HOLD = 4.0        # seconds one picture may stay without a cut
HOLD_NEEDS_MOTION = 2.5   # a scene longer than this must show clear motion
MOTION_MIN = 3.0      # mean pixel change (0 to 255) between two frames that counts as clear motion
LENGTHS = {6: (5.0, 7.5), 15: (13.0, 17.0), 30: (27.0, 33.0)}   # allowed total seconds for each declared length
KINDS = {"photo", "clip", "card", "testimonial", "cta"}
SHOWS = {"scene", "product", "person", "result"}
IMG_EXT = {".jpg", ".jpeg", ".png", ".webp", ".svg"}
VID_EXT = {".mp4", ".mov", ".webm", ".m4v"}
MOTIONS = {"push_slow", "pull_back", "pan_left", "pan_right", "none", "parallax", "cutout"}
LOUD_MIN, LOUD_MAX, PEAK_MAX = -20.0, -10.0, -1.0  # our rule of thumb for social video, not a Meta rule
BANNED_RESULT_CATEGORIES = {"weight-loss", "weight_loss", "anti-aging", "anti_aging", "wrinkle", "wrinkles", "filler", "botox", "body"}
EXPERIENCE_CLAIM = re.compile(r"\b(i|we)\s+(used|tried|bought|switched|lost|gained|loved|tested)\b|\bmy (results?|experience|journey)\b|"
                              r"\bchanged my life\b|\bas a (customer|patient|client)\b|\bi was (skeptical|sceptical)\b|\bafter (using|trying) (it|this)\b", re.I)
PLACEHOLDER = re.compile(r"<<fill[^>]*>>|\{[a-z_0-9]+\}")
AI_LABEL_DEFAULT = "AI-generated"
AI_WORD = re.compile(r"\bAI\b|artificial intelligence", re.I)
FILL_NOTE = "<<fill: %s>>"


class Fail(Exception):
    pass


CTA_ENUM = {"apply now": "APPLY_NOW", "book now": "BOOK_TRAVEL", "buy now": "BUY_NOW", "contact us": "CONTACT_US", "download": "DOWNLOAD",
            "get offer": "GET_OFFER", "get quote": "GET_QUOTE", "learn more": "LEARN_MORE", "no button": "NO_BUTTON", "open link": "OPEN_LINK",
            "shop now": "SHOP_NOW", "sign up": "SIGN_UP", "subscribe": "SUBSCRIBE", "watch more": "WATCH_MORE"}


def cta_enum(label: str) -> str:
    """The brief holds a button label like "Book Now". The launch sheet holds Meta's button name (BOOK_TRAVEL is Meta's name for Book Now)."""
    s = str(label or "").strip()
    if re.fullmatch(r"[A-Z_]+", s):
        return s
    return CTA_ENUM.get(s.lower(), "LEARN_MORE")


def safe_box(size_key: str):
    """Left, top, width, height. 9x16 keeps ~14% top, 35% bottom and 6% each side free of text (Meta's Reels guide).
    4x5 and 1x1 keep 6% (4x5) and 7% (1x1): our rule of thumb."""
    W, H = SIZES[size_key]
    if size_key == "9x16":
        t, b, s = round(H * .14), round(H * .35), round(W * .06)
    elif size_key == "4x5":
        t = b = round(H * .06)
        s = round(W * .06)
    else:
        t = b = round(H * .07)
        s = round(W * .07)
    return s, t, W - 2 * s, H - t - b


# ---------- where the words sit (shared by validate and build) ----------

def layout_for(size: str, v_scene: dict | None = None) -> dict:
    """Bands in pixels: where the title and the caption sit. A face must stay between them."""
    sc = v_scene or {}
    W, H = SIZES[size]
    sx, st, sw, sh = safe_box(size)
    tall = size == "9x16"
    tfs = {"9x16": 96, "4x5": 84, "1x1": 74}[size]
    cap_h = {"9x16": 250, "4x5": 220, "1x1": 190}[size]
    cy = {"9x16": st + sh - cap_h - 6, "4x5": H - st - cap_h - 4, "1x1": H - st - cap_h - 4}[size]
    if sc.get("cap_at") == "top":
        cy = st + 8 + (60 if sc.get("title") else 0) + (64 if sc.get("ai") else 0)
    ty = st + 20 + (64 if sc.get("ai") else 0)   # an AI label sits above the title
    title = str(sc.get("title", "")).replace("*", "")
    kind = sc.get("kind")
    if kind in ("card", "cta"):
        big = {"9x16": 150, "4x5": 100, "1x1": 92}[size] if kind == "card" else {"9x16": 120, "4x5": 100, "1x1": 84}[size]
        tfs = big if not sc.get("cutout") else {"9x16": 104, "4x5": 80, "1x1": 70}[size]
        if kind == "cta":
            ty = st + 170 + (64 if sc.get("ai") else 0)
    lines = max(1, -(-int(len(title) * 0.56 * tfs) // sw)) if title else 0
    height = round(lines * tfs * 1.06)
    if kind == "card" and not sc.get("cutout"):      # a card scene has no face: its words sit in the middle
        ty = st + max(0, (cy - st - height) // 2)
    if sc.get("title_at") == "low":                  # the title sits just above the caption, so the face can sit at the top
        ty = cy - 28 - height
    out = {"W": W, "H": H, "sx": sx, "st": st, "sw": sw, "sh": sh, "tfs": tfs, "cap_h": cap_h, "cy": cy, "ty": ty,
           "title_top": ty, "title_bottom": ty + height, "cap_top": cy}
    if kind == "cta" and sc.get("cutout"):     # end card: price on top, the product sharp in the middle, then button and address
        tfs = {"9x16": 112, "4x5": 92, "1x1": 80}[size]
        lines = max(1, -(-int(len(title) * 0.6 * tfs) // sw)) if title else 0
        ty = st + 8
        out.update(tfs=tfs, ty=ty, title_top=ty, title_bottom=ty + round(lines * tfs * 1.04),
                   sub_y=ty + round(lines * tfs * 1.04) + 8, cut_top=st + round(sh * .21), cut_h=round(sh * .54),
                   btn_y=st + round(sh * .775), url_y=st + round(sh * .87))
    if kind == "cta" and sc.get("media") and not sc.get("cutout"):
        # still end card: a sharp full-bleed product still, the product in the lower half; the words sit in the clean space above it
        ai = 60 if sc.get("ai") else 0
        efs = {"9x16": 104, "4x5": 76, "1x1": 66}[size]
        bfs = {"9x16": 54, "4x5": 44, "1x1": 44}[size]
        bpad = {"9x16": 26, "4x5": 20, "1x1": 20}[size]
        cfs = {"9x16": 100, "4x5": 88, "1x1": 78}[size]
        ty = st + 8 + ai
        lines = max(1, -(-int(len(title) * 0.6 * efs) // sw)) if title else 0
        t_bot = ty + round(lines * efs * 1.04)
        sub_y = t_bot + 8
        off_h = round(efs * .52 * 1.3) if sc.get("offer") else 0
        btn_y = sub_y + off_h + (22 if size == "9x16" else 10)
        btn_h = round(bfs * 1.2) + 2 * bpad
        cap_h = round(cfs * 1.08)
        cy = btn_y + btn_h + (20 if size == "9x16" else 8)
        out.update(tfs=efs, ty=ty, title_top=ty, title_bottom=t_bot, sub_y=sub_y, btn_y=btn_y, bfs=bfs, bpad=bpad,
                   cap_h=cap_h, cy=cy, cap_top=cy, endcard=True, stack_bottom=cy + cap_h)
    return out


def text_rect(size: str, s: dict, which: str) -> list[float]:
    """Where a scene's words sit, as [x, y, w, h] fractions of the frame (an estimate from the font size and the character count)."""
    L = layout_for(size, s)
    W, H = L["W"], L["H"]
    if which == "title":
        title = str(s.get("title", "")).replace("*", "")
        if not title:
            return [0, 0, 0, 0]
        tl = max(1, -(-int(len(title) * 0.6 * L["tfs"]) // L["sw"]))
        wt = min(L["sw"], -(-len(title) // tl) * 0.6 * L["tfs"])
        return [L["sx"] / W, L["title_top"] / H, wt / W, max(L["title_bottom"] - L["title_top"], 60) / H]
    cfs = {"9x16": 100, "4x5": 88, "1x1": 78}[size]
    cap = longest_caption(s)
    lines = max(1, -(-int(len(cap) * 0.72 * cfs) // L["sw"]))
    h = round(lines * cfs * 1.08)
    wtxt = min(L["sw"], -(-len(cap) // lines) * 0.72 * cfs)       # the longest line, text is centered
    y = L["cy"] if s.get("cap_at") == "top" else L["cy"] + L["cap_h"] - h
    return [(W - wtxt) / 2 / W, y / H, wtxt / W, h / H]


def rects_overlap(a: list[float], b: list[float]) -> bool:
    if not a[2] or not a[3] or not b[2] or not b[3]:
        return False
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def overlap_problems(v: dict) -> list[str]:
    """Caption against headline, and caption or headline against the product's key part (scene 'key': [x, y, w, h] as fractions of the frame)."""
    out = []
    for hid, w in variants(v):
        for s in w["scenes"]:
            for size in SIZES:
                cap, ttl = text_rect(size, s, "caption"), text_rect(size, s, "title")
                key = s.get("key_" + size) or s.get("key")
                if rects_overlap(cap, ttl):
                    out.append(f"scene {s.get('id')} ({size}): the caption would sit on the headline. Move one with cap_at top, or shorten the words")
                if key and rects_overlap(cap, key):
                    out.append(f"scene {s.get('id')} ({size}): the caption would cover the product's key part. Use cap_at top or change the still")
                if key and rects_overlap(ttl, key):
                    out.append(f"scene {s.get('id')} ({size}): the headline would cover the product's key part")
    return sorted(set(out))


def same_words(a: str, b: str) -> bool:
    ws = lambda x: {w for w in re.findall(r"[a-z0-9$]+", x.lower()) if len(w) > 2}
    x, y = ws(a), ws(b)
    if not x or not y:
        return False
    return len(x & y) / min(len(x), len(y)) >= .6


def face_problems(v: dict) -> list[str]:
    """A scene may say where faces are: "face": {"9x16": [top, bottom]} as fractions of the picture height.
    The title and the caption must not cover that band."""
    errs = []
    for n, s in enumerate(v.get("scenes") or [], 1):
        for size, band in (s.get("face") or {}).items():
            if size not in SIZES or not (isinstance(band, list) and len(band) == 2 and 0 <= band[0] < band[1] <= 1):
                errs.append(f"scene {n} ({s.get('id', '?')}): face.{size} must be [top, bottom] between 0 and 1")
                continue
            L = layout_for(size, s)
            top, bottom = band[0] * L["H"], band[1] * L["H"]
            if s.get("title") and top < L["title_bottom"] and bottom > L["title_top"]:
                errs.append(f"scene {n} ({s.get('id', '?')}): the title would cover the face in the {size} cut (title is at {L['title_top']} to {L['title_bottom']}px, "
                            f"face is at {round(top)} to {round(bottom)}px). Shorten the title, set title_at to low, or move the picture (focus)")
            if bottom > L["cap_top"]:
                errs.append(f"scene {n} ({s.get('id', '?')}): the caption would cover the face in the {size} cut (caption starts at {L['cap_top']}px, face ends at {round(bottom)}px)")
    return errs


# ---------- load, hooks, AI marking ----------

def load(path: Path) -> dict:
    try:
        return json.loads(Path(path).read_text())
    except FileNotFoundError:
        raise Fail(f"{path} not found")
    except json.JSONDecodeError as e:
        raise Fail(f"{Path(path).name} is not valid JSON ({e})")


def variants(v: dict) -> list[tuple[str, dict]]:
    """One body, several hooks. Returns (hook id, a full video dict) per hook. No hooks means one version."""
    hooks = v.get("hooks") or []
    if not hooks:
        return [("", use_presenter_clip(copy.deepcopy(v), ""))]
    out = []
    for h in hooks:
        w = copy.deepcopy(v)
        s0 = w["scenes"][0]
        if h.get("picture"):
            s0["media"] = h["picture"]
            if s0.get("kind") == "clip" and Path(h["picture"]).suffix.lower() in IMG_EXT:
                s0["kind"] = "photo"
        for k in ("focus", "origin", "face", "motion", "cutout", "shows", "claim", "key", "cap_at", "title_at", "media_4x5", "media_1x1"):
            if k in h:
                s0[k] = h[k]
        s0["title"] = h.get("on_screen", s0.get("title", ""))
        s0["spoken"] = h.get("spoken", "")
        s0["caption"] = h.get("caption") or h.get("spoken") or s0.get("caption", "")
        if h.get("presenter") is False:      # this hook opens on the product, not on the presenter
            s0.pop("presenter", None)
        w["_hook"] = h["id"]
        out.append((h["id"], use_presenter_clip(w, h["id"])))
    return out


def presenter_span(w: dict) -> tuple[float, float] | None:
    """Where the presenter is on screen: from the first presenter scene to the end of the last one, in seconds."""
    t, spans = 0.0, []
    for s in w.get("scenes", []):
        d = float(s.get("duration") or 0)
        if s.get("presenter"):
            spans.append((t, t + d))
        t += d
    return (spans[0][0], spans[-1][1]) if spans else None


def use_presenter_clip(w: dict, hook_id: str) -> dict:
    """Put the talking clip in every presenter scene. One clip runs under all of them, so the mouth and the voice stay together."""
    clip = ((w.get("presenter") or {}).get("clips") or {}).get(hook_id or "main")
    if not clip:
        return w
    t, k = 0.0, 0
    for s in w["scenes"]:
        if s.get("presenter"):
            s.update(kind="clip", media=clip["file"], media_start=round(t - clip["start"], 3), motion="none", closer=bool(k % 2))
            for x in ("media_4x5", "media_1x1", "cutout"):
                s.pop(x, None)
            k += 1
        t += float(s.get("duration") or 0)
    return w


def caption_text(s: dict) -> str:
    """The words shown as captions: the short caption, or every spoken word when caption_from is 'spoken'."""
    return str(s.get("spoken") or "") if s.get("caption_from") == "spoken" else str(s.get("caption") or "")


def caption_chunks(words: list[str], size: int = 4) -> list[list[int]]:
    """Split a spoken line into short groups. A group ends at punctuation or at `size` words. No group is left with one small word."""
    out, cur = [], []
    for k, w in enumerate(words):
        cur.append(k)
        if len(cur) >= size or (len(cur) >= 2 and re.search(r"[.,!?:;]$", w)):
            out.append(cur)
            cur = []
    if cur:
        if len(cur) == 1 and out and len(out[-1]) < MAX_CAP_WORDS:
            out[-1] += cur
        else:
            out.append(cur)
    return out


def longest_caption(s: dict) -> str:
    ws = caption_text(s).split()
    if s.get("caption_from") != "spoken":
        return " ".join(ws)
    return max((" ".join(ws[k] for k in c) for c in caption_chunks(ws)), key=len, default="")


def folder_name(v: dict, hook_id: str) -> str:
    return f"{v['idea']}-{hook_id}" if hook_id else v["idea"]


def ai_media(root: Path) -> dict:
    """Which media files are AI: every file in the stills registry and every clip registered or made as AI."""
    out = {}
    for it in routes.load_stills(root)["items"]:
        out[it["file"]] = it
    for it in routes.load_clips(root)["items"]:
        if it.get("ai"):
            out[it["file"]] = {"id": it["file"], "status": "approved" if it.get("approved_by") else "pending", "approved_by": it.get("approved_by", ""), "clip": True, "label": it.get("label") or AI_LABEL_DEFAULT, "from_still": it.get("from_still")}
    return out


def mark_ai(v: dict, root: Path) -> dict:
    """A scene whose picture comes from the stills registry is AI. It gets a label on screen."""
    reg = ai_media(root)
    for s in v.get("scenes", []):
        for key in ("media", "cutout_src"):
            m = s.get(key)
            if m and m in reg and key == "media":
                s["ai"] = True
                s.setdefault("ai_label", reg[m].get("label") or AI_LABEL_DEFAULT)
    if v.get("presenter"):
        for s in v["scenes"]:
            if s.get("presenter"):
                s["ai"] = True
                s["ai_label"] = v["presenter"].get("label") or "AI presenter"
    return v


def all_text(v: dict) -> list[str]:
    t = []
    for _, w in variants(v):
        for s in w["scenes"]:
            for k in (("title", "button") if s.get("caption_from") == "spoken" else ("title", "caption", "button")) + ( "sub", "ai_label", "quote", "spoken"):
                if s.get(k):
                    t.append(str(s[k]))
    return t


def fact_files(client: Path) -> list[Path]:
    """The files that say what is true: advertiser.json (or an old client.json) and brief.json, wherever the layout keeps them."""
    ws = advertiser.locate(client)
    out = [ws.facts_file] if ws.facts_file else []
    for b in (ws.file("brief.json"), client / "brief.json"):
        if b.exists() and b not in out:
            out.append(b)
    return out


def source_text(client: Path) -> str:
    """Everything the advertiser has said is true: advertiser.json (or an old client.json) and brief.json, as one lowercase string."""
    return " ".join(p.read_text() for p in fact_files(client)).lower()


# ---------- validate ----------

def validate(v: dict, root: Path, client: Path | None = None) -> list[str]:
    errs: list[str] = []
    mark_ai(v, root)
    scenes = v.get("scenes") or []
    if not v.get("idea"):
        errs.append("idea is empty")
    if len(scenes) < 3:
        errs.append("a video needs at least 3 scenes (hook, middle, call to action)")
    length = v.get("length")
    if length not in LENGTHS:
        errs.append(f"length must be one of {sorted(LENGTHS)} (seconds), got {length!r}")
    total = 0.0
    ctas = 0
    reg = ai_media(root)
    facts = [str(f).lower() for f in (v.get("facts") or [])]
    folder = client or root
    try:
        facts += [str(f).lower() for f in advertiser.load(advertiser.locate(folder), required=False).get("product_facts") or []]
    except advertiser.AdvertiserError as e:
        errs.append(str(e))
    for n, s in enumerate(scenes, 1):
        tag = f"scene {n} ({s.get('id', '?')})"
        kind = s.get("kind", "photo")
        if kind not in KINDS:
            errs.append(f"{tag}: kind '{kind}' must be one of {sorted(KINDS)}")
        d = s.get("duration")
        if not isinstance(d, (int, float)) or not 1 <= d <= 8:
            errs.append(f"{tag}: duration must be 1 to 8 seconds")
        else:
            total += d
        spoken_caps = s.get("caption_from") == "spoken"
        if s.get("caption_from", "caption") not in ("caption", "spoken"):
            errs.append(f"{tag}: caption_from must be caption or spoken")
        if not caption_text(s).strip():
            errs.append(f"{tag}: caption is empty. Every line needs a caption (most people watch with the sound off)")
        elif spoken_caps:
            secs = d if isinstance(d, (int, float)) else 0
            if secs and len(caption_text(s).split()) > secs * 3.4:
                errs.append(f"{tag}: {len(caption_text(s).split())} spoken words in {secs:g} seconds is too fast to say or read. Use about {int(secs * 2.8)}")
        elif len(s["caption"]) > 90:
            errs.append(f"{tag}: caption is {len(s['caption'])} characters. Keep it under 90")
        elif len(str(s["caption"]).split()) > MAX_CAP_WORDS:
            errs.append(f"{tag}: caption has {len(str(s['caption']).split())} words. Show {MAX_CAP_WORDS} or fewer at a time: big words, one beat per scene")
        if s.get("veil", "dark") not in ("dark", "brand", "none"):
            errs.append(f"{tag}: veil must be dark, brand or none")
        if s.get("motion", "push_slow") not in MOTIONS:
            errs.append(f"{tag}: motion must be one of {sorted(MOTIONS)}")
        shows = s.get("shows", "scene")
        if shows not in SHOWS:
            errs.append(f"{tag}: shows '{shows}' must be one of {sorted(SHOWS)}")
        media = s.get("media")
        if kind in ("photo", "clip") or media:
            if not media:
                errs.append(f"{tag}: kind {kind} needs a media file")
            elif not (root / media).exists():
                errs.append(f"{tag}: media file {media} not found")
            else:
                ext = Path(media).suffix.lower()
                if kind == "clip" and ext not in VID_EXT:
                    errs.append(f"{tag}: a clip needs a video file, got {ext}")
                if kind == "photo" and ext not in IMG_EXT:
                    errs.append(f"{tag}: a photo needs an image file, got {ext}")
        for sz in ("4x5", "1x1"):
            mv = s.get("media_" + sz)
            if mv and not (root / mv).exists():
                errs.append(f"{tag}: media_{sz} file {mv} not found")
            elif mv and mv in reg and (reg[mv].get("status") != "approved" or not reg[mv].get("approved_by")):
                errs.append(f"{tag}: {mv} is AI and has not been approved by a person. Run still check, look, then still approve")
        if s.get("cutout") and not (root / s["cutout"]).exists():
            errs.append(f"{tag}: cutout file {s['cutout']} not found. Make it with: cutout --image <studio photo> --out <file>")
        # AI media: a person approved it, and it is labeled
        if media and media in reg:
            it = reg[media]
            if it.get("status") != "approved" or not it.get("approved_by"):
                errs.append(f"{tag}: {media} is AI and has not been approved by a person. " + ("Watch it to the end, then clip approve" if it.get("clip") else "Run still check, look, then still approve"))
            if not it.get("clip") and not it.get("likeness", {}).get("checked"):
                errs.append(f"{tag}: {media} has no likeness check against the reference photos")
        if s.get("ai") and not str(s.get("ai_label", "")).strip():
            errs.append(f"{tag}: AI scene needs ai_label, the words shown on screen (for example '{AI_LABEL_DEFAULT}')")
        if s.get("ai") and str(s.get("ai_label", "")).strip() and not AI_WORD.search(str(s["ai_label"])):
            errs.append(f"{tag}: ai_label '{s['ai_label']}' must say AI in plain words (for example '{AI_LABEL_DEFAULT}' or 'AI presenter'). The label cannot be turned off")
        if s.get("ai") and shows == "result":
            errs.append(f"{tag}: AI cannot show a result. A result must be real (the advertiser's own footage, with permission), never generated")
        if s.get("ai") and shows == "product":
            claim = str(s.get("claim", "")).strip().lower()
            if not claim:
                errs.append(f"{tag}: shows the product, so say what the product is shown doing in 'claim'. It must be one of the product facts")
            elif not any(claim in f or f in claim for f in facts):
                errs.append(f"{tag}: claim '{claim}' is not in the product facts (video.json facts or product_facts in advertiser.json or an old client.json). A product may only be shown doing what it really does")
        if shows == "product" and not s.get("ai") and not media and not s.get("cutout"):
            errs.append(f"{tag}: shows the product, so it needs a real photo, an approved still made from a reference, or a cut-out of the real photo")
        if shows == "result" and not s.get("ai"):
            proof = s.get("result_proof")
            if not proof or not (root / proof).exists():
                errs.append(f"{tag}: a result needs result_proof, a real file from the advertiser (their own photo or clip, with permission)")
            if v.get("category", "").lower() in BANNED_RESULT_CATEGORIES:
                errs.append(f"{tag}: before and after is not allowed for category '{v['category']}'. Read Meta's live Health and Wellness policy")
        if kind == "testimonial":
            for k in ("quote", "name", "proof"):
                if not str(s.get(k, "")).strip():
                    errs.append(f"{tag}: testimonial needs {k}. No quote without a real person and proof")
            if s.get("proof") and not (root / s["proof"]).exists():
                errs.append(f"{tag}: proof file {s['proof']} not found (a screenshot or message from the customer)")
            elif all(str(s.get(k, "")).strip() for k in ("quote", "name", "proof")):
                qp = quote_problem(str(s["quote"]), str(s["name"]), root / s["proof"], folder)
                if qp:
                    errs.append(f"{tag}: {qp}")
            if s.get("ai"):
                errs.append(f"{tag}: an AI scene cannot be a testimonial. A testimonial is a real person's real words")
        if kind == "cta":
            ctas += 1
            if n != len(scenes):
                errs.append(f"{tag}: the call to action scene must be last")
            if not s.get("button"):
                errs.append(f"{tag}: cta scene needs button text")
            if isinstance(d, (int, float)) and d < 2:
                errs.append(f"{tag}: the end card needs at least 2 seconds")
    pres = v.get("presenter")
    if pres:
        if pres.get("role") != "business-presenter":
            errs.append("presenter.role must be 'business-presenter': an AI presenter speaks for the business, never as a customer")
        if not str(pres.get("label", "")).strip():
            errs.append("presenter.label is needed (for example 'AI presenter'): the label stays on screen")
        errs += policy.presenter_problems(pres, root, folder, str(v.get("format") or ""))
        if pres.get("likeness") == "customer":
            errs.append("a presenter cannot be a customer")
        for _, w in variants(v):
            for s in w["scenes"]:
                for k in ("spoken", "caption", "title"):
                    if s.get(k) and EXPERIENCE_CLAIM.search(str(s[k])):
                        errs.append(f"scene {s.get('id')}: the presenter says '{s[k]}'. A presenter speaks for the business ('we', 'our', 'this'), never as someone who used it")
        errs += presenter_problems(v, root, reg)
    if v.get("format") == "ugc-presenter" and not pres:
        errs.append("format ugc-presenter needs a 'presenter' block (role, label, likeness)")
    for s in scenes:          # a real person by name: listed in people, or a written permission file (the old way)
        if s.get("person"):
            p = policy.person_problem(folder, str(s["person"]), str(s.get("permission") or ""), root, "a real person", "written permission file (permission)",
                                      ai=bool(s.get("ai")))
            if p:
                errs.append(f"scene {s.get('id')}: {p}")
    if v.get("format") == "founder-talk" and any(s.get("ai") and s.get("shows") == "person" and not s.get("person") for s in scenes):
        errs.append("format founder-talk shows the real founder or team. An AI person scene must name a person listed in people "
                    "(an AI photoshoot made from their reference photos). An invented person cannot stand in for the founder")
    if v.get("format") == "real-customer":
        cu = v.get("customer") or {}
        if not str(cu.get("name", "")).strip() or not (cu.get("permission") and (root / cu["permission"]).exists()):
            errs.append("format real-customer needs a 'customer' block: name, and permission (a file where the customer agrees in writing to be in an ad)")
        if any(s.get("ai") and s.get("shows") == "person" for s in scenes):
            errs.append("format real-customer cannot show an AI person. The customer is real or there is no customer ad")
    if v.get("format") == "before-after" and not any(s.get("shows") == "result" for s in scenes):
        errs.append("format before-after needs real result scenes (shows: result with result_proof)")
    if v.get("voice", {}).get("kind") == "clone":
        c = v["voice"].get("consent")
        if not c or not (root / c).exists():
            errs.append("a cloned voice needs voice.consent: a file where the voice's owner agrees in writing. Clone only your own voice")
        if v["voice"].get("owner") and v["voice"]["owner"] != v.get("voice", {}).get("speaker", v["voice"]["owner"]):
            errs.append("voice.speaker must be the voice owner")
    errs += face_problems(v)
    if scenes and not str(scenes[0].get("title", "")).strip() and not v.get("hooks"):
        errs.append("scene 1 needs a title: the hook words must be on screen in the first 2 seconds")
    if ctas != 1:
        errs.append(f"need exactly 1 cta scene, found {ctas}")
    if scenes and length in LENGTHS and not LENGTHS[length][0] <= total <= LENGTHS[length][1]:
        errs.append(f"total length is {total:g} seconds. A {length} second ad runs {LENGTHS[length][0]:g} to {LENGTHS[length][1]:g}")
    # hooks: picture, spoken line and on-screen line are three different things
    hooks = v.get("hooks") or []
    if hooks:
        if not 2 <= len(hooks) <= 5:
            errs.append(f"{len(hooks)} hooks. Plan 3 to 5 (2 is the least that is a test)")
        seen = set()
        for h in hooks:
            hid = h.get("id", "?")
            if hid in seen or not hid:
                errs.append(f"hook id '{hid}' is empty or repeated")
            seen.add(hid)
            for k in ("picture", "spoken", "on_screen"):
                if not str(h.get(k, "")).strip():
                    errs.append(f"hook {hid}: {k} is empty. A hook is a picture, a spoken line and an on-screen line planned together")
            if h.get("spoken") and h.get("on_screen") and re.sub(r"\W+", "", h["spoken"].lower()) == re.sub(r"\W+", "", h["on_screen"].lower()):
                errs.append(f"hook {hid}: the spoken line and the on-screen line are the same words. Each must add something the other does not")
            if h.get("picture") and not (root / h["picture"]).exists():
                errs.append(f"hook {hid}: picture {h['picture']} not found")
            if h.get("picture") in reg and reg[h["picture"]].get("status") != "approved":
                errs.append(f"hook {hid}: picture {h['picture']} is AI and not approved by a person")
            on_presenter = scenes and scenes[0].get("presenter") and h.get("presenter") is not False
            if h.get("picture") in reg and not reg[h["picture"]].get("clip") and not on_presenter:
                hc = str(h.get("claim", "")).strip().lower()
                if not hc or not any(hc in f or f in hc for f in facts):
                    errs.append(f"hook {hid}: its picture is an AI still of the product, so 'claim' must name what it shows, one of the product facts")
        if scenes and not scenes[0].get("hook"):
            errs.append("with hooks, scene 1 must have \"hook\": true (its words and picture are replaced by each hook)")
    for tl in all_text(v):
        if PLACEHOLDER.search(tl):
            errs.append(f"unfilled text: '{tl[:60]}'. Write the real words")
            break
    if v.get("logo") and not (root / v["logo"]).exists():
        errs.append(f"logo file {v['logo']} not found")
    for k in ("music",):
        if v.get(k) and not (root / v[k]).exists():
            errs.append(f"{k} file {v[k]} not found")
    # children: this advertiser's choice in rules.md, off by default
    for s in scenes:
        for k in ("still_prompt", "motion_prompt"):
            p = policy.child_problem(s.get(k) or "", folder)
            if p:
                errs.append(f"scene {s.get('id')}: {k} {p}")
    errs += claim_problems(v, folder)
    for hid, w in variants(v):
        for s in w["scenes"]:
            if s.get("title") and caption_text(s) and same_words(str(s["title"]).replace("*", ""), caption_text(s)):
                errs.append(f"scene {s.get('id')}{' (hook ' + hid + ')' if hid else ''}: the headline and the caption say nearly the same thing. Each must add something")
    errs += overlap_problems(v)
    return errs


TEXT_PROOF_EXT = {".txt", ".md", ".json", ".csv", ".html", ".htm", ".eml", ".srt", ".vtt"}


def folded(text: str) -> str:
    """Case and spacing do not count when a quote is compared with its proof. Every other character does."""
    return " ".join(str(text).casefold().split())


def proof_text(path: Path) -> str:
    """The proof file as text, or '' when it is a picture, a video or anything else that cannot be read as words."""
    if path.suffix.lower() not in TEXT_PROOF_EXT:
        return ""
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def proof_records(proof: Path, folder: Path) -> list[str]:
    """The places a quote may be bound to its customer: each paragraph of a text proof file (text between blank lines), and each
    offer.proof line in advertiser.json (or an old client.json). Each is one record, folded for case and spacing."""
    recs = [folded(x) for x in re.split(r"\n\s*\n", proof_text(proof))]
    try:
        recs += [folded(x) for x in (advertiser.load(advertiser.locate(folder), required=False).get("offer") or {}).get("proof") or []]
    except advertiser.AdvertiserError:
        pass
    return [r for r in recs if r]


def quote_problem(quote: str, name: str, proof: Path, folder: Path) -> str:
    """'' when the quote is found word for word AND the customer's name as whole words, both in the SAME record:
    one paragraph of the text proof file, or one offer.proof line. "Ann" never matches "Joanne", and one customer's
    words never borrow another customer's name from elsewhere in the file."""
    q, n = folded(quote).strip("\"'\u201c\u201d "), folded(name)
    name_rx = re.compile(r"(?<!\w)" + re.escape(n) + r"(?!\w)") if n else None
    if q and name_rx and any(q in rec and name_rx.search(rec) for rec in proof_records(proof, folder)):
        return ""
    kind = "a text file" if proof_text(proof) else "not text (a picture or a video), so the words cannot be checked in it"
    return (f"the quote is not found word for word together with the name '{name}' (in the same paragraph of its proof file, or in "
            f"one offer.proof line in advertiser.json or an old client.json). {proof.name} is {kind}. Paste the customer's real words "
            "and their name together, as one paragraph of a text proof file or as one offer.proof line. No real words, no testimonial")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def presenter_problems(v: dict, root: Path, reg: dict) -> list[str]:
    """A talking presenter must really talk: an approved lip-synced clip per hook, made from the voice that is in the ad now."""
    pres = v["presenter"]
    if not AI_WORD.search(str(pres.get("label", ""))) and pres.get("likeness") not in ("real-footage",):
        return ["presenter.label must say AI (for example 'AI presenter'). Some places require it by law"]
    if pres.get("talking") is False:
        return []
    errs = []
    for hid, w in variants(v):
        if not presenter_span(w):
            continue
        clip = (pres.get("clips") or {}).get(hid or "main")
        name = f"hook {hid}" if hid else "the video"
        if not clip:
            errs.append(f"{name}: the presenter is a still picture, so the mouth does not move. Make the voice, then: presenter video.json"
                        f"{' --hook ' + hid if hid else ''}. If the person is only shown and does not speak, set presenter.talking to false")
            continue
        if not (root / clip["file"]).exists():
            errs.append(f"{name}: presenter clip {clip['file']} not found")
        elif not (reg.get(clip["file"]) or {}).get("approved_by"):
            errs.append(f"{name}: {clip['file']} has not been approved by a person. Watch it to the end with sound, then clip approve")
        voice = root / "voice" / folder_name(v, hid) / "voice.wav"
        if not voice.exists():
            errs.append(f"{name}: the voice file is missing, so the mouth would move with no sound")
        elif sha(voice) != clip.get("voice_sha"):
            errs.append(f"{name}: the voice changed after the presenter clip was made, so the lips no longer match. Make the presenter clip again")
        span = presenter_span(w)
        if span[0] < clip["start"] - .01 or span[1] > clip["end"] + .01:
            errs.append(f"{name}: the presenter is on screen from {span[0]:g} to {span[1]:g}s but the clip covers {clip['start']:g} to {clip['end']:g}s. Make it again")
    return errs


def script_warnings(v: dict, d: dict | None = None) -> list[str]:
    """Not errors: signs that the script is a list of features or has no reason to care. A person decides.
    The headline length and hype-word notes use this advertiser's defaults (advertiser.defaults: rules.md beats ad_defaults.json)."""
    d = d or advertiser.defaults()
    out = []
    for h in (v.get("ad") or {}).get("headlines") or []:
        if len(str(h)) > d["headline_max_chars"]:
            out.append(f"headline '{h}' is {len(str(h))} characters. Most placements cut it after {d['headline_max_chars']}")
    if not d.get("hype_words_allowed"):
        words = " ".join([*all_text(v), *[str(x) for x in (v.get("ad") or {}).get("primary_texts") or []]]).lower()
        hype = sorted({w for w in d.get("hype_words") or [] if re.search(r"\b" + re.escape(w) + r"\b", words)})
        if hype:
            out.append("hype words: " + ", ".join(hype) + ". Say what it does instead (or allow them in rules.md: '- Hype words allowed: yes')")
    for hid, w in variants(v):
        lines = [(s, str(s.get("spoken") or "").strip()) for s in w["scenes"] if s.get("kind") != "cta"]
        lines = [(s, x) for s, x in lines if x and not PLACEHOLDER.search(x)]
        run_, worst = 0, 0
        for _, x in lines:
            run_ = run_ + 1 if len(x.split()) <= 3 else 0
            worst = max(worst, run_)
        name = f"hook {hid}: " if hid else ""
        if worst >= 3:
            out.append(f"{name}{worst} lines in a row are 3 words or shorter. That reads like a feature list. Say what each feature does for the buyer (references/scripts.md)")
        if lines and not re.search(r"\b(you|your|you're|you'll)\b", " ".join(x for _, x in lines), re.I):
            out.append(f"{name}the script never says 'you'. Talk to the buyer")
    return sorted(set(out))


def claim_problems(v: dict, client: Path) -> list[str]:
    """Every price, percent and number on screen must be in advertiser.json (or an old client.json) or brief.json (or video.json allowed_facts)."""
    src = source_text(client) + " " + " ".join(str(x).lower() for x in v.get("allowed_facts", []))
    if not fact_files(client) and not v.get("allowed_facts"):
        return []   # no source to compare: validate says so in its summary
    errs = []
    seen = set()
    for t in all_text(v):
        for num in re.findall(r"\$?\d[\d,]*(?:\.\d+)?%?", t):
            core = num.strip("$%").replace(",", "")
            if core in seen or len(core) == 0:
                continue
            seen.add(core)
            if core.isdigit() and len(core) == 1 and "step" in t.lower():
                continue
            if re.match(r"^\d\.\s", t) and core == t[0]:     # "1. step" list numbers
                continue
            if core not in src.replace(",", ""):
                errs.append(f"the number '{num}' on screen or in the script is not in advertiser.json (or an old client.json) or brief.json. Add it there if it is true, or remove it")
    return errs


def claim_source_state(v: dict, client: Path) -> str:
    if not fact_files(client) and not v.get("allowed_facts"):
        return "SKIPPED the number check: no advertiser.json (or old client.json) or brief.json found"
    return "numbers on screen were compared with advertiser.json (or the old client.json) and brief.json"
CSS = """
*{margin:0;padding:0;box-sizing:border-box}
html,body{width:%(W)dpx;height:%(H)dpx;overflow:hidden;background:#000;font-family:%(font)s}
.fill{position:absolute;left:0;top:0;width:%(W)dpx;height:%(H)dpx;object-fit:cover}
.card{background:linear-gradient(160deg,%(primary)s,%(ink)s)}
.veil{position:absolute;left:0;top:0;width:%(W)dpx;height:%(H)dpx;z-index:2;pointer-events:none}
.v-dark{background:linear-gradient(180deg,rgba(6,10,14,.32) 0%%,rgba(6,10,14,.1) 22%%,rgba(6,10,14,0) 40%%)}
.v-brand{background:linear-gradient(180deg,%(p78)s 0%%,%(p88)s 55%%,%(i92)s 100%%)}
.bar{position:absolute;left:%(sx)dpx;width:150px;height:12px;border-radius:6px;background:%(accent)s;z-index:5;transform-origin:0 50%%}
.ttl{position:absolute;left:%(sx)dpx;top:%(ty)dpx;width:%(sw)dpx;z-index:5;color:#fff;font-weight:900;font-size:%(tfs)dpx;line-height:1.04;
  -webkit-text-stroke:8px #0b0f12;paint-order:stroke fill;text-shadow:0 5px 22px rgba(0,0,0,.5);overflow-wrap:break-word}
.ctasub{position:absolute;left:%(sx)dpx;width:%(sw)dpx;z-index:5;color:#fff;font-weight:800;font-size:%(bfs)dpx;text-align:center}
.btn.c{left:50%%;margin-left:-0px;transform:none}
.ttl em{font-style:normal;color:%(accent)s}
.by{position:absolute;left:%(sx)dpx;top:%(by)dpx;width:%(sw)dpx;z-index:5;color:#fff;font-weight:700;font-size:%(bfs)dpx;opacity:.95}
.cap{position:absolute;left:%(sx)dpx;width:%(sw)dpx;font-size:%(cfs)dpx;z-index:6;display:flex;align-items:flex-end;justify-content:center}
.cap span{display:inline-block;color:#fff;font-weight:900;font-size:inherit;line-height:1.08;text-transform:uppercase;letter-spacing:.01em;
  -webkit-text-stroke:%(cstroke)dpx #0b0f12;paint-order:stroke fill;text-shadow:0 6px 22px rgba(0,0,0,.55);text-align:center;max-width:100%%}
.orb{position:absolute;left:%(orbx)dpx;top:%(orby)dpx;width:900px;height:900px;border-radius:50%%;z-index:1;opacity:.4;background:radial-gradient(circle,%(accent)s 0%%,rgba(0,0,0,0) 68%%)}
.lbl{position:absolute;left:%(sx)dpx;top:%(ly)dpx;z-index:7;background:rgba(255,255,255,.92);color:#111;font-weight:800;font-size:%(lfs)dpx;padding:8px 18px;border-radius:999px}
.logo{position:absolute;left:%(sx)dpx;top:%(lgy)dpx;height:%(lh)dpx;z-index:5}
.ctarow{position:absolute;left:%(sx)dpx;width:%(sw)dpx;z-index:5;display:flex;justify-content:center}
.btnin{background:%(accent)s;color:%(accent_fg)s;font-weight:900;font-size:%(bfs2)dpx;padding:26px 74px;border-radius:999px;box-shadow:0 10px 30px rgba(0,0,0,.35)}
.btn{position:absolute;left:%(sx)dpx;top:%(btny)dpx;z-index:5;background:%(accent)s;color:%(accent_fg)s;font-weight:900;font-size:%(bfs2)dpx;
  padding:28px 60px;border-radius:999px}
.cutbox{position:absolute;left:%(sx)dpx;width:%(sw)dpx;z-index:4}
.cutbox img{width:100%%;height:100%%;object-fit:contain}
.shadow{position:absolute;z-index:3;height:60px;border-radius:50%%;background:radial-gradient(ellipse,rgba(0,0,0,.45) 0%%,rgba(0,0,0,0) 70%%)}
.cap .w{display:inline-block;margin:0 .14em}
.sub{position:absolute;left:%(sx)dpx;top:%(suby)dpx;width:%(sw)dpx;z-index:5;color:#fff;font-weight:700;font-size:%(bfs)dpx}
"""


def rgba(h: str, a: float) -> str:
    h = h.lstrip("#")
    return f"rgba({int(h[0:2], 16)},{int(h[2:4], 16)},{int(h[4:6], 16)},{a})"


def lum(h: str) -> float:
    h = h.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= .03928 else ((c + .055) / 1.055) ** 2.4
    return .2126 * f(r) + .7152 * f(g) + .0722 * f(b)


def esc(t: str) -> str:
    return re.sub(r"\*(.+?)\*", r"<em>\1</em>", html.escape(str(t), quote=True))


def motion_tween(i: str, n: int, t: float, d: float, motion: str, first: bool) -> str:
    dx = 22 if n % 2 == 0 else -22
    if motion == "none":
        return ""
    if motion == "pull_back":
        return f'tl.fromTo("#{i}",{{scale:1.12,x:{dx}}},{{scale:1.04,x:{-dx},duration:{d:g},ease:"none"}},{t:g});'
    if motion == "pan_left":
        return f'tl.fromTo("#{i}",{{scale:1.1,x:44}},{{scale:1.1,x:-44,duration:{d:g},ease:"none"}},{t:g});'
    if motion == "pan_right":
        return f'tl.fromTo("#{i}",{{scale:1.1,x:-44}},{{scale:1.1,x:44,duration:{d:g},ease:"none"}},{t:g});'
    if motion == "parallax":
        return f'tl.fromTo("#{i}",{{scale:1.03,x:{-dx}}},{{scale:1.09,x:{dx},duration:{d:g},ease:"none"}},{t:g});'
    if first:   # the first 2 seconds: a quick settle from a closer shot, then the slow push
        return (f'tl.fromTo("#{i}",{{scale:1.1,x:{-dx}}},{{scale:1.05,x:0,duration:.9,ease:"power2.out"}},{t:g});'
                f'tl.to("#{i}",{{scale:1.13,x:{dx},duration:{max(d - .9, .1):g},ease:"none"}},{t + .9:g});')
    a0, a1 = (1.03, 1.11) if n % 2 == 0 else (1.11, 1.03)
    return f'tl.fromTo("#{i}",{{scale:{a0},x:{-dx}}},{{scale:{a1},x:{dx},duration:{d:g},ease:"none"}},{t:g});'


def build_one(v: dict, root: Path, size: str, out: Path, timing: dict | None = None) -> dict:
    W, H = SIZES[size]
    sx, st, sw, sh = safe_box(size)
    br = v.get("brand", {})
    primary, accent, ink = br.get("primary", "#0f6e7a"), br.get("accent", "#ffb703"), br.get("ink", "#12303a")
    for k, c in (("primary", primary), ("accent", accent), ("ink", ink)):
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", c):
            raise Fail(f"brand {k} '{c}' must look like #0f6e7a")
    L0 = layout_for(size)
    cy, cap_h = L0["cy"], L0["cap_h"]
    vals = dict(W=W, H=H, font=f'"{br.get("font", "Montserrat")}", Arial, sans-serif', primary=primary, accent=accent, ink=ink,
                accent_fg="#101418" if lum(accent) > .35 else "#fff", sx=sx, sw=sw, ty=st + 20, tfs=L0["tfs"],
                by=st + 20 + (560 if size == "9x16" else 470), bfs=40, cy=cy, ch=cap_h, cfs={"9x16": 100, "4x5": 88, "1x1": 78}[size], cstroke={"9x16": 14, "4x5": 12, "1x1": 11}[size], cpv=16, cph=30, cr=26,
                ly=st, lgy=st, lfs=40, lh=90, btny=st + 470, orbx=W - 560, orby=round(H * .30), bfs2=54, suby=st + 640,
                p78=rgba(primary, .72), p88=rgba(primary, .82), i92=rgba(ink, .9))
    assets = out / "assets"
    assets.mkdir(parents=True, exist_ok=True)

    def asset(rel: str) -> str:
        src = root / rel
        dst = assets / src.name
        if not dst.exists() or dst.stat().st_size != src.stat().st_size:
            shutil.copy2(src, dst)
        return f"assets/{src.name}"

    body, tweens, caps = [], [], []
    spans_list = []
    t = 0.0
    scene_bounds = []
    cta_start = None
    for n, s in enumerate(v["scenes"]):
        d = float(s["duration"])
        kind = s.get("kind", "photo")
        i = f"s{n}"
        motion = s.get("motion", "none" if kind == "clip" else "push_slow")
        if s.get("cutout") and motion == "push_slow" and kind in ("card", "cta"):
            motion = "cutout"
        base = f'class="clip fill" data-start="{t:g}" data-duration="{d:g}" data-track-index="1" style="z-index:1"'
        L = layout_for(size, s)
        # A 9:16 picture cropped to 4:5 or 1:1 loses its top and bottom. The skill plans the product in the upper middle, so the wide crops keep the top.
        raw_focus = s.get("focus_" + size) or (s.get("focus", "50% 50%") if size == "9x16" else s.get("focus_wide", {"4x5": "50% 30%", "1x1": "50% 20%"}[size]))
        focus = html.escape(str(raw_focus), quote=True)
        origin = html.escape(str(s.get("origin", raw_focus)), quote=True)
        if kind != "clip" and s.get("media"):
            pic = s.get("media_" + size) or s["media"]
            body.append(f'<img id="{i}" {base.replace(chr(34) + "z-index:1", chr(34) + "z-index:1;object-position:" + focus + ";transform-origin:" + origin)} src="{asset(pic)}" alt="">')
        elif kind == "clip":
            near = base.replace("z-index:1", "z-index:1;transform:scale(1.14);transform-origin:50% 28%") if s.get("closer") else base   # the same clip, cut closer
            body.append(f'<video id="{i}" {near} src="{asset(s["media"])}" data-media-start="{s.get("media_start", 0)}" muted playsinline></video>')
        else:
            body.append(f'<div id="{i}" {base.replace("clip fill", "clip fill card")}></div>')
        veil = s.get("veil", ("dark" if L.get("endcard") else "brand" if kind in ("card", "cta") else "dark") if s.get("media") else "none")
        if veil != "none":
            body.append(f'<div id="v{n}" class="clip veil v-{veil}" data-start="{t:g}" data-duration="{d:g}" data-track-index="1"></div>')
        if s.get("media") or kind == "clip":
            tw = motion_tween(i, n, t, d, "parallax" if motion == "cutout" else motion, n == 0 and motion == "push_slow")
            if tw:
                tweens.append(tw)
        if kind in ("card", "cta") and not L.get("endcard"):
            dx = 22 if n % 2 == 0 else -22
            body.append(f'<div id="o{n}" class="clip orb" data-start="{t:g}" data-duration="{d:g}" data-track-index="1" style="z-index:1"></div>')
            tweens.append(f'tl.fromTo("#o{n}",{{x:{-dx * 5},y:60,scale:.9}},{{x:{dx * 5},y:-120,scale:1.25,duration:{d:g},ease:"none"}},{t:g});')
        if s.get("cutout"):
            top = L["title_bottom"] + 36
            bottom = L["cap_top"] - 50
            hgt = max(bottom - top, 200)
            if kind == "cta":
                top, hgt = L["cut_top"], L["cut_h"]
            body.append(f'<div id="sh{n}" class="clip shadow" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="left:{sx + sw * .2:g}px;width:{sw * .6:g}px;top:{top + hgt - 34}px"></div>')
            body.append(f'<div id="kb{n}" class="clip cutbox" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{top}px;height:{hgt}px"><img id="k{n}" src="{asset(s["cutout"])}" alt=""></div>')
            tweens.append(f'tl.fromTo("#k{n}",{{y:170,scale:.8,opacity:0,rotation:-3}},{{y:0,scale:1.12,opacity:1,rotation:0,duration:.6,ease:"back.out(1.6)"}},{t + .08:g});')
            tweens.append(f'tl.to("#k{n}",{{x:26,y:-14,rotation:5,scale:1.12,duration:{max(d - .7, .2):g},ease:"sine.inOut"}},{t + .68:g});')
            tweens.append(f'tl.fromTo("#sh{n}",{{scaleX:.5,opacity:0}},{{scaleX:1,opacity:1,duration:.6,ease:"power2.out"}},{t + .08:g});')
        if s.get("title"):
            body.append(f'<div id="t{n}" class="clip ttl" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["ty"]}px;font-size:{L["tfs"]}px{";text-align:center" if L.get("endcard") else ""}">{esc(s["title"])}</div>')
            if n == 0:   # the hook words are fully on screen from the very first frame
                body.append(f'<div id="bar{n}" class="clip bar" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["ty"] - 26}px"></div>')
                tweens.append(f'tl.fromTo("#t{n}",{{scale:1.07,y:10}},{{scale:1,y:0,duration:.3,ease:"power3.out"}},{t:g});')
                tweens.append(f'tl.fromTo("#bar{n}",{{scaleX:0}},{{scaleX:1,duration:.4,ease:"power3.out"}},{t:g});')
            else:
                tweens.append(f'tl.fromTo("#t{n}",{{opacity:0,y:30}},{{opacity:1,y:0,duration:.18,ease:"power3.out"}},{t:g});')
        if kind == "testimonial":
            body.append(f'<div id="b{n}" class="clip by" data-start="{t:g}" data-duration="{d:g}" data-track-index="2">{esc("- " + s["name"])}</div>')
        if kind == "cta":
            cta_start = t
            if v.get("logo"):
                body.append(f'<img id="lg{n}" class="clip logo" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{st + (64 if s.get("ai") else 0)}px" src="{asset(v["logo"])}" alt="">')
            if s.get("cutout"):
                body.append(f'<div id="bt{n}" class="clip ctarow" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["btn_y"]}px"><div class="btnin">{esc(s["button"])}</div></div>')
                if s.get("offer"):
                    body.append(f'<div id="of{n}" class="clip ctasub" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["sub_y"]}px;font-size:{L["tfs"] * .52:g}px;-webkit-text-stroke:5px #0b0f12;paint-order:stroke fill;color:{accent}">{esc(s["offer"])}</div>')
                if s.get("sub"):
                    body.append(f'<div id="sb{n}" class="clip ctasub" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["url_y"]}px;font-size:44px;font-weight:900;-webkit-text-stroke:4px #0b0f12;paint-order:stroke fill">{esc(s["sub"])}</div>')
            elif L.get("endcard"):
                body.append(f'<div id="bt{n}" class="clip ctarow" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["btn_y"]}px"><div class="btnin" style="font-size:{L["bfs"]}px;padding:{L["bpad"]}px 74px">{esc(s["button"])}</div></div>')
                if s.get("offer"):
                    body.append(f'<div id="of{n}" class="clip ctasub" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["sub_y"]}px;font-size:{L["tfs"] * .52:g}px;-webkit-text-stroke:5px #0b0f12;paint-order:stroke fill;color:{accent}">{esc(s["offer"])}</div>')
                tweens.append(f'tl.fromTo("#bt{n}",{{y:30,opacity:0}},{{y:0,opacity:1,duration:.35,ease:"back.out(1.5)"}},{t + .25:g});')
            else:
                body.append(f'<div id="bt{n}" class="clip btn" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["title_bottom"] + 44}px">{esc(s["button"])}</div>')
                if s.get("sub"):
                    body.append(f'<div id="sb{n}" class="clip sub" data-start="{t:g}" data-duration="{d:g}" data-track-index="2" style="top:{L["title_bottom"] + 44 + 150}px">{esc(s["sub"])}</div>')
        if s.get("ai"):
            body.append(f'<div id="ai{n}" class="clip lbl" data-start="{t:g}" data-duration="{d:g}" data-track-index="2">{esc(s["ai_label"])}</div>')
        # captions: one group per scene, or several short groups that follow every spoken word
        cs, cd = t + .12, d - .12
        tm = (timing or {}).get(s.get("id")) if timing else None
        words = caption_text(s).split()
        timed = tm["words"] if tm and tm.get("words") and len(tm["words"]) == len(words) else None
        if s.get("caption_from") == "spoken":
            times = timed or words_timing(" ".join(words), cs, t + d - .25)
            groups = caption_chunks(words)
            starts = [max(times[g[0]]["s"] - .04, t) for g in groups]
            ends = starts[1:] + [min(times[-1]["e"] + .35, t + d)]
        else:
            times, groups, starts, ends = timed, [list(range(len(words)))], [cs], [cs + cd]
        capalign = "flex-start" if s.get("cap_at") == "top" else "flex-end"
        for gi, (g, gs, ge) in enumerate(zip(groups, starts, ends)):
            cid = f"c{n}" if len(groups) == 1 else f"c{n}g{gi}"
            if times:
                spans = "".join(f'<span class="w" id="c{n}w{k}">{html.escape(words[k])}</span>' for k in g)
                for k in g:
                    wt = times[k]
                    tweens.append(f'tl.to("#c{n}w{k}",{{color:"{accent}",duration:.06}},{wt["s"]:g});tl.to("#c{n}w{k}",{{color:"#ffffff",duration:.06}},{max(wt["e"] - .02, wt["s"] + .05):g});')
            else:
                spans = esc(caption_text(s))
            fs = min(vals["cfs"], int(sw / (max(len(words[k]) for k in g) * .74)))
            body.append(f'<div id="{cid}" class="clip cap" data-start="{gs:g}" data-duration="{ge - gs:g}" data-track-index="3" style="top:{L["cy"]}px;height:{L["cap_h"]}px;align-items:{capalign};font-size:{fs}px"><span>{spans}</span></div>')
            tweens.append(f'tl.fromTo("#{cid}",{{opacity:0,y:{24 if gi == 0 else 10}}},{{opacity:1,y:0,duration:{.2 if gi == 0 else .08},ease:"power3.out"}},{gs:g});')
            caps.append({"start": round(gs, 3), "end": round(ge, 3), "text": " ".join(words[k] for k in g), "box": {"x": sx, "y": L["cy"], "w": sw, "h": L["cap_h"]}})
        if n:
            scene_bounds.append(round(t, 3))
        spans_list.append([round(t, 3), round(t + d, 3)])
        t += d
    total = round(t, 3)
    page = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width={W}, height={H}">'
            f'<script src="https://cdn.jsdelivr.net/npm/gsap@3.15.0/dist/gsap.min.js"></script><style>{CSS % vals}</style></head><body>'
            f'<div id="root" data-composition-id="main" data-start="0" data-duration="{total:g}" data-width="{W}" data-height="{H}">'
            f'{"".join(body)}</div>'
            f'<script>const tl=gsap.timeline({{paused:true}});{"".join(tweens)}window.__timelines["main"]=tl;tl.seek(0);</script></body></html>')
    (out / "index.html").write_text(page)
    (out / "hyperframes.json").write_text(json.dumps({
        "$schema": "https://hyperframes.heygen.com/schema/hyperframes.json",
        "registry": "https://raw.githubusercontent.com/heygen-com/hyperframes/main/registry",
        "paths": {"blocks": "compositions", "components": "compositions/components", "assets": "assets"},
        "media": {"autoProxy": True}}, indent=2))
    (out / "meta.json").write_text(json.dumps({"id": f"{v['idea']}-{size}", "name": f"{v['idea']}-{size}"}, indent=2))
    L1 = layout_for(size, v["scenes"][0])
    plan = {"idea": v["idea"], "hook": v.get("_hook", ""), "size": size, "width": W, "height": H, "fps": FPS, "duration": total, "length": v.get("length"),
            "captions": caps, "caption_box": {"x": sx, "y": cy, "w": sw, "h": cap_h},
            "title_box": {"x": sx, "y": L1["title_top"], "w": sw, "h": max(L1["title_bottom"] - L1["title_top"], 60)},
            "accent": accent, "scene_bounds": scene_bounds, "cta_start": cta_start,
            "scene_spans": spans_list,
            "scene_boxes": [{"id": s.get("id"), "caption": text_rect(size, s, "caption"), "title": text_rect(size, s, "title"), "key": s.get("key_" + size) or s.get("key")} for s in v["scenes"]],
            "texts": [str(x) for x in all_text({"scenes": v["scenes"], "hooks": []})], "spell_ok": v.get("spell_ok", []),
            "ai_scenes": [s["id"] for s in v["scenes"] if s.get("ai")], "has_audio": bool(v.get("_voice") or v.get("music")),
            "voice_kind": (v.get("voice") or {}).get("kind", "none")}
    (out / "qc-plan.json").write_text(json.dumps(plan, indent=2))
    return plan


def report(errs):
    print("Fix these first:")
    for e in errs:
        print(" -", e)


def prep(a, need_valid=True) -> tuple[dict, Path]:
    vp = Path(a.video).resolve()
    v = load(vp)
    root = vp.parent
    errs = validate(v, root)
    if errs and need_valid:
        report(errs)
        raise SystemExit(1)
    return v, root


def cmd_build(a) -> int:
    v, root = prep(a)
    only_sizes = a.sizes.split(",") if a.sizes else list(SIZES)
    for hid, w in variants(v):
        folder = folder_name(v, hid)
        base = Path(a.out).resolve() / folder if a.out else root / "video" / folder
        timing = load_timing(root, folder)
        for size in only_sizes:
            plan = build_one(w, root, size, base / f"hf-{size}", timing)
            print(f"built  {base / ('hf-' + size)}  {plan['width']}x{plan['height']}  {plan['duration']:g}s  {len(plan['captions'])} captions")
    return 0


def load_timing(root: Path, folder: str) -> dict | None:
    p = root / "voice" / folder / "timing.json"
    if not p.exists():
        return None
    return {ln["scene"]: ln for ln in json.loads(p.read_text())["lines"]}


def cmd_validate(a) -> int:
    vp = Path(a.video).resolve()
    v = load(vp)
    errs = validate(v, vp.parent)
    if errs:
        report(errs)
        return 1
    print("video.json passed: honesty rules, approvals, hooks, captions and length.")
    print(" ", claim_source_state(v, vp.parent))
    ws = advertiser.locate(vp.parent)
    d = advertiser.defaults(ws, advertiser.load(ws, required=False))
    print("  Defaults used:", d["_used"])
    for w in script_warnings(v, d):
        print("  LOOK AT THIS:", w)
    return 0


# ---------- render ----------

def hf_cmd() -> list[str]:
    return shlex.split(os.environ.get("HYPERFRAMES_CMD", "npx --yes hyperframes"))


def run_render(project: Path, out_mp4: Path) -> None:
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = hf_cmd() + ["render", "--quality", "looks", "-o", str(out_mp4)]
    r = subprocess.run(cmd, cwd=project, capture_output=True, text=True)
    if r.returncode != 0 or not out_mp4.exists() or out_mp4.stat().st_size == 0:
        raise Fail("HyperFrames render failed:\n" + (r.stdout + r.stderr)[-1200:])


def mix(silent: Path, voice: Path | None, music: Path | None, music_db: float, total: float, out: Path, comment: str) -> None:
    """Put sound under the picture. Music sits under the voice and ducks when the voice speaks. Loudness is set once, at the end."""
    ff = tool("ffmpeg")
    meta = ["-metadata", f"comment={comment}", "-metadata", "title=ad"]
    if not voice and not music:
        cmd = [ff, "-v", "error", "-y", "-i", str(silent), "-c", "copy", *meta, "-movflags", "+faststart", str(out)]
    else:
        ins, fc = ["-i", str(silent)], []
        k = 1
        vl = ml = None
        if voice:
            ins += ["-i", str(voice)]
            fc.append(f"[{k}:a]apad,atrim=0:{total},aresample=44100,volume=1.0[vo]")
            vl = "vo"
            k += 1
        if music:
            ins += ["-stream_loop", "-1", "-i", str(music)]
            fc.append(f"[{k}:a]atrim=0:{total},aresample=44100,volume={music_db}dB,afade=t=out:st={max(total - 1.2, 0):g}:d=1.2[mu]")
            ml = "mu"
        if vl and ml:
            fc.append(f"[{vl}]asplit=2[vo1][vo2];[{ml}][vo1]sidechaincompress=threshold=0.04:ratio=8:attack=20:release=500[du];[vo2][du]amix=inputs=2:normalize=0[mx]")
            last = "mx"
        else:
            last = vl or ml
        fc.append(f"[{last}]loudnorm=I=-16:TP=-1.5:LRA=9[a]")
        cmd = [ff, "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
               "-t", f"{total:g}", *meta, "-movflags", "+faststart", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        raise Fail("mixing the sound failed: " + r.stderr[-400:])


def cmd_render(a) -> int:
    v, root = prep(a)
    only_sizes = a.sizes.split(",") if a.sizes else list(SIZES)
    only_hooks = a.hooks.split(",") if a.hooks else None
    bad = 0
    for hid, w in variants(v):
        if only_hooks and hid not in only_hooks:
            continue
        folder = folder_name(v, hid)
        base = root / "video" / folder
        timing = load_timing(root, folder)
        vfile = root / "voice" / folder / "voice.wav"
        voice = vfile if vfile.exists() else None
        music = (root / v["music"]) if v.get("music") else None
        w["_voice"] = bool(voice)
        for size in only_sizes:
            proj = base / f"hf-{size}"
            plan = build_one(w, root, size, proj, timing)
            silent = base / f"{size}-silent.mp4"
            run_render(proj, silent)
            mp4 = root / "creative" / folder / f"{size}.mp4"
            mp4.parent.mkdir(parents=True, exist_ok=True)
            labels = ", ".join(plan["ai_scenes"]) or "none"
            comment = f"AI-generated content. Scenes with AI pictures or clips: {labels}. Voice: {plan['voice_kind']}. Made with jah-video-ads."
            mix(silent, voice, music, float(v.get("music_db", -20)), plan["duration"], mp4, comment)
            print(f"render {mp4}")
            r = qc(mp4, plan, a.require_audio)
            bad += print_qc(r)
            (mp4.parent / f"qc-{size}.json").write_text(json.dumps(r, indent=2))
            (mp4.parent / f"qc-plan-{size}.json").write_text(json.dumps(plan, indent=2))
    return 1 if bad else 0


# ---------- checks ----------

def tool(name: str) -> str:
    p = shutil.which(name)
    if not p:
        raise Fail(f"{name} not found. Install ffmpeg (it brings ffprobe).")
    return p


def probe(path: Path) -> dict:
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        raise Fail(f"ffprobe cannot read {path.name}: {r.stderr.strip()[:200]}")
    return json.loads(r.stdout)


def band_white_fraction(path: Path, at: float, box: dict, scale: int = 4) -> float:
    """Share of near-white pixels in a band at time `at`. Text is white."""
    w, h = max(box["w"] // scale, 1), max(box["h"] // scale, 1)
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", f"crop={box['w']}:{box['h']}:{box['x']}:{box['y']},scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    data = r.stdout
    if len(data) < w * h:
        return -1.0
    return sum(1 for b in data[: w * h] if b > 235) / (w * h)


def color_fraction(path: Path, at: float, rgb: tuple, tol: int = 46) -> float:
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=108:-2,format=rgb24", "-f", "rawvideo", "-"], capture_output=True)
    d = r.stdout
    n = len(d) // 3
    if n == 0:
        return -1.0
    hit = sum(1 for i in range(0, n * 3, 3) if abs(d[i] - rgb[0]) < tol and abs(d[i + 1] - rgb[1]) < tol and abs(d[i + 2] - rgb[2]) < tol)
    return hit / n


def mean_luma(path: Path, at: float) -> float:
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{at:.3f}", "-i", str(path), "-frames:v", "1",
                        "-vf", "scale=64:-2,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    return (sum(r.stdout) / len(r.stdout) / 255.0) if r.stdout else -1.0


def gray_frame(path: Path, at: float, w: int = 54, h: int = 96) -> bytes:
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-ss", f"{max(at, 0):.3f}", "-i", str(path), "-frames:v", "1", "-vf", f"scale={w}:{h},format=gray", "-f", "rawvideo", "-"],
                       capture_output=True)
    return r.stdout


def motion_between(path: Path, a: float, b: float) -> float:
    """Mean pixel change, 0 to 255, between two moments. Under about 3 the picture is standing still."""
    x, y = gray_frame(path, a), gray_frame(path, b)
    if not x or len(x) != len(y):
        return 0.0
    return sum(abs(p - q) for p, q in zip(x, y)) / len(x)


def hold_problems(mp4: Path, spans: list) -> tuple[float, list[str]]:
    """The longest stretch with no cut and no clear motion, and what is wrong. A scene of 2.5s or less counts as moving because it cuts soon.
    The first scene is always measured: the first second must move."""
    bad, longest = [], 0.0
    for i, (a, b) in enumerate(spans):
        d = b - a
        if d > MAX_HOLD:
            bad.append(f"scene {i + 1} holds {d:.1f}s with no cut (limit {MAX_HOLD:g}s)")
        if a < 6 and d > HOLD_NEEDS_MOTION:
            bad.append(f"scene {i + 1} holds {d:.1f}s in the first 6 seconds: cut every {HOLD_NEEDS_MOTION:g}s or less")
        if d > HOLD_NEEDS_MOTION or i == 0:
            lo, hi = (a + .05, a + min(.9, d - .1)) if i == 0 else (a + .3, b - .3)
            m = motion_between(mp4, lo, hi)
            if m < MOTION_MIN:
                bad.append(f"scene {i + 1} shows almost no motion ({m:.1f} change, need {MOTION_MIN:g}){' in its first second' if i == 0 else ''}")
                longest = max(longest, d)
        else:
            longest = max(longest, 0.0)
    if not bad:
        longest = max((b - a for a, b in spans), default=0.0)
    return round(longest, 2), bad


def loudness(path: Path):
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-af", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True)
    tail = r.stderr.split("Summary:")[-1]
    i = re.search(r"I:\s+(-?[\d.]+)\s+LUFS", tail)
    p = re.search(r"Peak:\s+(-?[\d.]+)\s+dBFS", tail)
    return (float(i.group(1)) if i else None, float(p.group(1)) if p else None)


def filter_events(path: Path, vf: str, key: str) -> list[str]:
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-vf", vf, "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [ln.strip() for ln in r.stderr.splitlines() if key in ln]


def jump_times(path: Path, level: float = 0.4) -> list[float]:
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostats", "-i", str(path), "-vf", f"select='gt(scene,{level})',showinfo", "-an", "-f", "null", "-"],
                       capture_output=True, text=True)
    return [float(m.group(1)) for m in re.finditer(r"pts_time:([\d.]+)", r.stderr)]


_DICT = None


def dictionary():
    global _DICT
    if _DICT is None:
        _DICT = set()
        for p in ("/usr/share/dict/words", "/usr/share/dict/american-english"):
            if Path(p).exists():
                _DICT = {w.strip().lower() for w in Path(p).read_text(errors="ignore").splitlines()}
                break
    return _DICT


def spelling_problems(texts: list[str], ok_words: list[str]) -> tuple[list[str], int]:
    d = dictionary()
    if not d:
        return [], -1
    ok = {w.lower() for w in ok_words}
    bad, n = [], 0
    for t in texts:
        for w in re.findall(r"[A-Za-z][A-Za-z']+", t.replace("-", " ")):
            lw = w.lower().strip("'")
            if len(lw) <= 2 or lw in ok:
                continue
            n += 1
            stems = {lw, lw[:-2] if lw.endswith("'s") else lw}
            for suf in ("s", "es", "ed", "ing", "ly", "d", "er", "est"):
                if lw.endswith(suf) and len(lw) > len(suf) + 2:
                    stems.add(lw[: -len(suf)])
                    if suf == "ing":
                        stems.add(lw[:-3] + "e")
            if not stems & d:
                bad.append(w)
    return sorted(set(bad)), n


def qc(mp4: Path, plan: dict, require_audio: bool = False) -> dict:
    """Return {checks: [{name, status: pass|fail|skip, detail}]}."""
    out = []
    add = lambda n, s, d: out.append({"name": n, "status": s, "detail": d})
    info = probe(mp4)
    vs = [s for s in info["streams"] if s["codec_type"] == "video"]
    aus = [s for s in info["streams"] if s["codec_type"] == "audio"]
    if not vs:
        add("size", "fail", "no video stream")
        return {"file": mp4.name, "checks": out}
    v0 = vs[0]
    dur = float(info["format"].get("duration", 0))
    ok = (v0["width"], v0["height"]) == (plan["width"], plan["height"])
    add("size", "pass" if ok else "fail", f"{v0['width']}x{v0['height']}, wanted {plan['width']}x{plan['height']}")
    lo, hi = LENGTHS.get(plan.get("length"), (5.0, 33.0))
    ok = lo - .3 <= dur <= hi + .3 and abs(dur - plan["duration"]) <= .5
    add("length", "pass" if ok else "fail", f"{dur:.2f}s (a {plan.get('length')} second ad runs {lo:g} to {hi:g}s, planned {plan['duration']:g}s)")
    num, den = (v0.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    fps = float(num) / float(den or 1)
    add("frame rate", "pass" if 23 <= fps <= 60 else "fail", f"{fps:g} fps")
    caps = plan.get("captions", [])
    if not caps:
        add("captions", "fail", "plan lists 0 captions")
    else:
        missing = []
        for c in caps:
            mid = (c["start"] + c["end"]) / 2
            frac = band_white_fraction(mp4, min(mid, max(dur - .1, 0)), c.get("box") or plan["caption_box"])
            if not .003 <= frac <= .5:
                missing.append(f"{mid:.1f}s")
        add("captions", "fail" if missing else "pass",
            f"no caption text in the caption band at {', '.join(missing)}" if missing else f"caption text found in all {len(caps)} lines")
    # the first second: words on screen, picture not black
    tb = plan.get("title_box")
    if tb:
        f1, f2 = band_white_fraction(mp4, 0.1, tb), band_white_fraction(mp4, 0.9, tb)
        lum0 = mean_luma(mp4, 0.1)
        okf = .003 <= f1 <= .7 and .003 <= f2 <= .7 and lum0 > .04
        add("first second", "pass" if okf else "fail", f"hook words on screen at 0.1s and 0.9s, picture not black" if okf else f"hook words missing or picture dark in the first second (text {f1:.3f}/{f2:.3f}, brightness {lum0:.2f})")
    else:
        add("first second", "skip", "plan has no title box")
    if aus:
        i, p = loudness(mp4)
        if i is None:
            add("loudness", "fail", "could not measure")
        else:
            good = LOUD_MIN <= i <= LOUD_MAX and (p is None or p <= PEAK_MAX)
            add("loudness", "pass" if good else "fail", f"{i} LUFS, peak {p} dBFS (aim {LOUD_MIN:g} to {LOUD_MAX:g} LUFS, peak under {PEAK_MAX:g})")
    elif require_audio:
        add("loudness", "fail", "no audio track and --require-audio was set")
    else:
        add("loudness", "skip", "no audio track. Fine for a silent captioned ad. Not measured, so not a pass")
    black = filter_events(mp4, "blackdetect=d=0.25:pix_th=0.10", "black_start")
    add("black frames", "fail" if black else "pass", f"{len(black)} black stretch(es) of 0.25s or more" if black else "none")
    frozen = filter_events(mp4, "freezedetect=n=-55dB:d=1.5", "freeze_start")
    add("frozen frames", "fail" if frozen else "pass", f"{len(frozen)} still stretch(es) of 1.5s or more" if frozen else "none")
    bounds = plan.get("scene_bounds", [])
    odd = [t for t in jump_times(mp4) if all(abs(t - b) > .15 for b in bounds)]
    add("glitch frames", "fail" if odd else "pass", f"unplanned jumps at {', '.join(f'{t:.2f}s' for t in odd[:5])}" if odd else "no jump outside the planned cuts")
    spans = plan.get("scene_spans")
    if spans:
        longest, bad = hold_problems(mp4, spans)
        add("longest hold", "fail" if bad else "pass", "; ".join(bad[:3]) if bad else f"longest scene {longest:g}s, every long scene moves, the first second moves")
    else:
        add("longest hold", "skip", "plan has no scene times")
    boxes = plan.get("scene_boxes")
    if boxes is not None:
        clash = []
        for bx in boxes:
            if rects_overlap(bx["caption"], bx["title"]):
                clash.append(f"{bx['id']}: caption on headline")
            if bx.get("key") and rects_overlap(bx["caption"], bx["key"]):
                clash.append(f"{bx['id']}: caption on the product's key part")
        add("caption overlap", "fail" if clash else "pass", ", ".join(clash) if clash else "no caption on a headline or on a marked key part (from the planned boxes; you still read the frames)")
    else:
        add("caption overlap", "skip", "plan has no boxes")
    if plan.get("cta_start") is not None:
        acc = plan["accent"].lstrip("#")
        rgb = tuple(int(acc[k:k + 2], 16) for k in (0, 2, 4))
        frac = color_fraction(mp4, max(dur - .5, 0), rgb)
        okc = frac >= .004 and dur - plan["cta_start"] >= 1.9
        add("end card", "pass" if okc else "fail", f"button color found, end card runs {dur - plan['cta_start']:.1f}s" if okc else f"end card missing its button color or shorter than 2s (color share {frac:.4f})")
    else:
        add("end card", "fail", "plan has no call to action scene")
    bad, n = spelling_problems(plan.get("texts", []), plan.get("spell_ok", []))
    if n < 0:
        add("text spelling", "skip", "no dictionary on this computer (/usr/share/dict/words). Read every word yourself")
    else:
        add("text spelling", "fail" if bad else "pass", f"not in the dictionary: {', '.join(bad)}. Fix, or add to spell_ok if it is a brand word" if bad else f"{n} words checked")
    tags = {k.lower(): str(x) for k, x in (info["format"].get("tags") or {}).items()}
    if plan.get("ai_scenes") or plan.get("voice_kind") in ("ai", "placeholder", "clone"):
        has = "ai-generated" in tags.get("comment", "").lower()
        add("AI label in file", "pass" if has else "fail", "AI note is in the file's comment tag" if has else "the file's comment tag does not say AI-generated")
    return {"file": mp4.name, "checks": out}


def print_qc(r: dict) -> int:
    bad = 0
    print(f"checks for {r['file']}")
    for c in r["checks"]:
        print(f"  {c['status'].upper():4} {c['name']}: {c['detail']}")
        bad += c["status"] == "fail"
    return 1 if bad else 0


def cmd_check(a) -> int:
    plan = load(Path(a.plan))
    r = qc(Path(a.video), plan, a.require_audio)
    return print_qc(r)


def cmd_sheet(a) -> int:
    mp4 = Path(a.video).resolve()
    dur = float(probe(mp4)["format"]["duration"])
    n, cols = a.frames, a.cols
    rows = -(-n // cols)
    out = Path(a.out) if a.out else mp4.with_name(mp4.stem + "-sheet.png")
    vf = f"fps={n}/{dur:.3f},scale={a.width}:-2,tile={cols}x{rows}:padding=6:margin=6:color=black"
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", str(mp4), "-vf", vf, "-frames:v", "1", str(out)], capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        raise Fail("could not make the sheet: " + r.stderr[-200:])
    print(f"wrote {out}: {n} frames across {dur:.1f}s. Open it and read every frame: words, faces, product, glitches.")
    return 0


# ---------- launch rows ----------

def cmd_launch(a) -> int:
    vp = Path(a.video).resolve()
    v = load(vp)
    client = Path(a.client).resolve()
    ws = advertiser.locate(client)
    try:
        cj = advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        raise Fail(str(e))
    key = cj.get("client_key") or re.sub(r"[^a-z0-9]+", "-", cj.get("name", "client").lower()).strip("-")
    campaign = a.campaign or f"{key}-{(cj.get('goal') or {}).get('result', 'leads')}".lower().replace(" ", "-")
    ad = v.get("ad", {})
    if not ad.get("primary_texts"):
        raise Fail("video.json ad.primary_texts is empty")
    url = a.url or cj.get("website", "")
    if not url:
        raise Fail("no link: advertiser.json (or an old client.json) has no website. Add it or pass --url")
    sp = ws.file("launch-sheet.json", create_parent=True)
    sheet = json.loads(sp.read_text()) if sp.exists() else []
    mark_ai(v, client)
    vlist = variants(v)
    hook_ids = [h for h, _ in vlist if h]
    new_rows = []
    for hid, w in vlist:
        folder = folder_name(v, hid)
        files = {}
        for size in SIZES:
            f = vp.parent / "creative" / folder / f"{size}.mp4"
            if not f.exists():
                f = client / "creative" / folder / f"{size}.mp4"
            if not f.exists():
                raise Fail(f"creative/{folder}/{size}.mp4 is missing. Render first.")
            qf = f.parent / f"qc-{size}.json"
            if not qf.exists():
                raise Fail(f"no check result for {folder} {size}. Run render (it checks) first.")
            q = json.loads(qf.read_text())
            if any(c["status"] == "fail" for c in q["checks"]):
                raise Fail(f"{folder} {size} failed its checks. Fix it before it goes on the launch sheet.")
            try:
                files[size] = f.relative_to(ws.ads).as_posix()
            except ValueError:
                files[size] = str(f)
        files["video"] = files["4x5"]  # the ad-builder skill sends one main video: the feed cut. The 9x16 is set per placement
        name = f"{v['idea']} | video | {hid or 'v1'}"
        row = {"ad_name": name, "idea": v["idea"], "format": "video", "files": files, "primary_texts": ad.get("primary_texts", []),
               "headlines": ad.get("headlines", []), "descriptions": ad.get("descriptions", []), "cta": cta_enum(ad.get("cta")), "url": url,
               "utm": {"source": "meta", "medium": "paid", "campaign": campaign, "term": a.adset, "content": name}, "approved": False,
               "ai_labels": {"scenes": [s["id"] for s in w["scenes"] if s.get("ai")], "voice": (v.get("voice") or {}).get("kind", "none")},
               "test": {"variable": "hook", "versions": hook_ids, "same_body": True} if hook_ids else None}
        if row["test"] is None:
            del row["test"]
        new_rows.append(row)
    names = {r["ad_name"] for r in new_rows}
    sheet = [r for r in sheet if r.get("ad_name") not in names] + new_rows
    sp.write_text(json.dumps(sheet, indent=2) + "\n")
    for r in new_rows:
        print(f"wrote launch-sheet.json row: {r['ad_name']} (approved: false)")
    print("Nothing is sent to Meta. The ad-builder skill drafts these PAUSED, and the hooks go in one ad set as one test.")
    return 0


# ---------- plan ----------

def fill_template(s: str, vals: dict) -> str:
    def rep(m):
        k = m.group(1)
        return str(vals[k]) if vals.get(k) else FILL_NOTE % k
    return re.sub(r"\{([a-z_0-9]+)\}", rep, s)


def short(s: str, n: int = 38) -> str:
    """On-screen words must be short. A long line is never cut mid-sentence: the plan asks for a short version instead."""
    s = re.sub(r"\s+", " ", s).strip()
    if len(s) <= n or "<<" in s:
        return s
    return FILL_NOTE % ("on-screen words, 5 words or fewer, for: " + s[:40])


def price_words(offer: dict[str, Any]) -> str:
    """The price as people read it: 64 becomes $64. Words such as "Free" stay as they are, and are not said twice."""
    price = str(offer.get("price") or "").strip()
    if price and price.lower() in str(offer.get("what") or "").lower().split():
        return ""
    return f"${price}" if price[:1].isdigit() else price


def cmd_plan(a) -> int:
    fm = json.loads((HERE.parent / "references" / "formats.json").read_text())
    hk = json.loads((HERE.parent / "references" / "hooks.json").read_text())
    if a.format not in fm["formats"]:
        raise Fail(f"format must be one of {', '.join(fm['formats'])}")
    if a.length not in LENGTHS:
        raise Fail("length must be 6, 15 or 30")
    if a.hooks < 2:
        raise Fail("use --hooks 2 or more. Two openings on one body is the smallest test that can teach you something, and the body is made only once")
    brief = load(Path(a.brief))
    idea = next((i for i in brief.get("ideas", []) if i.get("id") == a.idea), None)
    if not idea:
        raise Fail(f"idea '{a.idea}' is not in brief.json")
    if idea.get("status") != "approved" or str(idea.get("format", "")).lower() != "video":
        raise Fail('the idea must have status "approved" and format "video"')
    cp = idea.get("copy") or {}
    if not (idea.get("hook") and idea.get("main_point")):
        raise Fail("the idea needs a hook and a main_point")
    client = Path(a.client).resolve()
    ws = advertiser.locate(client)
    try:
        pick = policy.learned_pick(ws, idea)        # the type and the look come from a picked video winner, never from a table alone
        cj = advertiser.load(ws, required=False)
    except (policy.PickError, advertiser.AdvertiserError) as e:
        raise Fail(str(e))
    offer = cj.get("offer") or {}
    vals = {"hook_spoken": idea["hook"], "hook_on_screen": cp.get("on_image_line", ""), "benefit": idea["main_point"],
            "offer": " ".join(x for x in [offer.get("what", ""), price_words(offer)] if x),
            "deadline": offer.get("deadline", ""), "cta": (cp.get("descriptions") or [""])[0], "cta_short": cp.get("cta", ""),
            "product": cj.get("product") or offer.get("what") or "the product", "place": cj.get("place", "its everyday setting"), "presenter": "a friendly made-up presenter"}
    for kv in a.set or []:
        k, _, val = kv.partition("=")
        vals[k.strip()] = val.strip()
    for k in list(vals):                                  # short forms for on-screen words
        if k + "_short" not in vals and k in ("benefit", "benefit2", "problem", "offer", "fact", "deadline", "setting_line", "step1", "step2", "step3", "cta"):
            vals[k + "_short"] = short(vals[k]) if vals[k] else ""
    vals.setdefault("problem_short", "")
    beats = [b for b in fm["formats"][a.format]["beats"] if a.length in b["lens"]]
    wsum = sum(b["w"] for b in beats)
    durs = [max(1.5 if b["role"] != "cta" else 2.0, round(b["w"] / wsum * a.length * 2) / 2) for b in beats]
    durs[-2 if len(durs) > 1 else -1] += a.length - sum(durs)
    scenes = []
    for b, d in zip(beats, durs):
        mk = {"still": "photo", "real_clip": "clip", "real": "photo", "card": "card", "presenter": "photo", "quote": "testimonial", "cta": "cta"}[b["media"]]
        s = {"id": b["id"], "kind": mk, "duration": d, "shows": "product" if b["role"] in ("product", "proof") and b["media"] == "still" else ("result" if b["role"] in ("before", "after", "result") else "scene"),
             "title": fill_template(b["title"], vals), "caption": short(fill_template(b["spoken"], vals), 88), "spoken": fill_template(b["spoken"], vals)}
        if b["media"] in ("still", "presenter"):
            s["media"] = ""
            s["still_prompt"] = fill_template(b["still"], vals) + ". Composition: vertical 9:16, the product in the upper-middle of the frame (centre about 38 percent from the top), calm empty space in the lower third because captions sit there. Natural light, no text, no logos, no watermark."
            if s["shows"] == "product":
                s["claim"] = FILL_NOTE % "what the product is shown doing, one of the product facts"
        if b["media"] == "presenter":
            s.update(presenter=True, caption_from="spoken")
        if b["media"] == "quote":
            s.update(quote=FILL_NOTE % "the customer's exact words", name=FILL_NOTE % "the customer's name", proof="")
        if b.get("clip"):      # this beat needs real movement: say which route makes it
            s.update(motion_source="ai_clip", clip_route=b["clip"], motion_prompt=FILL_NOTE % "the movement, with the pattern in references/prompts.md")
        if b["media"] == "card" and b["motion"] == "cutout":
            s["cutout"] = ""
        if b["media"] in ("real_clip", "real"):
            s["media"] = ""
        s["motion"] = b["motion"] if b["motion"] != "cutout" else "push_slow"
        if b["media"] == "cta":
            s.update({"title": s["title"] or FILL_NOTE % "end card headline", "button": cp.get("cta") or "Learn More", "sub": cj.get("website", "")})
            s["caption"] = short(fill_template(b["spoken"], vals), 88)
        if b["media"] != "cta" and len(s["spoken"].split()) > MAX_CAP_WORDS:     # too long for one caption: show it in groups
            s["caption_from"] = "spoken"
            s.pop("caption", None)
        said = s["spoken"] if s.get("caption_from") == "spoken" else s.get("caption", "")
        if s["title"] and said and same_words(s["title"], said):      # the headline must add something to the words people hear
            s["title"] = FILL_NOTE % "a headline of 5 words or fewer that does not repeat the spoken line, or leave it empty"
        scenes.append(s)
    scenes[0]["hook"] = True
    hooks = []
    for k in range(max(a.hooks, 0)):
        p = hk["patterns"][k % len(hk["patterns"])]
        h = {"id": f"h{k + 1}", "pattern": p["id"], "picture": FILL_NOTE % f"file path of an approved still or a real photo: {p['picture']}",
             "spoken": idea["hook"] if k == 0 else FILL_NOTE % p["spoken"],
             "on_screen": (cp.get("on_image_line") or FILL_NOTE % p["on_screen"]) if k == 0 else FILL_NOTE % p["on_screen"]}
        hooks.append(h)
    brand = cj.get("brand") or {}
    cols = brand.get("colors") or []
    v = {"idea": idea["id"], "format": a.format, "length": a.length, "learns_from": {"pick": pick["id"], "look": pick.get("look", ""), "why": pick.get("why", "")},
         "brand": {"primary": cols[0] if cols else "#1f3a5f", "accent": cols[1] if len(cols) > 1 else "#f2a900", "ink": "#101820", "font": (brand.get("fonts") or ["Montserrat"])[0]},
         "logo": "", "facts": list(cj.get("product_facts") or []) or [FILL_NOTE % "one true thing about what you sell or do, in plain words"], "voice": {"kind": "none"},
         "scenes": scenes, "hooks": hooks,
         "ad": {"primary_texts": cp.get("primary_texts", []), "headlines": cp.get("headlines", []), "descriptions": cp.get("descriptions", []), "cta": cta_enum(cp.get("cta"))}}
    if a.format == "ugc-presenter":
        v["presenter"] = {"role": "business-presenter", "label": "AI presenter", "likeness": "synthetic", "talking": True, "clips": {}}
    if a.format == "real-customer":
        v["customer"] = {"name": "", "permission": ""}
    out = Path(a.out) if a.out else (ws.file("video/video.json", create_parent=True) if ws.layout == "staged" else Path("video.json"))
    if out.exists() and not a.force:
        raise Fail(f"{out} exists. Use --force to replace it.")
    out.write_text(json.dumps(v, indent=2) + "\n")
    need = len(stills_to_make(v, client))
    own = sum(1 for b in beats if b["media"] in ("real_clip", "real"))
    print(f"wrote {out}: {a.format}, {a.length}s, {len(scenes)} scenes ({', '.join(str(s['duration']) for s in scenes)}), {len(hooks)} hook(s).")
    print(f"Learns from the picked ad '{pick['id']}'" + (f" ({pick['advertiser']})" if pick.get("advertiser") else "") + (f": {pick['look']}" if pick.get("look") else "")
          + ". Copy its structure in words only, never its picture, words, logo or claims.")
    found = policy.photos(ws)
    print(f"Reference photos: {len(found)} in {policy.photos_label(ws)}")
    r = advertiser.rules(ws, cj)
    if r["lines"]:
        print("This advertiser's rules (" + r["source"] + "): " + " | ".join(r["lines"]))
    print("Defaults used:", advertiser.defaults(ws, cj)["_used"])
    print(f"Next: fill every <<fill: ...>> marker, {f'put your own {own} clip(s) or photo(s) in media, ' if own else ''}make {need} still(s) from the reference photos, run cost, then validate. Placeholders block validate on purpose.")
    return 0


# ---------- cost ----------

def stills_to_make(v: dict[str, Any], root: Path) -> list[str]:
    """The stills this plan still needs. Each hook brings its own picture, so it replaces the hook scene's still and is not added
    to it. One presenter still serves every presenter scene. A hook that opens on your own footage needs no still."""
    missing = lambda path: not (path and not str(path).startswith("<<") and (root / str(path)).exists())
    hooks, need = v.get("hooks") or [], []
    for s in v["scenes"]:
        if not s.get("still_prompt") or not missing(s.get("media")):
            continue
        if s.get("presenter"):
            if "presenter" not in need:
                need.append("presenter")
        elif s.get("hook") and hooks:
            need += [f"hook {h['id']}" for h in hooks if missing(h.get("picture"))]
        else:
            need.append(str(s.get("id")))
    return need


def cmd_cost(a) -> int:
    vp = Path(a.video).resolve()
    v = load(vp)
    root = vp.parent
    st = routes.settings()
    rows = []
    reg = {i["id"]: i for i in routes.load_stills(root)["items"]}
    still_route = st["routes"][a.still_route]
    need = stills_to_make(v, root)
    if a.still_route == "still_free":
        rows.append(("stills", len(need), 0.0, f"{len(need)} stills with the free Codex route ({still_route['note'][:40]}...)"))
    else:
        rows.append(("stills", len(need), len(need) * still_route["price"], f"{len(need)} x ${still_route['price']:g} ({still_route['model']})"))
    clips = [s for s in v["scenes"] if s.get("motion_source") == "ai_clip" and not (s.get("kind") == "clip" and s.get("media") and (root / s["media"]).exists())]
    clip_cost, notes = 0.0, []
    for s in clips:
        name = {"draft": "clip_draft", "final": "clip_final"}.get(a.tier) or s.get("clip_route") or "clip"
        if name not in st["routes"] or st["routes"][name]["kind"] != "fal_video":
            raise Fail(f"scene {s.get('id')}: clip_route '{name}' is not an AI clip route")
        r = st["routes"][name]
        secs = r["min_seconds"] if a.tier == "draft" else min(max(math.ceil(s["duration"]), r["min_seconds"]), r["max_seconds"])
        clip_cost += secs * r["price"]
        notes.append(f"{s.get('id')} {secs:g}s x ${r['price']:g} ({r['model']})")
    rows.append(("AI clips", len(clips), clip_cost, "; ".join(notes) or "none"))
    voice_kind = (v.get("voice") or {}).get("route")
    words = sum(len(str(s.get("spoken", "")).split()) for s in v["scenes"])
    hooks_n = max(len(v.get("hooks") or []), 1)
    vr = st["routes"].get(voice_kind or "voice_placeholder")
    if vr and vr.get("price") and str(vr.get("unit", "")).startswith("1000 char"):
        chars = sum(len(str(s.get("spoken", ""))) for s in v["scenes"]) * hooks_n
        rows.append(("voice", hooks_n, chars / 1000 * vr["price"], f"{chars} characters x ${vr['price']:g} per 1,000 ({vr['model']})"))
    elif vr and vr.get("price"):
        secs_v = words / 2.6 * hooks_n
        rows.append(("voice", hooks_n, secs_v / 60 * vr["price"], f"about {secs_v:.0f}s of speech x ${vr['price']:g}/min (estimate)"))
    else:
        rows.append(("voice", hooks_n, 0.0, f"{voice_kind or 'none'}: free"))
    pres = v.get("presenter") or {}
    if pres and pres.get("talking") is not False:
        r = st["routes"][a.presenter_route]
        psecs = []
        for hid, w in variants(v):
            span = presenter_span(w)
            if span and not (pres.get("clips") or {}).get(hid or "main"):
                psecs.append(max(span[1] - span[0], r.get("min_seconds", 0)))
        if psecs:
            rows.append(("presenter", len(psecs), sum(routes.price_for(r, x, None)[0] for x in psecs),
                         f"{len(psecs)} talking clip(s), {sum(psecs):g}s in all x ${r['price']:g} ({r['model']})"))
    expected = sum(r[2] for r in rows)
    redo = st["redo_limit"]
    worst = sum(r[2] * {"stills": redo["still"], "AI clips": 1 + redo["clip"], "presenter": 1 + redo["clip"]}.get(r[0], 1) for r in rows)
    cap = a.cap if a.cap is not None else (routes.ledger(root).get("cap") or st["spend_cap_default"])
    print(f"Cost estimate for {v['idea']} ({a.tier} tier). Nothing is bought by this command.")
    for r in rows:
        print(f"  {r[0]:10} ${r[2]:6.2f}   {r[3]}")
    print(f"  expected ${expected:.2f}   worst case with redos ${worst:.2f}   spend cap ${cap:.2f}")
    if worst > cap:
        print(f"  WARNING: the worst case passes the cap. Cut AI clips, use motion in code, or raise the cap on purpose.")
    (root / "estimate.json").write_text(json.dumps({"tier": a.tier, "rows": [{"step": r[0], "n": r[1], "dollars": round(r[2], 2), "note": r[3]} for r in rows],
                                                   "expected": round(expected, 2), "worst_case": round(worst, 2), "cap": cap, "checked": st["checked"]}, indent=2) + "\n")
    print("Prices come from settings.json (checked " + st["checked"] + "). Each paid command shows its price again and waits for --yes.")
    return 0


# ---------- voice and captions timed to words ----------

def ffdur(p: Path) -> float:
    return float(probe(p)["format"]["duration"])


def words_timing(caption: str, start: float, end: float) -> list[dict]:
    """Word times inside a line. Measured line length, words spread by letters: an estimate, and the file says so."""
    ws = caption.split()
    if not ws:
        return []
    weights = [len(re.sub(r"\W", "", w)) + 1 for w in ws]
    tot = sum(weights)
    t, out = start, []
    for w, k in zip(ws, weights):
        e = t + (end - start) * k / tot
        out.append({"w": w, "s": round(t, 3), "e": round(e, 3)})
        t = e
    return out


def cmd_voice(a) -> int:
    vp = Path(a.video).resolve()
    v = load(vp)
    root = vp.parent
    st = routes.settings()
    env = Path(a.env) if a.env else root / ".env"
    kind = {"voice_placeholder": "placeholder", "own": "own", "voice": "ai", "voice_alt": "ai", "none": "none"}[a.route]
    todo = [(h, w) for h, w in variants(v) if not a.hook or h == a.hook]
    if not todo:
        raise Fail(f"hook '{a.hook}' not found")
    if a.route == "none":
        v["voice"] = {"kind": "none"}
        vp.write_text(json.dumps(v, indent=2) + "\n")
        print("voice: none. Captions carry the ad. Written to video.json.")
        return 0
    if a.route in ("voice", "voice_alt"):
        r = st["routes"][a.route]
        routes.check_shutdown(a.route, r)
        qty = sum(routes.speech_quantity(r, str(s.get("spoken", ""))) if s.get("spoken") else 0 for _, w in todo for s in w["scenes"])
        if qty < 1 and not str(r.get("unit", "")).startswith("1000 char"):
            qty = 1.0
        routes.gate(root, a.route, r, qty, a.price, a.yes, a.cap, f"{len(todo)} voice version(s)")
    total_paid = 0.0
    for hid, w in todo:
        folder = folder_name(v, hid)
        vdir = root / "voice" / folder
        vdir.mkdir(parents=True, exist_ok=True)
        lines, t = [], 0.0
        for s in w["scenes"]:
            d = float(s["duration"])
            if s.get("spoken") and not PLACEHOLDER.search(s["spoken"]):
                lines.append((s, t + (0.1 if t == 0 else 0.15), d))
            t += d
        if not lines:
            raise Fail("no scene has a spoken line to voice")
        total = round(t, 3)
        out_lines = []
        if a.route == "own":
            if not a.file or not Path(a.file).exists():
                raise Fail("--file is needed: your own recording of all the lines, read to the beats of the script")
            subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-i", a.file, "-ar", "44100", "-ac", "1", "-af", "highpass=f=70,loudnorm=I=-16:TP=-1.5:LRA=9", str(vdir / "voice.wav")], check=True)
            gw = json.loads(Path(a.words).read_text()) if a.words else None
            pos = 0
            for s, st_, d in lines:
                cw = caption_text(s).split()
                if gw is not None:
                    seg = gw[pos:pos + len(cw)]
                    if len(seg) != len(cw):
                        raise Fail("words.json has fewer words than the captions. Check the transcript against the script")
                    pos += len(cw)
                    ws_ = [{"w": c, "s": g["s"], "e": g["e"]} for c, g in zip(cw, seg)]
                    out_lines.append({"scene": s["id"], "start": ws_[0]["s"], "end": ws_[-1]["e"], "text": s["spoken"], "words": ws_})
                else:
                    out_lines.append({"scene": s["id"], "start": round(st_, 3), "end": round(st_ + d - .3, 3), "text": s["spoken"], "words": words_timing(caption_text(s), st_, st_ + d - .3)})
            how = "measured from your word times" if gw is not None else "estimated: the whole recording is assumed to follow the scene starts. Give --words for exact timing"
        else:
            ins, fc, labels = [], [], []
            for k, (s, st_, d) in enumerate(lines):
                f = vdir / f"{s['id']}.wav"
                total_paid += routes.tts(root, a.route, s["spoken"], f, a.voice, a.yes, a.cap, a.price, env, gated=True)
                dur = ffdur(f)
                if dur > d - .3:
                    raise Fail(f"the line for scene '{s['id']}' is {dur:.1f}s but the scene is {d:g}s. Shorten the words or lengthen the scene")
                ins += ["-i", str(f)]
                fc.append(f"[{k}:a]adelay={int(st_ * 1000)}|{int(st_ * 1000)},apad[a{k}]")
                labels.append(f"[a{k}]")
                out_lines.append({"scene": s["id"], "start": round(st_, 3), "end": round(st_ + dur, 3), "text": s["spoken"], "words": words_timing(caption_text(s), st_, st_ + dur), "file": str(f.relative_to(root))})
            fc.append("".join(labels) + f"amix=inputs={len(labels)}:normalize=0,atrim=0:{total:g}[o]")
            r_ = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), "-map", "[o]", "-ar", "44100", str(vdir / "voice.wav")], capture_output=True, text=True)
            if r_.returncode != 0:
                raise Fail("could not join the voice lines: " + r_.stderr[-300:])
            how = "line lengths measured, word times estimated by letters inside each line"
        (vdir / "timing.json").write_text(json.dumps({"kind": kind, "timing": how, "placeholder": kind == "placeholder", "lines": out_lines}, indent=2))
        print(f"voice {folder}: {len(out_lines)} lines, {kind}. Timing: {how}.")
    if a.route in ("voice", "voice_alt"):
        rr = st["routes"][a.route]
        qty2 = sum(routes.speech_quantity(rr, str(s_.get("spoken", ""))) if s_.get("spoken") else 0 for _, w_ in todo for s_ in w_["scenes"])
        routes.record(root, a.route, routes.price_for(rr, max(qty2, 1.0) if not str(rr.get("unit", "")).startswith("1000 char") else qty2, a.price)[0], f"voice lines for {len(todo)} version(s)")
    v["voice"] = {**(v.get("voice") or {}), "kind": kind, "route": a.route}
    vp.write_text(json.dumps(v, indent=2) + "\n")
    if kind == "placeholder":
        print("PLACEHOLDER voice: for timing only. It is a computer voice. Do not publish it. Replace it with your own recording or a paid AI voice, then render again.")
    if kind == "ai":
        print("AI voice: label it in the ad text or caption. Both ElevenLabs and OpenAI ask you to say clearly that the voice is AI.")
    return 0


# ---------- cutout ----------

def cmd_cutout(a) -> int:
    """Cut a product out of a clean studio photo on a white background. The white that touches the edge is removed; white INSIDE the
    product (a dial face, a label) stays. Standard library plus ffmpeg."""
    from collections import deque
    src = Path(a.image)
    if not src.exists():
        raise Fail(f"{src} not found")
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    info = probe(src)
    W, H = int(info["streams"][0]["width"]), int(info["streams"][0]["height"])
    raw = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", str(src), "-vf", "format=rgba", "-f", "rawvideo", "-"], capture_output=True).stdout
    if len(raw) != W * H * 4:
        raise Fail("could not read the picture")
    px = bytearray(raw)
    lim = int(a.threshold)

    def bg(k: int) -> bool:
        return px[k] >= lim and px[k + 1] >= lim and px[k + 2] >= lim

    seen = bytearray(W * H)
    q = deque()
    for x in range(W):
        for y in (0, H - 1):
            if bg((y * W + x) * 4):
                q.append((x, y))
                seen[y * W + x] = 1
    for y in range(H):
        for x in (0, W - 1):
            if bg((y * W + x) * 4) and not seen[y * W + x]:
                q.append((x, y))
                seen[y * W + x] = 1
    while q:
        x, y = q.popleft()
        for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
            if 0 <= nx < W and 0 <= ny < H and not seen[ny * W + nx] and bg((ny * W + nx) * 4):
                seen[ny * W + nx] = 1
                q.append((nx, ny))
    cleared = 0
    for p in range(W * H):
        if seen[p]:
            px[p * 4 + 3] = 0
            cleared += 1
    # soften the edge: a product pixel that touches the removed area gets half see-through
    for y in range(1, H - 1):
        row = y * W
        for x in range(1, W - 1):
            p = row + x
            if not seen[p] and (seen[p - 1] or seen[p + 1] or seen[p - W] or seen[p + W]):
                px[p * 4 + 3] = 140
    share = cleared / (W * H)
    if not .15 <= share <= .93:
        raise Fail(f"the cut-out did not work: {share:.0%} of the picture was removed. Use a clean studio photo on plain white, or change --threshold")
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgba", "-s", f"{W}x{H}", "-i", "-",
                        "-vf", "crop=iw:ih", "-frames:v", "1", str(out)], input=bytes(px), capture_output=True)
    if r.returncode != 0 or not out.exists():
        raise Fail("could not write the cut-out: " + r.stderr[-200:].decode("utf-8", "replace"))
    print(f"wrote {out}: {share:.0%} removed. Open it on a dark color and look at the edges before use.")
    return 0


# ---------- stills, clips, spend: thin wrappers ----------

def cmd_still(a) -> int:
    c = Path(a.client).resolve()
    env = Path(a.env) if a.env else c / ".env"
    if a.action == "add":
        it = routes.register_still(c, a.id, a.file, a.ref or [], a.prompt or "", a.route, a.person_ref, a.permission or "", a.person)
        print(f"registered still '{a.id}', attempt {it['attempt']} of {routes.settings()['redo_limit']['still']}. Next: still check")
    elif a.action == "make":
        return routes.make_still(c, a.id, a.route, a.ref or [], a.prompt or "", a.aspect, a.yes, a.cap, a.price, env, a.person_ref, a.permission or "",
                                 a.person, a.send_photo_ok)
    elif a.action == "check":
        out = routes.likeness_sheet(c, a.id)
        print(f"wrote {out}: the reference photos on the left, the new still on the right.")
        print("Look at it. Compare: " + ", ".join(routes.LIKENESS_ITEMS) + ". Then: still approve --by <your name> --all-pass, or still reject --reason ...")
    elif a.action == "approve":
        passed = routes.LIKENESS_ITEMS if a.all_pass else (a.passed.split(",") if a.passed else [])
        routes.approve_still(c, a.id, a.by or "", passed, a.note or "")
        print(f"approved '{a.id}' by {a.by}")
    elif a.action == "reject":
        routes.reject_still(c, a.id, a.reason or "")
    elif a.action == "list":
        for it in routes.load_stills(c)["items"]:
            print(f"{it['id']:12} {it['status']:9} attempt {it['attempt']}  {it['file']}  approved by: {it.get('approved_by') or '-'}")
    return 0


def cmd_clip(a) -> int:
    c = Path(a.client).resolve()
    env = Path(a.env) if a.env else c / ".env"
    if a.action == "make":
        return routes.make_clip(c, a.route, a.still, a.prompt, a.seconds, a.out, a.yes, a.cap, a.price, env)
    if a.action == "approve":
        routes.approve_clip(c, a.file or "", a.by or a.approved_by or "")
        print(f"approved {a.file} by {a.by or a.approved_by}")
        return 0
    routes.manual_clip(c, a.file, a.made_with, a.still or "", a.label or AI_LABEL_DEFAULT, a.approved_by or a.by or "")
    print(f"registered {a.file} ({a.made_with}). AI clips stay labeled on screen.")
    return 0


def cmd_presenter(a) -> int:
    """Cut the voice to the part where the presenter is on screen, make one talking clip from it, and write it into video.json."""
    vp = Path(a.video).resolve()
    v = load(vp)
    root = vp.parent
    pres = v.get("presenter")
    if not pres:
        raise Fail("this video has no presenter block")
    who = policy.presenter_problems(pres, root, root, str(v.get("format") or ""))
    if who:
        raise Fail(who[0])
    todo = [(h, w) for h, w in variants(v) if (not a.hook or h == a.hook) and presenter_span(w)]
    if not todo:
        raise Fail("no scene has the presenter on screen" + (f" in hook '{a.hook}'" if a.hook else ""))
    if len(todo) > 1:
        raise Fail("make one hook at a time, so you can look before you buy the next: --hook " + " or ".join(h for h, _ in todo))
    hid, w = todo[0]
    folder = folder_name(v, hid)
    voice = root / "voice" / folder / "voice.wav"
    if not voice.exists():
        raise Fail(f"make the voice first: voice {vp.name} --route own or --route voice")
    meta = json.loads((voice.parent / "timing.json").read_text())
    if meta.get("placeholder"):
        raise Fail("the voice is the free placeholder. Replace it first: a presenter clip made from it would be wasted money")
    need = routes.route(a.route)["min_seconds"]
    total = routes.audio_seconds(voice)
    start, end = presenter_span(w)
    if end - start < need:                      # the tool needs a longest-enough voice: take a little more on either side
        end = min(total, start + need)
        start = max(0.0, end - need)
    part = voice.parent / "presenter.wav"
    subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-ss", f"{start:g}", "-t", f"{end - start:g}", "-i", str(voice), "-af", f"apad=whole_dur={end - start:g}", "-ar", "44100", "-ac", "1", str(part)], check=True)
    out = f"clips/presenter-{hid or 'main'}.mp4"
    routes.make_presenter(root, a.still, str(part.relative_to(root)), out, a.yes, a.cap, a.price, Path(a.env) if a.env else root / ".env", a.route)
    pres.setdefault("clips", {})[hid or "main"] = {"file": out, "start": round(start, 3), "end": round(end, 3), "voice_sha": sha(voice), "still": a.still}
    vp.write_text(json.dumps(v, indent=2) + "\n")
    print(f"written into {vp.name}: every presenter scene{' of hook ' + hid if hid else ''} now uses the talking clip.")
    return 0


def cmd_spend(a) -> int:
    c = Path(a.client).resolve()
    if a.action == "cap":
        routes.set_cap(c, float(a.value))
        print(f"cap set to ${float(a.value):.2f}")
    elif a.action == "add":
        routes.spend_add(c, a.value, float(a.amount), a.what or "manual")
        print("recorded")
    led = routes.ledger(c)
    print(f"spent ${routes.total_spent(led):.2f}; cap {('$%.2f' % led['cap']) if led.get('cap') is not None else 'not set (default $%.2f)' % routes.settings()['spend_cap_default']}")
    for x in led["spent"]:
        print(f"  {x['at']}  {x['route']:12} ${x['amount']:.2f}  {x['what']}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    def money(sp):
        sp.add_argument("--yes", action="store_true", help="say yes to the price shown")
        sp.add_argument("--cap", type=float, help="spend cap in dollars for this work folder")
        sp.add_argument("--price", type=float, help="unit price, only when the route has no confirmed price")
        sp.add_argument("--env", help="path of the .env file (default: .env next to video.json or in --client)")

    sp = sub.add_parser("plan")
    sp.add_argument("brief")
    sp.add_argument("--idea", required=True)
    sp.add_argument("--format", default="product-demo")
    sp.add_argument("--length", type=int, default=15)
    sp.add_argument("--hooks", type=int, default=3)
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the advertiser or video work folder")
    sp.add_argument("--set", action="append", help="fill a plan word, for example --set problem='...'")
    sp.add_argument("--out", help="where to write the plan (default video.json here; in a staged folder 2-creative/<batch>/video/video.json)")
    sp.add_argument("--force", action="store_true")
    sp = sub.add_parser("new", help="same as plan with the defaults")
    sp.add_argument("brief")
    sp.add_argument("--idea", required=True)
    sp.add_argument("--out", default="video.json")
    sp.add_argument("--force", action="store_true")
    for n in ("validate", "cost"):
        sp = sub.add_parser(n)
        sp.add_argument("video")
        if n == "cost":
            sp.add_argument("--tier", choices=["draft", "default", "final"], default="default")
            sp.add_argument("--still-route", default="still", dest="still_route")
            sp.add_argument("--presenter-route", default="presenter", dest="presenter_route", choices=["presenter", "presenter_backup", "presenter_alt"])
            sp.add_argument("--cap", type=float)
    for n in ("build", "render"):
        sp = sub.add_parser(n)
        sp.add_argument("video")
        sp.add_argument("--out")
        sp.add_argument("--sizes", help="for example 9x16,4x5")
        if n == "render":
            sp.add_argument("--hooks", help="for example h1,h2")
            sp.add_argument("--require-audio", action="store_true")
    sp = sub.add_parser("launch")
    sp.add_argument("video")
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the advertiser or video work folder")
    sp.add_argument("--campaign")
    sp.add_argument("--adset", default="ADSET-TBD", help="utm_term: the ad set name. The ad-builder skill fills it when it picks the ad set")
    sp.add_argument("--url")
    sp = sub.add_parser("check")
    sp.add_argument("video")
    sp.add_argument("--plan", required=True, help="qc-plan.json written by build")
    sp.add_argument("--require-audio", action="store_true")
    sp = sub.add_parser("sheet")
    sp.add_argument("video")
    sp.add_argument("--frames", type=int, default=12)
    sp.add_argument("--cols", type=int, default=6)
    sp.add_argument("--width", type=int, default=270)
    sp.add_argument("--out")
    sp = sub.add_parser("voice")
    sp.add_argument("video")
    sp.add_argument("--route", required=True, choices=["voice_placeholder", "own", "voice", "voice_alt", "none"])
    sp.add_argument("--hook")
    sp.add_argument("--file", help="own recording (route own)")
    sp.add_argument("--words", help="word times json from your transcript: [{w,s,e}]")
    sp.add_argument("--voice", help="voice name (OpenAI) or voice id (ElevenLabs)")
    money(sp)
    sp = sub.add_parser("cutout")
    sp.add_argument("--image", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--threshold", default="165", help="how white the background is (0 to 255)")
    sp = sub.add_parser("still")
    sp.add_argument("action", choices=["add", "make", "check", "approve", "reject", "list"])
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the advertiser or video work folder")
    sp.add_argument("--id")
    sp.add_argument("--file")
    sp.add_argument("--ref", action="append")
    sp.add_argument("--prompt")
    sp.add_argument("--route", default="still", help="still (default paid), still_backup, still_alt, still_free (Codex, you run it)")
    sp.add_argument("--aspect", default="9:16")
    sp.add_argument("--person-ref", action="store_true", help="a reference shows a real person")
    sp.add_argument("--person", default="", help="the real person in the reference, as named in advertiser.json people")
    sp.add_argument("--permission", help="that person's written permission file (only when they are not listed, or rules.md asks for one)")
    sp.add_argument("--send-photo-ok", action="store_true", help="that person said yes, once, to their photo going to the image service")
    sp.add_argument("--by")
    sp.add_argument("--all-pass", action="store_true")
    sp.add_argument("--passed")
    sp.add_argument("--note")
    sp.add_argument("--reason")
    money(sp)
    sp = sub.add_parser("clip")
    sp.add_argument("action", choices=["make", "add", "approve"])
    sp.add_argument("--by", help="the person who watched the clip (approve)")
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the advertiser or video work folder")
    sp.add_argument("--route", default="clip", help="clip_draft, clip, clip_ref, clip_final or clip_backup")
    sp.add_argument("--still")
    sp.add_argument("--prompt")
    sp.add_argument("--seconds", type=int, default=5)
    sp.add_argument("--out")
    sp.add_argument("--file")
    sp.add_argument("--made-with", default="own", choices=["own", "higgsfield", "heygen", "other-ai"])
    sp.add_argument("--label")
    sp.add_argument("--approved-by")
    money(sp)
    sp = sub.add_parser("presenter", help="make the talking presenter clip from an approved still and the finished voice")
    sp.add_argument("video")
    sp.add_argument("--still", required=True, help="id of the approved presenter still")
    sp.add_argument("--hook", help="which hook version, for example h1")
    sp.add_argument("--route", default="presenter", choices=["presenter", "presenter_backup", "presenter_alt"])
    money(sp)
    sp = sub.add_parser("choose", help="pick the ad type, tool and price from the offer, product, industry and audience")
    choose.add_arguments(sp)
    finished.add_parser(sub)
    sp = sub.add_parser("spend")
    sp.add_argument("action", choices=["show", "cap", "add"])
    sp.add_argument("value", nargs="?")
    sp.add_argument("amount", nargs="?")
    sp.add_argument("--what")
    sp.add_argument("--client", "--folder", dest="client", default=".", help="the advertiser or video work folder")
    a = ap.parse_args(argv)
    if a.cmd == "new":
        a.format, a.length, a.hooks, a.client, a.set = "product-demo", 15, 3, ".", None
        a.cmd = "plan"
    fn = {"plan": cmd_plan, "validate": cmd_validate, "cost": cmd_cost, "build": cmd_build, "render": cmd_render, "check": cmd_check, "sheet": cmd_sheet,
          "launch": cmd_launch, "voice": cmd_voice, "cutout": cmd_cutout, "still": cmd_still, "clip": cmd_clip, "presenter": cmd_presenter, "spend": cmd_spend, "choose": choose.cmd_choose,
          "finished": finished.cmd_finished}[a.cmd]
    try:
        return fn(a)
    except (Fail, routes.Stop, choose.Stop, finished.Stop, advertiser.AdvertiserError, policy.PickError, KeyError, ValueError, RuntimeError) as e:
        print("STOP:", e, file=sys.stderr)
        return 1
    except subprocess.CalledProcessError as e:
        print("STOP: a tool failed:", e, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
