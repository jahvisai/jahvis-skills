import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { run, withDb, tmp, copyClient, writeJson, readJson, q, noSecrets, TABLES_12, DB_PASSWORD, SCRIPT, EXAMPLE } from './helpers.mjs';

const count = async (d, t, where = '') => (await q(d.db, `select count(*)::int n from ${t} ${where}`))[0].n;

test('--help works with no database and no install; an unknown command exits 2', async () => {
  const h = await run(['--help']);
  assert.equal(h.code, 0);
  assert.match(h.stdout, /init[\s\S]*sync[\s\S]*pull-days[\s\S]*leads[\s\S]*query[\s\S]*export[\s\S]*delete-client/);
  const bad = await run(['frobnicate']);
  assert.equal(bad.code, 2);
});

test('init twice: the second run changes nothing', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  const a = await run(['init'], { env });
  assert.equal(a.code, 0, a.all);
  assert.match(a.stdout, /Created 12 table/);
  const b = await run(['init'], { env });
  assert.equal(b.code, 0, b.all);
  assert.match(b.stdout, /already there/);
  const tables = (await q(d.db, `select table_name from information_schema.tables where table_schema='public' order by 1`)).map((r) => r.table_name);
  assert.deepEqual(tables, TABLES_12);
  // every table except clients has a foreign key from client_key to clients
  const fks = await q(d.db, `select conrelid::regclass::text t from pg_constraint where contype='f' and confrelid='clients'::regclass order by 1`);
  assert.deepEqual(fks.map((r) => r.t), TABLES_12.filter((t) => t !== 'clients'));
  assert.ok(noSecrets(a) && noSecrets(b));
}));

test('DATABASE_URL is read from .env.local when it is not in the environment', async () => withDb(async (d) => {
  const dir = tmp();
  fs.writeFileSync(path.join(dir, '.env.local'), `# pulled by vercel env pull\nDATABASE_URL="${d.url}"\n`);
  const r = await run(['init'], { cwd: dir });
  assert.equal(r.code, 0, r.all);
  assert.equal((await q(d.db, `select count(*)::int n from information_schema.tables where table_schema='public'`))[0].n, 12);
  assert.ok(noSecrets(r));
  // the lesson's folder: ~/ads-database, found from any other folder
  const home = tmp();
  fs.mkdirSync(path.join(home, 'ads-database'));
  fs.writeFileSync(path.join(home, 'ads-database', '.env.local'), `DATABASE_URL=${d.url}\n`);
  const viaHome = await run(['query', '--sql', 'select count(*) as n from information_schema.tables where table_schema = \'public\''], { cwd: tmp(), env: { HOME: home } });
  assert.equal(viaHome.code, 0, viaHome.all);
  assert.match(viaHome.stdout, /12/);
  const none = await run(['init'], { cwd: tmp(), env: { HOME: tmp() } });
  assert.equal(none.code, 2);
  assert.match(none.stderr, /DATABASE_URL was not found/);
}));

test('sync twice: the first run adds rows, the second adds 0', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  const first = await run(['sync', '--client', EXAMPLE], { env });
  assert.equal(first.code, 0, first.all);
  const want = { clients: 1, kpi_targets: 1, audits: 1, competitor_ads: 2, ad_ideas: 6, launch_ads: 2, tracking_checks: 1, reports: 2, change_log: 2 };
  for (const [t, n] of Object.entries(want)) assert.equal(await count(d, t), n, t);
  assert.ok((await count(d, 'decisions')) >= 5);
  const snapshot = {};
  for (const t of TABLES_12) snapshot[t] = await count(d, t);
  const second = await run(['sync', '--client', EXAMPLE], { env });
  assert.equal(second.code, 0, second.all);
  assert.match(second.stdout, /Added 0 new row/);
  for (const t of TABLES_12) assert.equal(await count(d, t), snapshot[t], t);
  // the client folder's own files hold no PII we keep: the approver name is not stored
  const profile = (await q(d.db, `select profile from clients`))[0].profile;
  assert.equal(profile.budget.approver, undefined);
  assert.equal(profile.open_items, undefined);
  // goal text and the audit's currency came through
  const c = (await q(d.db, `select * from clients`))[0];
  assert.equal(c.client_key, 'bright-smile');
  assert.equal(c.currency, 'USD');
}));

