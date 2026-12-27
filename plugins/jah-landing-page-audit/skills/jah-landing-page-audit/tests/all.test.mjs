// node --test tests/*.test.mjs     Needs Node 22+ and Google Chrome. Opens only pages on your own computer.
import test, { before, after } from 'node:test';
import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { AREAS, checks, OFFER_TYPES, offerType, fieldLimit, priceRule } from '../scripts/rubric.mjs';
import { overlap, numbers, checkJudged } from '../scripts/audit.mjs';
import { isOwned } from '../scripts/formtest.mjs';
import { auditHtml, formHtml, plain, spot } from '../scripts/report.mjs';
import { judgeTimers, watchTimers } from '../scripts/timer.mjs';
import { launch, readFacts, args } from '../scripts/browser.mjs';
import { createSample } from '../scripts/sample_server.mjs';

const SKILL = path.join(path.dirname(fileURLToPath(import.meta.url)), '..'), SAMPLE = path.join(SKILL, 'sample');
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'page-audit-test-')), at = (...p) => path.join(tmp, ...p);
const run = (script, ...a) => new Promise((ok) => execFile(process.execPath, [path.join(SKILL, 'scripts', script), ...a], { maxBuffer: 1e7 }, (e, out, err) => ok({ code: e ? e.code : 0, out: out + err })));
const json = (...p) => JSON.parse(fs.readFileSync(at(...p), 'utf8'));
const results = (dir) => Object.fromEntries(Object.entries(json(dir, 'test-results.json').results).map(([k, v]) => [k, v.result]));

// Small pages for the odd cases
const head = '<!doctype html><meta name="viewport" content="width=device-width"><h1>Get a boiler quote</h1>';
const thanks = `e.preventDefault();fetch('/save',{method:'POST',body:JSON.stringify(Object.fromEntries(new FormData(f)))}).then(r=>{if(r.ok)location.href='/thanks'})`;
const PAGES = {
  '/steps': `${head}<form id=f novalidate><div id=a><h2>What do you need?</h2><button type=button onclick="go('b')">Repair</button><button type=button onclick="go('b')">New boiler</button><button type=button onclick="go('c')">Something else</button></div>
    <div id=b hidden><label>Boiler type <select name=boiler><option value="">Pick</option><option>Gas</option><option>Electric</option></select></label><button type=button onclick="go('d')">Next</button></div>
    <div id=c hidden><label>Tell us more <textarea name=more></textarea></label><button type=button onclick="go('d')">Next</button></div>
    <div id=d hidden><label>Email <input name=email type=email></label><button>Get my quote</button></div></form>
    <script>function go(x){for(const i of 'abcd')document.getElementById(i).hidden=i!==x}f.onsubmit=e=>{${thanks}}</script>`,
  '/stuck': `${head}<form id=f><label><input type=radio name=own value=y>I own</label><label><input type=radio name=own value=n>I rent</label><div id=e hidden><label>Email <input name=email></label><button>Send me a quote</button></div></form><script>f.onchange=()=>{e.hidden=f.own.value!=='y'}</script>`,
  '/plain': `${head}<form method=post action=/save><label>Email <input name=email type=email required></label><button>Get my quote</button></form>`,
  '/cover': `${head}<p>We fit boilers in one day and clean up after. Call us for a price.</p><iframe src="/plain" width=350 height=300></iframe><div style="position:fixed;inset:0;background:#fff">Wait! Join our list</div>`,
  '/photo': `${head.replace('<h1>', '<div style="position:relative"><div><svg style="position:absolute;inset:0;width:100%;height:100%;background:#123"></svg></div><h1 style="position:relative;color:#fff">')}</div><p>We fit boilers in one day and clean up after. Call us for a price.</p><p style="color:#ddd">Faint words on white</p>`,
  '/picker': `${head}<p>Fresh coffee, sent to your door within two days of roasting.</p><img src="../gone.jpg" width=9 height=9><fieldset><legend>Choose a size</legend><label><input type=radio name=s checked> 1 bag</label><label><input type=radio name=s> 2 bags</label></fieldset><a href="/plain" style="background:#123;color:#fff;display:block;padding:16px">Add to cart</a>`,
  '/thanks': '<h1>Thank you. We call you today.</h1>',
};
let site, sample, odd, oddUrl; const oddSaves = [];
before(async () => {
  sample = createSample(); site = await sample.listen();
  odd = http.createServer((q, r) => { if (q.method === 'POST') { oddSaves.push(q.url); r.writeHead(303, { location: '/thanks' }); return r.end(); } const h = PAGES[q.url] || PAGES[q.url.split('?')[0]]; r.writeHead(h ? 200 : 404, { 'content-type': 'text/html' }); r.end(h || 'no'); });
  await new Promise((ok) => odd.listen(0, '127.0.0.1', ok)); oddUrl = `http://localhost:${odd.address().port}`;
});
after(() => { for (const s of [sample.server, odd]) { s.closeAllConnections(); s.close(); } fs.rmSync(tmp, { recursive: true, force: true }); });

