// Test helpers. The database is PGlite (real Postgres compiled to WebAssembly) behind a real socket, so the script
// talks to it with the same `pg` package it uses against Neon or Supabase. No cloud account, nothing leaves this computer.
import { PGlite } from '@electric-sql/pglite';
import { PGLiteSocketServer } from '@electric-sql/pglite-socket';
import { spawn } from 'node:child_process';
import http from 'node:http';
import net from 'node:net';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

export const SKILL = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
export const SCRIPT = path.join(SKILL, 'scripts', 'ads_db.mjs');
export const EXAMPLE = path.join(SKILL, 'example', 'bright-smile');
export const DB_PASSWORD = 'PWTEST_correct_horse_9';
export const META_TOKEN = 'TESTTOKEN_meta_not_real_123';

function freePort() {
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.listen(0, '127.0.0.1', () => { const { port } = s.address(); s.close(() => resolve(port)); });
    s.on('error', reject);
  });
}

export async function startDb() {
  const db = await PGlite.create();
  const port = await freePort();
  const server = new PGLiteSocketServer({ db, port, host: '127.0.0.1' });
  await server.start();
  return {
    db, port, url: `postgres://postgres:${DB_PASSWORD}@127.0.0.1:${port}/postgres`,
    async stop() { await server.stop(); await db.close(); },
  };
}

export function tmp(prefix = 'adsdb-') { return fs.mkdtempSync(path.join(os.tmpdir(), prefix)); }

export function copyClient(to, from = EXAMPLE) { fs.cpSync(from, to, { recursive: true }); return to; }
export function writeJson(file, data) { fs.mkdirSync(path.dirname(file), { recursive: true }); fs.writeFileSync(file, JSON.stringify(data, null, 2)); }
export function readJson(file) { return JSON.parse(fs.readFileSync(file, 'utf8')); }

// Run the script as a child process. Returns { code, stdout, stderr, all }.
export function run(args, { env = {}, cwd } = {}) {
  return new Promise((resolve) => {
    const clean = { ...process.env };
    for (const k of ['DATABASE_URL', 'META_API_BASE', 'META_ACCESS_TOKEN', 'META_AD_ACCOUNT_ID']) delete clean[k];
    const p = spawn(process.execPath, [SCRIPT, ...args], { cwd: cwd || os.tmpdir(), env: { ...clean, ...env } });
    let stdout = '', stderr = '';
    p.stdout.on('data', (d) => { stdout += d; });
    p.stderr.on('data', (d) => { stderr += d; });
    p.on('close', (code) => resolve({ code, stdout, stderr, all: stdout + stderr }));
  });
}

// A fake Meta Graph API on this computer. `handler(req, url)` returns [status, body]. Every request is recorded.
export async function startMeta(handler) {
  const requests = [];
  const server = http.createServer((req, res) => {
    const url = new URL(req.url, 'http://127.0.0.1');
    requests.push({ method: req.method, url: req.url, headers: req.headers });
    const [status, body] = handler(req, url);
    res.writeHead(status, { 'content-type': 'application/json' });
    res.end(JSON.stringify(body));
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const base = `http://127.0.0.1:${server.address().port}`;
  return { base, requests, stop: () => new Promise((r) => server.close(r)) };
}

export function insightRow(adId, name, day, spend, leads, extra = {}) {
  const row = {
    campaign_id: 'c1', campaign_name: 'Camp', adset_id: 's1', adset_name: 'Set', ad_id: adId, ad_name: name,
    spend: String(spend), impressions: '1000', reach: '900', inline_link_clicks: '30', date_start: day, date_stop: day, ...extra,
  };
  if (leads !== null) row.actions = [{ action_type: 'link_click', value: '30' }, { action_type: 'lead', value: String(leads) }];
  return row;
}

export const q = async (db, sql, params = []) => (await db.query(sql, params)).rows;

// A fresh empty database for one test.
export async function withDb(fn) {
  const d = await startDb();
  try { return await fn(d); } finally { await d.stop(); }
}

// Nothing the script prints may hold the database password or the Meta token.
export function noSecrets(result, ...extra) {
  const bad = [DB_PASSWORD, META_TOKEN, ...extra].filter((s) => result.all.includes(s));
  return bad.length === 0;
}

export const TABLES_12 = ['ad_days', 'ad_ideas', 'audits', 'change_log', 'clients', 'competitor_ads', 'decisions',
  'kpi_targets', 'launch_ads', 'leads', 'reports', 'tracking_checks'];