test('a changed KPI keeps the old row as history; the same KPI adds nothing', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  const dir = copyClient(path.join(tmp(), 'c'));
  await run(['init'], { env });
  await run(['sync', '--client', dir], { env });
  const k = readJson(path.join(dir, 'kpis.json'));
  assert.equal(k.built, '2026-12-19');
  writeJson(path.join(dir, 'kpis.json'), { ...k, built: '2026-12-28', target_cost_per_result: 30 });
  const r = await run(['sync', '--client', dir], { env });
  assert.match(r.stdout, /targets changed: the old row is kept as history/);
  let rows = await q(d.db, `select valid_from::text vf, target_cost_per_result::float t from kpi_targets order by valid_from, id`);
  assert.deepEqual(rows, [{ vf: '2026-12-19', t: 25 }, { vf: '2026-12-28', t: 30 }]);
  await run(['sync', '--client', dir], { env });
  assert.equal(await count(d, 'kpi_targets'), 2, 'same targets again adds nothing');
  writeJson(path.join(dir, 'kpis.json'), { ...k, built: '2027-01-05' }); // back to 25: a third row, not an overwrite
  await run(['sync', '--client', dir], { env });
  rows = await q(d.db, `select valid_from::text vf, target_cost_per_result::float t from kpi_targets order by valid_from, id`);
  assert.deepEqual(rows.map((x) => x.t), [25, 30, 25]);
}));

test('a missing file is listed as "no data": never an error, never a zero', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  const dir = copyClient(path.join(tmp(), 'c'));
  for (const f of ['kpis.json', 'brief.json', 'change-log.md', 'tracking', 'reports', 'decisions']) fs.rmSync(path.join(dir, f), { recursive: true });
  await run(['init'], { env });
  const r = await run(['sync', '--client', dir], { env });
  assert.equal(r.code, 0, r.all);
  assert.match(r.stdout, /No data \(file not found[^)]*\): [^\n]*kpis\.json[^\n]*reports\/\*\/numbers\.json[^\n]*decisions\/\*\.md[^\n]*change-log\.md/);
  assert.equal(await count(d, 'kpi_targets'), 0);
  assert.equal(await count(d, 'reports'), 0);
  assert.equal(await count(d, 'ad_ideas'), 0);
  // only client.json
  const only = path.join(tmp(), 'only');
  fs.mkdirSync(only);
  writeJson(path.join(only, 'client.json'), { client_key: 'only-one', name: 'Only One' });
  const r2 = await run(['sync', '--client', only], { env });
  assert.equal(r2.code, 0, r2.all);
  assert.equal(await count(d, 'clients', `where client_key='only-one'`), 1);
}));

test('sync refuses a broken file and writes nothing; a file for another client is skipped', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  const dir = copyClient(path.join(tmp(), 'c'));
  fs.writeFileSync(path.join(dir, 'kpis.json'), '{ not json');
  const bad = await run(['sync', '--client', dir], { env });
  assert.equal(bad.code, 1);
  assert.match(bad.stderr, /Nothing was written[\s\S]*kpis\.json is not valid JSON/);
  assert.equal(await count(d, 'clients'), 0);
  fs.writeFileSync(path.join(dir, 'kpis.json'), JSON.stringify(readJson(path.join(EXAMPLE, 'kpis.json'))));
  const b = readJson(path.join(dir, 'brief.json'));
  writeJson(path.join(dir, 'brief.json'), { ...b, client_key: 'someone-else' });
  const ok = await run(['sync', '--client', dir], { env });
  assert.equal(ok.code, 0, ok.all);
  assert.match(ok.stdout, /brief\.json: skipped, it is for "someone-else"/);
  assert.equal(await count(d, 'ad_ideas'), 0);
  const empty = path.join(tmp(), 'empty'); fs.mkdirSync(empty);
  const nokey = await run(['sync', '--client', empty], { env });
  assert.equal(nokey.code, 1);
  assert.match(nokey.stderr, /No advertiser\.json \(or old client\.json\)/);
  assert.match(nokey.stderr, /jah-meta-client-intake/);
}));