test('the points add up to 100, area by area', () => {
  assert.equal(AREAS.reduce((s, a) => s + a.points, 0), 100);
  for (const a of AREAS) assert.equal(a.checks.reduce((s, c) => s + c.points, 0), a.points, a.name);
});

test('the field limit and the price rule depend on the offer type, and the default is the old rule', () => {
  assert.equal(fieldLimit(), 5);
  assert.equal(fieldLimit('lead'), 5);
  assert.equal(fieldLimit('newsletter'), 2);
  assert.equal(fieldLimit('checkout'), 12);
  assert.ok(fieldLimit('checkout') > fieldLimit('consult') && fieldLimit('consult') > fieldLimit('lead') && fieldLimit('lead') > fieldLimit('newsletter'));
  assert.equal(fieldLimit('CONSULT'), 6);
  assert.equal(offerType('nonsense'), null);
  assert.equal(fieldLimit('nonsense'), 5);
  for (const [id, t] of Object.entries(OFFER_TYPES)) { assert.ok(t.max_fields >= 1 && t.price.length > 30 && t.label, id); }
  assert.match(priceRule('donation'), /no price/i);
  assert.match(priceRule('checkout'), /fee/i);
  assert.notEqual(priceRule('trial'), priceRule('lead'));
  assert.equal(checks.find((c) => c.id === 'field_count').points + checks.find((c) => c.id === 'clear_price').points, checks.find((c) => c.id === 'field_count').points + 4);
});

test('an unknown offer type stops the audit before anything is opened', async () => {
  const r = await run('audit.mjs', 'measure', '--page', SAMPLE + '/good', '--offer-type', 'pizza', '--out', at('bad-type'));
  assert.notEqual(r.code, 0);
  assert.match(r.out, /Offer type "pizza" is not one of/);
});

test('headline words and numbers are compared', () => {
  assert.equal(overlap('$199 teeth whitening in 1 visit', 'Teeth whitened in 1 visit for $199'), 1);
  assert.equal(overlap('$199 teeth whitening', 'Welcome to our family'), 0);
  assert.equal(overlap('', 'x'), 0);
  assert.deepEqual(numbers('$1,200 and 4.9 and 15.00'), ['1200', '4.9', '15']);
});

test('only a listed page counts as owned', () => {
  const c = { website: 'https://shop.com', owned_pages: ['https://offer.shop.com', 'https://big.host/me', 'not a link'] };
  for (const u of ['https://offer.shop.com/', 'https://offer.shop.com/a?b=1', 'https://big.host/me/x', 'http://localhost:99/']) assert.ok(isOwned(u, c), u);
  for (const u of ['https://shop.com/', 'http://offer.shop.com/', 'https://offer.shop.com.evil.com/', 'https://big.host/melon', 'https://localhost.evil.com/']) assert.ok(!isOwned(u, c), u);
  assert.ok(!isOwned('https://offer.shop.com/', null));
});

