#!/usr/bin/env python3
"""Check brief.json before anyone approves it. Exit 0 = pass, 1 = at least one error.

Checks: the offer score, the number and shape of ideas, that every idea learns from a picked ad, copy counts,
duplicates, claims that are in none of the advertiser's facts, fake deadlines, words the advertiser banned,
copied competitor wording. Length, on-image words, hype words and dashes are defaults (a note), read from
ad_defaults.json with this advertiser's rules.md changes on top. The honesty checks cannot be switched off.

Usage:
  python3 validate_brief.py [brief.json] [--folder DIR] [--client client.json] [--ads research/ads-raw.json]
Options: --max-headline N (beats the default for this run)  --strict (warnings fail, notes never do)
         --require-proposed (every status must be proposed)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date as _date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402

STATUSES = ("proposed", "approved", "change", "dropped")
FORMATS = ("static", "video")
ROUTE_HINTS = ("photoshoot", "native", "card")
RULE_SOURCES = ("advertiser", "client", "ours")
PARTS = ("clear_result", "proof", "low_risk", "reason_to_act_now")
STRUCTURE_KEYS = ("shape", "hook_position", "subject_position", "text_share", "background")
MIN_IDEAS, MAX_IDEAS = 8, 10
COPY_COUNTS = {"primary_texts": 3, "headlines": 3, "descriptions": 2}
OWN_PICK = ("ours", "our own", "own", "us", "mine", "me")  # how picked.md marks one of your own past ads (the research skill writes "ours")
COPY_GRAM = 6              # six words in a row copied from a competitor ad is a copy
DUP_SIMILARITY = 0.8
WINNER_SHARE = 0.4         # post text under 40% of the picked winners' length gets a note
WINNER_MIN_CHARS = 200     # only when the winners write at least this much
NOTE = "NOTE: "
DASHES = (chr(0x2014), chr(0x2013), " - ")
SUPERLATIVE = re.compile(r"(?<!\w)(best|#1|number one|top[- ]rated|award[- ]winning|leading|most trusted|world[- ]class)(?!\w)", re.I)
# Urgency words and dates, in one place. DAY_TIED words are true only on the day the ad is seen; an ad runs for many
# days, so they fail in every case (name the date instead). GENERAL words pass when a deadline is on file; with no
# deadline they pass only when the whole phrase is in offer.reason_to_act (a true limit the advertiser wrote down).
WEEKDAYS = r"(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
MONTHS = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
SPAN = r"(?:days?|hours?|nights?|weeks?)"
DEADLINE_WORDS = r"(?:ends?|ending|closes?|close|closing|until|by|before|deadline|last day|expires?)"
DAY_TIED_WORDS = (
    r"today", r"tonight", r"tomorrow", rf"\d+ {SPAN} (?:left|to go)", r"last day", r"last chance today",
    rf"(?:ends?|ending|closes?|close|closing|expires?|goes up|is gone|are gone|over|starts?|opens?) in (?:just |only )?\d+ {SPAN}",
    r"in (?:just |only )?\d+ hours?",
    r"(?:this|next) (?:week|weekend|month|year)", r"by the end of (?:the )?(?:day|week|month|year)",
    rf"(?:ends?|until|by|closes?|before) {WEEKDAYS}", rf"this {WEEKDAYS}",
)
GENERAL_WORDS = (
    r"ends? soon", r"last chance", r"limited[- ]time", r"hurry", r"expires?", r"before it closes", r"doors close",
    r"only \d+ (?:spots?|slots?|seats?|left|appointments?|openings?)", r"while (?:supplies|spots|slots|seats) last",
    r"act now", r"don'?t miss", r"offer ends", rf"until {MONTHS} \d+", rf"by {MONTHS} \d+",
)
DAY_TIED = re.compile(r"\b(?:" + "|".join(DAY_TIED_WORDS) + r")\b", re.I)
URGENCY = re.compile(r"\b(?:" + "|".join(DAY_TIED_WORDS + GENERAL_WORDS) + r")\b", re.I)
DEADLINE_WORD = re.compile(rf"\b{DEADLINE_WORDS}\b", re.I)
MONTH_NUM = {m: i for i, m in enumerate(("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"), 1)}
# Dates: 2027-01-15 | 15 January 2027, 15 Jan | January 15, 2027, Jan 15 | 1/15/2027
DATE_TEXT = re.compile(
    rf"\b(?:(\d{{4}})-(\d{{1,2}})-(\d{{1,2}})"
    rf"|(\d{{1,2}})(?:st|nd|rd|th)? ({MONTHS})\.?(?:,? (\d{{4}}))?"
    rf"|({MONTHS})\.? (\d{{1,2}})(?:st|nd|rd|th)?(?:,? (\d{{4}}))?"
    rf"|(\d{{1,2}})/(\d{{1,2}})/(\d{{4}}))\b", re.I)
# A slash date with no year counts only right after a deadline word ("Ends 12/31"), so "3/4 of patients" is not a date.
SLASH_NEAR_DEADLINE = re.compile(rf"\b{DEADLINE_WORDS}:?\s+(?:on\s+)?(\d{{1,2}})/(\d{{1,2}})\b(?!/\d)", re.I)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+|\n+")
CLAIM_NUM = re.compile(r"(\$\s?\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s?(?:%|percent|\+?\s?(?:years?|yrs|reviews?|stars?|[- ]star|patients?|customers?|clients?|families|members|students|subscribers|users|homes)))", re.I)
MONEY = re.compile(r"\$\s?\d")
RULE_LEAD = re.compile(r"^\s*(never say|do not say|don'?t say|never use|do not use|don'?t use|avoid|no|never show|do not show|don'?t show|never mention|do not mention)\b[:\s]*(.+)$", re.I)
SWITCH_LINE = re.compile(r"^[^:]{3,60}:\s*(yes|no|on|off|true|false|-?\d[\d.]*)\b", re.I)


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (s or "").lower())


def offer_pool(client: dict) -> str:
    """The claim words in the facts file alone. Used when no folder is given (claim_pool adds the sheets)."""
    o = client.get("offer") or {}
    parts = [str(o.get(k) or "") for k in ("what", "result", "price", "deadline", "reason_to_act", "guarantee")]
    parts += [str(p) for p in (o.get("proof") or [])] + [str(f) for f in (client.get("facts") or [])]
    return " ".join(parts).lower().replace(",", "")


def rule_lines(adv: dict, ws: advertiser.Workspace | None = None) -> list[str]:
    """The advertiser's plain rules: advertiser.json rules plus rules.md lines, without the switch lines a script reads."""
    if ws is None:
        return [str(r) for r in adv.get("rules") or []]
    return [ln for ln in advertiser.rules(ws, adv)["lines"] if not SWITCH_LINE.match(ln)]


