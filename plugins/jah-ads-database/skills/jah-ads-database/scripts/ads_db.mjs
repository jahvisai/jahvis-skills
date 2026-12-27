#!/usr/bin/env node
// jah-ads-database: one Postgres database that keeps the ads history of one business or many (your own, or clients).
//
//   node ads_db.mjs init
//   node ads_db.mjs sync --folder ../ads/bright-smile
//   node ads_db.mjs validate --folder ../ads/bright-smile
//   node ads_db.mjs bundle --folder ../ads/bright-smile --out out/
//   node ads_db.mjs pull-days --folder ../ads/bright-smile --days 28
//   node ads_db.mjs leads --folder ../ads/bright-smile --csv leads.csv
//   node ads_db.mjs query --question cost_per_result_by_week
//   node ads_db.mjs query --sql "select client_key, count(*) from ad_days group by 1"
//   node ads_db.mjs export --key bright-smile
//   node ads_db.mjs delete-client bright-smile --confirm bright-smile
//
// The ads folder (advertiser.json, or an old client.json) stays the working copy the other skills use. This database only keeps the history.
// It works with any Postgres (Neon, Supabase, a local one): it reads DATABASE_URL from the environment,
// then .env.local, then .env (this folder, the ads folder, --env-dir, or ~/ads-database). Nothing here prints a key, a password or the database address.
// Exit codes: 0 done, 1 refused or failed (nothing was written), 2 bad usage or missing setup.
import { parseArgs } from 'node:util';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import os from 'node:os';
import { fileURLToPath } from 'node:url';
import { locate, load as loadAdvertiser, fileOf } from './advertiser.mjs';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const DEFAULT_GRAPH_VERSION = 'v25.0'; // a setting: change it here, or set META_API_VERSION in the client's .env
const KEY_RE = /^[a-z0-9][a-z0-9._-]{0,63}$/;

// ---------------------------------------------------------------------------------------------------------
// MY CHANGES: add your own columns here, then run `init` again. Each line must be safe to run twice.
// Example: 'ALTER TABLE ad_ideas ADD COLUMN IF NOT EXISTS notes text',
// `sync` never overwrites a column it does not know, so what you type into your own columns stays.
// ---------------------------------------------------------------------------------------------------------
export const MY_CHANGES = [];

// ---------------------------------------------------------------------------------------------------------
// The tables. Every table has client_key and a foreign key to clients, so one client can be exported or
// deleted without touching another.
// ---------------------------------------------------------------------------------------------------------
const SCHEMA = [
  `CREATE TABLE IF NOT EXISTS clients (
     client_key text PRIMARY KEY CHECK (client_key ~ '^[a-z0-9][a-z0-9._-]{0,63}$'),
     name text, website text, goal_result text, monthly_target numeric, monthly_budget numeric,
     revenue_per_customer numeric, close_rate numeric, currency text, account_timezone text, profile jsonb,
     created_at timestamptz NOT NULL DEFAULT now(), updated_at timestamptz NOT NULL DEFAULT now())`,
  `CREATE TABLE IF NOT EXISTS kpi_targets (
     id bigserial PRIMARY KEY,
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     valid_from date NOT NULL, goal_event text, target_cost_per_result numeric, max_cost_per_result numeric,
     rules jsonb, benchmarks jsonb, content_hash text NOT NULL, recorded_at timestamptz NOT NULL DEFAULT now())`,
  `CREATE INDEX IF NOT EXISTS kpi_targets_client_from ON kpi_targets (client_key, valid_from)`,
  `CREATE TABLE IF NOT EXISTS ad_days (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     ad_id text NOT NULL, day date NOT NULL, ad_name text, adset_id text, adset_name text,
     campaign_id text, campaign_name text,
     spend numeric, impressions bigint, reach bigint, link_clicks bigint, results numeric, result_event text,
     currency text, account_timezone text, pulled_at timestamptz NOT NULL DEFAULT now(),
     PRIMARY KEY (client_key, ad_id, day))`,
  `CREATE INDEX IF NOT EXISTS ad_days_client_day ON ad_days (client_key, day)`,
  `CREATE TABLE IF NOT EXISTS ad_ideas (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     idea_id text NOT NULL, name text, status text, format text, hook text, main_point text, rule text,
     learns_from jsonb, proof_used jsonb, copy jsonb, client_note text, answered_at text,
     brief_built date, offer_score numeric, offer_weakest text,
     PRIMARY KEY (client_key, idea_id))`,
  `CREATE TABLE IF NOT EXISTS launch_ads (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     ad_name text NOT NULL, idea_id text, format text, cta text, url text, utm jsonb, approved boolean,
     campaign_name text, ad_set_name text, objective text, source text,
     PRIMARY KEY (client_key, ad_name))`,
  `CREATE TABLE IF NOT EXISTS competitor_ads (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     ad_archive_id text NOT NULL, competitor text, tier text, format text, start_date date,
     primary_text text, headline text, cta text, landing_url text, ad_library_url text,
     days_running integer, copies integer, source text, seen_on date,
     PRIMARY KEY (client_key, ad_archive_id))`,
  `CREATE TABLE IF NOT EXISTS audits (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     audit_date date NOT NULL, goal_event text, total_spend numeric, total_results numeric,
     fix_count integer, section_status jsonb, fix_list jsonb, numbers jsonb,
     PRIMARY KEY (client_key, audit_date))`,
  `CREATE TABLE IF NOT EXISTS reports (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     week_start date NOT NULL, week_end date, timezone text, goal_event text,
     spend numeric, results numeric, cost_per_result numeric, verdict text,
     client_count numeric, gap numeric, tracking_warning text, numbers jsonb,
     PRIMARY KEY (client_key, week_start))`,
  `CREATE TABLE IF NOT EXISTS decisions (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     decided_on date NOT NULL, call text NOT NULL, item text NOT NULL, ad_set text, detail text, source_file text,
     PRIMARY KEY (client_key, decided_on, call, item))`,
  `CREATE TABLE IF NOT EXISTS change_log (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     changed_on date NOT NULL, change_text text NOT NULL,
     PRIMARY KEY (client_key, changed_on, change_text))`,
  `CREATE TABLE IF NOT EXISTS tracking_checks (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     checked_at timestamptz NOT NULL, result text, paths_tested integer, failures jsonb, paths jsonb,
     PRIMARY KEY (client_key, checked_at))`,
  `CREATE TABLE IF NOT EXISTS leads (
     client_key text NOT NULL REFERENCES clients(client_key) ON DELETE CASCADE,
     record_id text NOT NULL, lead_date date NOT NULL, campaign text, ad_set text, ad_name text,
     click_id text, fbc text, fbp text, status text, sale_amount numeric,
     imported_at timestamptz NOT NULL DEFAULT now(),
     PRIMARY KEY (client_key, record_id))`,
  `CREATE INDEX IF NOT EXISTS leads_client_date ON leads (client_key, lead_date)`,
];

// Child tables first, so a delete never trips a foreign key. `clients` is last.
const TABLES = [
  'kpi_targets', 'ad_days', 'ad_ideas', 'launch_ads', 'competitor_ads', 'audits', 'reports',
  'decisions', 'change_log', 'tracking_checks', 'leads', 'clients',
];

// ---------------------------------------------------------------------------------------------------------
// Plain helpers
// ---------------------------------------------------------------------------------------------------------
class Fail extends Error {
  constructor(message, code = 1) { super(message); this.exitCode = code; }
}

const secrets = new Set();
function hide(value) { if (value && String(value).length >= 4) secrets.add(String(value)); }
function scrub(text) {
  let s = String(text);
  for (const v of secrets) s = s.split(v).join('[hidden]');
  return s;
}
const say = (text = '') => process.stdout.write(scrub(text) + '\n');
const warn = (text = '') => process.stderr.write(scrub(text) + '\n');

const num = (x) => {
  if (x === null || x === undefined || x === '') return null;
  const n = typeof x === 'number' ? x : Number(String(x).replace(/[$,\s]/g, ''));
  return Number.isFinite(n) ? n : null;
};
const txt = (x, max = 20000) => (x === null || x === undefined || x === '' ? null : String(x).slice(0, max));
const dateOnly = (x) => {
  const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(String(x ?? '').trim());
  if (!m) return null;
  const d = new Date(Date.UTC(+m[1], +m[2] - 1, +m[3]));
  return d.getUTCFullYear() === +m[1] && d.getUTCMonth() === +m[2] - 1 && d.getUTCDate() === +m[3] ? m[0] : null;
};
const addDays = (iso, n) => new Date(Date.parse(iso + 'T00:00:00Z') + n * 86400000).toISOString().slice(0, 10);
const stable = (v) => JSON.stringify(v, (k, val) => (val && typeof val === 'object' && !Array.isArray(val)
  ? Object.fromEntries(Object.keys(val).sort().map((key) => [key, val[key]])) : val));
