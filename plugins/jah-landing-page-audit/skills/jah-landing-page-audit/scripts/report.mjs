// The report a business owner reads: one HTML file that works alone, with no links to outside files.
// Change the look in CSS. Change the words in the functions below it.
import fs from 'node:fs';
import path from 'node:path';

const ACCENT = '#1f4b3f'; // used when client.json has no brand color
const PILL = { pass: ['#1d7a4f', '#e4f3ea'], fail: ['#b3372b', '#fbe6e3'], 'not tested': ['#49566a', '#e9edf2'] };

export const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);
const isHex = (c) => /^#[0-9a-f]{6}$/i.test(String(c || ''));
const light = (hex) => { const f = (i) => { const v = parseInt(hex.slice(i, i + 2), 16) / 255; return v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }; return 0.2126 * f(1) + 0.7152 * f(3) + 0.0722 * f(5); };
const onColor = (hex) => (1.05 / (light(hex) + 0.05) >= (light(hex) + 0.05) / 0.05 ? '#ffffff' : '#14181b');

// Words for the owner: no file names and no commands.
export const plain = (s) => String(s ?? '')
  .replace(/`?client\.json`? says/gi, 'your business facts say').replace(/`?client\.json`? has/gi, 'your business facts have').replace(/`?client\.json`?/gi, 'your business facts')
  .replace(/,? ?(then |Now look in the lead list, then )?run "record[^"]*"/gi, '').replace(/:? ?use jah-funnel-tracking-qa/gi, '. A separate tracking check does that before launch')
  .replace(/ ?Raise --max-walks\.?/g, '').replace(/ ?Add --ad ad\.json\.?/g, '').replace(/`?(ad|brief|launch-sheet|judged|measured)\.json`?/g, 'the notes')
  .replace(/(^|[.!?] )your business/g, '$1Your business').trim();