test('leads refuses columns and cells that look like a person, and saves only tags and money', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  await run(['sync', '--client', EXAMPLE], { env });
  const dir = tmp();
  const csv = (name, text) => { const f = path.join(dir, name); fs.writeFileSync(f, text); return f; };
  const refuse = async (text, expect) => {
    const r = await run(['leads', '--client', EXAMPLE, '--csv', csv(`x${Math.random()}.csv`, text)], { env });
    assert.equal(r.code, 1, r.all);
    assert.match(r.stderr, expect);
    assert.equal(await count(d, 'leads'), 0, 'nothing is written on a refusal');
    assert.ok(!/jane|555|@/i.test(r.all), 'the refusal never repeats the person\'s details');
  };
  await refuse('id,date,name,utm_content\n1,2026-12-08,Jane Doe,ad one\n', /Refused[\s\S]*"name"/);
  await refuse('id,date,email,utm_content\n1,2026-12-08,jane@example.com,ad one\n', /Refused[\s\S]*"email"/);
  await refuse('id,date,Phone Number\n1,2026-12-08,555\n', /Refused[\s\S]*"phone number"/);
  await refuse('id,date,first_name\n1,2026-12-08,Jane\n', /Refused[\s\S]*"first_name"/);
  await refuse('id,date,status\n1,2026-12-08,jane@example.com\n', /Refused[\s\S]*1 cell\(s\)[\s\S]*email address/);
  await refuse('id,date,status\n1,2026-12-08,(555) 123-4567\n', /Refused[\s\S]*phone number/);
  // a good file
  const good = csv('good.csv', 'Record ID,Date,utm_campaign,utm_term,utm_content,fbclid,status,Sale Amount,Notes\n'
    + 'r-1,2026-12-08,camp,set,new-patient-99 | static | v1,FBCL1,new,,x\n'
    + 'r-2,2026-12-09,camp,set,new-patient-99 | static | v1,FBCL2,won,"$1,200.50",y\n'
    + 'r-3,12/10/2026,camp,set,ad,FBCL3,new,,z\n'
    + 'r-1,2026-12-08,camp,set,dup,FBCL9,new,,w\n');
  const r = await run(['leads', '--client', EXAMPLE, '--csv', good], { env });
  assert.equal(r.code, 0, r.all);
  assert.match(r.stdout, /Saved 2 lead record\(s\)[\s\S]*Skipped 2 row\(s\)[\s\S]*Ignored column\(s\) the database has no place for: notes/);
  const rows = await q(d.db, `select record_id, lead_date::text d, ad_name, click_id, status, sale_amount::float s from leads order by 1`);
  assert.deepEqual(rows, [
    { record_id: 'r-1', d: '2026-12-08', ad_name: 'new-patient-99 | static | v1', click_id: 'FBCL1', status: 'new', s: null },
    { record_id: 'r-2', d: '2026-12-09', ad_name: 'new-patient-99 | static | v1', click_id: 'FBCL2', status: 'won', s: 1200.5 }]);
  // run again with a changed status: refreshed, no new rows
  const again = csv('again.csv', 'id,date,status,sale_amount\nr-1,2026-12-08,won,300\n');
  const r2 = await run(['leads', '--client', EXAMPLE, '--csv', again], { env });
  assert.equal(r2.code, 0, r2.all);
  assert.match(r2.stdout, /0 new, 1 updated/);
  assert.equal(await count(d, 'leads'), 2);
  assert.deepEqual(await q(d.db, `select status, sale_amount::float s from leads where record_id='r-1'`), [{ status: 'won', s: 300 }]);
  // no columns of ours at all, and a client that is not synced
  const none = await run(['leads', '--client', EXAMPLE, '--csv', csv('n.csv', 'id,date\n,2026-12-08\n')], { env });
  assert.equal(none.code, 1);
  assert.match(none.stderr, /0 usable rows/);
  const nosync = copyClient(path.join(tmp(), 'z')); writeJson(path.join(nosync, 'client.json'), { client_key: 'not-synced' });
  const ns = await run(['leads', '--client', nosync, '--csv', good], { env });
  assert.equal(ns.code, 1);
  assert.match(ns.stderr, /not in the database yet/);
}));