const sha = (v) => crypto.createHash('sha256').update(stable(v)).digest('hex');
const isObj = (x) => x && typeof x === 'object' && !Array.isArray(x);

function parseEnvFile(file) {
  const out = {};
  if (!fs.existsSync(file)) return out;
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const line = raw.trim();
    if (!line || line.startsWith('#')) continue;
    const m = /^(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*)$/.exec(line);
    if (!m) continue;
    let v = m[2].trim();
    if ((v.startsWith('"') && v.endsWith('"')) || (v.startsWith("'") && v.endsWith("'"))) v = v.slice(1, -1);
    out[m[1]] = v;
  }
  return out;
}

// Where to look for DATABASE_URL after the environment: this folder, then the folders named by --client and --env-dir,
// then ~/ads-database (the folder the lesson makes). The first .env.local or .env that has it wins.
const ENV_DIRS = [];
function findDatabaseUrl(extraDirs) {
  const fromEnv = process.env.DATABASE_URL;
  let url = fromEnv && fromEnv.trim();
  if (!url) {
    const dirs = [process.cwd(), ...extraDirs.filter(Boolean), ...ENV_DIRS, path.join(os.homedir(), 'ads-database')];
    outer: for (const d of dirs) {
      for (const f of ['.env.local', '.env']) {
        const v = parseEnvFile(path.join(d, f)).DATABASE_URL;
        if (v) { url = v; break outer; }
      }
    }
  }
  if (!url) {
    throw new Fail('DATABASE_URL was not found in the environment, .env.local or .env. In the folder where you run this, '
      + 'run `vercel env pull` (Neon through Vercel puts it in .env.local), or add a DATABASE_URL line to .env. The value is never printed.', 2);
  }
  hide(url);
  try {
    const u = new URL(url);
    if (u.password) { hide(u.password); hide(decodeURIComponent(u.password)); }
    if (u.username) hide(u.username);
  } catch { /* pg reports a bad address itself */ }
  return url;
}

async function connect(extraDirs = []) {
  const url = findDatabaseUrl(extraDirs);
  let pg;
  try { pg = (await import('pg')).default; } catch {
    throw new Fail('The pg package is not installed. Run `npm install` once in the skill folder, then run this again.', 2);
  }
  pg.types.setTypeParser(1082, (v) => v); // keep dates as YYYY-MM-DD text, never shifted by a time zone
  const client = new pg.Client({ connectionString: url, connectionTimeoutMillis: 30000 });
  client.on('error', () => {});
  try { await client.connect(); } catch (e) {
    throw new Fail('Could not connect to the database: ' + (e.code || e.message || 'unknown error')
      + '. Check that DATABASE_URL is the current one (run `vercel env pull` again) and that the database is on.');
  }
  return client;
}

async function inTransaction(db, fn) {
  await db.query('BEGIN');
  try { const r = await fn(); await db.query('COMMIT'); return r; } catch (e) {
    try { await db.query('ROLLBACK'); } catch { /* connection already gone */ }
    throw e;
  }
}

async function count(db, table, key) {
  const r = await db.query(`SELECT count(*)::int AS n FROM ${table} WHERE client_key = $1`, [key]);
  return r.rows[0].n;
}

// Insert or update rows in chunks. `cols` is [name, type?]. Columns in `keep` keep the old value when the new one is null.
async function upsert(db, table, cols, keys, rows, keep = []) {
  const byKey = new Map();
  for (const r of rows) byKey.set(keys.map((k) => String(r[k])).join('\u0001'), r); // one row per key, the last wins
  rows = [...byKey.values()];
  if (!rows.length) return 0;
  const names = cols.map((c) => c[0]);
  const upd = names.filter((n) => !keys.includes(n)).map((n) => (keep.includes(n)
    ? `${n} = COALESCE(EXCLUDED.${n}, ${table}.${n})` : `${n} = EXCLUDED.${n}`));
  const action = upd.length ? `DO UPDATE SET ${upd.join(', ')}` : 'DO NOTHING';
  const per = Math.max(1, Math.floor(60000 / names.length));
  const size = Math.min(per, 200);
  for (let i = 0; i < rows.length; i += size) {
    const chunk = rows.slice(i, i + size);
    const vals = [];
    const tuples = chunk.map((row) => '(' + cols.map(([n, t]) => {
      let v = row[n];
      if (t === 'jsonb' && v !== null && v !== undefined) v = JSON.stringify(v);
      vals.push(v === undefined ? null : v);
      return `$${vals.length}${t ? '::' + t : ''}`;
    }).join(', ') + ')');
    await db.query(`INSERT INTO ${table} (${names.join(', ')}) VALUES ${tuples.join(', ')} ON CONFLICT (${keys.join(', ')}) ${action}`, vals);
  }
  return rows.length;
}