def banned_terms(client: dict, lines: list[str] | None = None) -> tuple[list[tuple[str, str]], list[str]]:
    """Turn rules like 'Never say painless' into (term, rule) pairs. Return also the rules a script cannot check."""
    terms, unchecked = [], []
    for rule in (lines if lines is not None else client.get("rules") or []):
        m = RULE_LEAD.match(str(rule))
        if not m:
            unchecked.append(str(rule))
            continue
        rest = re.sub(r"[\"“”'’]", "", m.group(2)).strip().rstrip(".")
        for t in re.split(r",|\bor\b|\band\b(?! after)", rest):
            t = t.strip().lower()
            if len(t) >= 3:
                terms.append((t, str(rule)))
    return terms, unchecked


def idea_texts(idea: dict) -> list[tuple[str, str]]:
    c = idea.get("copy") or {}
    out = [("hook", str(idea.get("hook") or "")), ("main_point", str(idea.get("main_point") or "")),
           ("on_image_line", str(c.get("on_image_line") or "")), ("cta", str(c.get("cta") or ""))]
    for key in COPY_COUNTS:
        for i, t in enumerate(c.get(key) or [], 1):
            out.append((f"{key[:-1]} {i}", str(t)))
    return out


def jaccard(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


def match_pick(picks: list[dict], lf) -> dict | None:
    """The pick a learns_from points at, from a list of picks (the same rule as advertiser.find_pick)."""
    if not isinstance(lf, dict):
        return None
    want_id = re.sub(r"[^a-z0-9]+", "-", str(lf.get("pick") or "").lower()).strip("-")
    want_ad = str(lf.get("ad_id") or lf.get("ad_archive_id") or "").strip()
    for p in picks:
        if (want_id and p.get("id") == want_id) or (want_ad and str(p.get("ad_id", "")).strip() == want_ad):
            return p
    return None


def dates_in(text: str) -> list[tuple[int | None, int, int, str]]:
    """Every date written in the text: (year or None, month, day, the words)."""
    out = []
    for m in DATE_TEXT.finditer(text or ""):
        g = m.groups()
        try:
            if g[0]:
                y, mo, d = int(g[0]), int(g[1]), int(g[2])
            elif g[3]:
                y, mo, d = (int(g[5]) if g[5] else None), MONTH_NUM[g[4].lower()[:3]], int(g[3])
            elif g[6]:
                y, mo, d = (int(g[8]) if g[8] else None), MONTH_NUM[g[6].lower()[:3]], int(g[7])
            else:
                y, mo, d = int(g[11]), int(g[9]), int(g[10])
            _date(y or 2000, mo, d)
        except (ValueError, KeyError):
            continue
        out.append((y, mo, d, m.group(0)))
    for m in SLASH_NEAR_DEADLINE.finditer(text or ""):
        try:
            mo, d = int(m.group(1)), int(m.group(2))
            _date(2000, mo, d)
        except ValueError:
            continue
        out.append((None, mo, d, f"{mo}/{d}"))
    return out


def sentences(text: str) -> list[str]:
    return [x for x in SENTENCE_END.split(text or "") if x.strip()]


def deadline_date(deadline: str, today: _date) -> _date | None:
    """The deadline as a date, or None when it is words (for example 'when the 20 seats are gone').
    A date with no year is the next time that day comes round."""
    found = dates_in(deadline)
    if len(found) != 1:
        return None
    y, mo, d, _ = found[0]
    if y:
        return _date(y, mo, d)
    this = _date(today.year, mo, d)
    return this if this >= today else _date(today.year + 1, mo, d)


def urgency_errors(tag: str, texts: list[str], deadline: str, dl: _date | None, reason_to_act: str, pool: str) -> list[str]:
    """Every urgency phrase and every deadline date in an idea's copy. Honesty: never switched off."""
    errs: list[str] = []
    allowed = (reason_to_act or "").lower()
    name_it = f" ({dl.strftime('%B')} {dl.day})" if dl else ""
    seen: set[str] = set()
    for t in texts:
        for m in URGENCY.finditer(t):
            phrase = m.group(0).lower()
            if phrase in seen:
                continue
            seen.add(phrase)
            if DAY_TIED.fullmatch(phrase):
                errs.append(f"idea {tag}: {m.group(0)!r} is only true on the day the ad is seen, and an ad runs for many days. "
                            f"Name the date instead{name_it}")
            elif not deadline and phrase not in allowed:
                errs.append(f"idea {tag}: {m.group(0)!r} is a deadline or limit, but offer.deadline is empty and offer.reason_to_act "
                            "does not say it. No fake deadline")
        for sent in sentences(t):
            near = DEADLINE_WORD.search(sent)
            for y, mo, dd, said in dates_in(sent):
                if dl is not None and (mo, dd) == (dl.month, dl.day) and (y is None or y == dl.year):
                    continue
                if near:
                    if dl is None and said.lower() in allowed:
                        continue
                    want = f"the deadline on file ({dl.isoformat()})" if dl else "on file: offer.deadline is empty"
                    errs.append(f"idea {tag}: {said!r} is used as a deadline but is not {want}. No fake deadline")
                elif said.lower().replace(",", "") not in pool:
                    errs.append(f"idea {tag}: the date {said!r} is in none of the advertiser's facts and is not the deadline. No made-up date")
    return errs


def _median(nums: list[int]) -> float:
    s = sorted(nums)
    return (s[len(s) // 2] + s[(len(s) - 1) // 2]) / 2 if s else 0.0


def validate(brief: dict, client: dict, ads: list[dict] | None, max_headline: int | None = None,
             require_proposed: bool = False, picks: list[dict] | None = None, pool: str | None = None,
             defaults: dict | None = None, rules: list[str] | None = None,
             ws: advertiser.Workspace | None = None, today: _date | None = None,
             skip_copy_check: bool = False) -> tuple[list[str], list[str]]:
    """Returns (errors, warnings). A warning that starts with NOTE: is a default the advertiser can change, never a fail."""
    errs: list[str] = []
    warns: list[str] = []
    if not isinstance(brief, dict) or not brief:
        return ["brief.json is empty or not an object"], []
    d = defaults or (advertiser.defaults(ws, client) if ws else advertiser.defaults())
    warn_chars = int(d["headline_warn_chars"])
    max_chars = int(max_headline or d["headline_max_chars"])
    first_chars = int(d["primary_text_first_chars"])
    hype = re.compile(r"(?<!\w)(" + "|".join(re.escape(w).replace(r"\-", "[- ]") for w in d["hype_words"]) + r")(?!\w)", re.I) if d.get("hype_words") else None
    if picks is None:
        picks = advertiser.picks(ws) if ws else []
    find = (lambda lf: advertiser.find_pick(ws, lf)) if ws else (lambda lf: match_pick(picks, lf))
    # ---- offer score
    sc = brief.get("offer_score")
    if not isinstance(sc, dict):
        errs.append("offer_score is missing")
    else:
        parts = sc.get("parts") or {}
        scores = {}
        for p in PARTS:
            e = parts.get(p)
            if not isinstance(e, dict):
                errs.append(f"offer_score.parts.{p} is missing")
                continue
            if not isinstance(e.get("score"), int) or isinstance(e.get("score"), bool) or not 1 <= e["score"] <= 5:
                errs.append(f"offer_score.parts.{p}.score must be a whole number from 1 to 5")
            else:
                scores[p] = e["score"]
            if not str(e.get("why") or "").strip():
                errs.append(f"offer_score.parts.{p}.why is empty: say why in one line")
        if scores:
            low = min(scores.values())
            if sc.get("weakest") not in [p for p, v in scores.items() if v == low]:
                errs.append(f"offer_score.weakest must be the lowest scoring part ({', '.join(p for p, v in scores.items() if v == low)})")
            if sc.get("total") != sum(scores.values()) and len(scores) == 4:
                errs.append(f"offer_score.total should be {sum(scores.values())}")
        fixes = sc.get("fixes")
        if not isinstance(fixes, list) or len(fixes) != 3 or not all(isinstance(f, dict) and str(f.get("fix") or "").strip() for f in fixes):
            errs.append("offer_score.fixes needs exactly 3 fixes, each with a 'fix' line")
    # ---- ideas
    ideas = brief.get("ideas")
    if not isinstance(ideas, list) or not ideas:
        return errs + ["ideas is empty. 0 ideas is a failure, not a pass"], warns
    if not MIN_IDEAS <= len(ideas) <= MAX_IDEAS:
        errs.append(f"{len(ideas)} ideas. Write {MIN_IDEAS} to {MAX_IDEAS}")
    if not picks:
        errs.append("no picked ads. Pick the ads you want yours to be like first, with the research skill (adlib.py board, then pick)")
    offer = client.get("offer") or {}
    pool = (pool if pool is not None else offer_pool(client)).lower().replace(",", "")
    pool_nums = set(re.findall(r"\d+(?:\.\d+)?", pool))
    lines = rules if rules is not None else [str(r) for r in client.get("rules") or []]
    terms, unchecked = banned_terms(client, lines)
    for r in unchecked:
        warns.append(f"advertiser rule cannot be checked by a script, check it by eye: {r!r}")
    ids, seen_headlines, seen_hooks = set(), {}, {}
    ad_by_id = {str(a.get("ad_archive_id")): a for a in (ads or [])}
    proof_on_file = [str(p).lower() for p in offer.get("proof") or []]
    deadline = str(offer.get("deadline") or "").strip()
    today = today or _date.today()
    dl = deadline_date(deadline, today) if deadline else None
    if deadline and dl is None:
        warns.append(f"{NOTE}offer.deadline {deadline!r} is not a date, so copy is not checked against it by date. "
                     "Words tied to the day the ad is seen still fail")
    if dl is not None and dl < today:
        errs.append(f"offer.deadline {deadline!r} is already past ({dl.isoformat()}). Remove it or put the real new date")
    guarantee = str(offer.get("guarantee") or "").strip() or ("guarantee" in pool)
    for n, idea in enumerate(ideas, 1):
        if not isinstance(idea, dict):
            errs.append(f"idea {n}: not an object")
            continue
        iid = str(idea.get("id") or "")
        tag = iid or f"#{n}"
        if not iid:
            errs.append(f"idea {n}: id is missing")
        elif iid in ids:
            errs.append(f"idea {tag}: id used twice")
        ids.add(iid)
        if idea.get("status") not in STATUSES:
            errs.append(f"idea {tag}: status must be one of {', '.join(STATUSES)}")
        elif require_proposed and idea["status"] != "proposed":
            errs.append(f"idea {tag}: a new brief must start as proposed")
        if idea.get("format") not in FORMATS:
            errs.append(f"idea {tag}: format must be static or video")
        if idea.get("route_hint") not in (None, "") and idea["route_hint"] not in ROUTE_HINTS:
            errs.append(f"idea {tag}: route_hint must be one of {', '.join(ROUTE_HINTS)}, or left out")
        for k in ("name", "hook", "main_point", "rule"):
            if not str(idea.get(k) or "").strip():
                errs.append(f"idea {tag}: {k} is empty")
        if idea.get("rule_source") not in RULE_SOURCES:
            errs.append(f"idea {tag}: rule_source must be advertiser or ours (client still works)")
        elif idea["rule_source"] in ("advertiser", "client") and str(idea.get("rule")) not in lines:
            errs.append(f"idea {tag}: rule says it comes from the advertiser but is not in this advertiser's rules (advertiser.json, client.json or rules.md)")
        # ---- the pick it learns from
        lf = idea.get("learns_from")
        pick = None
        if not isinstance(lf, dict) or not any(str(lf.get(k) or "").strip() for k in ("pick", "ad_id", "ad_archive_id")):
            errs.append(f"idea {tag}: learns_from is empty. Name the picked ad it learns from, for example {{\"pick\": \"pick-1\"}} (picked.md lists the picks)")
        else:
            pick = find(lf)
            if pick is None:
                said = lf.get("pick") or lf.get("ad_id") or lf.get("ad_archive_id")
                errs.append(f"idea {tag}: learns_from {said!r} matches no pick in picked.md. Use a pick id from picked.md, or pick that ad first with the research skill")
        src_ad = None
        ours = pick is not None and str(pick.get("advertiser") or "").strip().lower() in OWN_PICK and not pick.get("ad_id")
        if pick and not ours:  # every pick that is not marked as your own past ad is someone else's ad, with or without an ad id
            aid = str(pick.get("ad_id") or "")
            found = ad_by_id.get(aid) if aid else None
            if found and words(" ".join(str(found.get(k) or "") for k in ("primary_text", "headline"))):
                src_ad = found
            else:
                # no words to compare against: that is not a pass. It fails unless the person says they compared the words themselves.
                name = f"picked ad {aid}" if aid else f"pick {pick.get('id')}"
                why = (f"{name} has no ad_id in picked.md, so there is no pulled ad to compare with (if it is one of your own past ads, "
                       "add the line `- advertiser: ours` to that pick)" if not aid
                       else "ads-raw.json was not found" if ads is None else "ads-raw.json holds 0 ads" if not ads
                       else f"{name} has no words saved in ads-raw.json (they may be in its picture)" if found
                       else f"{name} is not in ads-raw.json")
                if skip_copy_check:
                    warns.append(f"idea {tag}: the copy check against {name} did not run ({why}). You passed --skip-copy-check, "
                                 "so compare your words to that ad yourself before you approve")
                else:
                    errs.append(f"idea {tag}: the copy check against {name} could not run, because {why}. Put the pulled ads file back in "
                                "your research folder (or pass --ads), then run this check again. If the file is gone for good, compare the words "
                                "yourself and pass --skip-copy-check")
        st = idea.get("structure")
        missing = [k for k in STRUCTURE_KEYS if not (isinstance(st, dict) and str(st.get(k) or "").strip())]
        if missing:
            errs.append(f"idea {tag}: structure needs {', '.join(missing)}. Describe the picked ad's structure in words "
                        "(never send its picture to an image tool)")
        # ---- copy shape
        c = idea.get("copy")
        if not isinstance(c, dict):
            errs.append(f"idea {tag}: copy is missing")
            continue
        for key, want in COPY_COUNTS.items():
            v = c.get(key)
            if not isinstance(v, list) or len(v) != want or not all(str(x).strip() for x in v):
                errs.append(f"idea {tag}: {key} needs exactly {want} non-empty lines")
        for key in ("cta", "on_image_line"):
            if not str(c.get(key) or "").strip():
                errs.append(f"idea {tag}: copy.{key} is empty")
        hl = [str(x) for x in c.get("headlines") or []]
        for h in hl:
            if len(h) > max_chars:
                errs.append(f"idea {tag}: headline is {len(h)} characters (limit {max_chars}): {h!r}")
            elif len(h) > warn_chars:
                warns.append(f"{NOTE}idea {tag}: headline is {len(h)} characters. The Facebook feed on a phone shows about {warn_chars}: put the key words first")
        if len({" ".join(words(h)) for h in hl}) < len(hl):
            errs.append(f"idea {tag}: two headlines are the same")
        texts_p = [str(p) for p in c.get("primary_texts") or []]
        for i, p in enumerate(texts_p, 1):
            if len(p) > first_chars:
                warns.append(f"{NOTE}idea {tag}: primary text {i} is {len(p)} characters, which is fine. Only about {first_chars} show before 'more': make the point in them")
        winner_lens = []
        for p in picks:
            a = ad_by_id.get(str(p.get("ad_id", "")))
            if a and a.get("primary_text"):
                winner_lens.append(len(str(a["primary_text"])))
        med = _median(winner_lens)
        if texts_p and med >= WINNER_MIN_CHARS and max(len(t) for t in texts_p) < med * WINNER_SHARE:
            warns.append(f"{NOTE}idea {tag}: the post texts are much shorter than the picked winners (about {int(med)} characters). Try one at about their length")
        if len(words(str(c.get("on_image_line") or ""))) > int(d["on_image_max_words"]):
            warns.append(f"{NOTE}idea {tag}: on_image_line is over {d['on_image_max_words']} words. A picture is read in about a second")
        # ---- duplicates across ideas
        for h in hl:
            k = " ".join(words(h))
            if k in seen_headlines and seen_headlines[k] != tag:
                errs.append(f"idea {tag}: headline {h!r} repeats idea {seen_headlines[k]}")
            seen_headlines.setdefault(k, tag)
        hook_w = words(str(idea.get("hook") or ""))
        for other_tag, other_w in seen_hooks.items():
            if jaccard(hook_w, other_w) >= DUP_SIMILARITY:
                errs.append(f"idea {tag}: hook is almost the same as idea {other_tag}")
        seen_hooks[tag] = hook_w
        # ---- proof, deadline, banned words (honesty: never switched off)
        texts = idea_texts(idea)
        whole = " ".join(t for _, t in texts)
        used = [str(p).lower() for p in idea.get("proof_used") or []]
        for u in used:
            if not any(u in p or p in u for p in proof_on_file) and u.replace(",", "") not in pool:
                errs.append(f"idea {tag}: proof_used {u!r} is in none of the advertiser's offer, proof or fact sheets. No made-up proof")
        if SUPERLATIVE.search(whole) and not used:
            errs.append(f"idea {tag}: uses a claim ({SUPERLATIVE.search(whole).group(0)!r}) with no proof_used on file")
        if re.search(r"\bguarantee", whole, re.I) and not guarantee:
            errs.append(f"idea {tag}: mentions a guarantee, but there is none in offer.guarantee or the offer and proof sheets")
        for m in CLAIM_NUM.finditer(whole):
            nums = re.findall(r"\d+(?:\.\d+)?", m.group(0).replace(",", ""))
            if nums and not all(x in pool_nums for x in nums):
                errs.append(f"idea {tag}: the number in {m.group(0)!r} is in none of the advertiser's offer, proof or fact sheets. No made-up proof")
        errs += urgency_errors(tag, [t for _, t in texts], deadline, dl, str(offer.get("reason_to_act") or ""), pool)
        for term, rule in terms:
            if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", whole, re.I):
                errs.append(f"idea {tag}: uses {term!r}, which the advertiser banned ({rule!r})")
        # ---- defaults (notes)
        h = hype.search(whole) if hype else None
        if h and not d.get("hype_words_allowed"):
            warns.append(f"{NOTE}idea {tag}: hype word {h.group(0)!r}. Use a plain word (rules.md can allow hype words)")
        if not d.get("dashes_allowed") and any(x in whole for x in DASHES):
            warns.append(f"{NOTE}idea {tag}: a dash used as punctuation. A comma, colon or period reads better (rules.md can allow dashes)")
        if not d.get("price_in_ideas", True) and MONEY.search(whole):
            warns.append(f"{NOTE}idea {tag}: shows a price, and this advertiser's rules.md says no price in ideas")
        # ---- copying the picked ad
        if src_ad:
            src = words(" ".join(str(src_ad.get(k) or "") for k in ("primary_text", "headline")))
            grams = {" ".join(src[i:i + COPY_GRAM]) for i in range(len(src) - COPY_GRAM + 1)}
            for label, t in texts:
                w = words(t)
                for i in range(len(w) - COPY_GRAM + 1):
                    if " ".join(w[i:i + COPY_GRAM]) in grams:
                        errs.append(f"idea {tag}: {label} copies {COPY_GRAM} words in a row from the picked ad. Learn the structure, write your own words")
                        break
            their = " ".join(words(str(src_ad.get("headline") or "")))
            if len(their.split()) >= 2:
                for label, t in texts:
                    mine = " ".join(words(t))
                    if mine == their or (len(their.split()) >= 3 and f" {their} " in f" {mine} "):
                        errs.append(f"idea {tag}: {label} repeats the picked ad's headline. Write your own headline")
                        break
    # ---- mix
    fmts = {i.get("format") for i in ideas if isinstance(i, dict)}
    if len(ideas) >= MIN_IDEAS and len(fmts & set(FORMATS)) < 2:
        warns.append("all ideas use one format. Mix static and video so the test teaches something")
    return errs, warns


def _folder(a) -> Path:
    if a.folder:
        return Path(a.folder)
    if a.client and Path(a.client).is_file():
        return Path(a.client).resolve().parent
    if a.brief:
        return Path(a.brief).resolve().parent
    return Path(".")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief", nargs="?", help="brief.json (default: the brief in this ads folder)")
    ap.add_argument("--folder", "--dir", dest="folder", help="the advertiser's ads folder")
    ap.add_argument("--client", help="an old client.json path (its folder is used)")
    ap.add_argument("--ads", help="ads-raw.json (default: the one in this ads folder)")
    ap.add_argument("--max-headline", type=int, default=None)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--require-proposed", action="store_true")
    ap.add_argument("--skip-copy-check", action="store_true",
                    help="go on when the pulled ads file is missing or lacks a picked ad (you compare the words yourself)")
    ap.add_argument("--today", help="YYYY-MM-DD, for tests (default: today)")
    a = ap.parse_args(argv)
    ws = advertiser.locate(_folder(a))
    try:
        adv = advertiser.load(ws)
    except advertiser.AdvertiserError as e:
        print(f"ERROR {e}")
        return 1
    brief_path = Path(a.brief) if a.brief else ws.file("brief.json")
    try:
        brief = json.loads(brief_path.read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR cannot read {brief_path}: {e}")
        return 1
    ads = None
    ads_path = Path(a.ads) if a.ads else ws.file("research/ads-raw.json")
    if ads_path.exists():
        try:
            ads = json.loads(ads_path.read_text()).get("ads") or []
        except json.JSONDecodeError:
            print(f"ERROR {ads_path} is not valid JSON")
            return 1
        if not ads:  # not a pass and not a dead end: each idea that learns from a competitor ad fails below, one that learns from your own winner does not
            print(f"NOTE  {ads_path} has 0 ads, so no competitor ad can be compared.")
    elif a.ads:
        print(f"ERROR no file at {a.ads}")
        return 1
    d = advertiser.defaults(ws, adv)
    sheets = sorted(k for k in advertiser.reference_texts(ws) if k in ("offer", "proof"))
    print(f"Facts: {ws.facts_kind}. Defaults: {d['_used']}.")
    print("Claims checked against: the offer and proof in " + ws.facts_kind + (f", plus the {' and '.join(sheets)} sheet(s)" if sheets else ", no offer or proof sheet found"))
    errs, warns = validate(brief, adv, ads, a.max_headline, a.require_proposed, picks=advertiser.picks(ws),
                           pool=advertiser.claim_pool(ws, adv), defaults=d, rules=rule_lines(adv, ws), ws=ws,
                           today=_date.fromisoformat(a.today) if a.today else None, skip_copy_check=a.skip_copy_check)
    notes = [w for w in warns if w.startswith(NOTE)]
    real = [w for w in warns if not w.startswith(NOTE)]
    for w in notes:
        print("NOTE  " + w[len(NOTE):])
    for w in real:
        print("WARN  " + w)
    for e in errs:
        print("ERROR " + e)
    n = len(brief.get("ideas") or []) if isinstance(brief, dict) else 0
    print(f"{n} ideas checked, {len(errs)} errors, {len(real)} warnings, {len(notes)} notes")
    return 1 if errs or (a.strict and real) else 0


if __name__ == "__main__":
    sys.exit(main())
