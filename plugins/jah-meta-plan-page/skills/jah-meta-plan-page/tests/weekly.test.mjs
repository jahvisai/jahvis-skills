// The Weekly report view, run on a tiny fake page. The fake has no innerHTML, so any use of raw HTML fails here.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import vm from 'node:vm';
import { makeLogin, makePlan } from '../templates/site/api/_lib/handlers.js';

const code = await readFile(new URL('../templates/site/public/weekly.js', import.meta.url), 'utf8');
const sample = async () => JSON.parse(await readFile(new URL('./fixtures/reports/latest.json', import.meta.url), 'utf8'));
const element = (tag) => Object.seal({ tag, className: '', kids: [], data: {}, appendChild(k) { this.kids.push(k); }, setAttribute(k, v) { this.data[k] = v; } });
const run = (w) => { const window = {}; vm.runInNewContext(code, { window, document: { createElement: element, createTextNode: (text) => ({ text }) } }); return window.weeklyReport(w); };
const words = (n) => (n.text !== undefined ? n.text : n.kids.map(words).join(' '));
const tags = (n) => (n.tag ? [n.tag, ...n.kids.flatMap(tags)] : []);

test('shows every part of the report, on the page and in both downloads', async () => {
  const r = run(await sample());
  for (const out of [words(r.view), r.md, r.csv]) {
    for (const want of ['Price to be seen', '$76.92', '$87.50', 'Free cleaning offer', 'Old whitening offer', 'Nov 23', 'down 10% from the week before']) assert.ok(out.includes(want), want);
  }
  for (const out of [words(r.view), r.md]) for (const want of ['On target', '13 leads last week', 'Pause "Old whitening offer"']) assert.ok(out.includes(want), want);
});

test('a missing number reads "no data", never 0 or null', async () => {
  const w = await sample();
  Object.keys(w.numbers).forEach((k) => { w.numbers[k] = null; });
  Object.assign(w, { best_ad: null, worst_ad: null, meanings: [], history: [], next_steps: [] });
  const r = run(w);
  const text = words(r.view);
  assert.ok(text.split('no data').length > 25);
  for (const out of [text, r.md, r.csv]) assert.doesNotMatch(out, /null|undefined|NaN|\$0/);
});

test('HTML in a report stays plain text, and a formula stays text in a spreadsheet', async () => {
  const w = await sample();
  w.best_ad.name = '<img src=x onerror=alert(1)>';
  w.worst_ad.name = '=HYPERLINK("https://bad.example")';
  w.headline = '<script>1</script>';
  const r = run(w);
  assert.ok(words(r.view).includes('<img src=x onerror=alert(1)>'));
  assert.ok(!tags(r.view).includes('img') && !tags(r.view).includes('script'));
  assert.ok(r.csv.includes(`"'=HYPERLINK(""https://bad.example"")"`));
});

test('the report comes only after the password', async () => {
  const env = { PLAN_PASSWORD: 'correct horse', PLAN_SECRET: 'x'.repeat(32) };
  const route = makePlan({ env, plan: { title: 'T', sections: [{ id: 'weekly' }], ideas: [], weekly_report: await sample() } });
  const no = await route(new Request('https://plan.test/api/plan'));
  assert.equal(no.status, 401);
  assert.doesNotMatch(await no.text(), /leads last week/);
  const login = await makeLogin({ env })(new Request('https://plan.test/api/login', { method: 'POST', body: JSON.stringify({ password: 'correct horse' }) }));
  const yes = await route(new Request('https://plan.test/api/plan', { headers: { cookie: login.headers.get('set-cookie').split(';')[0] } }));
  assert.equal((await yes.json()).weekly_report.status_label, 'On target');
});
