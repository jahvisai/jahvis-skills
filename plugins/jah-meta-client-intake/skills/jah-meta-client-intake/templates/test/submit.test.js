// Run: node --test   (no install needed: the storage call is replaced by a fake)
import test from 'node:test';
import assert from 'node:assert/strict';
import submit, { makeHandler } from '../api/submit.js';
import { makeNotifier } from '../lib/notify.js';
import spec from '../lib/spec.js';

const CODE = 'letmein-123';
function setup(over = {}) {
  const store = new Map();
  const put = over.put || (async (path, body, opts) => { store.set(path, { body, opts }); return { pathname: path }; });
  const handler = makeHandler({ put, env: { INTAKE_ACCESS_CODE: CODE, ...(over.env || {}) }, now: () => new Date('2026-12-19T12:00:00Z'), ...(over.notify ? { notify: over.notify } : {}) });
  return { store, handler };
}
const good = () => ({
  v: 1, draft_id: 'draft-abcdef12', client_key: 'sample-client',
  answers: { 'goal.monthly_target': '40', 'access.dataset.exists': 'No' },
  reviews: { name: { decision: 'approve' } },
  access: { page: true }, extra: { notes: 'hi', links: ['https://example.com/a'] }, files: [],
});
const call = (handler, body, { code = CODE, method = 'POST', raw } = {}) =>
  handler(new Request('https://x.test/api/submit', { method, headers: { 'content-type': 'application/json', ...(code === null ? {} : { 'x-intake-code': code }) }, body: raw ?? (method === 'GET' ? undefined : JSON.stringify(body)) }));

test('saves to PRIVATE storage first, then says saved', async () => {
  const { handler, store } = setup();
  const res = await call(handler, good());
  const j = await res.json();
  assert.equal(res.status, 200);
  assert.equal(j.saved, true);
  assert.equal(store.size, 1);
  const [[path, { body, opts }]] = [...store];
  assert.equal(opts.access, 'private');
  assert.match(path, /^intake\/sample-client\/draft-abcdef12-[0-9a-f]{8}\.json$/);
  assert.equal(JSON.parse(body).answers['goal.monthly_target'], '40');
});

test('a failed save is never reported as saved', async () => {
  const { handler } = setup({ put: async () => { throw new Error('storage down'); } });
  const res = await call(handler, good());
  const j = await res.json();
  assert.equal(res.status, 503);
  assert.equal(j.saved, false);
});

test('wrong, missing or unset access code is refused and saves nothing', async () => {
  for (const [code, env, status] of [['nope', {}, 401], [null, {}, 401], [CODE, { INTAKE_ACCESS_CODE: '' }, 503]]) {
    const { handler, store } = setup({ env });
    const res = await call(handler, good(), { code });
    assert.equal(res.status, status);
    assert.equal(store.size, 0);
  }
});

test('server-side required check', async () => {
  const { handler, store } = setup();
  const b = good(); delete b.answers['goal.monthly_target'];
  const res = await call(handler, b);
  assert.equal(res.status, 422);
  assert.match((await res.json()).error, /goal\.monthly_target/);
  const b2 = good(); b2.reviews = {};
  assert.equal((await call(handler, b2)).status, 422);
  assert.equal(store.size, 0);
});

test('size limits and unknown fields', async () => {
  const { handler, store } = setup();
  const long = good(); long.answers.name = 'x'.repeat(101);
  assert.equal((await call(handler, long)).status, 422);
  const bigNote = good(); bigNote.extra.notes = 'n'.repeat(201);
  assert.equal((await call(handler, bigNote)).status, 422);
  const unknown = good(); unknown.answers['__proto__'] = 'x'; unknown.answers.evil = 'x';
  assert.equal((await call(handler, unknown)).status, 422);
  const huge = await call(handler, null, { raw: 'a'.repeat(20001) });
  assert.equal(huge.status, 413);
  const wrongClient = good(); wrongClient.client_key = 'someone-else';
  assert.equal((await call(handler, wrongClient)).status, 422);
  assert.equal(store.size, 0);
});

test('links must be https', async () => {
  const { handler } = setup();
  const b = good(); b.extra.links = ['javascript:alert(1)'];
  assert.equal((await call(handler, b)).status, 422);
});

