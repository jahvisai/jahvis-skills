import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { run, withDb, tmp, copyClient, readJson, writeJson, q, startMeta, insightRow, noSecrets, META_TOKEN, DB_PASSWORD } from './helpers.mjs';

const TODAY = '2026-12-21'; // the day the test "runs": --days 14 means 2026-12-07 to 2026-12-20

function clientWithKeys(extraEnv = '') {
  const dir = copyClient(path.join(tmp(), 'c'));
  fs.writeFileSync(path.join(dir, '.env'), `META_ACCESS_TOKEN=${META_TOKEN}\nMETA_AD_ACCOUNT_ID=act_111\n${extraEnv}`);
  return dir;
}

// A fake Meta that serves one account and one list of insight rows (optionally in pages).
function fakeMeta({ rows = [], pages = 1, fail = null, failPage = 0, tz = 'America/New_York', currency = 'USD', transient = 0 } = {}) {
  let hits = 0;
  return startMeta((req, url) => {
    if (fail === 'account' && /\/act_111$/.test(url.pathname)) return [400, { error: { code: 100, message: `denied for ${META_TOKEN}` } }];
    if (/\/act_111$/.test(url.pathname)) return [200, { id: 'act_111', name: 'Bright Smile Dental', currency, timezone_name: tz }];
    if (/\/act_111\/insights$/.test(url.pathname)) {
      if (transient && hits++ < transient) return [400, { error: { code: 4, message: 'rate limit' } }];
      const after = Number(url.searchParams.get('after') || 0);
      if (fail === 'insights' && after === failPage) return [400, { error: { code: 100, message: `denied for ${META_TOKEN}` } }];
      const per = Math.ceil(rows.length / pages) || 1;
      const slice = rows.slice(after * per, (after + 1) * per);
      const more = (after + 1) * per < rows.length;
      return [200, { data: slice, paging: more ? { cursors: { after: String(after + 1) }, next: `http://example.invalid/never-followed?access_token=LEAKED` } : {} }];
    }
    return [404, { error: { code: 803, message: 'unknown' } }];
  });
}

const dayRows = () => [
  insightRow('a1', 'new-patient-99 | static | v1', '2026-12-08', 100, 4),
  insightRow('a1', 'new-patient-99 | static | v1', '2026-12-09', 100, 6),
  insightRow('a2', 'saturday-open | static | v1', '2026-12-08', 60, 0),
  insightRow('a3', 'No actions ad', '2026-12-10', 30, null),
];

async function setup(d, meta, dir) {
  const env = { DATABASE_URL: d.url, META_API_BASE: meta.base, ADS_DB_TODAY: TODAY, ADS_DB_RETRY_BASE_MS: '1' };
  await run(['init'], { env });
  await run(['sync', '--client', dir], { env });
  return env;
}

test('pull-days: GET only, key in a header never a URL, one row per ad per day, results by the goal event', async () => withDb(async (d) => {
  const meta = await fakeMeta({ rows: dayRows(), pages: 2 });
  try {
    const dir = clientWithKeys();
    const env = await setup(d, meta, dir);
    const r = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(r.code, 0, r.all);
    assert.match(r.stdout, /Pulled 4 ad-day row\(s\)[\s\S]*2026-12-07 to 2026-12-20[\s\S]*Currency USD, account time zone America\/New_York/);
    assert.ok(noSecrets(r));
    assert.ok(meta.requests.length >= 3);
    for (const req of meta.requests) {
      assert.equal(req.method, 'GET');
      assert.ok(!req.url.includes(META_TOKEN) && !req.url.includes('access_token'), 'the key is not in the web address');
      assert.equal(req.headers.authorization, `Bearer ${META_TOKEN}`);
    }
    assert.ok(!meta.requests.some((x) => x.url.includes('never-followed')), 'Meta\'s "next" link is never followed');
    const ins = meta.requests.find((x) => x.url.includes('/insights'));
    const u = new URL(ins.url, 'http://x');
    assert.equal(u.searchParams.get('time_increment'), '1');
    assert.equal(u.searchParams.get('level'), 'ad');
    assert.deepEqual(JSON.parse(u.searchParams.get('time_range')), { since: '2026-12-07', until: '2026-12-20' });
    const rows = await q(d.db, `select ad_id, day::text d, spend::float s, results::float r, result_event, currency, account_timezone, impressions::int i, reach::int rc, link_clicks::int lc from ad_days order by ad_id, day`);
    assert.deepEqual(rows[0], { ad_id: 'a1', d: '2026-12-08', s: 100, r: 4, result_event: 'lead', currency: 'USD', account_timezone: 'America/New_York', i: 1000, rc: 900, lc: 30 });
    assert.equal(rows.find((x) => x.ad_id === 'a2').r, 0, 'a real zero stays 0');
    assert.equal(rows.find((x) => x.ad_id === 'a3').r, null, 'a row with no result data is saved empty, not 0');
    assert.match(r.stdout, /1 row\(s\) had no result data/);
    const cl = (await q(d.db, `select currency, account_timezone from clients`))[0];
    assert.deepEqual(cl, { currency: 'USD', account_timezone: 'America/New_York' });
  } finally { await meta.stop(); }
}));