test('a countdown must be seen going down, and is fake only when it starts again', async () => {
  const tick = (f, left, every = 1000) => `<b id=t></b><script>const p=n=>String(n).padStart(2,'0');const go=()=>{const s=Math.max(0,Math.round(${left}));t.innerHTML=${f}};go();setInterval(go,${every})</script>`;
  const clock = "Math.floor(s/60)+':'+p(s%60)", full = "`${p(Math.floor(s/86400))} Days ${p(Math.floor(s/3600)%24)} Hours ${p(Math.floor(s/60)%60)} Minutes ${p(s%60)} Seconds`";
  const boxes = "[[s/86400,'Days'],[s/3600%24,'Hours'],[s/60%60,'Mins'],[s%60,'Secs']].map(([n,w])=>`<div><div>${p(Math.floor(n))}</div><div>${w}</div></div>`).join('')";
  const date = new Date(Date.now() + 2 * 86400e3 + 4000e3).toISOString(), own = (n) => `${n}-(Date.now()-performance.timeOrigin)/1000`, real = `(new Date('${date}')-Date.now())/1000`;
  const cases = {
    'static clock time': ['<p>8:00</p><p>Text from the office: your crew arrives at 8:00 tomorrow</p>', 'none'],
    'business hours': ['<p>Open Monday to Friday, 8:00 am to 5:30 pm. Saturday 9:00 to 12:00</p>', 'none'],
    'event time': ['<p>Live class on Tuesday, 7:00 PM. Doors open at 18:30. It runs 45 minutes</p>', 'none'],
    'a clock that shows the time now': [tick(clock, 'Date.now()/1000%3600'), 'none'],
    'a number that counts down fast': [tick("'Spots: 0:'+p(s%60)", own(50) + '-(Date.now()-performance.timeOrigin)/100', 100), 'none'],
    'minutes, starts again': [tick(clock, own(599)), 'restarts'],
    'hours, starts again': [tick("Math.floor(s/3600)+':'+p(Math.floor(s/60)%60)+':'+p(s%60)", own(7200)), 'restarts'],
    'days in words, starts again': [tick(full, own(180000)), 'restarts'],
    'days in boxes, starts again': [tick(boxes, own(180000)), 'restarts'],
    'real date, days in words': [tick(full, real), 'real'],
    'real date, days in boxes': [tick(boxes, real), 'real'],
    'real date, with a fixed time beside it': ['<p>Starts at 8:00</p>' + tick(clock, `(${real})%3000`), 'real'],
    'no seconds': ['<p>Offer ends in 2 days 5 hours</p>', 'unknown'],
  };
  const chrome = await launch();
  try {
    const see = async (name) => { const p = await chrome.page('phone'); await p.goto(`${oddUrl}/timer?${encodeURIComponent(name)}`); const x = await watchTimers(p); await p.close(); return x; };
    for (const [name, [html]] of Object.entries(cases)) PAGES[`/timer?${encodeURIComponent(name)}`] = `${head}${html}`;
    const names = Object.keys(cases), all = async () => { const out = {}; for (let i = 0; i < names.length; i += 5) await Promise.all(names.slice(i, i + 5).map(async (n) => { out[n] = await see(n); })); return out; };
    const first = await all(), second = await all();
    for (const n of names) assert.equal(judgeTimers(first[n], second[n]).state, cases[n][1], `${n}: ${JSON.stringify([first[n], second[n]])}`);
    assert.match(judgeTimers(first['days in boxes, starts again'], second['days in boxes, starts again']).shown, /^02 Days/i);
  } finally { await chrome.close(); }
});

