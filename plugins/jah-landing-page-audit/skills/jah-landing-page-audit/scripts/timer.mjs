// Is there a countdown, and is it real?
// A countdown is only a countdown when the script sees it go down. A fixed time such as "8:00 am" never counts.
// It is fake when its end moment moves for a new visitor. A timer tied to a real date ends at the same moment for everyone.

// Runs inside the page. Looks three times, about 3 seconds in all.
async function watch() {
  const tidy = (t) => t.replace(/\s+/g, ' ').replace(/ ?: ?/g, ':').replace(/\b(\d) (?=\d\b)/g, '$1');
  const D = 'd(?:ays?)?', H = 'h(?:ours?|rs?)?', M = 'm(?:in(?:ute)?s?)?', S = 's(?:ec(?:ond)?s?)?', gap = '[ ,:]*(?:and )?';
  const after = new RegExp(`(?<![\\d.:$])(?:(\\d{1,3}) ?${D}\\b${gap})?(?:(\\d{1,3}) ?${H}\\b${gap})?(?:(\\d{1,3}) ?${M}\\b${gap})?(\\d{1,3}) ?${S}\\b`, 'gi');
  const before = /(?:\bdays?:? (\d{1,3}) )?(?:\bhours?:? (\d{1,2}) )?(?:\bmin(?:ute)?s?:? (\d{1,2}) )\bsec(?:ond)?s?:? (\d{1,2})\b/gi;
  const colons = /(?:(\d{1,3}) ?d(?:ays?)?\b[ ,:]*)?(?<![\d.:])(\d{1,3}(?::[0-5]?\d){1,3})(?![\d:])/gi;
  const sum = (d, h, m, s) => (+d || 0) * 86400 + (+h || 0) * 3600 + (+m || 0) * 60 + (+s || 0);
  const read = (text) => {
    const t = tidy(text), out = [];
    for (const x of t.matchAll(colons)) { const p = x[2].split(':').map(Number); while (p.length < 4) p.unshift(0); out.push({ shown: x[0].trim(), secs: sum(p[0] + (+x[1] || 0), p[1], p[2], p[3]) }); }
    for (const re of [after, before]) for (const x of t.matchAll(re)) out.push({ shown: x[0].trim(), secs: sum(x[1], x[2], x[3], x[4]) });
    return out;
  };
  const snap = () => {
    const at = Date.now(), all = new Map();
    (function walk(e, key) {
      if (/^(SCRIPT|STYLE|NOSCRIPT|TEMPLATE|SVG|IFRAME)$/i.test(e.tagName)) return;
      const text = (e.textContent || '').length < 2000 && e.getClientRects().length ? e.innerText || '' : '';
      if (/\d/.test(text) && text.length <= 400) { const found = read(text); if (found.length) all.set(key, found); }
      [...e.children].forEach((c, i) => walk(c, `${key}/${i}`));
    })(document.body, '');
    return { at, all };
  };
  const words = tidy(document.body.innerText || '');
  // "2 days 5 hours left" has no seconds, so 3 seconds cannot show if it moves.
  const slow = (words.match(/(?:\b(?:ends?|expires?|closes?|left|remaining|hurry)\b[^.!?\d]{0,25})\b\d{1,3} ?(?:days?|d),? ?\d{1,2} ?(?:hours?|hrs?|h)\b(?!,? ?(?:and )?\d{1,2} ?(?:m|min|minutes?)\b,? ?(?:and )?\d{1,2} ?s)|\b\d{1,3} ?(?:days?|d),? ?\d{1,2} ?(?:hours?|hrs?|h)(?:,? ?(?:and )?\d{1,2} ?(?:minutes?|mins?|m))? (?:left|remaining|to go)\b/i) || [''])[0];
  const a = snap(); if (!a.all.size) return { running: [], slow };
  const wait = () => new Promise((ok) => setTimeout(ok, 1600));
  await wait(); const b = snap(); await wait(); const c = snap();
  const past = (c.at - a.at) / 1000, hits = new Map();
  for (const [key, first] of a.all) {
    const two = b.all.get(key), three = c.all.get(key);
    if (!two || !three || two.length !== first.length || three.length !== first.length) continue;
    const run = three.filter((x, i) => { const drop = first[i].secs - x.secs; return drop >= 2 && drop <= past + 1.5 && first[i].secs > two[i].secs && two[i].secs > x.secs; });
    if (run.length) hits.set(key, run.map((x) => ({ ...x, at: c.at })));
  }
  // The widest box that still reads as a timer has all its parts: days, hours, minutes and seconds.
  const top = [...hits].filter(([key]) => ![...hits.keys()].some((k) => k !== key && key.startsWith(k + '/')));
  return { running: top.flatMap(([, run]) => run), slow };
}
export const watchTimers = (p) => p.eval(watch);

// first and second are what two new visitors saw. The answer: none, real, restarts or unknown.
export function judgeTimers(first, second) {
  const a = first?.running || [], b = second?.running || [], ends = (t) => t.at / 1000 + t.secs;
  if (!a.length && !b.length) return { state: first?.slow || second?.slow ? 'unknown' : 'none', slow: first?.slow || second?.slow };
  if (!a.length || !b.length) return { state: 'unknown', shown: (a[0] || b[0]).shown };
  for (const t of a) {
    const same = [...b].sort((x, y) => Math.abs(ends(x) - ends(t)) - Math.abs(ends(y) - ends(t)))[0];
    if (Math.abs(ends(same) - ends(t)) > 3) return { state: 'restarts', shown: t.shown, later: same.shown, gap: Math.round((same.at - t.at) / 1000) };
  }
  return { state: 'real', shown: a[0].shown };
}
