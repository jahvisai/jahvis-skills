import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import { makeLogin, makePlan, makeAnswers, makeMedia, validateAnswer, MAX_TRIES } from '../templates/site/api/_lib/handlers.js';
import { makeToken, verifyToken } from '../templates/site/api/_lib/auth.js';

const env = { PLAN_PASSWORD: 'correct horse', PLAN_SECRET: 'x'.repeat(32) };
const plan = { title: 'T', sections: [{ id: 'kpis' }, { id: 'open' }], ideas: [{ id: 'idea-1' }] };
const req = (method, body, headers = {}) => new Request('https://plan.test/api/x', { method, headers: { 'content-type': 'application/json', ...headers }, body: body === undefined ? undefined : JSON.stringify(body) });
const cookieOf = (res) => res.headers.get('set-cookie').split(';')[0];

test('wrong password is refused, right password sets a secure cookie', async () => {
  const login = makeLogin({ env });
  assert.equal((await login(req('POST', { password: 'nope' }))).status, 401);
  assert.equal((await login(req('POST', {}))).status, 401);
  const ok = await login(req('POST', { password: 'correct horse' }));
  assert.equal(ok.status, 200);
  const c = ok.headers.get('set-cookie');
  assert.match(c, /HttpOnly/);
  assert.match(c, /Secure/);
  assert.match(c, /SameSite=Strict/);
});

test('login fails closed when the server is not set up', async () => {
  assert.equal((await makeLogin({ env: {} })(req('POST', { password: 'a' }))).status, 500);
  assert.equal((await makeLogin({ env: { PLAN_PASSWORD: 'a', PLAN_SECRET: 'short' } })(req('POST', { password: 'a' }))).status, 500);
});

test('too many wrong tries are blocked even for the right password', async () => {
  const login = makeLogin({ env });
  for (let i = 0; i < MAX_TRIES; i++) await login(req('POST', { password: 'bad' }, { 'x-forwarded-for': '1.2.3.4' }));
  assert.equal((await login(req('POST', { password: 'correct horse' }, { 'x-forwarded-for': '1.2.3.4' }))).status, 429);
  assert.equal((await login(req('POST', { password: 'correct horse' }, { 'x-forwarded-for': '9.9.9.9' }))).status, 200);
});

test('the plan is only served with a valid session', async () => {
  const login = makeLogin({ env });
  const route = makePlan({ env, plan });
  assert.equal((await route(req('GET'))).status, 401);
  assert.equal((await route(req('GET', undefined, { cookie: 'plan_session=1.abc' }))).status, 401);
  const cookie = cookieOf(await login(req('POST', { password: 'correct horse' })));
  const res = await route(req('GET', undefined, { cookie }));
  assert.equal(res.status, 200);
  assert.deepEqual(await res.json(), plan);
});

test('a token signed with another secret, or expired, is rejected', () => {
  const now = Date.now();
  assert.equal(verifyToken('s'.repeat(32), makeToken('t'.repeat(32), now), now), false);
  assert.equal(verifyToken('s'.repeat(32), makeToken('s'.repeat(32), now), now + 8 * 24 * 3600 * 1000), false);
  assert.equal(verifyToken('s'.repeat(32), makeToken('s'.repeat(32), now), now), true);
});

test('answers need a session and a valid body, then go to the store', async () => {
  const saved = [];
  const store = { save: async (path, rec) => saved.push([path, rec]) };
  const login = makeLogin({ env });
  const route = makeAnswers({ env, plan, store, now: () => Date.parse('2026-12-20T10:00:00Z') });
  const body = { type: 'idea', id: 'idea-1', choice: 'yes' };
  assert.equal((await route(req('POST', body))).status, 401);
  const cookie = cookieOf(await login(req('POST', { password: 'correct horse' })));
  const ok = await route(req('POST', body, { cookie }));
  assert.equal(ok.status, 200);
  assert.equal(saved.length, 1);
  assert.match(saved[0][0], /^answers\/2026-12-20T10-00-00-000Z-idea\.json$/);
  assert.equal(saved[0][1].at, '2026-12-20T10:00:00.000Z');
  assert.equal((await route(req('POST', { type: 'idea', id: 'nope', choice: 'yes' }, { cookie }))).status, 400);
  assert.equal((await route(req('POST', { type: 'idea', id: 'idea-1', choice: 'maybe' }, { cookie }))).status, 400);
  assert.equal(saved.length, 1);
});

