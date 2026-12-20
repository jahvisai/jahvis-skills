#!/usr/bin/env python3
"""Check brief.json before the client sees it. Exit 0 = pass, 1 = at least one error.

Checks: the offer score, the number and shape of ideas, copy counts and lengths, duplicates,
proof that is not on file, fake deadlines, words the client banned, copied competitor wording.

Usage:
  python3 validate_brief.py brief.json --client client.json [--ads research/ads-raw.json]
Options: --max-headline 27  --strict (warnings fail)  --require-proposed (every status must be proposed)
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

STATUSES = ("proposed", "approved", "change", "dropped")
FORMATS = ("static", "video")
PARTS = ("clear_result", "proof", "low_risk", "reason_to_act_now")
MIN_IDEAS, MAX_IDEAS = 8, 10
COPY_COUNTS = {"primary_texts": 3, "headlines": 3, "descriptions": 2}
MAX_HEADLINE = 27          # Meta's ad guide: the Facebook feed headline shows about 27 characters before it is cut
PRIMARY_NOTE = 125         # Instagram feed shows about 125 characters before "more"
MAX_ON_IMAGE_WORDS = 12
COPY_GRAM = 6              # six words in a row copied from a competitor ad is a copy
DUP_SIMILARITY = 0.8
HYPE = re.compile(r"\b(leverage|seamless(ly)?|unlock|revolutionary|game[- ]chang(er|ing)|cutting[- ]edge|state[- ]of[- ]the[- ]art|synergy|robust|elevate)\b", re.I)
SUPERLATIVE = re.compile(r"(?<!\w)(best|#1|number one|top[- ]rated|award[- ]winning|leading|most trusted|world[- ]class)(?!\w)", re.I)
URGENCY = re.compile(
    r"\b(today only|ends? (today|soon|tonight|friday|sunday|monday|this \w+)|last chance|limited[- ]time|hurry|expires?|"
    r"only \d+ (spots?|slots?|left|appointments?|openings?)|while (supplies|spots|slots) last|act now|don'?t miss|offer ends|"
    r"(this|by the end of) (week|month|year)|until (\w+ \d+|\w+day)|by (jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\w* \d+)\b", re.I)
CLAIM_NUM = re.compile(r"(\$\s?\d[\d,]*(?:\.\d+)?|\d[\d,]*(?:\.\d+)?\s?(?:%|percent|\+?\s?(?:years?|yrs|reviews?|stars?|[- ]star|patients?|customers?|clients?|families|members|smiles|homes)))", re.I)
RULE_LEAD = re.compile(r"^\s*(never say|do not say|don'?t say|never use|do not use|don'?t use|avoid|no|never show|do not show|don'?t show|never mention|do not mention)\b[:\s]*(.+)$", re.I)


def words(s: str) -> list[str]:
    return re.findall(r"[a-z0-9']+", (s or "").lower())


def is_num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def offer_pool(client: dict) -> str:
    o = client.get("offer") or {}
    parts = [str(o.get(k) or "") for k in ("what", "price", "deadline", "guarantee")] + [str(p) for p in (o.get("proof") or [])]
    return " ".join(parts).lower().replace(",", "")


def banned_terms(client: dict) -> tuple[list[tuple[str, str]], list[str]]:
    """Turn client rules like 'Never say painless' into (term, rule) pairs. Return also the rules a script cannot check."""
    terms, unchecked = [], []
    for rule in client.get("rules") or []:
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


def validate(brief: dict, client: dict, ads: list[dict] | None, max_headline: int = MAX_HEADLINE,
             require_proposed: bool = False) -> tuple[list[str], list[str]]:
    errs: list[str] = []
    warns: list[str] = []
    if not isinstance(brief, dict) or not brief:
        return ["brief.json is empty or not an object"], []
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
    pool = offer_pool(client)
    pool_nums = set(re.findall(r"\d+(?:\.\d+)?", pool))
    terms, unchecked = banned_terms(client)
    for r in unchecked:
        warns.append(f"client rule cannot be checked by a script, check it by eye: {r!r}")
    ids, seen_headlines, seen_hooks = set(), {}, {}
    ad_by_id = {str(a.get("ad_archive_id")): a for a in (ads or [])}
    proof_on_file = [str(p).lower() for p in (client.get("offer") or {}).get("proof") or []]
    deadline = str((client.get("offer") or {}).get("deadline") or "").strip()
    guarantee = str((client.get("offer") or {}).get("guarantee") or "").strip()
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
        for k in ("name", "hook", "main_point", "rule"):
            if not str(idea.get(k) or "").strip():
                errs.append(f"idea {tag}: {k} is empty")
        if idea.get("rule_source") not in ("client", "ours"):
            errs.append(f"idea {tag}: rule_source must be client or ours")
        elif idea["rule_source"] == "client" and str(idea.get("rule")) not in [str(r) for r in client.get("rules") or []]:
            errs.append(f"idea {tag}: rule says it comes from the client but is not in client.json rules")
        lf = idea.get("learns_from")
        if not isinstance(lf, dict) or not str(lf.get("ad_archive_id") or "").strip() or not str(lf.get("competitor") or "").strip():
            errs.append(f"idea {tag}: learns_from needs the competitor and its ad_archive_id (research.md has them)")
            lf = {}
        elif ads is not None and str(lf["ad_archive_id"]) not in ad_by_id:
            errs.append(f"idea {tag}: learns_from ad {lf['ad_archive_id']} is not in ads-raw.json")
        elif ads is None:
            warns.append(f"idea {tag}: no ads-raw.json given, so the competitor ad and the copy check were skipped")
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
            if len(h) > max_headline:
                errs.append(f"idea {tag}: headline is {len(h)} characters (limit {max_headline}): {h!r}")
        if len({" ".join(words(h)) for h in hl}) < len(hl):
            errs.append(f"idea {tag}: two headlines are the same")
        for i, p in enumerate(c.get("primary_texts") or [], 1):
            if len(str(p)) > PRIMARY_NOTE:
                warns.append(f"idea {tag}: primary text {i} is {len(str(p))} characters. Only about {PRIMARY_NOTE} show before 'more': put the hook first")
        if len(words(str(c.get("on_image_line") or ""))) > MAX_ON_IMAGE_WORDS:
            errs.append(f"idea {tag}: on_image_line is over {MAX_ON_IMAGE_WORDS} words")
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
        # ---- proof, deadline, banned words, copying
        texts = idea_texts(idea)
        whole = " ".join(t for _, t in texts)
        used = [str(p).lower() for p in idea.get("proof_used") or []]
        for u in used:
            if not any(u in p or p in u for p in proof_on_file) and u not in pool:
                errs.append(f"idea {tag}: proof_used {u!r} is not in client.json offer. No made-up proof")
        if SUPERLATIVE.search(whole) and not used:
            errs.append(f"idea {tag}: uses a claim ({SUPERLATIVE.search(whole).group(0)!r}) with no proof_used on file")
        if re.search(r"\bguarantee", whole, re.I) and not guarantee:
            errs.append(f"idea {tag}: mentions a guarantee but client.json offer.guarantee is empty")
        for m in CLAIM_NUM.finditer(whole):
            nums = re.findall(r"\d+(?:\.\d+)?", m.group(0).replace(",", ""))
            if nums and not all(x in pool_nums for x in nums):
                errs.append(f"idea {tag}: the number in {m.group(0)!r} is not in client.json offer. No made-up proof")
        u = URGENCY.search(whole)
        if u and not deadline:
            errs.append(f"idea {tag}: {u.group(0)!r} is a deadline, but client.json offer.deadline is empty. No fake deadline")
        for term, rule in terms:
            if re.search(rf"(?<!\w){re.escape(term)}(?!\w)", whole, re.I):
                errs.append(f"idea {tag}: uses {term!r}, which the client banned ({rule!r})")
        h = HYPE.search(whole)
        if h:
            warns.append(f"idea {tag}: hype word {h.group(0)!r}. Use a plain word")
        if lf and ads is not None and str(lf.get("ad_archive_id")) in ad_by_id:
            src = words(" ".join(str(ad_by_id[str(lf["ad_archive_id"])].get(k) or "") for k in ("primary_text", "headline")))
            grams = {" ".join(src[i:i + COPY_GRAM]) for i in range(len(src) - COPY_GRAM + 1)}
            for label, t in texts:
                w = words(t)
                for i in range(len(w) - COPY_GRAM + 1):
                    if " ".join(w[i:i + COPY_GRAM]) in grams:
                        errs.append(f"idea {tag}: {label} copies {COPY_GRAM} words in a row from the competitor ad. Learn the structure, write your own words")
                        break
    # ---- mix
    fmts = {i.get("format") for i in ideas if isinstance(i, dict)}
    if len(ideas) >= MIN_IDEAS and len(fmts & set(FORMATS)) < 2:
        warns.append("all ideas use one format. Mix static and video so the test teaches something")
    return errs, warns


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("brief")
    ap.add_argument("--client", default="client.json")
    ap.add_argument("--ads", help="research/ads-raw.json (default: research/ads-raw.json next to client.json if it exists)")
    ap.add_argument("--max-headline", type=int, default=MAX_HEADLINE)
    ap.add_argument("--strict", action="store_true")
    ap.add_argument("--require-proposed", action="store_true")
    a = ap.parse_args(argv)
    try:
        brief = json.loads(Path(a.brief).read_text())
        client = json.loads(Path(a.client).read_text())
    except (OSError, json.JSONDecodeError) as e:
        print(f"ERROR cannot read input: {e}")
        return 1
    ads = None
    ads_path = Path(a.ads) if a.ads else Path(a.client).parent / "research" / "ads-raw.json"
    if ads_path.exists():
        try:
            ads = json.loads(ads_path.read_text()).get("ads") or []
        except json.JSONDecodeError:
            print(f"ERROR {ads_path} is not valid JSON")
            return 1
        if not ads:
            print(f"ERROR {ads_path} has 0 ads. A check on 0 items is not a pass")
            return 1
    elif a.ads:
        print(f"ERROR no file at {a.ads}")
        return 1
    errs, warns = validate(brief, client, ads, a.max_headline, a.require_proposed)
    for w in warns:
        print("WARN  " + w)
    for e in errs:
        print("ERROR " + e)
    n = len(brief.get("ideas") or []) if isinstance(brief, dict) else 0
    print(f"{n} ideas checked, {len(errs)} errors, {len(warns)} warnings")
    return 1 if errs or (a.strict and warns) else 0


if __name__ == "__main__":
    sys.exit(main())
