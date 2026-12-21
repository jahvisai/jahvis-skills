// Run from this skill folder:  node --test tests/*.test.js
// The Meta event name, the value, text-message consent and amounts. Meta, the CRM and Vercel Blob are all faked.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHandler, resolveEvent, withAmount, EVENTS } from '../template/lib/lead.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const skill = path.join(here, '..');
const T0 = Date.UTC(2026, 11, 20, 12, 0, 0);

const DONATE = {
  questions: ['amount', 'amount_other', 'frequency'], require_phone: false, default: { redirect: 'https://donate.test/give' }, rules: [],
  event: { name: 'InitiateCheckout', currency: 'USD', amount_field: 'amount', amounts: { 25: 25, 50: 50, 100: 100 }, other_value: 'other', custom: { field: 'amount_other', min: 5, max: 5000 }, amount_param: 'amount' },
};

function setup(routing, envExtra = {}) {
  const calls = [];
  const saved = new Map();
  const put = async (p, body) => { calls.push({ kind: 'put', path: p }); saved.set(p, JSON.parse(body)); };
  const fetchFn = async (url, init) => { calls.push({ kind: 'fetch', url, body: JSON.parse(init.body) }); return { ok: true, status: 200, json: async () => ({ events_received: 1 }) }; };
  const env = { META_PIXEL_ID: '123456789012345', META_CAPI_TOKEN: 'TOKEN_SECRET', ...envExtra };
  return { handler: createHandler({ put, fetchFn, env, now: () => T0, rate: new Map(), routing }), calls, saved };
}
const good = (extra = {}) => ({ name: 'Jane Doe', email: 'jane@example.com', phone: '', consent: true, consent_text: 'I agree', event_id: 'evt-12345678', answers: {}, ...extra });
const post = (h, body) => h(new Request('https://x.example/api/lead', { method: 'POST', headers: { 'content-type': 'application/json', 'x-forwarded-for': '203.0.113.9', 'user-agent': 'TestUA/1.0' }, body: JSON.stringify(body) }));
const capi = (calls) => calls.find((c) => c.kind === 'fetch' && c.url.includes('graph.facebook.com'));

test('the event list is Meta standard names and a form can never send Purchase', () => {
  assert.equal(EVENTS.standard.length, 17);
  for (const n of EVENTS.on_save) assert.ok(EVENTS.standard.includes(n), n);
  for (const n of ['Purchase', 'Subscribe', 'AddPaymentInfo', 'Donate']) {
    assert.ok(!EVENTS.on_save.includes(n));
    assert.ok(EVENTS.never_from_page[n]);
    assert.equal(resolveEvent({ event: { name: n } }, {}).name, 'Lead');
  }
  assert.equal(resolveEvent({ event: { name: 'MadeUp' } }, {}).name, 'Lead');
  assert.equal(resolveEvent({}, {}).name, 'Lead');
  assert.equal(resolveEvent({ event: { name: 'InitiateCheckout', browser_only: true } }, {}).name, 'Lead'); // the tap reports it, not the form
});

test('every template names an event that is on the list', () => {
  for (const id of fs.readdirSync(path.join(skill, 'templates'))) {
    const t = JSON.parse(fs.readFileSync(path.join(skill, 'templates', id, 'template.json'), 'utf8'));
    assert.ok(t.event && t.event.why, id);
    for (const n of t.event.allowed) assert.ok(EVENTS.on_save.includes(n) || EVENTS.browser_click.includes(n), `${id} ${n}`);
    if (t.event.browser_only) assert.ok(EVENTS.browser_click.includes(t.event.name), id);
    else assert.ok(EVENTS.on_save.includes(t.event.name), id);
  }
});

test('browser and server use the same event name and the same event_id, and the server says which', async () => {
  const { handler, calls } = setup({ questions: [], default: {}, rules: [], event: { name: 'StartTrial' } });
  const r = await post(handler, good());
  const out = await r.json();
  assert.equal(out.event_name, 'StartTrial');
  const ev = capi(calls).body.data[0];
  assert.equal(ev.event_name, 'StartTrial');
  assert.equal(ev.event_id, out.event_id);
  assert.equal(ev.custom_data, undefined); // no value was decided, so none is sent
  assert.equal(out.value, null);
});

test('a gift value is the listed amount, sent to Meta and back to the browser, and the browser cannot choose it', async () => {
  const { handler, calls, saved } = setup(DONATE);
  const r = await post(handler, good({ answers: { amount: '50' }, value: 9999, currency: 'EUR', amount_value: 1 }));
  const out = await r.json();
  assert.equal(r.status, 200);
  assert.equal(out.event_name, 'InitiateCheckout');
  assert.equal(out.value, 50);
  assert.equal(out.currency, 'USD');
  assert.deepEqual(capi(calls).body.data[0].custom_data, { value: 50, currency: 'USD' });
  assert.deepEqual([...saved.values()][0].event, { name: 'InitiateCheckout', value: 50, currency: 'USD' });
  assert.equal(out.redirect, 'https://donate.test/give?amount=50');
});

test('an amount that is not on the list stops the lead: nothing saved, nothing sent', async () => {
  for (const answers of [{ amount: '75' }, {}, { amount: 'other' }, { amount: 'other', amount_other: '4' }, { amount: 'other', amount_other: '5001' },
    { amount: 'other', amount_other: 'ten' }, { amount: 'other', amount_other: '-20' }, { amount: 'other', amount_other: '1e3' }, { amount: 'constructor' }]) {
    const { handler, calls } = setup(DONATE);
    const r = await post(handler, good({ answers }));
    assert.equal(r.status, 400, JSON.stringify(answers));
    assert.equal((await r.json()).error, 'amount_invalid');
    assert.equal(calls.length, 0);
  }
});