test('approve records the typed name and rejects an empty one', async () => {
  const saved = [];
  const login = makeLogin({ env });
  const route = makeAnswers({ env, plan, store: { save: async (p, r) => saved.push(r) } });
  const cookie = cookieOf(await login(req('POST', { password: 'correct horse' })));
  assert.equal((await route(req('POST', { type: 'approve', name: '   ' }, { cookie }))).status, 400);
  assert.equal((await route(req('POST', { type: 'approve', name: ' Dr. Lee ' }, { cookie }))).status, 200);
  assert.equal(saved[0].name, 'Dr. Lee');
});

test('oversized and non-JSON bodies are refused', async () => {
  const login = makeLogin({ env });
  const route = makeAnswers({ env, plan, store: { save: async () => {} } });
  const cookie = cookieOf(await login(req('POST', { password: 'correct horse' })));
  const big = new Request('https://plan.test/api/answers', { method: 'POST', headers: { cookie }, body: 'x'.repeat(70000) });
  assert.equal((await route(big)).status, 413);
  const junk = new Request('https://plan.test/api/answers', { method: 'POST', headers: { cookie }, body: 'not json' });
  assert.equal((await route(junk)).status, 400);
});

test('validateAnswer rejects unknown types and sections', () => {
  assert.notEqual(validateAnswer({ type: 'delete' }, plan), '');
  assert.notEqual(validateAnswer({ type: 'comment', section: 'zzz', text: 'a' }, plan), '');
  assert.equal(validateAnswer({ type: 'comment', section: 'kpis', text: 'a' }, plan), '');
});

test('1 Send saves 1 record with every item, and refuses a bad item or no name', async () => {
  const saved = [];
  const full = { ...plan, questions: [{ id: 'q-1' }] };
  const route = makeAnswers({ env, plan: full, store: { save: async (p, r) => saved.push(r) } });
  const cookie = cookieOf(await makeLogin({ env })(req('POST', { password: 'correct horse' })));
  const items = [{ type: 'question', id: 'q-1', text: '555 0100', junk: 1 }, { type: 'comment', section: 'kpis', text: 'ok' }];
  assert.equal((await route(req('POST', { type: 'batch', items }, { cookie }))).status, 400);
  assert.equal((await route(req('POST', { type: 'batch', by: 'Lee', items: [] }, { cookie }))).status, 400);
  assert.equal((await route(req('POST', { type: 'batch', by: 'Lee', items: [...items, { type: 'question', id: 'q-9', text: 'x' }] }, { cookie }))).status, 400);
  assert.equal((await route(req('POST', { type: 'batch', by: 'Lee', items: [{ type: 'approve', name: 'x' }] }, { cookie }))).status, 400);
  assert.equal(saved.length, 0);
  assert.equal((await route(req('POST', { type: 'batch', by: ' Lee ', items }, { cookie }))).status, 200);
  assert.equal(saved.length, 1);
  assert.equal(saved[0].by, 'Lee');
  assert.deepEqual(saved[0].items[0], { type: 'question', id: 'q-1', text: '555 0100' });
  assert.equal(saved[0].test, undefined);
});

test('a review copy marks every record as a test, whatever the browser says', async () => {
  const saved = [];
  const route = makeAnswers({ env, plan: { ...plan, review: true }, store: { save: async (p, r) => saved.push(r) } });
  const cookie = cookieOf(await makeLogin({ env })(req('POST', { password: 'correct horse' })));
  await route(req('POST', { type: 'idea', id: 'idea-1', choice: 'yes', test: false }, { cookie }));
  assert.equal(saved[0].test, true);
});

test('ad pictures need the password, and only names from the build are served', async () => {
  const read = async (name) => Buffer.from('bytes of ' + name);
  const route = makeMedia({ env, plan: { ...plan, media: ['i01-4x5.png'] }, read });
  const at = (id, headers = {}) => route(new Request('https://plan.test/api/media?id=' + encodeURIComponent(id), { headers }));
  assert.equal((await at('i01-4x5.png')).status, 401);
  const cookie = cookieOf(await makeLogin({ env })(req('POST', { password: 'correct horse' })));
  const ok = await at('i01-4x5.png', { cookie });
  assert.equal(ok.status, 200);
  assert.equal(ok.headers.get('content-type'), 'image/png');
  assert.match(ok.headers.get('cache-control'), /private/);
  assert.equal((await at('../api/_plan-data.js', { cookie })).status, 404);
});

test('every route file exports fetch(request), the shape the host calls', async () => {
  for (const name of ['login', 'plan', 'answers', 'media']) {
    const text = await readFile(new URL(`../templates/site/api/${name}.js`, import.meta.url), 'utf8');
    assert.match(text, /export default \{ fetch: \w+ \};/);
  }
  assert.equal(typeof (await import('../templates/site/api/login.js')).default.fetch, 'function');
});