test('query is read only: a write, a second statement and a data-changing WITH are all refused', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  await run(['sync', '--client', EXAMPLE], { env });
  const ok = await run(['query', '--sql', 'select client_key, name from clients;'], { env });
  assert.equal(ok.code, 0, ok.all);
  assert.match(ok.stdout, /bright-smile\s+Bright Smile Dental/);
  const before = await count(d, 'clients');
  const attempts = [
    `insert into clients (client_key) values ('hacked')`,
    `delete from clients`,
    `drop table leads`,
    `update clients set name = 'x'`,
    `select 1; drop table clients`,
    `select 1; delete from clients`,
    `with gone as (delete from clients returning *) select * from gone`,
    `select 1) as x; commit; delete from clients; select * from (select 1`,
    `select 1) as x; delete from clients; select * from (select 1`,
    `select 1 /* unclosed ; delete from clients`,
    `truncate clients`,
    `select nextval('kpi_targets_id_seq')`,
  ];
  for (const sql of attempts) {
    const r = await run(['query', '--sql', sql], { env });
    assert.equal(r.code, 1, `${sql}\n${r.all}`);
  }
  await run(['query', '--sql', "select set_config('transaction_read_only', 'off', true)"], { env }); // may not switch read-only off
  assert.equal(await count(d, 'clients'), before);
  assert.equal(await count(d, 'kpi_targets'), 1);
  assert.deepEqual((await q(d.db, `select to_regclass('leads')::text t`))[0], { t: 'leads' });
  const seq = (await q(d.db, `select last_value::int v, is_called from kpi_targets_id_seq`))[0];
  assert.equal(seq.v, 1, 'a sequence was not advanced by a refused query');
  // row limit
  const lim = await run(['query', '--sql', 'select * from generate_series(1, 50) g', '--limit', '3', '--format', 'csv'], { env });
  assert.equal(lim.code, 0, lim.all);
  assert.deepEqual(lim.stdout.trim().split('\n'), ['g', '1', '2', '3']);
  assert.match(lim.stderr, /first 3 rows/);
  const js = await run(['query', '--sql', 'select 1 as one', '--format', 'json'], { env });
  assert.deepEqual(JSON.parse(js.stdout), [{ one: 1 }]);
  const list = await run(['query', '--list-questions'], { env });
  assert.match(list.stdout, /cost_per_result_by_week[\s\S]*spend_with_no_results[\s\S]*best_idea_by_cost_per_lead[\s\S]*meta_leads_vs_own_records/);
}));

