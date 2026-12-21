// Run from this skill folder:  node --test tests/*.test.js
// Meta, the CRM and Vercel Blob are all faked. Nothing leaves your computer.
import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { createHandler, sha256, normEmail, normPhone, normFirstName, GRAPH_VERSION } from '../template/lib/lead.js';

const here = path.dirname(fileURLToPath(import.meta.url));
const T0 = Date.UTC(2026, 11, 19, 12, 0, 0);

const ROUTING = {
  questions: ['job', 'timing'], require_phone: false, default: { redirect: '/thank-you' },
  rules: [
    { name: 'urgent', if: [{ q: 'job', eq: 'emergency' }], route: { redirect: '/thank-you/urgent', inbox: 'urgent' } },
    { name: 'planning', if: [{ q: 'timing', eq: 'planning' }], route: { redirect: '/thank-you/planning', lead_event: false } },
    { name: 'big', if: [{ q: 'job', in: ['replace', 'solar'] }], route: { redirect: 'https://cal.example.com/big' } },
    { name: 'not-small', if: [{ q: 'timing', not_in: ['planning'] }], route: { redirect: '/thank-you/other' } },
  ],
};

function setup(envExtra = {}, over = {}) {
  const calls = []; // everything that happens, in order
  const saved = new Map();
  const put = over.put || (async (p, body, opts) => {
    calls.push({ kind: 'put', path: p, opts });
    if (saved.has(p)) throw new Error('This blob already exists');
    saved.set(p, JSON.parse(body));
  });
  const fetchFn = over.fetchFn || (async (url, init) => {
    calls.push({ kind: 'fetch', url, init, body: JSON.parse(init.body) });
    return { ok: true, status: 200, json: async () => ({ events_received: 1, fbtrace_id: 'TRACE1' }) };
  });
  const env = { META_PIXEL_ID: '123456789012345', META_CAPI_TOKEN: 'TOKEN_SECRET', ...envExtra };
  const handler = createHandler({ put, fetchFn, env, now: () => T0, rate: new Map(), routing: over.routing || ROUTING });
  return { handler, calls, saved, env };
}

const good = (extra = {}) => ({
  name: 'Jane Doe', email: ' Jane.Doe@Example.com ', phone: '(650) 555-1212', consent: true, consent_text: 'I agree',
  event_id: 'evt-12345678', utm_source: 'meta', utm_medium: 'paid', utm_campaign: 'camp', utm_term: 'set', utm_content: 'ad one',
  fbclid: 'CLICK123', _fbc: '', _fbp: 'fb.1.111.222', page_url: 'https://x.example/?utm_source=meta', referrer: '', ...extra,
});
const req = (body, { method = 'POST', headers = {} } = {}) =>
  new Request('https://x.example/api/lead', { method, headers: { 'content-type': 'application/json', 'x-forwarded-for': '203.0.113.9, 10.0.0.1', 'user-agent': 'TestUA/1.0', ...headers }, body: method === 'GET' ? undefined : (typeof body === 'string' ? body : JSON.stringify(body)) });
const read = async (r) => ({ status: r.status, body: await r.json() });

test('hashing follows Meta: trim and lowercase, digits with country code, letters only', () => {
  assert.equal(normEmail(' Jane.Doe@Example.com '), 'jane.doe@example.com');
  assert.equal(sha256('jane.doe@example.com'), '86e0b9e56c17cc4d12387e1949b85053fbe73bc3ce5a1188713a9d300cc6133d');
  assert.equal(normPhone('(650) 555-1212'), '16505551212');
  assert.equal(normPhone('0016505551212'), '16505551212');
  assert.equal(normPhone('+44 7911 123456', ''), '447911123456');
  assert.equal(sha256('16505551212'), 'e323ec626319ca94ee8bff2e4c87cf613be6ea19919ed1364124e16807ab3176');
  assert.equal(normFirstName('Jane Doe'), 'jane');
  assert.equal(sha256('jane'), '81f8f6dde88365f3928796ec7aa53f72820b06db8664f5fe76a7eb13e24546a2');
  assert.equal(normFirstName('Zoë-Ann'), 'zoeann');
});

test('happy path: the lead is SAVED BEFORE Meta is called, privately, with the ad tags', async () => {
  const { handler, calls, saved } = setup();
  const { status, body } = await read(await handler(req(good())));
  assert.equal(status, 200);
  assert.equal(body.ok, true);
  assert.equal(body.event_id, 'evt-12345678');
  assert.equal(calls[0].kind, 'put');
  assert.equal(calls[0].opts.access, 'private');
  const firstFetch = calls.findIndex((c) => c.kind === 'fetch');
  assert.ok(firstFetch > 0, 'the Meta call comes after the save');
  const rec = saved.get('leads/2026-12-19/evt-12345678.json');
  assert.equal(rec.utm_source, 'meta');
  assert.equal(rec.utm_medium, 'paid');
  assert.equal(rec.utm_campaign, 'camp');
  assert.equal(rec.utm_term, 'set');
  assert.equal(rec.utm_content, 'ad one');
  assert.equal(rec.fbclid, 'CLICK123');
  assert.equal(rec.fbp, 'fb.1.111.222');
  assert.equal(rec.fbc, `fb.1.${T0}.CLICK123`); // built from fbclid when the cookie is missing
  assert.equal(rec.event_id, 'evt-12345678');
  assert.equal(rec.test_mode, false);
  assert.equal(rec.ip, undefined); // not stored
});

