"""Every claim on the picture traces to the advertiser's own offer and proof (advertiser.claim_pool).

  - Any number, price, percent, count or date in ANY copy field that can be drawn must appear in ONE line of the pool, with the same
    unit ($, %, thousand, million, days, weeks and so on). "99%" needs a line that says "99%" or "99 percent", not just "99".
    A plain number also needs the word after it in that line: "4 customers" does not pass on a line that says "4 miles".
    One exception: a phrase that only counts the list on the same ad ("4 steps", "all 4", "these 4" over four lines).
  - New copy fields are checked by default. Only the keys in NOT_DRAWN and keys that start with "_" are skipped.
  - A stat is checked like every other number. A named source and a link do not replace a line in the proof.
  - Each list or feature line (items, badge, stat_label, callouts, compare.right, pins) passes when its meaningful words are in
    the pool, or when copy.item_sources maps it to a line that is in the pool word for word and holds the same numbers.
Nothing here can be switched off by rules.md: proof is never invented.
"""
from __future__ import annotations

import calendar
import re

import advertiser

MSG = "is not in your offer or proof: add it there if it is true, or cut it"
NUM = re.compile(r"""(?P<cur>[$\u00a3\u20ac]\s*)?(?P<num>\d+(?:[.,/]\d+)*)
    (?:(?P<pct>\s*(?:%|percent\b|per\s+cent\b))
      |(?:[\s-]*(?P<mag>million\b|billion\b|thousand\b|mil\b|mm?\b|bn?\b|k\b))?\+?
       (?:[\s-]*(?P<dol>dollars?\b|bucks\b|usd\b)|[\s-]*(?P<time>(?:day|week|month|year|hour|minute|second|wk|yr|hr|min|sec)s?\b))?)""", re.X | re.I)
SCALE = {"thousand": "thousand", "k": "thousand", "million": "million", "mil": "million", "billion": "billion", "bn": "billion"}
TIMES = {"wk": "week", "yr": "year", "hr": "hour", "min": "minute", "sec": "second"}
LIST_NOUNS = {"things", "steps", "ways", "reasons", "tips"}
LIST_BEFORE = re.compile(r"\b(?:all|these)\s+$", re.I)
UNIT_WORDS = set("""dollar buck usd cent euro pound percent pct million billion thousand mil k bn day week month year hour minute second wk yr hr min sec
    inch foot feet ft yard mile km cm mm m meter metre ml liter litre gallon oz ounce lb kg g gram ton acre sqft square gb mb tb""".split())
FOLLOW_STOP = set("""a an and are as at but by for from if in is it of off on or out per so than that the then to until up was were when while
    who with""".split())       # after these the number stands alone: "4.8 out of 5 from", "8 to 2"
MONTHS = r"jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?"
MONTH_BEFORE = re.compile(r"\b(" + MONTHS + r")\.?\s+$", re.I)
STOP = set("""about after again also another because been before being best both does down each even every from have here into just
like made make more most much only other over same some such than that their them then there these they this those very what when
where which while will with without would your yours ours ourselves""".split())
NOT_DRAWN = {"item_sources", "source_url", "from", "at", "id", "file", "photo", "image", "color", "colour", "url"}   # never words on the picture
WITH_LABEL = {"stat": "stat_label", "big": "bottom"}       # the unit may sit in the label below: "30" over "days"
LINE_FIELDS = ("items", "pins", "chips", "screen_labels")


def _pool_norm(text: str) -> str:
    return " " + re.sub(r"\s+", " ", str(text).lower().replace(",", "")) + " "


def _strings(v) -> list:
    if isinstance(v, str):
        return [v]
    if isinstance(v, (list, tuple)):
        out = []
        for x in v:
            out += _strings(x)
        return out
    if isinstance(v, dict):
        out = []
        for x in v.values():
            out += _strings(x)
        return out
    return []


def claim_lines(ws, adv: dict) -> list:
    """The same material as advertiser.claim_pool, kept as single lines, so a number and its unit come from one real line."""
    o = adv.get("offer") or {}
    parts = [o.get(k) or "" for k in ("what", "result", "price", "deadline", "reason_to_act", "guarantee")]
    parts += list(o.get("proof") or []) + list(adv.get("facts") or [])
    texts = advertiser.reference_texts(ws)
    parts += [texts.get(k, "") for k in ("offer", "proof")]
    return [line.strip() for p in parts for line in str(p).splitlines() if line.strip()]


def numbers(text: str) -> list:
    """Every number in the text as (match, (number, units)). Two numbers are the same claim only when both parts are equal."""
    out = []
    for m in NUM.finditer(text):
        units = set()
        cur, mag = (m.group("cur") or "").strip(), m.group("mag") or ""
        if cur or m.group("dol"):
            units.add(cur or "$")
        if m.group("pct"):
            units.add("%")
        if mag:
            short = mag.lower() in ("m", "mm", "b")       # "5 m" is a length, "$5m" and "5M" are millions
            if not short:
                units.add(SCALE[mag.lower()])
            elif units or mag.isupper():
                units.add("billion" if mag.lower() == "b" else "million")
        if m.group("time"):
            t = m.group("time").lower().rstrip("s")
            units.add(TIMES.get(t, t))
        out.append((m, (m.group("num").replace(",", ""), frozenset(units))))
    return out


def _fold(word: str) -> str:
    """A simple plural fold: customers and customer, boxes and box, bodies and body."""
    w = word.lower()
    if len(w) > 4 and w.endswith("ies"):
        return w[:-3] + "y"
    if len(w) > 4 and re.search(r"(?:s|x|z|ch|sh)es$", w):
        return w[:-2]
    return w[:-1] if len(w) > 2 and w.endswith("s") and not w.endswith("ss") else w