test('pull-days: pulling a day again replaces it, it does not add a second row', async () => withDb(async (d) => {
  let rows = dayRows();
  const meta = await startMeta((req, url) => {
    if (/\/act_111$/.test(url.pathname)) return [200, { id: 'act_111', currency: 'USD', timezone_name: 'America/New_York' }];
    return [200, { data: rows }];
  });
  try {
    const dir = clientWithKeys();
    const env = await setup(d, meta, dir);
    await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal((await q(d.db, 'select count(*)::int n from ad_days'))[0].n, 4);
    // Meta adjusts a recent day, and one ad no longer reports that day at all
    rows = [insightRow('a1', 'new-patient-99 | static | v1', '2026-12-08', 100, 5), insightRow('a1', 'new-patient-99 | static | v1', '2026-12-09', 100, 6)];
    const r = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(r.code, 0, r.all);
    assert.match(r.stdout, /Replaced 4 row\(s\)/);
    assert.deepEqual(await q(d.db, `select ad_id, day::text d, results::float r from ad_days order by day`), [
      { ad_id: 'a1', d: '2026-12-08', r: 5 }, { ad_id: 'a1', d: '2026-12-09', r: 6 }]);
    // days outside the window are left alone
    await d.db.query(`insert into ad_days (client_key, ad_id, day, spend) values ('bright-smile','old','2026-11-01',5)`);
    await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal((await q(d.db, `select count(*)::int n from ad_days where day = '2026-11-01'`))[0].n, 1);
  } finally { await meta.stop(); }
}));

test('pull-days: a failed pull writes nothing and keeps what was saved; the key is never printed', async () => withDb(async (d) => {
  for (const scenario of [{ fail: 'account' }, { fail: 'insights', failPage: 0 }, { fail: 'insights', failPage: 1 }]) {
    const meta = await fakeMeta({ rows: dayRows(), pages: 2, ...scenario });
    try {
      const dir = clientWithKeys('META_APP_SECRET=APPSECRET_not_real_456\n');
      const env = await setup(d, meta, dir);
      await d.db.query(`delete from ad_days`);
      await d.db.query(`insert into ad_days (client_key, ad_id, day, spend, results) values ('bright-smile','keep','2026-12-08',77,7)`);
      const r = await run(['pull-days', '--client', dir, '--days', '14'], { env });
      assert.equal(r.code, 1, JSON.stringify(scenario) + r.all);
      assert.match(r.stderr, /Nothing was written/);
      assert.ok(noSecrets(r, 'APPSECRET_not_real_456'), 'no key in the output: ' + r.all);
      assert.deepEqual(await q(d.db, `select ad_id, spend::float s from ad_days`), [{ ad_id: 'keep', s: 77 }], 'the saved rows are exactly as before');
    } finally { await meta.stop(); }
  }
}));

test('pull-days: 0 rows is a failure, a bad row is a failure, setup problems exit 2', async () => withDb(async (d) => {
  const meta = await fakeMeta({ rows: [] });
  try {
    const dir = clientWithKeys();
    const env = await setup(d, meta, dir);
    const none = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(none.code, 1);
    assert.match(none.stderr, /0 rows[\s\S]*not a pass/);
    const noKey = copyClient(path.join(tmp(), 'nokey'));
    const r2 = await run(['pull-days', '--client', noKey], { env });
    assert.equal(r2.code, 2);
    assert.match(r2.stderr, /META_ACCESS_TOKEN and META_AD_ACCOUNT_ID must both be set/);
    assert.equal((await run(['pull-days', '--client', dir, '--days', '0'], { env })).code, 2);
    assert.equal((await run(['pull-days', '--client', dir, '--days', '91'], { env })).code, 2);
    const noGoal = clientWithKeys();
    fs.rmSync(path.join(noGoal, 'kpis.json'));
    const cj = readJson(path.join(noGoal, 'client.json')); delete cj.goal; writeJson(path.join(noGoal, 'client.json'), cj);
    const r3 = await run(['pull-days', '--client', noGoal], { env });
    assert.equal(r3.code, 2);
    assert.match(r3.stderr, /No goal event/);
    // a base address that is not this computer is refused, so the key cannot be sent anywhere else
    const away = await run(['pull-days', '--client', dir], { env: { ...env, META_API_BASE: 'https://example.com' } });
    assert.equal(away.code, 2);
    assert.match(away.stderr, /only point at this computer/);
  } finally { await meta.stop(); }
  const bad = await fakeMeta({ rows: [{ ...insightRow('a1', 'x', '2026-12-08', 1, 1), ad_id: undefined }] });
  try {
    const dir = clientWithKeys();
    const env = await setup(d, bad, dir);
    const r = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(r.code, 1);
    assert.match(r.stderr, /no ad id or no date[\s\S]*Nothing was written/);
  } finally { await bad.stop(); }
}));

test('pull-days: a client that was never synced is refused, and a short rate-limit hiccup is retried', async () => withDb(async (d) => {
  const meta = await fakeMeta({ rows: dayRows(), transient: 2 });
  try {
    const dir = clientWithKeys();
    const env = { DATABASE_URL: d.url, META_API_BASE: meta.base, ADS_DB_TODAY: TODAY, ADS_DB_RETRY_BASE_MS: '1' };
    await run(['init'], { env });
    const early = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(early.code, 1);
    assert.match(early.stderr, /not in the database yet/);
    await run(['sync', '--client', dir], { env });
    const ok = await run(['pull-days', '--client', dir, '--days', '14'], { env });
    assert.equal(ok.code, 0, ok.all);
    assert.ok(meta.requests.filter((x) => x.url.includes('/insights')).length >= 3, 'the insights read was retried');
  } finally { await meta.stop(); }
}));

test('the database password and the Meta key never appear when the database is down during a pull', async () => {
  const meta = await fakeMeta({ rows: dayRows() });
  try {
    const dir = clientWithKeys();
    const r = await run(['pull-days', '--client', dir, '--days', '14'], {
      env: { DATABASE_URL: `postgres://postgres:${DB_PASSWORD}@127.0.0.1:1/postgres`, META_API_BASE: meta.base, ADS_DB_TODAY: TODAY },
    });
    assert.equal(r.code, 1);
    assert.ok(noSecrets(r));
  } finally { await meta.stop(); }
});