test('delete-client removes only that client, and only with the key typed twice', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  const second = copyClient(path.join(tmp(), 'second'));
  for (const f of ['client.json', 'kpis.json', 'brief.json', 'launch-sheet.json', 'launch/ad-package.json', 'tracking/proof.json', 'reference/numbers.json']) {
    const file = path.join(second, f);
    fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replaceAll('bright-smile', 'harbor-yoga').replaceAll('Bright Smile Dental', 'Harbor Yoga'));
  }
  for (const f of fs.readdirSync(path.join(second, 'reports'))) {
    const file = path.join(second, 'reports', f, 'numbers.json');
    fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replaceAll('Bright Smile Dental', 'Harbor Yoga'));
  }
  await run(['sync', '--client', EXAMPLE], { env });
  await run(['sync', '--client', second], { env });
  await d.db.query(`insert into ad_days (client_key, ad_id, day, ad_name, spend) values ('bright-smile','a1','2026-12-08','x',1),('harbor-yoga','b1','2026-12-08','y',2)`);
  await d.db.query(`insert into leads (client_key, record_id, lead_date) values ('bright-smile','r1','2026-12-08'),('harbor-yoga','r1','2026-12-08')`);
  const perClient = async (k) => {
    const o = {};
    for (const t of TABLES_12) o[t] = (await q(d.db, `select count(*)::int n from ${t} where client_key=$1`, [k]))[0].n;
    return o;
  };
  const harborBefore = await perClient('harbor-yoga');
  assert.ok(harborBefore.ad_days === 1 && harborBefore.leads === 1 && harborBefore.kpi_targets === 1);
  const noConfirm = await run(['delete-client', 'bright-smile'], { env });
  assert.equal(noConfirm.code, 2);
  const wrong = await run(['delete-client', 'bright-smile', '--confirm', 'harbor-yoga'], { env });
  assert.equal(wrong.code, 2);
  assert.ok((await perClient('bright-smile')).ad_days === 1, 'nothing deleted without the matching key');
  const gone = await run(['delete-client', 'bright-smile', '--confirm', 'bright-smile'], { env });
  assert.equal(gone.code, 0, gone.all);
  const left = await perClient('bright-smile');
  assert.deepEqual(Object.values(left).filter((n) => n !== 0), [], 'every table is empty for the deleted client');
  assert.deepEqual(await perClient('harbor-yoga'), harborBefore, 'the other client is untouched');
  const unknown = await run(['delete-client', 'bright-smile', '--confirm', 'bright-smile'], { env });
  assert.equal(unknown.code, 1);
  assert.match(unknown.stderr, /No client "bright-smile"/);
}));

test('export writes one CSV per table for one client only, and neutralizes spreadsheet formulas', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  await run(['sync', '--client', EXAMPLE], { env });
  await d.db.query(`insert into clients (client_key, name) values ('other','Other Co')`);
  await d.db.query(`insert into change_log values ('other','2026-12-01','secret other-client line'), ('bright-smile','2026-12-02','=HYPERLINK("http://x","click")')`);
  const out = path.join(tmp(), 'out');
  const r = await run(['export', '--client', 'bright-smile', '--out', out], { env });
  assert.equal(r.code, 0, r.all);
  assert.deepEqual(fs.readdirSync(out).sort(), TABLES_12.map((t) => `${t}.csv`));
  const all = fs.readdirSync(out).map((f) => fs.readFileSync(path.join(out, f), 'utf8')).join('\n');
  assert.ok(!all.includes('Other Co') && !all.includes('secret other-client'));
  const cl = fs.readFileSync(path.join(out, 'change_log.csv'), 'utf8');
  assert.match(cl, /"'=HYPERLINK\(""http:\/\/x"",""click""\)"/);
  const none = await run(['export', '--client', 'nobody'], { env });
  assert.equal(none.code, 1);
}));

test('the database password is never printed, even when the connection fails', async () => {
  const dead = `postgres://postgres:${DB_PASSWORD}@127.0.0.1:1/postgres`;
  for (const args of [['init'], ['query', '--sql', 'select 1'], ['sync', '--client', EXAMPLE], ['export', '--client', 'x']]) {
    const r = await run(args, { env: { DATABASE_URL: dead } });
    assert.equal(r.code, 1, r.all);
    assert.match(r.stderr, /Could not connect/);
    assert.ok(noSecrets(r), `${args[0]} printed a secret`);
    assert.ok(!r.all.includes('127.0.0.1:1'), 'the database address is not printed either');
  }
  const src = fs.readFileSync(SCRIPT, 'utf8');
  assert.ok(!/console\.(log|error)\(.*(DATABASE_URL|connectionString|token)/i.test(src));
});