test('files: type, size, signature and count are checked', async () => {
  const { handler, store } = setup();
  const png = Buffer.from([0x89, 0x50, 0x4e, 0x47, 1, 2, 3]).toString('base64');
  const ok = good(); ok.files = [{ name: '../logo.png', data_b64: png }];
  const res = await call(handler, ok);
  assert.equal(res.status, 200);
  const paths = [...store.keys()];
  assert.equal(paths.length, 2);
  assert.ok(paths.every((p) => !p.includes('..')));
  for (const files of [
    [{ name: 'x.exe', data_b64: png }],
    [{ name: 'x.png', data_b64: Buffer.from('not a png').toString('base64') }],
    [{ name: 'x.png', data_b64: Buffer.alloc(2000, 1).toString('base64') }],
    [{ name: 'a.txt', data_b64: 'aGk=' }, { name: 'b.txt', data_b64: 'aGk=' }, { name: 'c.txt', data_b64: 'aGk=' }],
  ]) {
    const b = good(); b.files = files;
    assert.equal((await call(handler, b)).status, 422);
  }
});

test('a changed resubmission gets a new reference, an identical one the same', async () => {
  const { handler } = setup();
  const a = await (await call(handler, good())).json();
  const same = await (await call(handler, good())).json();
  const b = good(); b.answers['goal.monthly_target'] = '50';
  const changed = await (await call(handler, b)).json();
  assert.equal(a.ref, same.ref);
  assert.notEqual(a.ref, changed.ref);
});

test('only POST; test submissions go to the _tests folder', async () => {
  const { handler, store } = setup();
  assert.equal((await call(handler, null, { method: 'GET' })).status, 405);
  const t = good(); t.test = true;
  await call(handler, t);
  assert.ok([...store.keys()][0].startsWith('intake/_tests/'));
  assert.equal(spec.clientKey, 'sample-client');
});

// ----- the optional notice. Every sender below is a fake: no message leaves this computer. -----
const NOTICE_ENV = { NOTICE_SLACK_WEBHOOK: 'https://hooks.slack.com/' + 'services/T0/B0/fake', RESEND_API_KEY: 'fake-key', NOTICE_EMAIL_FROM: 'Forms <forms@example.com>', NOTICE_EMAIL_TO: 'me@example.com' };
const okSend = (sent) => async (url, init) => { sent.push([url, JSON.parse(init.body)]); return { ok: true, status: 200 }; };

test('the notice goes out after the save, with counts and none of the answers', async () => {
  const sent = [];
  const order = [];
  const put = async () => { order.push('saved'); };
  const real = makeNotifier({ env: NOTICE_ENV, send: okSend(sent) });
  const { handler } = setup({ put, notify: async (n) => { order.push('notice'); return real(n); } });
  const b = good(); b.extra.notes = 'PRIVATE-NOTE';
  assert.equal((await call(handler, b)).status, 200);
  assert.deepEqual(order, ['saved', 'notice']);
  assert.equal(sent.length, 2);
  assert.match(JSON.stringify(sent), /2 answers, 0 suggested edits, 0 files/);
  assert.doesNotMatch(JSON.stringify(sent), /PRIVATE-NOTE/);
});

test('answers still save when the notice fails, throws or hangs', async () => {
  const senders = [
    async () => ({ ok: false, status: 500 }),
    async () => { throw new Error('no network'); },
    (_u, init) => new Promise((_r, reject) => { init.signal.addEventListener('abort', () => reject(new Error('timeout'))); }),
  ];
  for (const send of senders) {
    const { handler, store } = setup({ notify: makeNotifier({ env: NOTICE_ENV, send, timeoutMs: 20 }) });
    const res = await call(handler, good());
    assert.equal(res.status, 200);
    assert.equal((await res.json()).saved, true);
    assert.equal(store.size, 1);
  }
  const { handler } = setup({ notify: async () => { throw new Error('bug in the notice'); } });
  assert.equal((await call(handler, good())).status, 200);
});

test('no notice when nothing was saved, and none when it is not set up', async () => {
  const sent = [];
  const { handler } = setup({ put: async () => { throw new Error('storage down'); }, notify: makeNotifier({ env: NOTICE_ENV, send: okSend(sent) }) });
  assert.equal((await call(handler, good())).status, 503);
  assert.deepEqual(await makeNotifier({ env: {}, send: okSend(sent) })({ client_key: 'x' }), { sent: [], failed: [] });
  assert.deepEqual(await makeNotifier({ env: { NOTICE_SLACK_WEBHOOK: 'https://evil.example.com/' }, send: okSend(sent) })({ client_key: 'x' }), { sent: [], failed: [] });
  assert.equal(sent.length, 0);
});

test('the deployed file exports fetch(request), the shape the host calls', () => {
  assert.equal(typeof submit.fetch, 'function');
});