test('a custom amount inside the limits is accepted, with or without a dollar sign', async () => {
  for (const [typed, value] of [['40', 40], ['$12.50', 12.5], ['5', 5], ['5000', 5000]]) {
    const { handler, calls } = setup(DONATE);
    const out = await (await post(handler, good({ answers: { amount: 'other', amount_other: typed } }))).json();
    assert.equal(out.value, value, typed);
    assert.equal(capi(calls).body.data[0].custom_data.value, value);
  }
});

test('a fixed value and currency come only from routing.json', async () => {
  const { handler, calls } = setup({ questions: [], default: {}, rules: [], event: { name: 'Lead', value: 30, currency: 'EUR' } });
  await post(handler, good({ value: 1, currency: 'USD' }));
  assert.deepEqual(capi(calls).body.data[0].custom_data, { value: 30, currency: 'EUR' });
  assert.equal(resolveEvent({ event: { name: 'Lead', value: 30, currency: 'euro' } }, {}).currency, 'USD');
});

test('the amount is added to an https redirect only', () => {
  const cfg = { amount_param: 'amount' };
  assert.equal(withAmount('https://d.test/give', cfg, 25), 'https://d.test/give?amount=25');
  assert.equal(withAmount('https://d.test/give?x=1', cfg, 25), 'https://d.test/give?x=1&amount=25');
  assert.equal(withAmount('/thank-you', cfg, 25), '/thank-you');
  assert.equal(withAmount('https://d.test/give', cfg, null), 'https://d.test/give');
  assert.equal(withAmount('https://d.test/give', {}, 25), 'https://d.test/give');
});

test('save first still holds for a gift: if the save fails there is a 500 and no event', async () => {
  const calls = [];
  const handler = createHandler({ put: async () => { throw new Error('disk full'); }, fetchFn: async (u) => { calls.push(u); return { ok: true, json: async () => ({}) }; },
    env: { META_PIXEL_ID: '123456789012345', META_CAPI_TOKEN: 'T' }, now: () => T0, rate: new Map(), routing: DONATE });
  const r = await post(handler, good({ answers: { amount: '25' } }));
  assert.equal(r.status, 500);
  assert.equal(calls.length, 0);
});

test('a lead_event:false route still saves and sends no event', async () => {
  const { handler, calls } = setup({ questions: [], default: {}, rules: [{ name: 'later', if: [], route: {} }], event: { name: 'StartTrial' } });
  const r2 = setup({ questions: ['t'], default: { lead_event: false }, rules: [], event: { name: 'StartTrial' } });
  const out = await (await post(r2.handler, good())).json();
  assert.equal(out.fire_lead, false);
  assert.equal(capi(r2.calls), undefined);
  assert.ok(handler);
});

// ---- text messages ----
const texted = (extra) => good({ phone: '(650) 555-3321', sms_consent: true, sms_consent_text: 'Yes, you may text me. Reply STOP to opt out.', ...extra });
const ROUTE = { questions: [], default: {}, rules: [], sms_consent_text: 'Yes, you may text me. Reply STOP to opt out.' };

test('ticked box and a phone number: consent is saved with the exact words and the time', async () => {
  const { handler, saved } = setup(ROUTE);
  assert.equal((await post(handler, texted())).status, 200);
  const rec = [...saved.values()][0];
  assert.deepEqual(rec.sms_consent, { given: true, text: 'Yes, you may text me. Reply STOP to opt out.', at: new Date(T0).toISOString(), text_matches_page: true });
  assert.equal(rec.consent.given, true); // the main consent is its own box
});

test('the form works without the box: no consent is recorded', async () => {
  const { handler, saved } = setup(ROUTE);
  assert.equal((await post(handler, good({ phone: '(650) 555-3321' }))).status, 200);
  assert.equal([...saved.values()][0].sms_consent.given, false);
  const b = setup(ROUTE);
  assert.equal((await post(b.handler, good({ phone: '(650) 555-3321', sms_consent: false }))).status, 200);
  assert.equal([...b.saved.values()][0].sms_consent.given, false);
});

test('a ticked box with no phone number, or a string instead of true, is not consent', async () => {
  const a = setup(ROUTE);
  await post(a.handler, texted({ phone: '' }));
  assert.equal([...a.saved.values()][0].sms_consent.given, false);
  const b = setup(ROUTE);
  await post(b.handler, texted({ sms_consent: 'yes' }));
  assert.equal([...b.saved.values()][0].sms_consent.given, false);
});

test('wording that differs from the page is flagged', async () => {
  const { handler, saved } = setup(ROUTE);
  await post(handler, texted({ sms_consent_text: 'Text me anything' }));
  assert.equal([...saved.values()][0].sms_consent.text_matches_page, false);
});

// ---- the page scripts do not hard-code Lead ----
test('lead.js and lead-form.js use the event the server names', () => {
  const lib = fs.readFileSync(path.join(skill, 'template', 'lib', 'lead.js'), 'utf8');
  const js = fs.readFileSync(path.join(skill, 'shared', 'lead-form.js'), 'utf8');
  assert.ok(!/event_name:\s*'Lead'/.test(lib));
  assert.ok(!/fbq\('track',\s*'Lead'/.test(js));
  assert.ok(/fbq\('track',\s*d\.event_name/.test(js));
  assert.ok(/data-browser-event/.test(js));
  assert.ok(/sms_consent/.test(js));
});