// Code is for the person who builds the page. The owner gets the same fix in plain words.
const OWNER = {
  privacy_link: ['No working link', 'A link that says "Privacy policy", to a page that says what you do with people\'s details'],
  field_labels: ['The words sit inside the box and go away when you type', 'A label above each box that stays'],
  field_types: ['The phone shows the plain keyboard and fills in nothing', 'The number keyboard for phone, the email keyboard for email, and boxes the phone can fill in'],
  no_sideways: ['One item is wider than the phone', 'Let that item shrink to fit the phone'],
  tap_size: [null, 'A taller button, as wide as the phone screen'],
};
const isCode = (s) => /<\/?[a-z]|[a-z-]+:[^ ]+;|\d+px|autocomplete=/i.test(s);
const bare = (s) => { const t = plain(s).replace(/^\(([^()]*)\)$/, '$1'); return t[0] ? t[0].toUpperCase() + t.slice(1) : t; };
const words = (f, key) => { const own = OWNER[f.id]?.[key === 'now' ? 0 : 1]; return own && (isCode(f[key]) || (f.id === 'privacy_link' && key === 'now')) ? own : key === 'now' && !/^\(/.test(f.now) ? f.now : bare(f[key]); };
const end = (s) => { const t = plain(s); return /[.!?]$/.test(t) || !t ? t : t + '.'; };
const cut = (s, n) => (s.length > n ? s.slice(0, n).replace(/\s+\S*$/, '') + '...' : s);

const CSS = `
:root{--accent:__ACCENT__;--on:__ON__;--bar:__BAR__;--second:__SECOND__;--ink:#1c2226;--soft:#56616b;--line:#e3e1db;--ground:#f1efe9;--panel:#f7f6f2;--bad:#b3372b;--good:#1d7a4f}
*{box-sizing:border-box;margin:0}
body{background:var(--ground);color:var(--ink);font:16px/1.5 "Avenir Next","Segoe UI",Roboto,Helvetica,Arial,sans-serif;padding:28px 20px;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.sheet{max-width:920px;margin:0 auto;background:#fff;border-radius:14px;overflow:hidden;border:1px solid var(--line)}
header{background:var(--accent);color:var(--on);padding:18px 44px;display:flex;justify-content:space-between;align-items:center;gap:20px;border-bottom:5px solid var(--second)}
.who{display:flex;align-items:center;gap:14px;font-weight:600;font-size:18px}
.who img{height:38px;max-width:160px;object-fit:contain;background:#fff;border-radius:6px;padding:4px}
.when{font-size:15px;text-align:right;overflow-wrap:anywhere}
main{padding:28px 44px 30px}
h1{font-size:34px;line-height:1.2;font-weight:600;letter-spacing:-.02em;text-wrap:balance}
h2{font-size:19px;font-weight:600;margin-bottom:12px}
section{margin-top:34px}
.top{display:grid;grid-template-columns:auto 1fr;gap:8px 34px;align-items:center}
.score{font-size:92px;line-height:.95;font-weight:600;letter-spacing:-.04em;font-variant-numeric:tabular-nums;color:var(--state)}
.score small{font-size:19px;letter-spacing:0;color:var(--soft);font-weight:400;margin-left:6px}
.pill{display:inline-block;font-size:14px;font-weight:600;padding:3px 12px;border-radius:99px;white-space:nowrap}
.top .pill{margin-bottom:8px}
.scale{position:relative;padding:8px 0 30px;margin-top:18px}
.track{position:relative;height:16px;border-radius:8px;overflow:hidden;background:linear-gradient(90deg,#efbdb6 0 var(--pass),#bfe0cd var(--pass) 100%)}
.mark{position:absolute;top:2px;width:4px;height:28px;border-radius:2px;background:var(--ink);transform:translateX(-2px)}
.scale span{position:absolute;top:34px;font-size:14px;color:var(--soft);white-space:nowrap}
.scale .goal{transform:translateX(-50%)}
.first{background:var(--ground);border-radius:10px;padding:18px 24px;margin-top:14px}
.first ol{list-style:none;padding:0;display:grid;gap:10px}
.first li{display:grid;grid-template-columns:28px 1fr;gap:12px}
.n{display:inline-grid;place-items:center;width:26px;height:26px;border-radius:50%;background:var(--ink);color:#fff;font-size:14px;font-weight:600;font-variant-numeric:tabular-nums;flex:none}
.n.bad{background:var(--bad)}
.first b{display:block;line-height:1.35;font-weight:600}
.first p{font-size:15px;color:var(--soft);line-height:1.4}
.stop{list-style:none;padding:0;border-top:1px solid var(--line)}
.stop li{display:flex;gap:12px;padding:11px 0;border-bottom:1px solid var(--line)}
.areas{display:grid;gap:9px}
.areas div{display:grid;grid-template-columns:210px 1fr 88px;gap:14px;align-items:center;font-size:15px}
.areas i{display:block;height:14px;border-radius:7px;background:#e9e6de;overflow:hidden}
.areas i u{display:block;height:100%;background:var(--bar)}
.areas em{font-style:normal;text-align:right;font-variant-numeric:tabular-nums;font-weight:600}
.work{display:grid;grid-template-columns:232px 1fr;gap:32px;align-items:start}
.work.solo{grid-template-columns:1fr}
.shot{position:relative;margin-left:34px}
.shot img{display:block;width:100%;border:1px solid var(--line);border-radius:10px}
.shot .n{position:absolute;left:-34px;transform:translateY(-50%)}
.shot .n:after{content:"";position:absolute;left:26px;top:12px;width:10px;height:2px;background:inherit}
.cap{font-size:14px;color:var(--soft);margin-top:8px}
.fix+.fix{margin-top:22px;padding-top:22px;border-top:1px solid var(--line)}
.fix h3{display:flex;gap:10px;align-items:center;font-size:17px;font-weight:600;line-height:1.3}
.fix h3 .pill{font-size:13px;padding:2px 10px}
.fix>p{font-size:15px;margin:6px 0 10px}
.pair{display:grid;grid-template-columns:1fr 1fr;gap:10px}
.pair div{border-radius:10px;padding:10px 14px;font-size:15px;line-height:1.4;overflow-wrap:anywhere}
.pair span{display:block;font-size:13px;font-weight:600;margin-bottom:2px}
.was{background:#fbefed}.was span{color:var(--bad)}
.new{background:#e9f5ee}.new span{color:var(--good)}
.meta{color:var(--soft);font-size:14px!important;margin:8px 0 0!important}
.words{display:grid;gap:14px}
.words h3{font-size:15px;font-weight:600;margin-bottom:6px}
.heads{list-style:none;padding:0;border-top:1px solid var(--line)}
.heads li{padding:10px 0;border-bottom:1px solid var(--line);display:flex;gap:12px;justify-content:space-between;align-items:center}
.heads li:first-child{font-size:20px;font-weight:600;line-height:1.3}
.plainlist{padding-left:20px;font-size:15px}.plainlist li{margin:5px 0}
table{width:100%;border-collapse:collapse;font-size:15px}
th{text-align:left;font-weight:600;font-size:14px;color:var(--soft)}
td,th{padding:9px 14px 9px 0;border-bottom:1px solid var(--line);vertical-align:top}
td:first-child{width:38%}td:last-child{color:var(--soft);padding-right:0;overflow-wrap:anywhere}
footer{border-top:1px solid var(--line);margin-top:34px;padding-top:14px;font-size:14px;color:var(--soft)}
footer p+p{margin-top:4px}
@media(max-width:640px){
body{padding:0;background:#fff}.sheet{border:0;border-radius:0}
header{padding:12px 20px;flex-direction:column;align-items:flex-start;gap:2px}.when{text-align:left;font-size:14px}.when br{display:none}.who img{height:30px}
main{padding:18px 20px 24px}h1{font-size:23px}
.top{grid-template-columns:auto 1fr;gap:4px 18px}.score{font-size:62px}.score small{display:block;font-size:14px;margin:2px 0 0}.top .pill{margin-bottom:4px}
.scale{margin-top:10px}.scale .goal{transform:translateX(-82%)}.first{padding:14px 16px;margin-top:8px}.first li{grid-template-columns:26px 1fr}
.areas div{grid-template-columns:1fr auto;gap:3px 12px}.areas i{grid-column:1/-1;grid-row:2}
.work,.pair{grid-template-columns:1fr}.shot{max-width:260px;margin:0 auto;left:17px}.cap{text-align:center}
.heads li{align-items:flex-start;flex-direction:column;gap:4px}
table,tbody,tr,td{display:block}tr:first-child{display:none}td,td:first-child{width:auto;border:0;padding:0 0 4px}tr{padding:12px 0;border-bottom:1px solid var(--line)}
}
@page{size:Letter;margin:12mm 0}
@media print{
@page:first{margin-top:0}
body{padding:0;background:#fff;font-size:13.5px}.sheet{border:0;border-radius:0;max-width:none;overflow:visible}
header,main{padding-left:44px;padding-right:44px}main{padding-top:20px;padding-bottom:0}
h1{font-size:27px}.score{font-size:76px}section{margin-top:24px}
.stop li{padding:6px 0}.first{margin-top:8px;padding:14px 20px}.areas{gap:5px}.scale{margin-top:10px}
.fixes{break-before:page;margin-top:0}.work{display:block}.work>aside{float:left;width:200px;margin:0 26px 14px 0}.fix{display:flow-root}.fix+.fix{margin-top:14px;padding-top:14px}
.fix,.stop li,.areas,.first,tr,.heads li,.pair,footer,.shot{break-inside:avoid}h2,h3{break-after:avoid}
.after{clear:both}
}`;

function shell({ title, name, kind, date, page, colors, logo, state, body, foot }) {
  const good = (Array.isArray(colors) ? colors : []).filter(isHex), accent = good[0] || ACCENT;
  const css = CSS.replace('__ACCENT__', accent).replace('__ON__', onColor(accent)).replace('__BAR__', light(accent) < 0.3 ? accent : '#3f4a52').replace('__SECOND__', good[1] || accent);
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; img-src data:; style-src 'unsafe-inline'"><title>${esc(title)}</title><style>${css}</style></head>
<body><div class="sheet" style="--state:${state}"><header><div class="who">${logo ? `<img alt="" src="${esc(logo)}">` : ''}<span>${esc(name || 'Landing page')}</span></div><div class="when">${esc(kind)}, ${esc(date)}<br> ${esc(cut(String(page || ''), 80))}</div></header><main>
${body}
<footer>${foot.map((f) => `<p>${esc(f)}</p>`).join('')}</footer></main></div></body></html>
`;
}

const asDate = (d) => new Date(`${d}T12:00:00Z`).toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric', timeZone: 'UTC' });
const pill = (word, kind) => `<span class="pill" style="color:${PILL[kind][0]};background:${PILL[kind][1]}">${esc(word)}</span>`;
const list = (items) => `<ul class="plainlist">${items.map((x) => `<li>${esc(end(x))}</li>`).join('')}</ul>`;
const pair = (now, next) => `<div class="pair"><div class="was"><span>Now</span>${esc(now)}</div><div class="new"><span>Change to</span>${esc(next)}</div></div>`;

// Where a fix sits on the phone picture, as a point in page pixels. Null when the script does not know.
export function spot(fix, m) {
  const key = (s) => String(s || '').toLowerCase().replace(/\d+:\d\d(:\d\d)?/g, '').replace(/[\u2018\u2019]/g, "'").replace(/[^\p{L}\p{N}$]+/gu, ' ').trim();
  const b = m.phone?.boxes || {}, now = key(fix.now), ids = [fix.id, ...(fix.also || [])];
  if (ids.some((i) => ['field_count', 'field_labels', 'field_types', 'only_needed'].includes(i))) return b.form || null;
  if (ids.some((i) => ['tap_size', 'button_words'].includes(i))) return b.button || null;
  if (/^\(/.test(fix.now) || now.length < 6) return null; // "(no privacy link)": there is nothing to point at
  const near = (b.texts || []).filter((t) => { const k = key(t.text); return k.length > 5 && (k.includes(now) || now.includes(k)); });
  return near.sort((x, y) => Math.abs(key(x.text).length - now.length) - Math.abs(key(y.text).length - now.length))[0] || null;
}

function picture(a, m, jpg) {
  if (!jpg || !m.phone?.shot) return '';
  const { h } = m.phone.shot, used = [];
  const marks = a.fixes.map((f) => ({ f, s: spot(f, m) })).filter(({ s }) => s && s.y >= 0 && s.y < h - 12).sort((x, y) => x.s.y - y.s.y).map(({ f, s }) => {
    const room = 66, y = Math.max(s.y, 20, (used[used.length - 1] ?? -room) + room); // numbers never sit on each other
    used.push(y);
    return `<span class="n${f.hard_fail ? ' bad' : ''}" style="top:${(y / h * 100).toFixed(2)}%">${f.rank}</span>`;
  });
  const tall = m.phone.page_height > h + 40 ? 'The top of the page on a phone.' : 'The page on a phone.';
  return `<aside><div class="shot"><img alt="The page on a phone" src="data:image/jpeg;base64,${jpg.toString('base64')}">${marks.join('')}</div><p class="cap">${tall}${marks.length ? ' The numbers match the fixes.' : ''}</p></aside>`;
}

// The form test as a table. It fits in both reports.
export function formSection(d, heading = 'Does the form work?') {
  const n = d.summary;
  return `<section class="after"><h2>${esc(heading)}</h2><p style="margin-bottom:10px">${n.pass} passed, ${n.fail} failed, ${n.not_tested} not tested. ${d.mode === 'dry run' ? 'This was a practice run. No lead was sent.' : 'We sent marked test leads.'}</p>
<table><tr><th>Check</th><th>Result</th><th>What we saw</th></tr>${d.rows.map((r) => `<tr><td>${esc(r.what)}</td><td>${pill(r.result === 'pass' ? 'Pass' : r.result === 'fail' ? 'Fail' : 'Not tested', r.result)}</td><td>${esc(cut(end(r.saw), 260))}</td></tr>`).join('')}</table></section>`;
}

export function auditHtml(a, m, { jpg = null, logo = '', form = null } = {}) {
  const ok = a.result === 'PASS', open = a.result === 'NOT ENOUGH CHECKED', state = ok ? PILL.pass[0] : open ? PILL['not tested'][0] : PILL.fail[0];
  const base = { title: `Landing page report: ${m.client?.name || a.page}`, name: m.client?.name, kind: 'Landing page report', date: asDate(a.date), page: a.address || a.page, colors: m.client?.colors, logo, state };
  if (m.dead) return shell({ ...base, body: `${pill('Not ready', 'fail')}<h1>This page does not open, so it cannot run ads.</h1><section><h2>What happened</h2><p>${esc(end(m.dead[0].toUpperCase() + m.dead.slice(1)))} Nothing else could be checked. Fix this first.</p></section>${form ? formSection(form) : ''}`, foot: [] });
  const hardFixes = a.fixes.filter((f) => f.hard_fail), listed = new Set(hardFixes.flatMap((f) => [f.id, ...f.also])), extra = a.hard_fails.filter((h) => !listed.has(h.id)), count = hardFixes.length + extra.length;
  const verdict = ok ? `This page is ready for ads.` : open ? 'We have not checked enough to judge this page yet.' : count ? `This page is not ready for ads: ${count} problem${count === 1 ? '' : 's'} must be fixed first.` : `This page is not ready for ads: it needs ${a.pass_mark} points and has ${a.score}.`;
  const share = Math.min(100, a.score / (a.points_checked || 1) * 100);
  const short = (f) => (/^\(delete/i.test(f.change_to) ? `Take out: "${f.now}"` : /^\(/.test(f.now) ? end(f.problems[0].saw) : isCode(f.change_to) ? words(f, 'change_to') : `Change it to: "${plain(f.change_to)}"`);
  const c = a.copy, best = c.headline.options[c.headline.best - 1], heads = [best, ...c.headline.options.filter((_, i) => i !== c.headline.best - 1)];
  const shot = picture(a, m, jpg);
  const body = `<div class="top"><div class="score">${a.score}<small>of ${a.points_checked}</small></div><div>${pill(ok ? 'Pass' : open ? 'Not finished' : 'Not ready', ok ? 'pass' : open ? 'not tested' : 'fail')}<h1>${esc(verdict)}</h1></div></div>
<div class="scale" style="--pass:${a.pass_mark}%"><div class="track"></div><i class="mark" style="left:${share.toFixed(1)}%"></i><span style="left:0">0</span><span class="goal" style="left:${a.pass_mark}%">Pass mark ${a.pass_mark}</span><span style="right:0">100</span></div>
${a.fixes.length ? `<div class="first"><h2>${ok ? 'Make it better' : 'Fix these first'}</h2><ol>${a.fixes.slice(0, 3).map((f) => `<li><span class="n${f.hard_fail ? ' bad' : ''}">${f.rank}</span><div><b>${esc(plain(f.where))}</b><p>${esc(cut(short(f), 110))}</p></div></li>`).join('')}</ol></div>` : ''}
${count ? `<section><h2>These stop the page at any score</h2><ul class="stop">${hardFixes.map((f) => `<li><span class="n bad">${f.rank}</span><span>${esc(end(f.problems[0].saw))}</span></li>`).join('')}${extra.map((h) => `<li><span class="n bad">!</span><span>${esc(end(h.saw))}</span></li>`).join('')}</ul></section>` : ''}
<section><h2>Score by area</h2><div class="areas">${a.areas.map((x) => `<div><span>${esc(x.name)}</span><i><u style="width:${x.checked ? (x.points / x.checked * 100).toFixed(0) : 0}%"></u></i><em>${x.checked ? `${x.points} of ${x.checked}` : 'not checked'}</em></div>`).join('')}</div></section>
${a.fixes.length ? `<section class="fixes"><h2>The ${a.fixes.length === 1 ? 'fix' : `${a.fixes.length} fixes`}, most important first</h2><div class="work${shot ? '' : ' solo'}">${shot}<div>${a.fixes.map((f) => `<article class="fix"><h3><span class="n${f.hard_fail ? ' bad' : ''}">${f.rank}</span>${esc(plain(f.where))}${f.hard_fail ? pill('Must fix', 'fail') : ''}</h3><p>${f.problems.map((p) => esc(end(p.saw))).join(' ')}</p>${pair(words(f, 'now'), words(f, 'change_to'))}<p class="meta">Work: ${esc(f.effort)}. Worth ${f.worth} point${f.worth === 1 ? '' : 's'}. ${[...new Set(f.problems.map((p) => p.how))].map((h) => (h === 'measured' ? 'Measured by a script' : 'Judged by eye')).join(' and ').replace(/ and J/, ' and j').replace(/ and M/, ' and m')}.</p></article>`).join('')}</div></div></section>` : ''}
${a.later.length ? `<section class="after"><h2>Later</h2>${list(a.later.map((x) => x.saw))}</section>` : ''}
${form ? formSection(form) : ''}
<section class="after"><h2>Better words</h2><div class="words"><div><h3>Headline. Now: "${esc(c.headline.now || 'none')}"</h3><ul class="heads">${heads.map((h, i) => `<li><span>${esc(h)}</span>${i === 0 ? pill('Our pick', 'pass') : ''}</li>`).join('')}</ul></div>${['offer', 'button', 'proof'].map((k) => `<div><h3>${k[0].toUpperCase() + k.slice(1)}</h3>${pair(c[k].now || 'Nothing on the page', c[k].change_to)}</div>`).join('')}</div></section>
<section><h2>Could not check</h2>${list(a.could_not_check)}</section>`;
  return shell({ ...base, body, foot: ['Measured: a script read it from the page. Judged: we looked at the page and decided. The points are our own scale.', 'A fix cannot promise more leads. Make the change, then watch your cost per lead.', 'Every number in the new words comes from the page, the ad or your business facts. Nothing changes until you say yes.'] });
}

export function formHtml(d, brand = {}) {
  const n = d.summary, word = n.fail ? 'fail' : n.not_tested ? 'not tested' : 'pass', total = n.pass + n.fail + n.not_tested;
  const verdict = n.fail ? `The form is not ready: ${n.fail} of ${total} checks failed.` : n.not_tested ? `Nothing failed, but ${n.not_tested} of ${total} checks are not done yet.` : 'The form works: every check passed.';
  const body = `<div class="top"><div class="score">${n.pass}<small>of ${total} passed</small></div><div>${pill(word === 'pass' ? 'Pass' : word === 'fail' ? 'Not ready' : 'Not finished', word)}<h1>${esc(verdict)}</h1></div></div>
${formSection(d, 'The checks')}
<section><h2>Ways through the form</h2>${list(d.paths.map((p) => `${p.path}${p.last_button ? `. It ends at the "${p.last_button}" button` : ''}`))}</section>`;
  return shell({ title: `Form test: ${brand.name || d.page}`, name: brand.name, kind: 'Form test', date: asDate(d.date), page: d.page, colors: brand.colors, logo: brand.logo, state: PILL[word][0], body, foot: ['This test shows that the form works. A separate tracking check, right before launch, shows that Meta ties each lead to the right ad.'] });
}

// The logo, built into the file. Only a small picture inside the client folder is read.
export function readLogo(clientDir) {
  if (!clientDir) return '';
  let root; try { root = fs.realpathSync(clientDir); } catch { return ''; }
  for (const [ext, kind] of [['png', 'png'], ['svg', 'svg+xml'], ['jpg', 'jpeg'], ['webp', 'webp']]) {
    try { const f = fs.realpathSync(path.join(root, 'brand', `logo.${ext}`)); if (f.startsWith(root + path.sep) && fs.statSync(f).size < 400000) return `data:image/${kind};base64,${fs.readFileSync(f).toString('base64')}`; } catch { /* no such logo */ }
  }
  return '';
}