test('Conversions API payload: same event_id, hashed email and phone, nothing hashed that must not be, key not in the address', async () => {
  const { handler, calls } = setup();
  await handler(req(good()));
  const f = calls.find((c) => c.kind === 'fetch');
  assert.equal(f.url, `https://graph.facebook.com/${GRAPH_VERSION}/123456789012345/events`);
  assert.ok(!f.url.includes('TOKEN_SECRET'));
  assert.equal(f.body.access_token, 'TOKEN_SECRET');
  const ev = f.body.data[0];
  assert.equal(ev.event_name, 'Lead');
  assert.equal(ev.event_id, 'evt-12345678');
  assert.equal(ev.action_source, 'website');
  assert.equal(ev.event_time, Math.floor(T0 / 1000));
  assert.equal(ev.event_source_url, 'https://x.example/?utm_source=meta');
  assert.deepEqual(ev.user_data.em, [sha256('jane.doe@example.com')]);
  assert.deepEqual(ev.user_data.ph, [sha256('16505551212')]);
  assert.deepEqual(ev.user_data.fn, [sha256('jane')]);
  assert.equal(ev.user_data.client_ip_address, '203.0.113.9');
  assert.equal(ev.user_data.client_user_agent, 'TestUA/1.0');
  assert.equal(ev.user_data.fbp, 'fb.1.111.222');
  assert.ok(ev.user_data.fbc.startsWith('fb.1.'));
  assert.ok(!('test_event_code' in f.body));
});

test('test_event_code is sent only in test mode, beside data, and the saved lead says test', async () => {
  const { handler, calls, saved } = setup({ META_TEST_EVENT_CODE: 'TEST12345' });
  await handler(req(good()));
  const f = calls.find((c) => c.kind === 'fetch');
  assert.equal(f.body.test_event_code, 'TEST12345');
  assert.ok(Array.isArray(f.body.data));
  assert.equal(saved.get('leads/2026-12-19/evt-12345678.json').test_mode, true);
});

test('a cookie fbc is used as is, never hashed', async () => {
  const { handler, calls } = setup();
  await handler(req(good({ _fbc: 'fb.1.1700000000000.ABC' })));
  assert.equal(calls.find((c) => c.kind === 'fetch').body.data[0].user_data.fbc, 'fb.1.1700000000000.ABC');
});

test('SAVE FAILS: 500, no Meta call, no CRM call, so the page never fires Lead', async () => {
  const calls = [];
  const put = async () => { throw new Error('store is down'); };
  const fetchFn = async (...a) => { calls.push(a); return { ok: true, status: 200, json: async () => ({}) }; };
  const handler = createHandler({ put, fetchFn, env: { META_PIXEL_ID: '123456789012345', META_CAPI_TOKEN: 't', CRM_WEBHOOK_URL: 'https://crm.example/hook' }, now: () => T0, rate: new Map() });
  const { status, body } = await read(await handler(req(good())));
  assert.equal(status, 500);
  assert.equal(body.ok, false);
  assert.equal(calls.length, 0);
});

test('Meta failing does not lose the lead: saved, ok true, failure written down', async () => {
  const { handler, saved } = setup({}, { fetchFn: async () => ({ ok: false, status: 400, json: async () => ({ error: { message: 'bad token' } }) }) });
  const { status, body } = await read(await handler(req(good())));
  assert.equal(status, 200);
  assert.equal(body.capi, 'failed');
  assert.ok(saved.has('leads/2026-12-19/evt-12345678.json'));
  assert.equal(saved.get('leads/2026-12-19/evt-12345678.status.json').capi, 'failed');
});

test('a network error to Meta is also written down, not thrown', async () => {
  const { handler, saved } = setup({}, { fetchFn: async () => { throw new Error('offline'); } });
  const { status } = await read(await handler(req(good())));
  assert.equal(status, 200);
  assert.equal(saved.get('leads/2026-12-19/evt-12345678.status.json').capi, 'failed');
});

