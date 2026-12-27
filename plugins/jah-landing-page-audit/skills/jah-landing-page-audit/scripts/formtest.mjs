#!/usr/bin/env node
// Test that a lead form works. Dry run by default: every save is caught inside the browser and never leaves it.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';
import { launch, args, readJson, readFacts, today, sleep, pool, PIXEL_SPY, Usage } from './browser.mjs';
import { formHtml, readLogo } from './report.mjs';

const HELP = `Test a lead form.

  formtest.mjs paths  --url ADDRESS [--out FOLDER] [--max-walks 100]
      lists every way through the form, with the answers that change the questions. Sends nothing.
  formtest.mjs test   --url ADDRESS --folder FOLDER [--plan form-test.json] [--out FOLDER]
      dry run: tests the form with a pretend save. Nothing leaves the browser.
      add --send --yes-from "NAME" --delete-by "NAME" to send marked test leads for real
      [--max-leads 10] [--log-url http://localhost:PORT/__log]
  formtest.mjs record --out FOLDER [--rows EXPORT.csv|.json] [--notice "what arrived, where, when"] [--phone "which phone, what you saw"]
      adds what you saw after a real send, and writes test-results.md and report.html again

The page's site must be listed in advertiser.json (or an old client.json): "owned_pages": ["https://offer.example.com"]. localhost is always allowed.
form-test.json (optional): {"routes": [{"answers": {"field name": "answer"}, "goes_to": "/thank-you"}]}
Exit 0 = every check passed. 1 = something failed. 3 = nothing failed, but some checks were not tested. 2 = wrong use or refused.`;

const NAME = 'TEST DELETE ME';
const TAGS = { utm_source: 'meta', utm_medium: 'paid', utm_campaign: 'QA-campaign', utm_term: 'QA-adset', utm_content: 'QA-ad' };
const CHECKS = [
  ['paths', 'Every path through the form can be finished'],
  ['save_first', 'The thank-you shows only after the lead is saved'],
  ['lead_saved', 'The lead is in the lead list'],
  ['one_lead', 'Tapping the button twice makes 1 lead'],
  ['bad_input', 'Empty boxes and a bad email are stopped, with a message'],
  ['notice', 'The business gets the notice'],
  ['tags', 'The ad tags and the click id are saved with the lead'],
  ['one_id', 'The page and the server tell Meta about the lead with the same id'],
  ['thank_you', 'The thank-you page has its own address, and opening it alone does not count a lead'],
  ['routes', 'Each answer goes to the right place'],
  ['phone_size', 'The form works at phone size and at desktop size'],
  ['real_phone', 'The form works on a real phone, opened from the ad'],
];

// ---------- may we test this page? ----------
export function isOwned(url, client) {
  const u = new URL(url);
  if (['localhost', '127.0.0.1', '[::1]'].includes(u.hostname)) return true;
  return (Array.isArray(client?.owned_pages) ? client.owned_pages : []).some((o) => {
    let w; try { w = new URL(o); } catch { return false; }
    const base = w.pathname.replace(/\/+$/, '');
    return w.origin === u.origin && (u.pathname === base || u.pathname.startsWith(base + '/'));
  });
}

