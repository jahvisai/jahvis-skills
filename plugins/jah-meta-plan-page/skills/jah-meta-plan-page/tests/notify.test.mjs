// The optional notice. Every sender here is a fake: no message leaves this computer.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { makeAnswers, makeLogin } from '../templates/site/api/_lib/handlers.js';
import { makeNotifier, noticeText } from '../templates/site/api/_lib/notify.js';

const env = { PLAN_PASSWORD: 'correct horse', PLAN_SECRET: 'x'.repeat(32) };
const SLACK = { NOTICE_SLACK_WEBHOOK: 'https://hooks.slack.com/' + 'services/T0/B0/fake' };
const EMAIL = { RESEND_API_KEY: 'fake-key', NOTICE_EMAIL_FROM: 'Plans <plans@example.com>', NOTICE_EMAIL_TO: 'me@example.com' };
const plan = { title: 'Bright Smile: ads plan', sections: [{ id: 'kpis' }], ideas: [{ id: 'i01', title: '1 visit, $199' }], questions: [{ id: 'q-1', question: 'Which phone?' }] };
const req = (body, cookie) => new Request('https://plan.test/api/answers', { method: 'POST', headers: { cookie }, body: JSON.stringify(body) });
const signIn = async () => (await makeLogin({ env })(new Request('https://plan.test/api/login', { method: 'POST', body: JSON.stringify({ password: 'correct horse' }) }))).headers.get('set-cookie').split(';')[0];
const recorder = (calls) => async (url, init) => { calls.push({ url, headers: init.headers, body: JSON.parse(init.body) }); return { ok: true, status: 200 }; };

test('a vote sends 1 Slack message and 1 email, after the save', async () => {
  const calls = []; const order = [];
  const real = makeNotifier({ env: { ...SLACK, ...EMAIL }, send: recorder(calls) });
  const route = makeAnswers({ env, plan, store: { save: async () => order.push('saved') }, notify: async (r, p) => { order.push('notice'); return real(r, p); } });
  const res = await route(req({ type: 'idea', id: 'i01', choice: 'change', note: 'Say 30 days', by: 'Dr. Lee' }, await signIn()));
  assert.equal(res.status, 200);
  assert.deepEqual(order, ['saved', 'notice']);
  assert.deepEqual(calls.map((c) => new URL(c.url).host), ['hooks.slack.com', 'api.resend.com']);
  assert.match(calls[0].body.text, /Dr\. Lee[\s\S]*Change it: ad "1 visit, \$199"\. Note: Say 30 days/);
  assert.deepEqual(calls[1].body.to, ['me@example.com']);
});

test('a plain Yes sends nothing, a Yes with a note does', async () => {
  const calls = [];
  const notify = makeNotifier({ env: SLACK, send: recorder(calls) });
  assert.equal((await notify({ type: 'idea', id: 'i01', choice: 'yes' }, plan)).skipped, true);
  assert.equal(calls.length, 0);
  await notify({ type: 'idea', id: 'i01', choice: 'yes', note: 'Run this one first' }, plan);
  assert.equal(calls.length, 1);
});

test('an approval says so in the subject, and a review copy says TEST', () => {
  assert.equal(noticeText({ type: 'approve', name: 'Dr. Lee' }, plan).subject, 'Bright Smile: ads plan: plan approved');
  assert.match(noticeText({ type: 'approve', name: 'Dr. Lee', test: true }, plan).subject, /^\[TEST\] /);
});

test('the answer is saved and the client sees OK when the notice fails, throws or hangs', async () => {
  const cookie = await signIn();
  for (const send of [
    async () => ({ ok: false, status: 500 }),
    async () => { throw new Error('no network'); },
    (_u, init) => new Promise((_r, reject) => { init.signal.addEventListener('abort', () => reject(new Error('timeout'))); }),
  ]) {
    const saved = [];
    const route = makeAnswers({ env, plan, store: { save: async (p, r) => saved.push(r) }, notify: makeNotifier({ env: { ...SLACK, ...EMAIL }, send, timeoutMs: 20 }) });
    assert.equal((await route(req({ type: 'approve', name: 'Dr. Lee' }, cookie))).status, 200);
    assert.equal(saved.length, 1);
  }
  const route = makeAnswers({ env, plan, store: { save: async () => {} }, notify: async () => { throw new Error('bug'); } });
  assert.equal((await route(req({ type: 'approve', name: 'Dr. Lee' }, cookie))).status, 200);
});

test('a failed save is an error, and sends no notice', async () => {
  const calls = [];
  const route = makeAnswers({ env, plan, store: { save: async () => { throw new Error('store down'); } }, notify: makeNotifier({ env: SLACK, send: recorder(calls) }) });
  assert.equal((await route(req({ type: 'approve', name: 'Dr. Lee' }, await signIn()))).status, 503);
  assert.equal(calls.length, 0);
});

test('nothing set up means nothing is sent, and a wrong webhook address is ignored', async () => {
  const calls = [];
  const record = { type: 'approve', name: 'A' };
  for (const e of [{}, { NOTICE_SLACK_WEBHOOK: 'https://evil.example.com/x' }, { RESEND_API_KEY: 'only-the-key' }]) {
    assert.deepEqual(await makeNotifier({ env: e, send: recorder(calls) })(record, plan), { sent: [], failed: [] });
  }
  assert.equal(calls.length, 0);
});

test('a client cannot ping your whole Slack channel', async () => {
  const calls = [];
  await makeNotifier({ env: SLACK, send: recorder(calls) })({ type: 'question', id: 'q-1', text: '<!channel> hi' }, plan);
  assert.doesNotMatch(calls[0].body.text, /<!channel>/);
});