test('the audit: the bad page shows its planted faults and the good page is clean', async (t) => {
  // One at a time, because speed is measured.
  for (const x of ['bad', 'good']) {
    const r = await run('audit.mjs', 'measure', '--url', `${site}/${x}/`, '--ad', path.join(SAMPLE, 'ad.json'), '--client', SAMPLE, '--out', at(x));
    assert.equal(r.code, 0, r.out);
    for (const f of ['phone-first-screen.png', 'phone-full-page.png', 'desktop-first-screen.png', 'desktop-full-page.png']) assert.equal(fs.readFileSync(at(x, f)).subarray(1, 4).toString(), 'PNG');
  }
  assert.equal(sample.saved.length, 0, 'an audit never sends a form');
  const lost = (x) => Object.entries(json(x, 'measured.json').checks).filter(([, c]) => c.points !== c.of).map(([id]) => id).sort();
  assert.deepEqual(lost('good'), []);
  // Everything measured is planted on the bad page, except a jumping layout and a pop-up.
  assert.deepEqual(lost('bad'), checks.filter((c) => c.by === 'measured' && !['cls', 'no_cover'].includes(c.id)).map((c) => c.id).sort());

  await t.test('a blank judged.json gives no score', async () => {
    const r = await run('audit.mjs', 'score', '--out', at('good')); assert.equal(r.code, 2); assert.match(r.out, /no points given/); assert.ok(!fs.existsSync(at('good', 'audit.md')));
  });
  await t.test('good passes, bad fails', async () => {
    for (const x of ['good', 'bad']) fs.copyFileSync(path.join(SAMPLE, `judged-${x}.json`), at(x, 'judged.json'));
    assert.equal((await run('audit.mjs', 'score', '--out', at('good'))).code, 0);
    assert.equal((await run('audit.mjs', 'score', '--out', at('bad'))).code, 1);
    const g = json('good', 'audit.json'), b = json('bad', 'audit.json');
    assert.equal(g.result, 'PASS'); assert.ok(g.score >= 90);
    assert.equal(b.result, 'FAIL'); assert.ok(b.score < 20);
    assert.deepEqual(b.hard_fails.map((h) => h.id).sort(), ['claims_backed', 'honest_timer', 'honest_urgency', 'privacy_link', 'same_promise']);
    assert.equal(b.fixes.length, 7); assert.ok(b.later.length);
    for (const f of b.fixes) { assert.ok(f.now && f.change_to && f.where && f.effort); for (const p of f.problems) assert.match(p.how, /^(measured|judged)$/); }
    const md = fs.readFileSync(at('bad', 'audit.md'), 'utf8'); for (const h of ['## Could not check', '## Ruled out', '## Better words']) assert.ok(md.includes(h));
  });
  await t.test('report.html: for the owner, safe, and it points at the fixes', async () => {
    const h = fs.readFileSync(at('bad', 'report.html'), 'utf8'), words = h.replace(/<style>[\s\S]*?<\/style>|<[^>]+>/g, ' ');
    assert.doesNotMatch(words, /\.json|\.mjs|--\w|hard_fail|undefined|NaN|\[object/); assert.doesNotMatch(h, /<script|src="http|url\(/);
    for (const x of ['not ready for ads', 'Fix these first', 'Score by area', 'Later', 'Better words', 'Could not check', 'your business facts']) assert.ok(words.includes(x), x);
    assert.ok(h.indexOf('These stop the page') < h.indexOf('Score by area')); assert.ok(h.includes('--accent:#0b3b46'));
    const a = json('bad', 'audit.json'), m = json('bad', 'measured.json');
    assert.deepEqual(a.fixes.filter((f) => spot(f, m)).map((f) => f.rank), [1, 2, 4, 5, 6, 7]); // 3 is the missing privacy link
    assert.match(fs.readFileSync(at('good', 'report.html'), 'utf8'), /ready for ads\./);
    const evil = '<img src=x onerror=alert(1)>"\'', e = structuredClone(a), me = structuredClone(m); e.fixes[0].now = e.fixes[0].where = e.copy.headline.now = e.page = e.address = evil; e.could_not_check = [evil]; me.client.name = evil; me.client.colors = ['red;}</style><script>'];
    const out = auditHtml(e, me); assert.ok(!out.includes('<img src=x')); assert.ok(!out.includes('<script>')); assert.doesNotMatch(words, /href|px;|<a/); assert.ok(out.includes('--accent:#1f4b3f'));
    assert.equal((await run('audit.mjs', 'pdf', '--out', at('bad'))).code, 0); assert.equal(fs.readFileSync(at('bad', 'report.pdf')).subarray(0, 4).toString(), '%PDF');
    assert.equal(plain('client.json says no. The ad and client.json say $199'), 'Your business facts say no. The ad and your business facts say $199');
  });
  await t.test('a made-up number or quote is refused', () => {
    const m = json('good', 'measured.json'), text = fs.readFileSync(at('good', 'page-text.txt'), 'utf8'), base = json('good', 'judged.json');
    assert.deepEqual(checkJudged(base, m, text), []);
    const a = structuredClone(base); a.copy.proof.change_to = '5 stars from 9,000 reviews'; assert.match(checkJudged(a, m, text).join(), /9000 is not on the page/);
    const b = structuredClone(base); b.checks[0].quote = 'Best in town'; assert.match(checkJudged(b, m, text).join(), /quote is not in the page text/);
    const c = structuredClone(base); c.checks[0].points = 99; assert.match(checkJudged(c, m, text).join(), /must be 0 to 6/);
  });
  await t.test('a scored audit is not written over', async () => {
    const r = await run('audit.mjs', 'measure', '--url', `${site}/good/`, '--out', at('good')); assert.equal(r.code, 2); assert.match(r.out, /already holds/);
  });
  await t.test('no ad means no pass', async () => {
    const m = json('good', 'measured.json'); m.ad = null; for (const id of ['headline_repeats_ad', 'ad_numbers_on_page']) m.checks[id].points = null;
    fs.cpSync(at('good'), at('noad'), { recursive: true }); fs.writeFileSync(at('noad', 'measured.json'), JSON.stringify(m));
    const r = await run('audit.mjs', 'score', '--out', at('noad')); assert.equal(r.code, 2); assert.match(r.out, /NOT ENOUGH CHECKED/);
  });
});

test('the audit: odd pages', { concurrency: true }, async (t) => {
  await Promise.all([
    t.test('a dead page is a hard fail', async () => {
      assert.equal((await run('audit.mjs', 'measure', '--url', `${oddUrl}/nothing`, '--out', at('dead'))).code, 1);
      assert.equal((await run('audit.mjs', 'score', '--out', at('dead'))).code, 1); assert.match(fs.readFileSync(at('dead', 'report.html'), 'utf8'), /does not open/);
    }),
    t.test('a pop-up and a form in a box are found, in a file on the computer', async () => {
      fs.mkdirSync(at('site')); fs.writeFileSync(at('site', 'index.html'), PAGES['/cover']); fs.writeFileSync(at('site', 'plain.html'), PAGES['/plain']);
      const r = await run('audit.mjs', 'measure', '--page', at('site'), '--out', at('cover')); assert.equal(r.code, 0, r.out);
      const c = json('cover', 'measured.json').checks;
      assert.equal(c.no_cover.points, 0); assert.equal(c.field_count.points, null); assert.match(c.field_count.saw, /box from another site/);
    }),
    t.test('a size picker is not graded as a lead form, and a missing picture is named', async () => {
      assert.equal((await run('audit.mjs', 'measure', '--url', `${oddUrl}/picker`, '--out', at('picker'))).code, 0);
      const m = json('picker', 'measured.json'); for (const id of ['field_count', 'consent', 'button_words']) assert.equal(m.checks[id].points, null, id);
      assert.match(m.could_not_check.join(), /1 picture did not load/);
    }),
    t.test('white text on a photo is not called hard to read, faint text on white is', async () => {
      assert.equal((await run('audit.mjs', 'measure', '--url', `${oddUrl}/photo`, '--out', at('photo'))).code, 0);
      const { phone } = json('photo', 'measured.json'); assert.deepEqual(phone.weak_text.map((w) => w.text), ['Faint words on white']); assert.equal(phone.text_unread, 1);
    }),
    t.test('wrong use', async () => {
      for (const a of [['measure'], ['measure', '--url', 'ftp://x'], ['measure', '--page', at('none')], ['score'], ['nope']]) assert.equal((await run('audit.mjs', ...a)).code, 2, a.join(' '));
      for (const s of ['audit.mjs', 'formtest.mjs', 'sample_server.mjs']) assert.equal((await run(s, '--help')).code, 0);
    }),
  ]);
});

test('the form test', { concurrency: 3 }, async (t) => {
  const client = ['--client', SAMPLE];
  await Promise.all([
    t.test('refuses a page that is not listed, and a send with no yes', async () => {
      const a = await run('formtest.mjs', 'test', '--url', 'https://not-mine.example.com/', ...client, '--out', at('no')); assert.equal(a.code, 2); assert.match(a.out, /REFUSED/);
      const b = await run('formtest.mjs', 'test', '--url', `${site}/good/`, '--send', '--out', at('no')); assert.equal(b.code, 2); assert.match(b.out, /yes-from/); assert.ok(!fs.existsSync(at('no')));
    }),
    t.test('steps, cards and lists: every path is walked', async () => {
      const r = await run('formtest.mjs', 'paths', '--url', `${oddUrl}/steps`, '--out', at('steps')); assert.equal(r.code, 0, r.out);
      const p = json('steps', 'paths.json').paths; assert.equal(p.length, 2);
      assert.deepEqual([p[0].answers[0].option, ...p[0].answers[0].same], ['Repair', 'New boiler']); assert.ok(p[0].fields.some((f) => f.startsWith('Boiler type')));
      assert.equal(p[1].answers[0].option, 'Something else'); assert.ok(p[1].fields.includes('Tell us more'));
      const cut = await run('formtest.mjs', 'paths', '--url', `${oddUrl}/steps`, '--max-walks', '2'); assert.notEqual(cut.code, 0); assert.match(cut.out, /were not walked/);
    }),
    t.test('a path with no way out fails', async () => {
      const r = await run('formtest.mjs', 'paths', '--url', `${oddUrl}/stuck`); assert.equal(r.code, 1); assert.match(r.out, /I rent[\s\S]*no button/);
    }),
    t.test('a plain web form that loads a new page: bad email stopped, nothing sent', async () => {
      const r = await run('formtest.mjs', 'test', '--url', `${oddUrl}/plain`, '--out', at('plain')); assert.notEqual(r.code, 0); assert.notEqual(r.code, 2, r.out);
      const x = results('plain'); assert.equal(x.save_first, 'not tested'); assert.equal(x.bad_input, 'pass');
    }),
    t.test('a page with no form', async () => assert.equal((await run('formtest.mjs', 'paths', '--url', `${oddUrl}/thanks`)).code, 2)),
  ]);
  assert.deepEqual(oddSaves, [], 'a dry run sends nothing');
  const [good, bad] = await Promise.all([
    run('formtest.mjs', 'test', '--url', `${site}/good/`, ...client, '--plan', path.join(SAMPLE, 'form-test.json'), '--out', at('gdry')),
    run('formtest.mjs', 'test', '--url', `${site}/bad/`, ...client, '--out', at('bdry'))]);
  await t.test('dry run: good has no fails, bad has 6, and nothing was saved', () => {
    assert.equal(good.code, 3, good.out); assert.equal(bad.code, 1, bad.out);
    assert.deepEqual(Object.entries(results('bdry')).filter(([, r]) => r === 'fail').map(([k]) => k).sort(), ['bad_input', 'one_id', 'one_lead', 'save_first', 'tags', 'thank_you']);
    const g = results('gdry'); for (const k of ['paths', 'save_first', 'one_lead', 'bad_input', 'thank_you', 'routes', 'phone_size']) assert.equal(g[k], 'pass', k);
    for (const k of ['lead_saved', 'notice', 'tags', 'one_id', 'real_phone']) assert.equal(g[k], 'not tested', k);
    assert.equal(sample.saved.length, 0); assert.equal(sample.sent.length, 0);
    const words = fs.readFileSync(at('bdry', 'report.html'), 'utf8').replace(/<style>[\s\S]*?<\/style>|<[^>]+>/g, ' ');
    assert.match(words, /6 of 12 checks failed/); assert.doesNotMatch(words, /record --|jah-|\.json|undefined/);
    const d = json('bdry', 'test-results.json'); d.rows[0].saw = '<script>alert(1)</script>'; assert.ok(!formHtml(d).includes('<script>'));
  });
  await t.test('real send to the practice page, then the lead list is read', async () => {
    const wrongPlan = at('wrong.json'); fs.writeFileSync(wrongPlan, JSON.stringify({ routes: [{ answers: { reason: 'I am in pain now' }, goes_to: '/good/thank-you' }] }));
    const r = await run('formtest.mjs', 'test', '--url', `${site}/good/`, ...client, '--plan', wrongPlan, '--out', at('gsend'), '--send', '--yes-from', 'Dr. Lee', '--delete-by', 'Sam', '--log-url', `${site}/__log`);
    assert.equal(r.code, 1, r.out); // the plan is wrong on purpose
    const x = results('gsend'); assert.equal(x.routes, 'fail'); for (const k of ['lead_saved', 'one_lead', 'tags', 'one_id', 'notice']) assert.equal(x[k], 'pass', k);
    assert.equal(sample.saved.length, 2); assert.ok(sample.saved.every((s) => s.name === 'TEST DELETE ME' && s.email.startsWith('test-delete-me-')));
    const d = json('gsend', 'test-results.json'), md = fs.readFileSync(at('gsend', 'test-results.md'), 'utf8'); for (const l of d.leads) assert.ok(md.includes(l.email));
    const csv = (n) => { const f = at(`rows${n}.csv`); fs.writeFileSync(f, ['email,tags', ...d.leads.slice(0, n).map((l) => `${l.email},meta paid QA-campaign QA-adset QA-ad ${d.click}`)].join('\n')); return f; };
    await run('formtest.mjs', 'record', '--out', at('gsend'), '--rows', csv(1), '--notice', 'none arrived'); assert.equal(results('gsend').lead_saved, 'fail'); assert.equal(results('gsend').notice, 'fail');
    await run('formtest.mjs', 'record', '--out', at('gsend'), '--rows', csv(2), '--notice', 'email at 10:42', '--phone', 'iPhone, from the ad preview, lead arrived');
    const y = results('gsend'); for (const k of ['lead_saved', 'one_lead', 'tags', 'notice', 'real_phone']) assert.equal(y[k], 'pass', k);
    assert.equal((await run('formtest.mjs', 'record', '--out', at('gdry'), '--notice', 'x')).code, 2);
  });
});

test('business facts: advertiser.json first, an old client.json still works, --folder is the same as --client', () => {
  const own = fs.mkdtempSync(path.join(os.tmpdir(), 'facts-own-'));
  fs.writeFileSync(path.join(own, 'advertiser.json'), JSON.stringify({ type: 'own', name: 'North Loop Yoga Club', owned_pages: ['https://yoga.example.com'] }));
  fs.writeFileSync(path.join(own, 'client.json'), JSON.stringify({ name: 'Old name' }));
  assert.equal(readFacts(own).name, 'North Loop Yoga Club');
  assert.ok(isOwned('https://yoga.example.com/join', readFacts(own)));
  assert.equal(readFacts(SAMPLE).name, JSON.parse(fs.readFileSync(path.join(SAMPLE, 'client.json'), 'utf8')).name);
  const staged = fs.mkdtempSync(path.join(os.tmpdir(), 'facts-staged-'));
  fs.mkdirSync(path.join(staged, 'marketing', 'ads'), { recursive: true });
  fs.writeFileSync(path.join(staged, 'marketing', 'ads', 'advertiser.json'), JSON.stringify({ type: 'own', name: 'Corner Bakery' }));
  assert.equal(readFacts(staged).name, 'Corner Bakery');
  const empty = fs.mkdtempSync(path.join(os.tmpdir(), 'facts-none-'));
  assert.throws(() => readFacts(empty), /No advertiser\.json \(or old client\.json\)[\s\S]*jah-meta-client-intake/);
  assert.equal(args(['test', '--folder', own]).client, own);
});