// ---------- runs inside the page ----------
const IN_PAGE = `(() => {
  const clean = (t) => (t || '').replace(/\\s+/g, ' ').trim();
  const txt = (e) => { if (!e) return ''; const out = [], w = document.createTreeWalker(e, NodeFilter.SHOW_TEXT); while (w.nextNode()) out.push(w.currentNode.data); return clean(out.join(' ')).replace(/ ([.,?!])/g, '$1'); };
  const shown = (e) => { const s = getComputedStyle(e), b = e.getBoundingClientRect(); return b.width > 1 && b.height > 1 && s.visibility !== 'hidden' && s.display !== 'none' && +s.opacity > 0.05 && b.right > 0 && !e.closest('[aria-hidden="true"]'); };
  const seen = (e) => shown(e) || (['radio', 'checkbox'].includes(e.type) && e.labels && e.labels[0] && shown(e.labels[0]));
  const isField = (e) => e.matches('input,select,textarea') && !['hidden', 'submit', 'button', 'image', 'reset', 'file'].includes(e.type);
  const root = () => { const f = [...document.forms].map((x) => [x, [...x.elements].filter(isField).length]).sort((a, b) => b[1] - a[1])[0]; return f && f[1] ? f[0] : document.body; };
  const labelOf = (e) => clean([...(e.labels || [])].map(txt).join(' ')) || clean(e.getAttribute('aria-label')) || e.placeholder || e.name || e.id;
  const groupLabel = (e) => txt(e.closest('fieldset') && e.closest('fieldset').querySelector('legend')) || clean(e.closest('[role=radiogroup]') && e.closest('[role=radiogroup]').getAttribute('aria-label')) || e.name;
  const btnText = (b) => clean(txt(b) || b.value || b.getAttribute('aria-label'));
  const buttons = () => [...root().querySelectorAll('button,input[type=submit],input[type=button]')].filter((b) => shown(b));
  const isNext = (t) => /^(next|continue|keep going|go on)\\b/i.test(t), isBack = (t) => /^(back|previous|go back|start over|close|x|\u00d7)$/i.test(t);
  const optionsOf = (s) => [...s.options].filter((o) => !o.disabled && o.value !== '' && clean(o.text));
  const put = (e, v) => { const p = e.tagName === 'SELECT' ? HTMLSelectElement : e.tagName === 'TEXTAREA' ? HTMLTextAreaElement : HTMLInputElement; Object.getOwnPropertyDescriptor(p.prototype, 'value').set.call(e, v); for (const n of ['input', 'change', 'blur']) e.dispatchEvent(new Event(n, { bubbles: true })); };
  const T = window.__t = {
    state() {
      const fields = [], names = new Set();
      for (const e of [...root().querySelectorAll('input,select,textarea')].filter(isField).filter(seen)) {
        if (e.type === 'radio') { if (names.has(e.name)) continue; names.add(e.name);
          const all = [...root().querySelectorAll('input[type=radio]')].filter((r) => r.name === e.name && !r.disabled && seen(r));
          fields.push({ key: e.name || 'radio', label: groupLabel(e), type: 'choice', options: all.map(labelOf) }); }
        else if (e.tagName === 'SELECT') fields.push({ key: e.name || e.id, label: labelOf(e), type: 'choice', options: optionsOf(e).map((o) => clean(o.text)) });
        else fields.push({ key: e.name || e.id || labelOf(e), label: labelOf(e), type: e.type });
      }
      const b = buttons().map((x) => ({ text: btnText(x), submit: x.type === 'submit' })).filter((x) => !isBack(x.text));
      const submit = b.find((x) => x.submit && !isNext(x.text)), next = b.find((x) => isNext(x.text)) || (!submit && b.length === 1 ? b[0] : undefined), cards = next || submit ? [] : b.map((x) => x.text).filter(Boolean);
      const head = [...root().querySelectorAll('h1,h2,h3,h4,legend,p')].filter(shown).map(txt)[0] || 'Pick one';
      return { fields, next: next && next.text, submit: submit && submit.text, cards, head, custom: [...root().querySelectorAll('[role=radio],[role=listbox],[role=combobox],[role=option]')].filter(shown).length };
    },
    choose(key, option) {
      const el = [...root().querySelectorAll('input[type=radio],select')].filter((e) => (e.name || e.id || 'radio') === key && (e.tagName === 'SELECT' || seen(e)));
      if (el[0] && el[0].tagName === 'SELECT') { const o = optionsOf(el[0]).find((x) => clean(x.text) === option); if (!o) return false; put(el[0], o.value); return true; }
      const r = el.find((e) => labelOf(e) === option); if (r) { r.click(); return true; }
      const c = buttons().find((x) => btnText(x) === option); if (c) { c.click(); return true; }
      return false;
    },
    fill(v) {
      for (const e of [...root().querySelectorAll('input,textarea')].filter(isField).filter(seen)) {
        const n = (e.name + ' ' + labelOf(e) + ' ' + e.autocomplete).toLowerCase();
        if (e.type === 'radio') continue;
        if (e.type === 'checkbox') { if (!e.checked && (e.required || /consent|agree|privacy|contact me|terms/.test(n) || !root().querySelector('input[type=checkbox]:checked'))) e.click(); continue; }
        if (e.value) continue;
        const later = new Date(Date.now() + 9 * 864e5).toISOString();
        put(e, e.type === 'email' || /e-?mail/.test(n) ? v.email : e.type === 'tel' || /phone|mobile/.test(n) ? v.phone : e.type === 'date' ? later.slice(0, 10) : e.type === 'datetime-local' ? later.slice(0, 16) : e.type === 'time' ? '10:00' : e.type === 'month' ? later.slice(0, 7)
          : ['number', 'range'].includes(e.type) ? String(e.min || 1) : e.type === 'url' ? 'https://example.com' : /zip|postal/.test(n) ? '10001' : /first/.test(n) ? 'TEST' : /last|surname/.test(n) ? 'DELETE ME' : v.name);
      }
    },
    set(kind, value) { // kind: "email" or "all"
      for (const e of [...root().querySelectorAll('input,textarea')].filter(isField).filter(seen)) {
        if (['radio', 'checkbox'].includes(e.type)) { if (kind === 'all' && e.type === 'checkbox' && e.checked) e.click(); continue; }
        if (kind === 'all' || e.type === 'email' || /e-?mail/i.test(e.name + labelOf(e))) put(e, value);
      }
    },
    press(times) { const s = T.state(), t = s.submit || s.next, b = buttons().find((x) => btnText(x) === t); if (!b) return false; b.scrollIntoView({ block: 'center' }); for (let i = 0; i < times; i++) b.click(); return true; },
    nativeStop() { const f = root(); return f.tagName === 'FORM' && !f.noValidate && !f.checkValidity(); },
    lines: () => document.body.innerText.split('\\n').map(clean).filter(Boolean),
  };
  // Keep the form in this tab, so this script always sees what it sends.
  addEventListener('submit', (e) => { if (e.target && e.target.target) e.target.target = '_self'; }, true);
})()`;
const NO_SOCKETS = `(() => { const Dead = function () { this.send = this.close = this.addEventListener = () => {}; }; window.WebSocket = window.EventSource = Dead; })()`;