test('optional CRM webhook gets the lead; its failure does not fail the form', async () => {
  const { handler, calls, saved } = setup({ CRM_WEBHOOK_URL: 'https://crm.example/hook' }, {
    fetchFn: async (url, init) => { if (url.includes('crm.example')) throw new Error('crm down'); return { ok: true, status: 200, json: async () => ({}) }; },
  });
  const { status } = await read(await handler(req(good())));
  assert.equal(status, 200);
  assert.equal(saved.get('leads/2026-12-19/evt-12345678.status.json').crm, 'failed');
  assert.equal(calls.filter((c) => c.kind === 'put').length, 2);
});

test('spam trap: a filled hidden field saves nothing and fires nothing', async () => {
  const { handler, calls } = setup();
  const { status, body } = await read(await handler(req(good({ company_website: 'http://spam.example' }))));
  assert.equal(status, 200);
  assert.equal(body.event_id, null);
  assert.equal(calls.length, 0);
});

test('rate limit: the 6th lead from one address in 10 minutes is refused', async () => {
  const { handler } = setup();
  for (let i = 0; i < 5; i++) assert.equal((await handler(req(good({ event_id: `evt-0000000${i}` })))).status, 200);
  const r = await handler(req(good({ event_id: 'evt-00000009' })));
  assert.equal(r.status, 429);
});

test('bad input is refused before anything is saved', async () => {
  for (const [bad, code] of [[{ name: '' }, 'name_required'], [{ email: 'nope' }, 'email_invalid'], [{ consent: false }, 'consent_required']]) {
    const { handler, calls } = setup();
    const { status, body } = await read(await handler(req(good(bad))));
    assert.equal(status, 400);
    assert.equal(body.error, code);
    assert.equal(calls.length, 0);
  }
  const { handler, calls } = setup();
  assert.equal((await handler(req('{not json'))).status, 400);
  assert.equal((await handler(req('x'.repeat(11000)))).status, 413);
  assert.equal((await handler(req(null, { method: 'GET' }))).status, 405);
  assert.equal(calls.length, 0);
});

test('phone can be required', async () => {
  const { handler } = setup({ REQUIRE_PHONE: '1' });
  assert.equal((await handler(req(good({ phone: '' })))).status, 400);
});

test('a double click (same event_id) is saved once and sent to Meta once', async () => {
  const { handler, calls } = setup();
  await handler(req(good()));
  const r = await read(await handler(req(good())));
  assert.equal(r.body.duplicate, true);
  assert.equal(calls.filter((c) => c.kind === 'fetch').length, 1);
});

test('no pixel configured: the lead is still saved and capi says not_configured', async () => {
  const { handler, calls } = setup({ META_PIXEL_ID: '', META_CAPI_TOKEN: '' });
  const { body } = await read(await handler(req(good())));
  assert.equal(body.capi, 'not_configured');
  assert.equal(calls.filter((c) => c.kind === 'fetch').length, 0);
});

test('a missing or bad event_id gets a new one from the server', async () => {
  const { handler } = setup();
  const { body } = await read(await handler(req(good({ event_id: 'x' }))));
  assert.match(body.event_id, /^[0-9a-f-]{36}$/);
});

// ---- the built page (needs: python3 scripts/build_page.py build ... --out <folder>; set LANDING_DIR to test it) ----

// ---- Routing and notices ----
const send = async (h, extra) => read(await h(req(good(extra))));
const capi = (calls) => calls.filter((c) => c.url && c.url.includes('graph.facebook.com'));

test('routing: no rule matches, so the default thank-you page is used and Lead fires', async () => {
  const { handler, calls } = setup();
  const r = await send(handler, { answers: { job: 'repair', timing: 'planning-not' } });
  assert.equal(r.body.redirect, '/thank-you/other'); // matched not_in rule
  const r2 = await send(setup().handler, { answers: {} });
  assert.equal(r2.body.redirect, '/thank-you');
  assert.equal(r2.body.fire_lead, true);
});
test('routing: eq sends an emergency to the urgent page and the urgent inbox, and the first matching rule wins', async () => {
  const { handler, saved } = setup();
  const r = await send(handler, { answers: { job: 'emergency', timing: 'planning' } });
  assert.equal(r.body.redirect, '/thank-you/urgent'); // urgent comes before planning
  const rec = [...saved.values()].find((v) => v.lead);
  assert.equal(rec.route, 'urgent');
});
test('routing: in sends to an outside calendar link', async () => {
  const r = await send(setup().handler, { answers: { job: 'replace' } });
  assert.equal(r.body.redirect, 'https://cal.example.com/big');
});
test('routing: lead_event false saves the lead but sends NOTHING to Meta and tells the page not to fire Lead', async () => {
  const { handler, calls, saved } = setup();
  const r = await send(handler, { answers: { job: 'repair', timing: 'planning' } });
  assert.equal(r.body.redirect, '/thank-you/planning');
  assert.equal(r.body.fire_lead, false);
  assert.equal(capi(calls).length, 0);
  assert.ok([...saved.keys()].some((k) => k.startsWith('leads/')));
});
test('routing: answer keys that are not in routing.questions are dropped, and long values are cut', async () => {
  const { handler, saved } = setup();
  await send(handler, { answers: { job: 'x'.repeat(900), evil: 'nope' } });
  const rec = [...saved.values()].find((v) => v.lead);
  assert.deepEqual(Object.keys(rec.answers), ['job']);
  assert.ok(rec.answers.job.length <= 300);
});
test('routing: a duplicate (same event_id) does not tell the page to fire Lead again', async () => {
  const { handler } = setup();
  await send(handler, { event_id: 'dup-12345678' });
  const again = await send(handler, { event_id: 'dup-12345678' });
  assert.equal(again.body.fire_lead, false);
});
test('routing: require_phone in routing.json makes the phone required', async () => {
  const { handler } = setup({}, { routing: { ...ROUTING, require_phone: true } });
  const r = await send(handler, { phone: '' });
  assert.equal(r.status, 400);
  assert.equal(r.body.error, 'phone_required');
});