def _words(text: str) -> set:
    return {_fold(w) for w in re.findall(r"[a-z]+", text.lower())}


def _word_needed(text: str, m, key: tuple) -> str:
    """The word that says what a plain number counts. Empty for $, % and time (the unit rule covers them) or when no such word follows."""
    if key[1] & ({"$", "%", "\u00a3", "\u20ac"} | set(TIMES.values()) | {"day", "week", "month"}):
        return ""
    month = MONTH_BEFORE.search(text[:m.start()])
    if month:                                             # "January 15 at noon": the day belongs to its month
        return _fold(month.group(1))
    nxt = re.match(r"\+?[\s-]*([A-Za-z]+)", text[m.end("mag") if key[1] else m.end("num"):])
    return "" if not nxt or nxt.group(1).lower() in FOLLOW_STOP else _fold(nxt.group(1))


def held_by(text: str, m, key: tuple, line: str) -> bool:
    """True when this one line has the number with the same unit, and the word the number counts."""
    word = _word_needed(text, m, key)
    return any(k == key for _, k in numbers(line)) and (not word or word in _words(line))


def counts_the_list(text: str, m, key: tuple, count: int) -> bool:
    """True for "4 steps", "all 4" or "these 4" on an ad with four list lines. The phrase must be only the count and a list noun, and
    no money, percent, size or time unit may come in the next three words ("all 4 free hours")."""
    if not count or key != (str(count), frozenset()):
        return False
    after = text[m.end("num"):]
    if any(_fold(w) in UNIT_WORDS for w in re.findall(r"[A-Za-z]+", after)[:3]):
        return False
    nxt = re.match(r"\s+([A-Za-z]+)", after)
    if nxt:
        return nxt.group(1).lower() in LIST_NOUNS
    return bool(LIST_BEFORE.search(text[:m.start()])) and not re.match(r"[\s-]*[\w$%]", after)


def mapped(line: str, src: str | None, lines: list) -> bool:
    """An item_sources line holds when it is word for word in one real line, and every number in the item is in it with its unit."""
    if not src or not _pool_norm(src).strip():
        return False
    want = numbers(line)
    return any(_pool_norm(src).strip() in _pool_norm(real) and all(held_by(line, m, k, src) and held_by(line, m, k, real) for m, k in want) for real in lines)


def words_in(line: str, pool: str) -> bool:
    words = [w for w in re.findall(r"[a-z]+", str(line).lower()) if len(w) >= 4 and w not in STOP]
    for w in words:
        stems = {w, w[:-1] if w.endswith("s") else w, w[:-2] if w.endswith("es") else w, w[:-3] if w.endswith("ing") else w,
                 w[:-2] if w.endswith("ed") else w}
        if not any(re.search(r"(?<![a-z])" + re.escape(s), pool) for s in stems if len(s) >= 3):
            return False
    return True


def trace_lines(copy: dict) -> list:
    lines = []
    for k in LINE_FIELDS:
        lines += [s for s in _strings(copy.get(k)) if s.strip()]
    badge = copy.get("badge") or {}
    if isinstance(badge, dict):
        lines += [str(badge.get(k)) for k in ("top", "bottom") if badge.get(k)]
    lines += [str(c.get("text", "")) for c in copy.get("callouts") or [] if isinstance(c, dict) and c.get("text")]
    comp = copy.get("compare") or {}
    if isinstance(comp, dict):
        lines += [s for s in _strings(comp.get("right")) if s.strip()]
    return lines


def number_texts(v) -> list:
    """Every text in the copy that a layout or a native look can draw. It walks the whole copy, so a new field is checked by default."""
    if isinstance(v, bool) or v is None:
        return []
    if isinstance(v, (str, int, float)):
        return [str(v)] if str(v).strip() else []
    out = []
    if isinstance(v, (list, tuple)):
        for x in v:
            out += number_texts(x)
    elif isinstance(v, dict):
        for k, x in v.items():
            if str(k).startswith("_") or k in NOT_DRAWN or not x:
                continue
            if k == "calendar" and isinstance(x, dict):      # drawn as a month page with one day ringed
                out.append(f"{calendar.month_name[int(x.get('month') or 1)]} {x.get('day') or 1}, {x.get('year') or 2026}")
                out += number_texts({a: b for a, b in x.items() if a not in ("year", "month", "day")})
            elif k in WITH_LABEL and isinstance(x, (str, int, float)):
                out.append(f"{x} {v.get(WITH_LABEL[k]) or ''}".strip())
            else:
                out += number_texts(x)
    return out


def problems(ws, adv: dict, copy: dict, cid: str) -> list:
    pool = _pool_norm(advertiser.claim_pool(ws, adv))
    lines = claim_lines(ws, adv)
    sources = {str(k): str(v) for k, v in (copy.get("item_sources") or {}).items()}
    count = len([s for s in _strings(copy.get("items")) if s.strip()])
    out, seen = [], set()
    for text in number_texts(copy):
        clean = re.sub(r"\*", "", text)
        for m, key in numbers(clean):
            if counts_the_list(clean, m, key, count) or any(held_by(clean, m, key, line) for line in lines):
                continue
            word = _word_needed(clean, m, key)
            num = m.group(0).strip()
            num += f" {word}" if word and not MONTH_BEFORE.search(clean[:m.start()]) and word not in num.lower() else ""
            if num not in seen:
                seen.add(num)
                out.append(f"{cid}: '{num}' (in \"{clean[:60]}\"): this number {MSG}")
    for line in trace_lines(copy):
        if words_in(line, pool):
            continue
        if mapped(line, sources.get(line), lines):
            continue
        out.append(f"{cid}: the line \"{line}\" {MSG}. Or map it in copy.item_sources to a line that is in your offer or proof word for word, with the same numbers.")
    return out