const idIn = (body) => (String(body || '').match(/"?event_?id"?\s*[:=]\s*"?([\w.-]+)/i) || [])[1];

// ---------- one visit to the page ----------
// mode: "pretend" answers each save with "ok" inside the browser. "broken" answers with an error. "send" lets it through.
async function visit(chrome, url, { mode, view = 'phone', who, delay = 250, saveUrls = new Set() }) {
  const p = await chrome.page(view), seen = { saves: [], leads: [], others: 0, pixel: false };
  const note = (c) => { seen.pixel = true; if (c.call.startsWith('track') && c.name && c.name !== 'PageView') seen.leads.push({ name: c.name, id: c.id, at: Date.now() }); };
  p.on('Runtime.bindingCalled', (e) => { if (e.name === '__note') note(JSON.parse(e.payload)); });
  await p.send('Runtime.addBinding', { name: '__note' });
  await p.send('Page.addScriptToEvaluateOnNewDocument', { source: PIXEL_SPY });
  await p.send('Page.addScriptToEvaluateOnNewDocument', { source: `addEventListener('DOMContentLoaded',()=>{${IN_PAGE}})` });
  if (mode !== 'send') await p.send('Page.addScriptToEvaluateOnNewDocument', { source: NO_SOCKETS });
  const plain = (s) => { try { return decodeURIComponent(String(s).replace(/\+/g, ' ')); } catch { return String(s); } };
  const marked = (s) => [who.email, NAME].some((m) => plain(s).includes(m));
  p.on('Network.responseReceived', async (e) => {
    const s = seen.saves.find((x) => x.net === e.requestId); if (!s) return;
    s.status = e.response.status; s.answered = Date.now();
  });
  p.on('Network.loadingFinished', async (e) => { const s = seen.saves.find((x) => x.net === e.requestId); if (s && mode === 'send') try { s.reply = (await p.send('Network.getResponseBody', { requestId: e.requestId })).body.slice(0, 5000); } catch { /* the page moved on */ } });
  p.on('Fetch.requestPaused', async (e) => {
    const { request: q, requestId, resourceType } = e, go = (m, a = {}) => p.send(m, { requestId, ...a }).catch(() => {});
    if (/facebook\.com\/tr\b/.test(q.url)) return go('Fetch.failRequest', { errorReason: 'BlockedByClient' }); // the spy already noted it
    const body = q.postData || (q.postDataEntries || []).map((x) => Buffer.from(x.bytes || '', 'base64').toString()).join('');
    const write = !['GET', 'HEAD', 'OPTIONS'].includes(q.method), bare = q.url.split('?')[0];
    const save = write ? marked(body) || marked(q.url) || saveUrls.has(bare) : marked(q.url) && !seen.saves.length;
    if (save) seen.saves.push({ url: bare, method: q.method, body: plain(body || q.url), page: resourceType === 'Document', at: Date.now(), net: e.networkId });
    if (mode === 'send' || (!write && !save)) return go('Fetch.continueRequest');
    const id = idIn(plain(body));
    const cors = [{ name: 'content-type', value: 'application/json' }, { name: 'access-control-allow-origin', value: q.headers.Origin || q.headers.origin || '*' }, { name: 'access-control-allow-credentials', value: 'true' }];
    if (!save) { seen.others++; return go('Fetch.fulfillRequest', { responseCode: 204, responseHeaders: cors.slice(1) }); }
    const mine = seen.saves.at(-1);
    await sleep(delay); mine.answered = Date.now(); mine.status = mode === 'broken' ? 500 : 200;
    const reply = mode === 'broken' ? { ok: false, success: false, error: 'test' } : { ok: true, success: true, ...(id ? { event_id: id } : {}) };
    return go('Fetch.fulfillRequest', { responseCode: mine.status, responseHeaders: cors, body: Buffer.from(JSON.stringify(reply)).toString('base64') });
  });
  await p.send('Fetch.enable', { patterns: [{ urlPattern: '*' }] });
  const got = await p.goto(url);
  if (got.error || got.status >= 400) { await p.close(); throw new Error(`The page did not open (${got.error || got.status})`); }
  if (!(await p.eval('!!window.__t'))) await p.eval(IN_PAGE);
  p.seen = seen; p.where = () => p.eval('location.href').catch(() => '');
  return p;
}

// Goes through the form to the last button. Past the given answers it picks the first option, and notes each question.
async function walk(p, who, answers, maxNext = 20) {
  const asked = new Set(), fields = [], asks = []; let nexts = 0;
  const add = (l) => { if (!fields.includes(l)) fields.push(l); };
  for (let i = 0; i < 60; i++) {
    const s = await p.eval('window.__t.state()');
    const cardKey = 'cards: ' + s.head;
    let q = s.fields.find((f) => f.type === 'choice' && !asked.has(f.key) && f.options.length);
    if (!q && !s.submit && !s.next && s.cards.length > 1 && !asked.has(cardKey)) q = { key: cardKey, label: s.head, options: s.cards };
    s.fields.filter((f) => f.type !== 'choice').forEach((f) => add(f.label));
    if (q) {
      add(q.label);
      asked.add(q.key);
      const a = answers[asks.length] || { option: q.options[0] };
      asks.push({ key: q.key, label: q.label, options: q.options });
      if (!(await p.eval((k, o) => window.__t.choose(k, o), q.key, a.option))) return { end: 'lost', asks, fields, nexts };
      await sleep(200); continue;
    }
    await p.eval((v) => window.__t.fill(v), who); await sleep(60);
    const after = await p.eval('window.__t.state()');
    if (after.fields.length !== s.fields.length) continue; // an answer opened a new question
    if (s.submit) return { end: 'button', button: s.submit, asks, fields, nexts, custom: s.custom };
    if (!s.next) return { end: 'no button', asks, fields, nexts, custom: s.custom };
    if (nexts >= maxNext) return { end: 'button', button: s.next, asks, fields, nexts, custom: s.custom };
    await p.eval('window.__t.press(1)'); await sleep(350);
    if (p.seen.saves.length) return { end: 'button', button: s.next, asks, fields, nexts, custom: s.custom }; // that "next" was the send button
    const now = await p.eval('window.__t ? window.__t.state() : null');
    if (!now || JSON.stringify(now) === JSON.stringify(after)) return { end: 'stuck', button: s.next, asks, fields, nexts };
    nexts++;
  }
  return { end: 'stuck', asks, fields, nexts };
}

async function explore(chrome, url, who, { maxWalks = 100, keepApart = [] } = {}) {
  let walks = 0, cut = 0; const notes = new Set(), slot = pool(4);
  const go = (answers) => slot(async () => {
    const p = await visit(chrome, url, { mode: 'pretend', who });
    try { return await walk(p, who, answers); } finally { await p.close(); }
  });
  async function grow(answers, known) {
    if (!known && walks >= maxWalks) { cut++; return [{ end: 'not walked', answers: [], fields: [], nexts: 0 }]; }
    if (!known) walks++;
    const w = known || await go(answers), q = w.asks[answers.length];
    if (w.custom) notes.add('The form has home-made pickers this script cannot press. Walk those by hand');
    if (!q) return [{ end: w.end, button: w.button, answers: [], fields: w.fields, nexts: w.nexts }];
    let opts = q.options;
    if (opts.length > 12) { notes.add(`"${q.label}" has ${opts.length} answers. Only the first and the last were walked`); opts = [opts[0], opts.at(-1)]; }
    const subs = await Promise.all(opts.map((o, i) => grow([...answers, { key: q.key, option: o }], i === 0 ? w : null)));
    const groups = new Map(); // answers that lead to the same questions are one path
    opts.forEach((o, i) => {
      const k = (keepApart.some((x) => x.key === q.key && sameAnswer(o, x.option)) ? o : '') + JSON.stringify(subs[i]);
      if (groups.has(k)) groups.get(k).same.push(o); else groups.set(k, { option: o, same: [], sub: subs[i] });
    });
    return [...groups.values()].flatMap((g) => g.sub.map((x) => ({ ...x, answers: [{ key: q.key, label: q.label, option: g.option, same: g.same }, ...x.answers] })));
  }
  const paths = await grow([], null);
  if (cut) notes.add(`Stopped after ${maxWalks} walks. ${cut} branches were not walked. Raise --max-walks`);
  return { paths, notes: [...notes] };
}

// The plan may hold the whole answer or just its first words, in any capitals.
const sameAnswer = (option, planned) => option.toLowerCase().startsWith(String(planned).toLowerCase().trim());

const sayPath = (p) => (p.answers.length ? p.answers.map((a) => `${a.label} = ${[a.option, ...a.same].join(' or ')}`).join(', then ') : 'No choices in the form');

// Presses the send button and waits for what happens.
async function submit(p, presses = 1, waitMs = 7000) {
  const before = new Set(await p.eval('window.__t.lines()')), from = new URL(await p.where()), t0 = Date.now();
  const pressed = await p.eval((n) => window.__t.press(n), presses).catch(() => true); // the page may move away at once
  const r = { pressed, thanks: false, thanks_at: 0, moved: false, message: '', native: await p.eval('window.__t ? window.__t.nativeStop() : false').catch(() => false) };
  while (Date.now() - t0 < waitMs) {
    await sleep(80);
    let here, lines; try { here = new URL(await p.where()); lines = await p.eval('document.body.innerText.split("\\n").map(t=>t.replace(/\\s+/g," ").trim()).filter(Boolean)'); } catch { continue; }
    const fresh = lines.filter((l) => !before.has(l)), moved = here.pathname !== from.pathname || here.host !== from.host;
    const saved = p.seen.saves.at(-1), words = fresh.find((l) => /\b(thank you|thanks|you'?re (in|booked)|we (got|have) your|request (is in|received)|we('ll| will) (call|be in touch|contact))\b/i.test(l));
    if ((moved && !saved?.page) || words) { r.thanks = true; r.thanks_at = Date.now(); r.moved = moved; r.address = here.href; await sleep(500); break; }
    if (moved) { r.moved = true; r.address = here.href; await sleep(500); break; }
    r.message = fresh[0] || '';
    if (saved ? saved.answered && Date.now() - saved.answered > 1500 : Date.now() - t0 > 1500) break;
  }
  return r;
}

const hasTags = (text, click) => [...Object.entries(TAGS).map(([k, v]) => [k, v]), ['fbclid', click]].filter(([, v]) => !text.includes(v)).map(([k]) => k);

async function readLog(url) {
  const u = new URL(url);
  if (!['localhost', '127.0.0.1'].includes(u.hostname)) throw new Usage('--log-url is only for a test server on your own computer');
  const d = await (await fetch(url)).json(), log = Array.isArray(d.log) ? d.log : [];
  const rows = log.length || !Array.isArray(d.saved) ? log.filter((x) => x.saved && !/\.status\.json$/.test(x.saved)).map((x) => JSON.stringify(x)) : d.saved.map((x) => JSON.stringify(x));
  const meta = (d.sent_to_meta || log.filter((x) => x.event).map((x) => x.event)).map((x) => x.event_id || '');
  return { rows, meta, notices: (d.notices || []).map((x) => JSON.stringify(x)) };
}

// ---------- the test ----------
async function test(a) {
  if (!a.url || !/^https?:\/\//i.test(a.url)) throw new Usage('--url is needed, and it starts with https:// or http://');
  const client = a.client ? readFacts(a.client) : null;
  const refuse = (u) => new Usage(`REFUSED: ${new URL(u).origin} is not listed in advertiser.json (or client.json) under "owned_pages". Only test a page the person owns. If it is theirs, and they say yes, add it: "owned_pages": ["${new URL(u).origin}"]`);
  if (!isOwned(a.url, client)) throw refuse(a.url);
  if (a.send && (!a['yes-from'] || !a['delete-by'])) throw new Usage('--send needs --yes-from "who said yes" and --delete-by "who deletes the test leads"');
  if (a['log-url']) await readLog(a['log-url']).catch((e) => { throw e instanceof Usage ? e : new Usage('--log-url did not answer'); });
  const plan = a.plan ? readJson(a.plan) : { routes: [] }, routes = plan.routes || [], run = Date.now().toString(36) + Math.random().toString(36).slice(2, 6), click = 'QATEST' + run.toUpperCase();
  const keepApart = routes.flatMap((r) => Object.entries(r.answers || {}).map(([key, option]) => ({ key, option })));
  const whoFor = (n) => ({ name: NAME, phone: '2025550143', email: `test-delete-me-${run}-${n}@example.com` });
  const link = new URL(a.url); for (const [k, v] of Object.entries({ ...TAGS, fbclid: click })) link.searchParams.set(k, v);
  const out = a.out || path.join(a.client ? path.join(a.client, 'reference') : '.', `form-test-${today()}`);
  if (fs.existsSync(path.join(out, 'test-results.json'))) throw new Usage(`${out} already holds a test. Use a new --out folder, so nothing is written over`);
  const res = Object.fromEntries(CHECKS.map(([id]) => [id, { result: 'not tested', saw: 'No lead was sent, so there was nothing to look at' }]));
  const set = (id, result, saw) => { res[id] = { result, saw }; };
  const leads = [];
  const chrome = await launch();
  try {
    const first = await visit(chrome, link.href, { mode: 'pretend', who: whoFor(0) }), landed = await first.where(); await first.close();
    if (!isOwned(landed, client)) throw refuse(landed);
    const { paths, notes } = await explore(chrome, link.href, whoFor(0), { maxWalks: Number(a['max-walks'] || 100), keepApart });
    const good = paths.filter((p) => p.end === 'button');
    const dead = paths.filter((p) => !['button', 'not walked'].includes(p.end));
    if (!notes.length && !paths.some((p) => p.fields.length)) throw new Usage('No form was found on the page. If the form is in a box from another site, test that address');
    set('paths', dead.length ? 'fail' : notes.length ? 'not tested' : 'pass', dead.length ? dead.map((p) => `${sayPath(p)}: no way to finish (${p.end})`).join('. ') : [`${good.length} path${good.length === 1 ? '' : 's'} walked to the last button`, ...notes].join('. '));
    if (!good.length) return finish();
    fs.mkdirSync(out, { recursive: true });
    const saveUrls = new Set(), say = a.send ? '' : ' (pretend save)';

    // One visit: fill in the path, change something, press the button.
    const play = async (n, pathItem, opt, change) => {
      const who = whoFor(n), p = await visit(chrome, link.href, { who, saveUrls, ...opt });
      try {
        const w = await walk(p, who, pathItem.answers, pathItem.nexts);
        if (w.end !== 'button') return { lost: true, seen: p.seen, who };
        if (change) await p.eval(change.kind ? (k, v) => window.__t.set(k, v) : () => {}, change.kind, change.value);
        const r = await submit(p, opt.presses || 1);
        if (opt.shot) await p.shot(path.join(out, opt.shot)).catch(() => {});
        p.seen.saves.forEach((s) => saveUrls.add(s.url));
        return { ...r, seen: p.seen, who };
      } finally { await p.close(); }
    };

    // 1. Each path with a pretend save
    const slot = pool(4), dry = (i) => play(`dry${i + 1}`, good[i], { mode: 'pretend', shot: a.send ? '' : `path-${i + 1}-after.png` });
    const runOne = await dry(0); // first and alone: it shows which address saves the lead
    const [desk, broke, twice, blank, wrong, ...more] = await Promise.all([
      () => play('desk', good[0], { mode: 'pretend', view: 'desktop' }),
      () => play('broken', good[0], { mode: 'broken' }),
      () => play('twice', good[0], { mode: 'pretend', presses: 2, delay: 900 }),
      () => play('blank', good[0], { mode: 'pretend' }, { kind: 'all', value: '' }),
      () => play('wrong', good[0], { mode: 'pretend' }, { kind: 'email', value: 'not-an-email' }),
      ...good.slice(1).map((_, i) => () => dry(i + 1)),
    ].map(slot));
    const runs = [runOne, ...more];
    const done = (r) => r && !r.lost && r.thanks;
    set('phone_size', [...runs, desk].every((r) => r.seen.saves.length && done(r)) ? 'pass' : [...runs, desk].some((r) => !r.seen.saves.length) ? 'fail' : 'not tested',
      [...runs, desk].some((r) => !r.seen.saves.length) ? 'The button was pressed with good answers, and no lead was sent' : [...runs, desk].every(done) ? 'Filled in and sent at 390 and 1280 pixels wide (pretend save)' : 'The lead was sent, but the page did not accept the pretend answer, so the rest needs a real send');

    // 2. The save fails: no thank-you, no Lead
    if (!broke.seen.saves.length) set('save_first', 'fail', broke.thanks ? 'The page says thank you and sends no lead at all' : 'No save was seen');
    else {
      const early = broke.thanks, lead = broke.seen.leads.length;
      if (early || lead) set('save_first', 'fail', `The save was made to fail. ${early ? 'The page still said thank you' : 'No thank-you was shown'}${lead ? ', and it still told Meta about a lead' : ''}`);
      else if (broke.seen.saves[0].page) set('save_first', 'not tested', 'The form loads a new page from the server, so a failed save cannot be copied here. Ask the builder to make the save fail once');
      else set('save_first', broke.message ? 'pass' : 'fail', broke.message ? `The save was made to fail. The page said "${broke.message}", showed no thank-you, and told Meta nothing` : 'The save was made to fail. The page showed no message, so the person does not know');
    }

    // 3. Two taps
    const ids = twice.seen.saves.map((s) => idIn(s.body));
    const sameId = ids.length > 1 && ids[0] && ids.every((x) => x === ids[0]);
    if (twice.seen.saves.length) set('one_lead', twice.seen.saves.length === 1 ? 'pass' : sameId ? 'not tested' : 'fail', twice.seen.saves.length === 1 ? 'Two quick taps sent 1 lead (pretend save)' : `Two quick taps sent ${twice.seen.saves.length} leads${sameId ? ' with the same id. The server must drop the second one: check the lead list' : ''}`);

    // 4. Bad answers
    const stopped = (r) => !r.seen.saves.length && !r.thanks, told = (r) => r.native || !!r.message;
    const hasMail = good[0].fields.some((f) => /e-?mail/i.test(f));
    const tests = [['an empty form', blank], ...(hasMail ? [['a bad email', wrong]] : [])];
    const through = tests.filter(([, r]) => !stopped(r)), quiet = tests.filter(([, r]) => stopped(r) && !told(r));
    set('bad_input', through.length || quiet.length ? 'fail' : 'pass', through.length ? `The page sent ${through.map(([n]) => n).join(' and ')} to the server` : quiet.length ? `The page stopped ${quiet.map(([n]) => n).join(' and ')} but gave no message` : `Stopped ${tests.map(([n]) => n).join(' and ')}. It said: ${[...new Set(tests.map(([, r]) => (r.native ? "the browser's own message" : `"${r.message}"`)))].join(' and ')}`);

    // 5. Real test leads, only with --send
    let real = runs;
    if (a.send) {
      if (good.length > Number(a['max-leads'] || 10)) throw new Usage(`This form has ${good.length} paths, so it needs ${good.length} test leads. The limit is ${a['max-leads'] || 10}. Add --max-leads ${good.length} if the owner agrees`);
      real = [];
      for (const [i, g] of good.entries()) {
        const r = await play(i + 1, g, { mode: 'send', presses: i === 0 ? 2 : 1, shot: `path-${i + 1}-after.png` });
        real.push(r); leads.push({ path: sayPath(g), name: NAME, email: r.who.email, sent: r.seen.saves.length, server_said: r.seen.saves[0]?.status || 0, event_id: r.seen.leads[0]?.id || idIn(r.seen.saves[0]?.body) || '', at: new Date().toISOString() });
      }
      const no = leads.filter((l) => !l.sent || l.server_said >= 400);
      set('lead_saved', no.length ? 'fail' : 'not tested', no.length ? `${no.length} of ${leads.length} test leads were not accepted by the server` : `The server said yes to ${leads.length} test leads. Now look in the lead list, then run "record --rows"`);
      if (real[0].seen.saves.length > 1 && !sameId) set('one_lead', 'fail', `Two quick taps sent ${real[0].seen.saves.length} leads`);
    }

    // 6. What went with the lead
    const withSave = real.filter((r) => r.seen.saves.length);
    if (withSave.length) {
      const lost = [...new Set(withSave.flatMap((r) => hasTags(r.seen.saves[0].body, click)))];
      set('tags', lost.length ? 'fail' : 'not tested', lost.length ? `Not sent with the lead: ${lost.join(', ')}` : `All 5 ad tags and the click id are sent with the lead${say}. Not yet seen in the lead list`);
    }
    const all = withSave.flatMap((r) => r.seen.leads), none = withSave.filter((r) => !r.seen.leads.length), many = withSave.filter((r) => r.seen.leads.length > 1);
    if (!all.length && !withSave.some(done)) set('one_id', 'not tested', 'The page did not finish, so no Lead event was seen');
    else if (withSave.every((r) => !r.seen.pixel)) set('one_id', 'not tested', 'The page has no Meta pixel yet. Add it, then test again');
    else if (none.length) set('one_id', 'fail', `${none.length} of ${withSave.length} paths told Meta nothing from the page`);
    else if (many.length) set('one_id', 'fail', `The page told Meta about ${many[0].seen.leads.length} leads for 1 lead`);
    else if (all.some((l) => !l.id)) set('one_id', 'fail', 'The page tells Meta about the lead with no event id. Meta cannot match it with the server copy, so it can count 2 leads');
    else {
      const miss = withSave.filter((r) => !(r.seen.saves[0].body + (r.seen.saves[0].reply || '')).includes(r.seen.leads[0].id));
      set('one_id', miss.length ? 'fail' : 'not tested', miss.length ? 'The id the page gave Meta is not the id the server has' : `The page gave Meta and the server the same id${say}. The server's own copy is proved in Meta's Test events tab: use jah-funnel-tracking-qa`);
    }

    // 7. Thank-you page and where each answer goes
    const ends = real.map((r) => (r.thanks && r.address ? new URL(r.address).pathname : ''));
    if (real.every(done)) {
      if (real.some((r) => !r.moved)) set('thank_you', 'fail', 'The thank-you shows on the same address as the form. Give it its own page');
      else {
        const p = await visit(chrome, real[0].address, { mode: 'pretend', who: whoFor('ty') }); await sleep(500); const l = p.seen.leads.length; await p.close();
        set('thank_you', l ? 'fail' : 'pass', l ? `Opening ${ends[0]} alone tells Meta about a new lead. A reload counts again` : `Opened alone, ${ends[0]} tells Meta nothing${say}`);
      }
      const fits = (r, g) => Object.entries(r.answers || {}).every(([k, o]) => g.answers.some((x) => x.key === k && [x.option, ...x.same].some((y) => sameAnswer(y, o))));
      if (!good.some((g) => g.answers.length)) set('routes', 'pass', `The form has no choices. Every lead goes to ${ends[0]}`);
      else if (!routes.length) set('routes', 'not tested', `Nobody said where each answer should go. What was seen${say}: ${good.map((g, i) => `${sayPath(g)} goes to ${ends[i]}`).join('; ')}`);
      else {
        const off = [], unused = routes.filter((r) => !good.some((g) => fits(r, g))), open = good.filter((g) => !routes.some((r) => fits(r, g)));
        good.forEach((g, i) => routes.filter((r) => fits(r, g)).forEach((r) => { if (ends[i].replace(/\/+$/, '') !== String(r.goes_to).replace(/\/+$/, '')) off.push(`${sayPath(g)} went to ${ends[i]}, not ${r.goes_to}`); }));
        set('routes', off.length || unused.length ? 'fail' : open.length ? 'not tested' : 'pass', off.length ? off.join('. ') : unused.length ? `These answers are in the plan but not in the form: ${unused.map((r) => JSON.stringify(r.answers)).join(', ')}` : open.length ? `No plan for: ${open.map(sayPath).join('; ')}` : `${good.map((g, i) => `${sayPath(g)} goes to ${ends[i]}`).join('; ')}${say}`);
      }
    } else { set('thank_you', 'not tested', 'No thank-you was seen'); set('routes', 'not tested', 'No thank-you was seen'); }

    if (a.send && a['log-url']) { await sleep(300); fromLog(res, leads, await readLog(a['log-url']), click); }
    if (!a.send) for (const [id, why] of [['lead_saved', 'Dry run: no lead was sent'], ['notice', 'Dry run: no lead was sent']]) set(id, 'not tested', why);
    else if (res.notice.saw.startsWith('No lead')) set('notice', 'not tested', 'Ask the person who gets the notice, then run "record --notice"');
    set('real_phone', 'not tested', 'A script cannot do this. Open the ad preview on your phone, send 1 test lead, then run "record --phone"');
    return finish(paths, notes);
  } finally { await chrome.close(); }

  function finish(paths = [], notes = []) {
    fs.mkdirSync(out, { recursive: true });
    const d = { page: a.url, date: today(), mode: a.send ? 'real send' : 'dry run', yes_from: a['yes-from'] || '', delete_by: a['delete-by'] || '', client: client && { name: client.name, colors: client.brand?.colors || [], folder: path.resolve(a.client) }, click, paths: paths.map((p) => ({ path: sayPath(p), asks: p.fields, last_button: p.button || '', end: p.end })), notes, results: res, leads };
    return write(out, d);
  }
}

function fromLog(res, leads, log, click) {
  const rowsFor = (l) => log.rows.filter((r) => r.includes(l.email) || (l.event_id && r.includes(l.event_id)));
  const counts = leads.map((l) => rowsFor(l).length);
  res.lead_saved = { result: counts.every((n) => n > 0) ? 'pass' : 'fail', saw: `${counts.filter((n) => n > 0).length} of ${leads.length} test leads are in the test server's lead list` };
  res.one_lead = counts[0] === 1 ? { result: 'pass', saw: 'Two quick taps made 1 row in the test server\'s lead list' } : counts[0] > 1 ? { result: 'fail', saw: `Two quick taps made ${counts[0]} rows` } : res.one_lead;
  const full = rowsFor(leads[0])[0] || '';
  if (full.includes(leads[0].email) && res.tags.result !== 'fail') { const lost = hasTags(full, click); res.tags = { result: lost.length ? 'fail' : 'pass', saw: lost.length ? `Not saved with the lead: ${lost.join(', ')}` : 'All 5 ad tags and the click id are in the saved row' }; }
  if (res.one_id.result === 'not tested' && leads.every((l) => l.event_id)) { const ok = leads.every((l) => log.meta.filter((x) => x === l.event_id).length === 1); res.one_id = { result: ok ? 'pass' : 'fail', saw: ok ? 'The page and the test server used the same id, once each (pretend Meta)' : 'The test server told Meta a different id, or told it twice' }; }
  if (log.notices.length) { const ok = leads.every((l) => log.notices.some((n) => n.includes(l.email))); res.notice = { result: ok ? 'pass' : 'fail', saw: ok ? 'The test server sent a notice for each lead (pretend notice)' : 'A lead had no notice' }; }
}

// ---------- what the person saw afterwards ----------
function record(a) {
  if (!a.out) throw new Usage('record needs --out, the folder the test made');
  if (!a.rows && !a.notice && !a.phone) throw new Usage('Give --rows, --notice or --phone');
  const d = readJson(path.join(a.out, 'test-results.json'));
  if (!d.leads.length) throw new Usage('That was a dry run, so there are no test leads to look for');
  if (a.rows) {
    if (!fs.existsSync(a.rows)) throw new Usage(`${a.rows} was not found`);
    const raw = fs.readFileSync(a.rows, 'utf8'); let rows;
    if (/\.json$/i.test(a.rows)) { const j = readJson(a.rows); rows = (Array.isArray(j) ? j : j.rows || j.leads || [j]).map((x) => JSON.stringify(x)); } else rows = raw.split(/\r?\n/).filter((l) => l.trim());
    const n = d.leads.map((l) => rows.filter((r) => r.includes(l.email)));
    d.results.lead_saved = { result: n.every((x) => x.length) ? 'pass' : 'fail', saw: `${n.filter((x) => x.length).length} of ${d.leads.length} test leads are in ${path.basename(a.rows)}` };
    if (n[0].length) d.results.one_lead = { result: n[0].length === 1 ? 'pass' : 'fail', saw: `Two quick taps made ${n[0].length} row${n[0].length === 1 ? '' : 's'} in the lead list` };
    if (n.every((x) => x.length)) { const lost = [...new Set(n.flatMap((x) => hasTags(x[0], d.click)))]; d.results.tags = { result: lost.length ? 'fail' : 'pass', saw: lost.length ? `Not in the lead list: ${lost.join(', ')}` : 'All 5 ad tags and the click id are in the lead list' }; }
  }
  const told = (id, s) => { if (s) d.results[id] = { result: /^(no|none|never|not)\b/i.test(s) ? 'fail' : 'pass', saw: `A person checked: ${s}` }; };
  told('notice', a.notice); told('real_phone', a.phone);
  return write(a.out, d);
}

function write(out, d) {
  const list = CHECKS.map(([id, what]) => ({ id, what, ...d.results[id] })), n = (r) => list.filter((x) => x.result === r).length;
  d.summary = { pass: n('pass'), fail: n('fail'), not_tested: n('not tested') };
  d.rows = list;
  const word = d.summary.fail ? 'FAIL' : d.summary.not_tested ? 'NOT FINISHED' : 'PASS';
  fs.writeFileSync(path.join(out, 'test-results.json'), JSON.stringify(d, null, 2));
  fs.writeFileSync(path.join(out, 'report.html'), formHtml(d, { ...d.client, logo: readLogo(d.client?.folder) }));
  fs.writeFileSync(path.join(out, 'test-results.md'), `# Form test

- **Page:** ${d.page}
- **Date:** ${d.date}
- **Kind of test:** ${d.mode === 'dry run' ? 'dry run. No lead was sent. The save was a pretend one inside the browser.' : `real send. ${d.yes_from} said yes.`}

**${word}. ${d.summary.pass} passed, ${d.summary.fail} failed, ${d.summary.not_tested} not tested.**

| Check | Result | What was seen |
|---|---|---|
${list.map((x) => `| ${x.what} | ${x.result === 'not tested' ? 'not tested' : `**${x.result}**`} | ${String(x.saw).replace(/\|/g, '/')} |`).join('\n')}

## Paths through the form

${d.paths.map((p, i) => `${i + 1}. ${p.path}. Asks: ${p.asks.join(', ')}. Last button: ${p.last_button || 'none'}.`).join('\n') || 'None found.'}
${d.notes.length ? `\n${d.notes.map((x) => `- ${x}.`).join('\n')}\n` : ''}
## Delete the test leads

${d.leads.length ? `**${d.delete_by}** deletes these. Search the lead list for \`test-delete-me\`, then delete only the rows with these emails:

${d.leads.map((l) => `- \`${l.email}\`${l.event_id ? ` (id \`${l.event_id}\`)` : ''}`).join('\n')}

- **In a CRM or a sheet:** also delete the contact, the deal and any task the lead started.
- **On a page made with jah-ads-landing-page:** in Vercel, open **Storage**, then the Blob store. Each lead is a file named with the id above, and a second file that ends in \`.status.json\`. Delete both. Vercel cannot bring them back.
- **In Meta:** test events cannot be deleted. They count like real ones.` : 'No test lead was sent, so there is nothing to delete.'}

## Before ads go on

This test shows that the form works. It does not show that Meta ties a lead to the right ad. Run \`jah-funnel-tracking-qa\` for that, right before launch.
`);
  console.log(`${word}: ${d.summary.pass} passed, ${d.summary.fail} failed, ${d.summary.not_tested} not tested (${d.mode}). Wrote test-results.md and report.html in ${out}`);
  for (const x of list) console.log(`  ${x.result.toUpperCase()}  ${x.id}: ${x.saw}`);
  return d.summary.fail ? 1 : d.summary.not_tested ? 3 : 0;
}

async function listPaths(a) {
  if (!a.url || !/^https?:\/\//i.test(a.url)) throw new Usage('--url is needed, and it starts with https:// or http://');
  const chrome = await launch();
  try {
    const { paths, notes } = await explore(chrome, a.url, { name: NAME, phone: '2025550143', email: 'test-delete-me@example.com' }, { maxWalks: Number(a['max-walks'] || 100) });
    if (!notes.length && !paths.some((p) => p.fields.length)) { console.error('No form was found on the page. If the form is in a box from another site, use that address'); return 2; }
    paths.forEach((p, i) => console.log(`${i + 1}. ${sayPath(p)}\n   asks: ${p.fields.join(', ')}\n   ends: ${p.end === 'button' ? `the "${p.button}" button` : p.end}`));
    notes.forEach((x) => console.log('NOTE: ' + x));
    if (a.out) { fs.mkdirSync(a.out, { recursive: true }); fs.writeFileSync(path.join(a.out, 'paths.json'), JSON.stringify({ page: a.url, paths, notes }, null, 2)); }
    console.log(`${paths.length} path${paths.length === 1 ? '' : 's'}. Nothing was sent.`);
    return paths.some((p) => p.end !== 'button') ? 1 : notes.length ? 3 : 0;
  } finally { await chrome.close(); }
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  try {
    const a = args(process.argv.slice(2), ['help', 'send']), cmd = a._[0], run = { paths: listPaths, test, record }[cmd];
    if (a.help || !cmd) { console.log(HELP); process.exitCode = a.help ? 0 : 2; }
    else if (!run) throw new Usage(`Unknown command ${cmd}. Use paths, test or record`);
    else process.exitCode = await run(a);
  } catch (e) { console.error((e instanceof Usage ? '' : 'Stopped: ') + e.message); process.exitCode = 2; }
}