// ---------------------------------------------------------------------------------------------------------
// init
// ---------------------------------------------------------------------------------------------------------
async function cmdInit() {
  const db = await connect();
  try {
    const have = async () => new Set((await db.query(
      `SELECT table_name FROM information_schema.tables WHERE table_schema = current_schema()`)).rows.map((r) => r.table_name));
    const before = await have();
    await inTransaction(db, async () => {
      for (const s of [...SCHEMA, ...MY_CHANGES]) await db.query(s);
    });
    const after = await have();
    const made = TABLES.filter((t) => !before.has(t) && after.has(t));
    say(made.length ? `Created ${made.length} table(s): ${made.join(', ')}.` : 'All tables were already there. Nothing was changed.');
    if (MY_CHANGES.length) say(`Ran ${MY_CHANGES.length} line(s) from MY_CHANGES (safe to run again).`);
    say(`The database has these tables: ${TABLES.slice().reverse().join(', ')}.`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
// sync: client folder files -> tables
// ---------------------------------------------------------------------------------------------------------
function readJsonFile(dir, rel, problems, file = path.join(dir, rel)) {
  if (!fs.existsSync(file)) return { state: 'missing' };
  try { return { state: 'ok', data: JSON.parse(fs.readFileSync(file, 'utf8').replace(/^\uFEFF/, '')) }; } catch (e) {
    problems.push(`${rel} is not valid JSON (${e.message.slice(0, 80)})`);
    return { state: 'bad' };
  }
}

export function parseDecisions(text, decidedOn, file) {
  const rows = [];
  let call = null;
  for (const line of text.split(/\r?\n/)) {
    const h = /^#{2,3}\s+(Keep|Fix|Stop|Too early|Budget moves)\b/i.exec(line);
    if (h) { call = h[1].toLowerCase() === 'budget moves' ? 'budget' : h[1].toLowerCase(); continue; }
    if (/^#{1,3}\s/.test(line)) { call = null; continue; }
    if (!call) continue;
    const m = /^-\s+\*\*(.+?)\*\*\s*(?:\(ad set ([^)]+)\))?:?\s*(.*)$/.exec(line);
    if (!m) continue;
    const item = m[1].replace(/:$/, '').trim();
    rows.push({ decided_on: decidedOn, call, item, ad_set: call === 'budget' ? item : txt(m[2]), detail: txt(m[3], 2000), source_file: file });
  }
  if (!rows.length) {
    rows.push({ decided_on: decidedOn, call: 'note', item: '(whole file)', ad_set: null, detail: txt(text.replace(/\s+/g, ' ').trim(), 2000), source_file: file });
  }
  const seen = new Set();
  return rows.filter((r) => { const k = `${r.call}|${r.item}`; if (seen.has(k)) return false; seen.add(k); return true; });
}

export function parseChangeLog(text) {
  const rows = []; let skipped = 0;
  for (const line of text.split(/\r?\n/)) {
    const t = line.trim();
    if (!t || t.startsWith('#')) continue;
    const m = /^\W*(\d{4}-\d{2}-\d{2})\W+(.*)$/.exec(t);
    const d = m && dateOnly(m[1]);
    if (!d) { skipped += 1; continue; }
    rows.push({ changed_on: d, change_text: m[2].trim().slice(0, 500) });
  }
  const seen = new Set();
  return { rows: rows.filter((r) => { const k = r.changed_on + r.change_text; if (seen.has(k)) return false; seen.add(k); return true; }), skipped };
}

const NO_FACTS = 'No advertiser.json (or old client.json) in that folder, so there is no key to file the rows under. '
  + 'Make one with the jah-meta-client-intake skill (it sets up your own business too), or pass --key <key>.';

// The advertiser's ads folder and facts: advertiser.json first, then an old client.json. Works for your own business or a
// client, in a staged folder (1-research, 2-creative, 3-launches, 4-reports) or an old flat one.
// Returns { ws, dir, facts, factsKind, key, given, problems }. The key is `key` or `client_key`, or --key / --client-key.
export function readFacts(o, usage) {
  const folder = o.folder || o.client;
  if (!folder) throw new Fail(usage, 2);
  const start = path.resolve(folder);
  if (!fs.existsSync(start) || !fs.statSync(start).isDirectory()) throw new Fail(`${folder} is not a folder.`, 2);
  const ws = locate(start);
  const problems = [];
  let facts = null;
  if (ws.factsFile) {
    const r = readJsonFile(ws.ads, ws.factsKind, problems, ws.factsFile);
    if (r.state === 'ok' && !isObj(r.data)) problems.push(`${ws.factsKind} must be a JSON object`);
    if (r.state === 'ok' && isObj(r.data)) facts = loadAdvertiser(ws);
  }
  const given = o.key || o['client-key'];
  // An old client.json keeps its old rule: the key is client_key. advertiser.json may use key, client_key or its name.
  const fromFile = !facts ? '' : ws.factsKind === 'client.json' ? (facts.client_key && String(facts.client_key)) || '' : facts.key;
  return { ws, dir: ws.ads, facts, factsKind: ws.factsKind, key: fromFile || given, given, problems };
}

// Reads and checks the advertiser's folder. No database, no network. Returns everything sync, validate and bundle need.
function readClientFolder(o) {
  const { ws, dir, facts, factsKind, key, given, problems } = readFacts(o, 'Give the ads folder: sync --folder <folder> (or --client <folder>)');
  const noData = [], notes = [];
  const rel = (name) => path.relative(dir, fileOf(ws, name)).split(path.sep).join('/');
  const J = (name) => { const r = readJsonFile(dir, rel(name), problems, fileOf(ws, name)); if (r.state === 'missing') noData.push(name); return r; };

  const client = facts;
  if (!factsKind && !given) throw new Fail(NO_FACTS);
  if (!key || !KEY_RE.test(String(key))) {
    problems.push(`key "${key ?? ''}" (key or client_key in ${factsKind || 'advertiser.json'}) must be 1 to 64 characters: lowercase letters, numbers, dot, dash or underscore`);
  }

  const kpis = J('kpis.json'), audit = J('reference/numbers.json'), brief = J('brief.json'), sheet = J('launch-sheet.json');
  const pkg = J('launch/ad-package.json'), proof = J('tracking/proof.json');
  const ranked = readJsonFile(dir, rel('research/ranked.json'), problems, fileOf(ws, 'research/ranked.json'));
  const raw = readJsonFile(dir, rel('research/ads-raw.json'), problems, fileOf(ws, 'research/ads-raw.json'));
  if (ranked.state === 'missing' && raw.state === 'missing') noData.push('research/ads-raw.json or research/ranked.json');

  const reportFiles = [];
  const reportsDir = fileOf(ws, 'reports/');
  if (fs.existsSync(reportsDir)) {
    for (const d of fs.readdirSync(reportsDir).sort()) {
      const f = path.join(reportsDir, d, 'numbers.json');
      if (fs.existsSync(f)) reportFiles.push(path.relative(dir, f).split(path.sep).join('/'));
    }
  }
  const reports = reportFiles.map((r) => ({ rel: r, ...readJsonFile(dir, r, problems) }));
  if (!reportFiles.length) noData.push('reports/*/numbers.json');

  const decFiles = [];
  const decDir = fileOf(ws, 'decisions');
  if (fs.existsSync(decDir)) for (const f of fs.readdirSync(decDir).sort()) if (/^\d{4}-\d{2}-\d{2}\.md$/.test(f)) decFiles.push(f);
  if (!decFiles.length) noData.push('decisions/*.md');
  const clFile = fileOf(ws, 'change-log.md');
  const changeLog = fs.existsSync(clFile) ? parseChangeLog(fs.readFileSync(clFile, 'utf8')) : null;
  if (!changeLog) noData.push('change-log.md');

  if (problems.length) {
    throw new Fail('Nothing was written. Fix these first:\n' + problems.map((p) => '  - ' + p).join('\n'));
  }

  // ---- build rows (every row carries the one client key)
  const rowsOf = (res, wanted) => {
    if (res.state !== 'ok') return null;
    if (isObj(res.data) && res.data.client_key && res.data.client_key !== key) {
      notes.push(`${wanted}: skipped, it is for "${res.data.client_key}" and this folder is "${key}"`);
      return null;
    }
    return res.data;
  };

  const P = {};
  const c = client || {};
  const budget = isObj(c.budget) ? c.budget : {};
  const econ = isObj(c.economics) ? c.economics : {};
  const profile = client ? { ...c, budget: { ...budget, approver: undefined }, open_items: undefined, _source: undefined } : null;
  const auditData = rowsOf(audit, 'reference/numbers.json');
  P.clients = [{
    client_key: key, name: txt(c.name, 300), website: txt(c.website, 500), goal_result: txt(c.goal?.result, 300),
    monthly_target: num(c.goal?.monthly_target), monthly_budget: num(budget.monthly),
    revenue_per_customer: num(econ.revenue_per_customer), close_rate: num(econ.close_rate),
    currency: txt(auditData?.setup?.currency, 10), account_timezone: txt(auditData?.setup?.timezone, 80),
    profile: profile ? JSON.parse(JSON.stringify(profile)) : null,
  }];

  const k = rowsOf(kpis, 'kpis.json');
  if (k && !isObj(k)) notes.push('kpis.json: skipped, it is not an object');
  const kpiValues = isObj(k) ? {
    goal_event: txt(k.goal_event, 40), target_cost_per_result: num(k.target_cost_per_result), max_cost_per_result: num(k.max_cost_per_result),
    rules: isObj(k.rules) ? k.rules : null, benchmarks: Array.isArray(k.benchmarks) ? k.benchmarks : null,
  } : null;

  P.audits = [];
  if (auditData && isObj(auditData)) {
    const day = dateOnly(auditData.generated);
    if (!day) notes.push('reference/numbers.json: skipped, it has no "generated" date');
    else {
      P.audits.push({
        audit_date: day, goal_event: txt(auditData.goal?.text, 40), total_spend: num(auditData.spend?.total_spend),
        total_results: num(auditData.spend?.total_results), fix_count: Array.isArray(auditData.fix_list) ? auditData.fix_list.length : null,
        section_status: auditData.section_status ?? null, fix_list: auditData.fix_list ?? null, numbers: auditData,
      });
    }
  }

  P.competitor_ads = [];
  {
    const base = new Map();
    const rd = rowsOf(raw, 'research/ads-raw.json'), rk = rowsOf(ranked, 'research/ranked.json');
    const seenOn = dateOnly(rk?.ranked_on) || dateOnly(rd?.pulled_at);
    for (const src of [rd?.ads, rk?.ads]) {
      if (!Array.isArray(src)) continue;
      for (const a of src) {
        if (!isObj(a) || !a.ad_archive_id) continue;
        base.set(String(a.ad_archive_id), { ...(base.get(String(a.ad_archive_id)) || {}), ...a });
      }
    }
    for (const [id, a] of base) {
      P.competitor_ads.push({
        ad_archive_id: id, competitor: txt(a.competitor, 300), tier: txt(a.tier, 40), format: txt(a.format, 40),
        start_date: dateOnly(a.start_date), primary_text: txt(a.primary_text), headline: txt(a.headline, 1000), cta: txt(a.cta, 100),
        landing_url: txt(a.landing_url, 1000), ad_library_url: txt(a.ad_library_url, 1000),
        days_running: num(a.days_running) === null ? null : Math.round(num(a.days_running)), copies: num(a.copies) === null ? null : Math.round(num(a.copies)),
        source: txt(a.source, 40), seen_on: seenOn,
      });
    }
  }

  P.ad_ideas = [];
  const b = rowsOf(brief, 'brief.json');
  if (b && Array.isArray(b.ideas)) {
    for (const i of b.ideas) {
      if (!isObj(i) || !i.id) continue;
      P.ad_ideas.push({
        idea_id: String(i.id), name: txt(i.name, 300), status: txt(i.status, 40), format: txt(i.format, 40), hook: txt(i.hook),
        main_point: txt(i.main_point), rule: txt(i.rule), learns_from: i.learns_from ?? null, proof_used: i.proof_used ?? null,
        copy: i.copy ?? null, client_note: txt(i.client_note), answered_at: txt(i.answered_at, 60),
        brief_built: dateOnly(b.built), offer_score: num(b.offer_score?.total), offer_weakest: txt(b.offer_score?.weakest, 60),
      });
    }
  }

  P.launch_ads = [];
  {
    const merged = new Map();
    const sh = sheet.state === 'ok' ? (Array.isArray(sheet.data) ? sheet.data : sheet.data?.rows) : null;
    const pk = rowsOf(pkg, 'launch/ad-package.json');
    for (const r of Array.isArray(sh) ? sh : []) {
      if (!isObj(r) || !r.ad_name) continue;
      merged.set(String(r.ad_name), {
        ad_name: String(r.ad_name), idea_id: txt(r.idea, 100), format: txt(r.format, 40), cta: txt(r.cta, 60), url: txt(r.url, 1000),
        utm: r.utm ?? null, approved: typeof r.approved === 'boolean' ? r.approved : null, source: 'launch-sheet',
      });
    }
    if (isObj(pk) && Array.isArray(pk.ads)) {
      for (const r of pk.ads) {
        if (!isObj(r) || !r.name) continue;
        const old = merged.get(String(r.name)) || {};
        merged.set(String(r.name), {
          ...old, ad_name: String(r.name), idea_id: txt(r.idea, 100) ?? old.idea_id ?? null, format: old.format ?? null,
          cta: txt(r.cta, 60) ?? old.cta ?? null, url: txt(r.url, 1000) ?? old.url ?? null, utm: r.utm ?? old.utm ?? null,
          approved: old.approved ?? null, campaign_name: txt(pk.campaign?.name, 300), ad_set_name: txt(pk.ad_set?.name, 300),
          objective: txt(pk.campaign?.objective, 60), source: old.source ? 'launch-sheet+ad-package' : 'ad-package',
        });
      }
    }
    for (const r of merged.values()) P.launch_ads.push({ campaign_name: null, ad_set_name: null, objective: null, ...r });
  }

  P.tracking_checks = [];
  const pf = rowsOf(proof, 'tracking/proof.json');
  if (isObj(pf)) {
    const at = txt(pf.checked_at, 60);
    if (!at || Number.isNaN(Date.parse(at))) notes.push('tracking/proof.json: skipped, it has no valid "checked_at"');
    else {
      P.tracking_checks.push({
        checked_at: new Date(at).toISOString(), result: txt(pf.result, 20), paths_tested: num(pf.paths_tested),
        failures: pf.failures ?? null, paths: pf.paths ?? null,
      });
    }
  }

  P.reports = [];
  for (const r of reports) {
    if (r.state !== 'ok') continue;
    const n = rowsOf(r, r.rel);
    if (!isObj(n)) continue;
    const start = dateOnly(n.week?.start) || dateOnly(r.rel.split('/')[1]);
    if (!start) { notes.push(`${r.rel}: skipped, no week start`); continue; }
    P.reports.push({
      week_start: start, week_end: dateOnly(n.week?.end), timezone: txt(n.week?.timezone, 80), goal_event: txt(n.goal?.text, 40),
      spend: num(n.meta?.spend), results: num(n.meta?.results), cost_per_result: num(n.meta?.cost_per_result),
      verdict: txt(n.meta?.verdict, 200), client_count: num(n.client_records?.count), gap: num(n.gap),
      tracking_warning: txt(n.meta?.tracking_warning, 500), numbers: n,
    });
  }

  P.decisions = [];
  for (const f of decFiles) {
    P.decisions.push(...parseDecisions(fs.readFileSync(path.join(decDir, f), 'utf8'), f.slice(0, 10), `decisions/${f}`));
  }
  P.change_log = changeLog ? changeLog.rows : [];
  if (changeLog?.skipped) notes.push(`change-log.md: ${changeLog.skipped} line(s) did not start with a date and were not saved`);

  return { dir, key, factsKind, layout: ws.layout, P, k, kpiValues, noData, notes };
}

// The row counts, in the order the tables are shown everywhere.
function folderLines(F) {
  const { P, kpiValues } = F;
  return [
    ['clients', 1, null], ['kpi_targets', kpiValues ? 1 : 0, null], ['audits', P.audits.length],
    ['competitor_ads', P.competitor_ads.length], ['ad_ideas', P.ad_ideas.length], ['launch_ads', P.launch_ads.length],
    ['tracking_checks', P.tracking_checks.length], ['reports', P.reports.length], ['decisions', P.decisions.length],
    ['change_log', P.change_log.length],
  ];
}

// validate: read and check the folder, write nothing, touch no network and no database.
async function cmdValidate(o) {
  const F = readClientFolder(o);
  say(`Checked "${F.key}" (${F.factsKind || 'no facts file, --key given'}) in ${path.basename(F.dir)}. Nothing was written and nothing was sent.`);
  let rows = 0;
  for (const [t, n] of folderLines(F)) { say(`  ${t}: ${n} row(s) ready`); if (t !== 'clients') rows += n; }
  if (F.noData.length) say(`No data (file not found): ${F.noData.join(', ')}`);
  for (const n of F.notes) say(`Note: ${n}`);
  if (!rows) throw new Fail('0 rows found besides advertiser.json (or client.json). A check that read nothing is not a pass: add the files from the other skills first.');
  say('The folder is valid.');
}

// bundle: the same rows sync would save, written as files. `<key>-bundle.json` plus one `<key>-<table>.csv` per table.
async function cmdBundle(o) {
  const F = readClientFolder(o);
  const outDir = path.resolve(o.out || path.join(F.dir, 'export'));
  fs.mkdirSync(outDir, { recursive: true });
  const tables = { clients: F.P.clients, ...F.P };
  if (F.kpiValues) tables.kpi_targets = [{ valid_from: dateOnly(F.k.built), ...F.kpiValues }];
  const order = ['clients', 'kpi_targets', 'audits', 'competitor_ads', 'ad_ideas', 'launch_ads', 'tracking_checks', 'reports', 'decisions', 'change_log'];
  const ordered = Object.fromEntries(order.filter((t) => tables[t]).map((t) => [t, tables[t]]));
  const files = [];
  const bundleFile = path.join(outDir, `${F.key}-bundle.json`);
  fs.writeFileSync(bundleFile, JSON.stringify({ client_key: F.key, tables: ordered }, null, 2) + '\n');
  files.push(path.basename(bundleFile));
  for (const [t, rows] of Object.entries(ordered)) {
    if (!rows.length) continue;
    const cols = [...new Set(rows.flatMap((r) => Object.keys(r)))];
    const body = [cols.join(','), ...rows.map((r) => cols.map((c) => csvCell(r[c])).join(','))].join('\n') + '\n';
    fs.writeFileSync(path.join(outDir, `${F.key}-${t}.csv`), body);
    files.push(`${F.key}-${t}.csv`);
  }
  say(`Wrote ${files.length} file(s) for "${F.key}" to ${outDir}: ${files.join(', ')}`);
  say('These files can hold business data: keep them private.');
}

async function cmdSync(o) {
  const { dir, key, P, k, kpiValues, noData, notes } = readClientFolder(o);

  // ---- write, all or nothing
  const db = await connect([dir]);
  try {
    const result = await inTransaction(db, async () => {
      const before = {};
      for (const t of TABLES) before[t] = await count(db, t, key);
      await upsert(db, 'clients', [['client_key'], ['name'], ['website'], ['goal_result'], ['monthly_target'], ['monthly_budget'],
        ['revenue_per_customer'], ['close_rate'], ['currency'], ['account_timezone'], ['profile', 'jsonb']], ['client_key'], P.clients,
      ['name', 'website', 'goal_result', 'monthly_target', 'monthly_budget', 'revenue_per_customer', 'close_rate', 'currency', 'account_timezone', 'profile']);
      await db.query('UPDATE clients SET updated_at = now() WHERE client_key = $1', [key]);

      let kpiNote = null;
      if (kpiValues) {
        const last = await db.query('SELECT content_hash, valid_from::text AS valid_from FROM kpi_targets WHERE client_key = $1 ORDER BY valid_from DESC, id DESC LIMIT 1', [key]);
        const hash = sha(kpiValues);
        if (!last.rows.length || last.rows[0].content_hash !== hash) {
          const built = dateOnly(k.built);
          const today = new Date().toISOString().slice(0, 10);
          const lastFrom = last.rows[0] ? last.rows[0].valid_from : null;
          const validFrom = !lastFrom ? (built || today) : (built && built > lastFrom ? built : today);
          await db.query(
            `INSERT INTO kpi_targets (client_key, valid_from, goal_event, target_cost_per_result, max_cost_per_result, rules, benchmarks, content_hash)
             VALUES ($1,$2,$3,$4,$5,$6::jsonb,$7::jsonb,$8)`,
            [key, validFrom, kpiValues.goal_event, kpiValues.target_cost_per_result, kpiValues.max_cost_per_result,
              kpiValues.rules && JSON.stringify(kpiValues.rules), kpiValues.benchmarks && JSON.stringify(kpiValues.benchmarks), hash]);
          kpiNote = last.rows.length ? 'targets changed: the old row is kept as history' : 'first targets saved';
        } else kpiNote = 'same targets as the newest row';
      }

      const withKey = (rows) => rows.map((r) => ({ client_key: key, ...r }));
      const T = (name, cols, keys, rows, keep) => upsert(db, name, cols, keys, withKey(rows), keep);
      await T('audits', [['client_key'], ['audit_date'], ['goal_event'], ['total_spend'], ['total_results'], ['fix_count'],
        ['section_status', 'jsonb'], ['fix_list', 'jsonb'], ['numbers', 'jsonb']], ['client_key', 'audit_date'], P.audits);
      await T('competitor_ads', [['client_key'], ['ad_archive_id'], ['competitor'], ['tier'], ['format'], ['start_date'], ['primary_text'],
        ['headline'], ['cta'], ['landing_url'], ['ad_library_url'], ['days_running'], ['copies'], ['source'], ['seen_on']],
      ['client_key', 'ad_archive_id'], P.competitor_ads);
      await T('ad_ideas', [['client_key'], ['idea_id'], ['name'], ['status'], ['format'], ['hook'], ['main_point'], ['rule'],
        ['learns_from', 'jsonb'], ['proof_used', 'jsonb'], ['copy', 'jsonb'], ['client_note'], ['answered_at'], ['brief_built'],
        ['offer_score'], ['offer_weakest']], ['client_key', 'idea_id'], P.ad_ideas);
      await T('launch_ads', [['client_key'], ['ad_name'], ['idea_id'], ['format'], ['cta'], ['url'], ['utm', 'jsonb'], ['approved'],
        ['campaign_name'], ['ad_set_name'], ['objective'], ['source']], ['client_key', 'ad_name'], P.launch_ads);
      await T('tracking_checks', [['client_key'], ['checked_at'], ['result'], ['paths_tested'], ['failures', 'jsonb'], ['paths', 'jsonb']],
        ['client_key', 'checked_at'], P.tracking_checks);
      await T('reports', [['client_key'], ['week_start'], ['week_end'], ['timezone'], ['goal_event'], ['spend'], ['results'],
        ['cost_per_result'], ['verdict'], ['client_count'], ['gap'], ['tracking_warning'], ['numbers', 'jsonb']],
      ['client_key', 'week_start'], P.reports);
      await T('decisions', [['client_key'], ['decided_on'], ['call'], ['item'], ['ad_set'], ['detail'], ['source_file']],
        ['client_key', 'decided_on', 'call', 'item'], P.decisions);
      await T('change_log', [['client_key'], ['changed_on'], ['change_text']], ['client_key', 'changed_on', 'change_text'], P.change_log);

      const after = {};
      for (const t of TABLES) after[t] = await count(db, t, key);
      return { before, after, kpiNote };
    });

    say(`Synced "${key}" from ${path.basename(dir)}.`);
    const lines = folderLines({ P, kpiValues }).map((l) => (l[0] === 'kpi_targets' ? [l[0], l[1], result.kpiNote] : l));
    let added = 0;
    for (const [t, read, note] of lines) {
      const a = result.after[t] - result.before[t];
      added += a;
      say(`  ${t}: ${read} read, ${a} added${note ? ` (${note})` : ''}`);
    }
    say(`Added ${added} new row(s) in all. Running this again with the same files adds 0.`);
    if (noData.length) say(`No data (file not found, so those tables were left as they are): ${noData.join(', ')}`);
    for (const n of notes) say(`Note: ${n}`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
// pull-days: Meta insights, GET only, one row per ad per day
// ---------------------------------------------------------------------------------------------------------
const GOAL_ACTIONS = {
  lead: 'lead', leads: 'lead', purchase: 'purchase', purchases: 'purchase', sale: 'purchase', sales: 'purchase',
  registration: 'complete_registration', complete_registration: 'complete_registration',
  message: 'onsite_conversion.messaging_conversation_started_7d', messages: 'onsite_conversion.messaging_conversation_started_7d',
  conversation: 'onsite_conversion.messaging_conversation_started_7d',
  link_click: 'link_click', landing_page_view: 'landing_page_view', schedule: 'schedule', contact: 'contact', subscribe: 'subscribe',
  add_to_cart: 'add_to_cart', booking: 'schedule', appointment: 'schedule', call: 'schedule',
};
const RETRY_CODES = new Set([1, 2, 4, 17, 32, 613, 80000, 80004]);
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function goalAction(text) {
  if (!text) return null;
  const k = String(text).trim().toLowerCase().replace(/[\s-]+/g, '_');
  return GOAL_ACTIONS[k] || String(text).trim();
}

function accountToday(tz) {
  if (process.env.ADS_DB_TODAY && dateOnly(process.env.ADS_DB_TODAY)) return { date: process.env.ADS_DB_TODAY, known: true }; // for tests
  try {
    return { date: new Intl.DateTimeFormat('en-CA', { timeZone: tz, year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()), known: true };
  } catch { return { date: new Date().toISOString().slice(0, 10), known: false }; }
}

function makeMeta(env) {
  const token = env.META_ACCESS_TOKEN;
  const secret = env.META_APP_SECRET || '';
  hide(token); hide(secret);
  let base = 'https://graph.facebook.com';
  if (process.env.META_API_BASE) {
    if (!/^http:\/\/(127\.0\.0\.1|localhost)(:\d+)?\/?$/.test(process.env.META_API_BASE)) {
      throw new Fail('META_API_BASE may only point at this computer (it exists for tests). Remove it.', 2);
    }
    base = process.env.META_API_BASE.replace(/\/$/, '');
  }
  const version = env.META_API_VERSION || DEFAULT_GRAPH_VERSION;
  const retryBase = Number(process.env.ADS_DB_RETRY_BASE_MS || 1000);
  async function once(pathname, params) {
    const q = new URLSearchParams(params);
    if (secret) q.set('appsecret_proof', crypto.createHmac('sha256', secret).update(token).digest('hex'));
    const url = `${base}/${version}/${pathname.replace(/^\//, '')}?${q}`;
    let err = {};
    for (let attempt = 0; attempt < 4; attempt += 1) {
      try {
        const res = await fetch(url, { method: 'GET', headers: { Authorization: `Bearer ${token}`, Accept: 'application/json' } });
        const body = await res.json().catch(() => ({}));
        if (res.ok && !body.error) return body;
        const e = body.error || {};
        err = { code: e.code ?? null, message: scrub(String(e.message || `HTTP ${res.status}`)).slice(0, 300) };
        if (!RETRY_CODES.has(e.code) && res.status < 500) break;
      } catch (e) { err = { code: null, message: scrub(String(e.message || e)).slice(0, 300) }; }
      await sleep(retryBase * 2 ** attempt);
    }
    return { error: err };
  }
  return {
    // Lists follow Meta's "after" cursor, never its "next" link.
    async get(pathname, params) {
      const rows = [];
      let p = { ...params };
      for (let page = 0; page < 200; page += 1) {
        const d = await once(pathname, p);
        if (d.error) return { error: d.error };
        if (!Array.isArray(d.data)) return d;
        rows.push(...d.data);
        const after = d.paging?.cursors?.after;
        if (!d.paging?.next || !after) return { data: rows };
        p = { ...p, after };
      }
      return { error: { code: null, message: 'more than 200 pages: refusing to continue' } };
    },
  };
}

const INSIGHT_FIELDS = 'campaign_id,campaign_name,adset_id,adset_name,ad_id,ad_name,spend,impressions,reach,inline_link_clicks,actions,date_start,date_stop';

async function cmdPullDays(o) {
  const F = readFacts(o, 'Give the ads folder: pull-days --folder <folder> --days 28');
  const dir = F.dir;
  const days = Number(o.days ?? 28);
  if (!Number.isInteger(days) || days < 1 || days > 90) throw new Fail('--days must be a whole number from 1 to 90.', 2);
  const env = { ...parseEnvFile(path.join(F.ws.start, '.env')), ...parseEnvFile(path.join(dir, '.env')) };
  for (const k of ['META_ACCESS_TOKEN', 'META_AD_ACCOUNT_ID', 'META_APP_SECRET', 'META_API_VERSION']) if (!env[k] && process.env[k]) env[k] = process.env[k];
  hide(env.META_ACCESS_TOKEN); hide(env.META_APP_SECRET);
  if (!env.META_ACCESS_TOKEN || !env.META_AD_ACCOUNT_ID) {
    throw new Fail('META_ACCESS_TOKEN and META_AD_ACCOUNT_ID must both be set in the ads folder .env file (names only shown, never values).', 2);
  }
  const kp = readJsonFile(dir, 'kpis.json', [], fileOf(F.ws, 'kpis.json'));
  const key = F.key;
  if (!key || !KEY_RE.test(String(key))) throw new Fail(`No valid key: ${NO_FACTS}`, 2);
  const goalText = o['goal-event'] || kp.data?.goal_event || F.facts?.goal?.result;
  const action = goalAction(goalText);
  if (!action) throw new Fail('No goal event. Set goal_event in kpis.json (for example "lead"), or pass --goal-event lead. Results are counted by one event only.', 2);
  const act = env.META_AD_ACCOUNT_ID.startsWith('act_') ? env.META_AD_ACCOUNT_ID : `act_${env.META_AD_ACCOUNT_ID}`;
  const meta = makeMeta(env);

  // 1) every Meta read first. If any read fails, nothing is written.
  const acct = await meta.get(act, { fields: 'id,name,currency,timezone_name' });
  if (acct.error) throw new Fail(`Meta refused the account read (${acct.error.code ?? 'no code'}: ${acct.error.message}). Nothing was written.`);
  const tz = acct.timezone_name, currency = acct.currency || null;
  const today = accountToday(tz);
  if (!today.known) warn('The account time zone could not be read, so days are counted in UTC.');
  const since = addDays(today.date, -days), until = addDays(today.date, -1);
  const ins = await meta.get(`${act}/insights`, {
    level: 'ad', fields: INSIGHT_FIELDS, time_increment: '1', time_range: JSON.stringify({ since, until }), limit: '500',
  });
  if (ins.error) throw new Fail(`Meta refused the insights read (${ins.error.code ?? 'no code'}: ${ins.error.message}). Nothing was written.`);
  const metaRows = ins.data || [];
  if (!metaRows.length) {
    throw new Fail(`Meta returned 0 rows for ${since} to ${until}. That is not a pass: either no ads delivered in that window or the account is wrong. Nothing was written.`);
  }
  const rows = [];
  const bad = [];
  for (const r of metaRows) {
    const day = dateOnly(r.date_start);
    if (!r.ad_id || !day) { bad.push(r.ad_id || '(no ad id)'); continue; }
    const results = Array.isArray(r.actions)
      ? r.actions.filter((a) => a.action_type === action).reduce((s, a) => s + (num(a.value) || 0), 0) : null; // no actions list = no data, never 0
    rows.push({
      client_key: key, ad_id: String(r.ad_id), day, ad_name: txt(r.ad_name, 500), adset_id: txt(r.adset_id, 100), adset_name: txt(r.adset_name, 500),
      campaign_id: txt(r.campaign_id, 100), campaign_name: txt(r.campaign_name, 500), spend: num(r.spend), impressions: num(r.impressions),
      reach: num(r.reach), link_clicks: num(r.inline_link_clicks), results, result_event: action, currency, account_timezone: tz || null,
    });
  }
  if (bad.length) throw new Fail(`${bad.length} row(s) from Meta had no ad id or no date. Nothing was written.`);
  const seen = new Set();
  for (const r of rows) {
    const k = `${r.ad_id}|${r.day}`;
    if (seen.has(k)) throw new Fail(`Meta sent two rows for ad ${r.ad_id} on ${r.day}. Nothing was written.`);
    seen.add(k);
  }

  // 2) then one transaction: replace the whole window
  const db = await connect([dir]);
  try {
    const exists = await db.query('SELECT 1 FROM clients WHERE client_key = $1', [key]);
    if (!exists.rows.length) throw new Fail(`"${key}" is not in the database yet. Run sync --folder ${o.folder || o.client} first.`);
    const out = await inTransaction(db, async () => {
      const del = await db.query('DELETE FROM ad_days WHERE client_key = $1 AND day BETWEEN $2 AND $3', [key, since, until]);
      await upsert(db, 'ad_days', [['client_key'], ['ad_id'], ['day'], ['ad_name'], ['adset_id'], ['adset_name'], ['campaign_id'], ['campaign_name'],
        ['spend'], ['impressions'], ['reach'], ['link_clicks'], ['results'], ['result_event'], ['currency'], ['account_timezone']], ['client_key', 'ad_id', 'day'], rows);
      await db.query('UPDATE clients SET currency = COALESCE($2, currency), account_timezone = COALESCE($3, account_timezone), updated_at = now() WHERE client_key = $1', [key, currency, tz || null]);
      return { replaced: del.rowCount };
    });
    const uniqueDays = new Set(rows.map((r) => r.day)).size;
    say(`Pulled ${rows.length} ad-day row(s) for "${key}": ${since} to ${until}, ${uniqueDays} day(s) with delivery. Currency ${currency ?? 'unknown'}, account time zone ${tz ?? 'unknown'}.`);
    say(`Replaced ${out.replaced} row(s) already saved for those days (Meta keeps adjusting recent days). Result counted: ${action}.`);
    const noResultData = rows.filter((r) => r.results === null).length;
    if (noResultData) say(`${noResultData} row(s) had no result data from Meta. They are saved as empty, not as 0.`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
// leads: a CSV from the client's own records. No names, emails or phones.
// ---------------------------------------------------------------------------------------------------------
export function parseCsv(text) {
  const rows = []; let row = [], cell = '', q = false;
  const s = text.replace(/^\uFEFF/, '');
  for (let i = 0; i < s.length; i += 1) {
    const ch = s[i];
    if (q) {
      if (ch === '"') { if (s[i + 1] === '"') { cell += '"'; i += 1; } else q = false; } else cell += ch;
    } else if (ch === '"') q = true;
    else if (ch === ',') { row.push(cell); cell = ''; }
    else if (ch === '\n' || ch === '\r') {
      if (ch === '\r' && s[i + 1] === '\n') i += 1;
      row.push(cell); cell = '';
      if (row.some((c) => c.trim() !== '')) rows.push(row);
      row = [];
    } else cell += ch;
  }
  row.push(cell);
  if (row.some((c) => c.trim() !== '')) rows.push(row);
  return rows;
}

const LEAD_COLUMNS = {
  record_id: ['record id', 'record_id', 'id', 'lead id', 'lead_id', 'row id', 'row_id', 'crm id', 'crm_id'],
  lead_date: ['date', 'lead_date', 'lead date', 'created', 'created_at', 'created at', 'date created'],
  campaign: ['utm_campaign', 'campaign', 'campaign name', 'campaign_name'],
  ad_set: ['utm_term', 'ad set', 'adset', 'ad_set', 'ad set name', 'adset_name', 'term'],
  ad_name: ['utm_content', 'ad name', 'ad_name', 'ad', 'content'],
  click_id: ['fbclid', 'click id', 'click_id'],
  fbc: ['_fbc', 'fbc'], fbp: ['_fbp', 'fbp'],
  status: ['status', 'stage', 'lead status'],
  sale_amount: ['sale_amount', 'sale amount', 'amount', 'revenue', 'value', 'sale value'],
};
const PII_HEADER = /(name|e-?mail|phone|mobile|cell|tel\b|telephone|whatsapp|address|street|city|zip|postal|postcode|birth|dob|ssn|contact|surname|first|last|company|signature)/i;
const EMAIL_VALUE = /[^\s@]+@[^\s@]+\.[a-z]{2,}/i;
const ISO_DATE = /^\d{4}-\d{2}-\d{2}([ T][\d:.+-]+Z?)?$/;
function looksLikePhone(v) {
  const s = String(v).trim();
  if (ISO_DATE.test(s)) return false;
  return /^\+?[\d\s().-]{10,}$/.test(s) && /[\s().+-]/.test(s) && (s.match(/\d/g) || []).length >= 10;
}

export function readLeadsCsv(csvText) {
  const table = parseCsv(csvText);
  if (table.length < 2) throw new Fail('The CSV has no data rows. That is not a pass.');
  const header = table[0].map((h) => h.trim().toLowerCase());
  const map = {}; const refused = []; const ignored = [];
  header.forEach((h, idx) => {
    const field = Object.keys(LEAD_COLUMNS).find((f) => LEAD_COLUMNS[f].includes(h));
    if (field && map[field] === undefined) map[field] = idx;
    else if (field) ignored.push(h);
    else if (PII_HEADER.test(h)) refused.push(h);
    else if (h) ignored.push(h);
  });
  if (refused.length) {
    throw new Fail(`Refused: the CSV has column(s) that look like a person's details: ${refused.map((h) => `"${h}"`).join(', ')}. `
      + 'People\'s names, emails and phone numbers stay in the client\'s own CRM. Delete those column(s) from a copy of the file and run it again. Nothing was written.');
  }
  if (map.record_id === undefined || map.lead_date === undefined) {
    throw new Fail('The CSV needs a record id column (one of: record id, id, lead id) and a date column (date or created). Nothing was written.');
  }
  const out = []; const skipped = []; let amountNotNumber = 0;
  const pii = [];
  for (let r = 1; r < table.length; r += 1) {
    const cells = table[r];
    for (const idx of Object.values(map)) {
      const v = (cells[idx] ?? '').trim();
      if (v && (EMAIL_VALUE.test(v) || looksLikePhone(v))) pii.push(`row ${r + 1}, column "${header[idx]}"`);
    }
  }
  if (pii.length) {
    throw new Fail(`Refused: ${pii.length} cell(s) look like an email address or a phone number (${pii.slice(0, 5).join('; ')}). `
      + 'Remove them from a copy of the file and run it again. Nothing was written.');
  }
  const ids = new Set();
  for (let r = 1; r < table.length; r += 1) {
    const cells = table[r];
    const g = (f) => (map[f] === undefined ? null : (cells[map[f]] ?? '').trim() || null);
    const id = g('record_id'), day = dateOnly(g('lead_date'));
    if (!id || !day) { skipped.push(r + 1); continue; }
    if (ids.has(id)) { skipped.push(r + 1); continue; }
    ids.add(id);
    const amount = g('sale_amount');
    const amt = num(amount);
    if (amount && amt === null) amountNotNumber += 1;
    out.push({
      record_id: id.slice(0, 200), lead_date: day, campaign: txt(g('campaign'), 300), ad_set: txt(g('ad_set'), 300), ad_name: txt(g('ad_name'), 500),
      click_id: txt(g('click_id'), 300), fbc: txt(g('fbc'), 300), fbp: txt(g('fbp'), 300), status: txt(g('status')?.toLowerCase(), 60), sale_amount: amt,
    });
  }
  if (!out.length) throw new Fail('0 usable rows (each needs a record id and a date as YYYY-MM-DD). That is not a pass. Nothing was written.');
  return { rows: out, skipped, ignored, amountNotNumber: amountNotNumber };
}

async function cmdLeads(o) {
  if (!o.csv) throw new Fail('Use: leads --folder <folder> --csv <file>', 2);
  const F = readFacts(o, 'Use: leads --folder <folder> --csv <file>');
  const dir = F.dir;
  const key = F.key;
  if (!key || !KEY_RE.test(String(key))) throw new Fail(`No valid key: ${NO_FACTS}`, 2);
  if (!fs.existsSync(o.csv)) throw new Fail(`${o.csv} was not found.`, 2);
  const parsed = readLeadsCsv(fs.readFileSync(o.csv, 'utf8'));
  const db = await connect([dir]);
  try {
    const exists = await db.query('SELECT 1 FROM clients WHERE client_key = $1', [key]);
    if (!exists.rows.length) throw new Fail(`"${key}" is not in the database yet. Run sync --folder ${o.folder || o.client} first.`);
    const before = await count(db, 'leads', key);
    await inTransaction(db, () => upsert(db, 'leads', [['client_key'], ['record_id'], ['lead_date'], ['campaign'], ['ad_set'], ['ad_name'],
      ['click_id'], ['fbc'], ['fbp'], ['status'], ['sale_amount']], ['client_key', 'record_id'], parsed.rows.map((r) => ({ client_key: key, ...r }))));
    const after = await count(db, 'leads', key);
    say(`Saved ${parsed.rows.length} lead record(s) for "${key}": ${after - before} new, ${parsed.rows.length - (after - before)} updated (status and sale amount are refreshed).`);
    if (parsed.skipped.length) say(`Skipped ${parsed.skipped.length} row(s) with no record id, no valid date or a repeated id: rows ${parsed.skipped.slice(0, 10).join(', ')}.`);
    if (parsed.ignored.length) say(`Ignored column(s) the database has no place for: ${[...new Set(parsed.ignored)].join(', ')}.`);
    if (parsed.amountNotNumber) say(`${parsed.amountNotNumber} sale amount(s) were not numbers and were saved empty.`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
// query: read only
// ---------------------------------------------------------------------------------------------------------
export function loadQuestions(file = path.join(HERE, '..', 'templates', 'questions.sql')) {
  if (!fs.existsSync(file)) return [];
  const out = []; let cur = null;
  for (const line of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const n = /^--\s*name:\s*(\S+)/.exec(line);
    if (n) { cur = { name: n[1], ask: '', sql: [] }; out.push(cur); continue; }
    if (!cur) continue;
    const a = /^--\s*ask:\s*(.*)$/.exec(line);
    if (a) { cur.ask = a[1].trim(); continue; }
    cur.sql.push(line);
  }
  return out.map((q) => {
    const sql = q.sql.join('\n').trim();
    const end = sql.lastIndexOf(';');
    return { ...q, sql: end >= 0 ? sql.slice(0, end) : sql }; // drop the closing semicolon and any note after it
  });
}

export function wrapReadOnly(sql, limit) {
  let s = String(sql).trim();
  if (!s) throw new Fail('The SQL is empty.', 2);
  s = s.replace(/;\s*$/, '');
  if (!/^(select|with|values|table)\b/i.test(s.replace(/^(\s|--[^\n]*\n|\/\*[\s\S]*?\*\/)+/, ''))) {
    throw new Fail('Only a read is allowed here: the SQL must start with SELECT or WITH. Nothing was run.');
  }
  // The limit goes in as a parameter on purpose: a query with a parameter runs through Postgres's extended protocol,
  // which refuses a second statement. Without that, `select 1) x; commit; delete ...` could end the read-only transaction.
  return { text: `SELECT * FROM (\n${s}\n) AS ads_db_query LIMIT $1`, values: [limit + 1] };
}

function formatTable(fields, rows) {
  if (!rows.length) return '(0 rows)';
  const cell = (v) => (v === null || v === undefined ? 'no data' : v instanceof Date ? v.toISOString().slice(0, 19) + 'Z' : typeof v === 'object' ? JSON.stringify(v) : String(v));
  const cut = (s) => (s.length > 48 ? s.slice(0, 45) + '...' : s);
  const body = rows.map((r) => fields.map((f) => cut(cell(r[f]))));
  const w = fields.map((f, i) => Math.max(f.length, ...body.map((b) => b[i].length)));
  const line = (cells) => cells.map((c, i) => c.padEnd(w[i])).join('  ').trimEnd();
  return [line(fields), line(w.map((n) => '-'.repeat(n))), ...body.map(line)].join('\n');
}

const csvCell = (v) => {
  if (v === null || v === undefined) return '';
  let s = v instanceof Date ? v.toISOString() : typeof v === 'object' ? JSON.stringify(v) : String(v);
  if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && Number.isNaN(Number(s))) s = `'${s}`; // spreadsheets run text that starts like a formula
  return /[",\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
};

async function cmdQuery(o) {
  let sql = o.sql;
  if (o['list-questions']) {
    for (const q of loadQuestions()) say(`${q.name}: ${q.ask}`);
    return;
  }
  if (o.question) {
    const q = loadQuestions().find((x) => x.name === o.question);
    if (!q) throw new Fail(`No question named "${o.question}". Run query --list-questions.`, 2);
    sql = q.sql;
  }
  if (!sql) throw new Fail('Give --sql "select ..." or --question <name> (see --list-questions).', 2);
  const limit = Math.min(Math.max(Number(o.limit ?? 200) || 200, 1), 1000);
  const wrapped = wrapReadOnly(sql, limit);
  const db = await connect();
  try {
    await db.query('BEGIN READ ONLY');
    let res;
    try {
      await db.query("SET LOCAL statement_timeout = '20s'");
      res = await db.query(wrapped);  // { text, values }
    } catch (e) {
      throw new Fail(`The database refused the query: ${String(e.message).split('\n')[0]}`);
    } finally { try { await db.query('ROLLBACK'); } catch { /* connection gone */ } }
    const more = res.rows.length > limit;
    const rows = res.rows.slice(0, limit);
    const fields = res.fields.map((f) => f.name);
    if (o.format === 'json') say(JSON.stringify(rows, null, 2));
    else if (o.format === 'csv') { say(fields.join(',')); for (const r of rows) say(fields.map((f) => csvCell(r[f])).join(',')); } else say(formatTable(fields, rows));
    if (more) warn(`Showing the first ${limit} rows. Add --limit (up to 1000) or a LIMIT to your query.`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
// export and delete-client
// ---------------------------------------------------------------------------------------------------------
async function cmdExport(o) {
  const key = o.client || o.key;
  if (!key || !KEY_RE.test(key)) throw new Fail('Use: export --key <key> (or --client <key>): the key, for example bright-smile, not a folder.', 2);
  const db = await connect();
  try {
    const exists = await db.query('SELECT 1 FROM clients WHERE client_key = $1', [key]);
    if (!exists.rows.length) throw new Fail(`No client "${key}" in the database. Nothing was exported.`);
    const outDir = path.resolve(o.out || `export-${key}-${new Date().toISOString().slice(0, 10)}`);
    fs.mkdirSync(outDir, { recursive: true });
    let total = 0;
    for (const t of TABLES.slice().reverse()) {
      const r = await db.query(`SELECT * FROM ${t} WHERE client_key = $1 ORDER BY 1, 2`, [key]);
      const fields = r.fields.map((f) => f.name);
      const body = [fields.join(','), ...r.rows.map((row) => fields.map((f) => csvCell(row[f])).join(','))].join('\n') + '\n';
      fs.writeFileSync(path.join(outDir, `${t}.csv`), body);
      total += r.rows.length;
      say(`  ${t}.csv: ${r.rows.length} row(s)`);
    }
    say(`Exported ${total} row(s) for "${key}" to ${outDir}. These files can hold business data: keep them private.`);
  } finally { await db.end(); }
}

async function cmdDelete(o, positionals) {
  const key = positionals[0];
  if (!key || !KEY_RE.test(key)) throw new Fail('Use: delete-client <client key> --confirm <client key>', 2);
  if (o.confirm !== key) {
    throw new Fail(`This deletes every row for "${key}" in every table and cannot be undone. To go ahead, type the key twice: delete-client ${key} --confirm ${key}. Nothing was deleted.`, 2);
  }
  const db = await connect();
  try {
    const exists = await db.query('SELECT 1 FROM clients WHERE client_key = $1', [key]);
    if (!exists.rows.length) throw new Fail(`No client "${key}" in the database. Nothing was deleted.`);
    const counts = await inTransaction(db, async () => {
      const done = {};
      for (const t of TABLES) {
        const r = await db.query(`DELETE FROM ${t} WHERE client_key = $1`, [key]);
        done[t] = r.rowCount;
      }
      for (const t of TABLES) {
        const left = await count(db, t, key);
        if (left !== 0) throw new Fail(`${left} row(s) were left in ${t}. Nothing was deleted.`);
      }
      return done;
    });
    for (const t of TABLES.slice().reverse()) say(`  ${t}: ${counts[t]} row(s) deleted`);
    say(`Deleted client "${key}". Other clients were not touched. Copies in the client folder, exports and your database provider's own restore history are separate: see the README.`);
  } finally { await db.end(); }
}

// ---------------------------------------------------------------------------------------------------------
const HELP = `jah-ads-database: one Postgres database that keeps the history of every ads client.

Commands (run: node scripts/ads_db.mjs <command> [options]):
  init                                     make the tables (safe to run twice)
  sync --folder DIR                        save the ads folder's files (advertiser.json or client.json, kpis.json, reports, ...). Safe to run twice.
  validate --folder DIR                    check the folder's files and count the rows. No database, no network.
  bundle --folder DIR [--out DIR]          write the same rows as <key>-bundle.json and one <key>-<table>.csv each. No database.
  pull-days --folder DIR [--days 28]       read Meta (GET only): one row per ad per day. Re-pulled days are replaced.
  leads --folder DIR --csv FILE            save a lead's record id, date, ad tags, click id, status and sale amount. No names, emails or phones.
  query --sql "select ..."                 read only: one statement, up to --limit rows (default 200, max 1000). Also --format json or csv.
  query --question NAME                    run a ready question from templates/questions.sql (--list-questions shows them)
  export --key KEY [--out DIR]             one CSV file per table for one advertiser
  delete-client KEY --confirm KEY          delete every row for one advertiser

Setup: DATABASE_URL in the environment, or in .env.local or .env in this folder, the ads folder, --env-dir DIR or ~/ads-database. Meta keys (META_ACCESS_TOKEN, META_AD_ACCOUNT_ID) in the ads folder's .env.
The ads folder: advertiser.json first, then an old client.json; a flat or a staged (1-research ... 4-reports) folder. --client DIR still works.
Nothing prints a key or the database address. Exit: 0 done, 1 refused or failed (nothing written), 2 bad usage or missing setup.
`;

export async function main(argv) {
  const cmd = argv[0];
  if (!cmd || cmd === '--help' || cmd === '-h' || cmd === 'help') { say(HELP); return 0; }
  let parsed;
  try {
    parsed = parseArgs({
      args: argv.slice(1), allowPositionals: true,
      options: {
        client: { type: 'string' }, folder: { type: 'string' }, 'client-key': { type: 'string' }, key: { type: 'string' }, days: { type: 'string' }, csv: { type: 'string' }, sql: { type: 'string' },
        question: { type: 'string' }, 'list-questions': { type: 'boolean' }, limit: { type: 'string' }, format: { type: 'string' },
        out: { type: 'string' }, 'env-dir': { type: 'string' }, confirm: { type: 'string' }, 'goal-event': { type: 'string' }, help: { type: 'boolean' },
      },
    });
  } catch (e) { warn(`ERROR ${e.message}. Run with --help.`); return 2; }
  const o = parsed.values;
  if (o['env-dir']) ENV_DIRS.push(path.resolve(o['env-dir']));
  if (o.help) { say(HELP); return 0; }
  if (o.format && !['table', 'json', 'csv'].includes(o.format)) { warn('ERROR --format must be table, json or csv.'); return 2; }
  try {
    switch (cmd) {
      case 'init': await cmdInit(); break;
      case 'sync': await cmdSync(o); break;
      case 'validate': await cmdValidate(o); break;
      case 'bundle': await cmdBundle(o); break;
      case 'pull-days': await cmdPullDays(o); break;
      case 'leads': await cmdLeads(o); break;
      case 'query': await cmdQuery(o); break;
      case 'export': await cmdExport(o); break;
      case 'delete-client': await cmdDelete(o, parsed.positionals); break;
      default: warn(`ERROR unknown command "${cmd}". Run with --help.`); return 2;
    }
    return 0;
  } catch (e) {
    if (e instanceof Fail) { warn(`ERROR ${e.message}`); return e.exitCode; }
    warn(`ERROR ${scrub(e && e.message ? e.message : e)}`);
    return 1;
  }
}

if (process.argv[1] && fs.realpathSync(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then((code) => { process.exitCode = code; });
}