const notifyEnv = { RESEND_API_KEY: 'RESEND_SECRET', NOTIFY_EMAIL_FROM: 'leads@example.com', NOTIFY_EMAIL_TO: 'owner@example.com', NOTIFY_EMAIL_TO_URGENT: 'urgent@example.com', SLACK_WEBHOOK_URL: 'https://hooks.slack.com/' + 'services/T/B/SECRET' };
const noticeCalls = (calls) => calls.filter((c) => c.url && !c.url.includes('graph.facebook.com'));

test('notice: email goes out after the lead is saved, key only in the header, never in the address', async () => {
  const { handler, calls } = setup(notifyEnv);
  await send(handler, {});
  const order = calls.map((c) => c.kind + (c.url && c.url.includes('resend') ? ':email' : ''));
  assert.ok(order.indexOf('put') < order.indexOf('fetch:email'));
  const mail = noticeCalls(calls).find((c) => c.url.includes('resend'));
  assert.equal(mail.init.headers.authorization, 'Bearer RESEND_SECRET');
  assert.ok(!mail.url.includes('RESEND_SECRET'));
  assert.deepEqual(mail.body.to, ['owner@example.com']);
});
test('notice: a route with an inbox uses that inbox address', async () => {
  const { handler, calls } = setup(notifyEnv);
  await send(handler, { answers: { job: 'emergency' } });
  const mail = noticeCalls(calls).find((c) => c.url.includes('resend'));
  assert.deepEqual(mail.body.to, ['urgent@example.com']);
});
test('notice: Slack gets a message when a webhook is set', async () => {
  const { handler, calls } = setup(notifyEnv);
  await send(handler, {});
  assert.ok(noticeCalls(calls).some((c) => c.url.startsWith('https://hooks.slack.com/')));
});
test('notice: nothing is sent when nothing is set up', async () => {
  const { handler, calls } = setup();
  await send(handler, {});
  assert.equal(noticeCalls(calls).length, 0);
});
test('notice: a failing notice never loses the lead or fails the form, and is written to the status file', async () => {
  const calls = [];
  const fetchFn = async (url, init) => {
    calls.push(url);
    if (!url.includes('graph.facebook.com')) throw new Error('mail is down');
    return { ok: true, status: 200, json: async () => ({ events_received: 1 }) };
  };
  const { handler, saved } = setup(notifyEnv, { fetchFn });
  const r = await send(handler, {});
  assert.equal(r.status, 200);
  assert.equal(r.body.ok, true);
  const status = [...saved.entries()].find(([k]) => k.includes('status'));
  assert.ok(status, 'a status file was saved');
  assert.match(JSON.stringify(status[1]), /notice/);
});

const built = process.env.LANDING_DIR;
test('built page: fires the server event only after a good save, with the server event_id; thank-you never fires Lead', { skip: !built }, () => {
  const page = fs.readFileSync(path.join(built, 'index.html'), 'utf8');
  const thanks = fs.readFileSync(path.join(built, 'thank-you', 'index.html'), 'utf8');
  const js = page; // the form script is inlined in the page
  assert.match(js, /fire_lead/);
  // changed from a fixed 'Lead': the page now fires the event name the server returns (same name as the server send), still in one place, inside finish()
  assert.equal(js.split("fbq('track', d.event_name").length - 1, 1);
  assert.doesNotMatch(js, /fbq\('track',\s*'(Lead|Purchase)'/);
  assert.ok(js.indexOf('if (!x.ok)') < js.indexOf('finish(x.d)')); // finish() runs only after a good save
  assert.match(js, /d\.fire_lead !== false/);
  assert.match(js, /eventID/);
  assert.doesNotMatch(thanks, /track\(/);
  assert.doesNotMatch(page, /<iframe/i);
});
