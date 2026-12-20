#!/usr/bin/env node
// Local test server: serves your landing folder and runs the real lead function with a FAKE store, FAKE Meta, FAKE email and FAKE Slack.
// Nothing leaves your computer. Click through the page, or point Playwright at it.
//   node scripts/dev_server.mjs <landing folder> [port]
// Open http://localhost:4173 (add ?utm_source=meta&fbclid=test123 to see the tags saved). /__log shows what happened.
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

if (process.argv.includes('--help') || process.argv.length < 3) {
  console.log('usage: node scripts/dev_server.mjs <landing folder> [port]\nServes the page, saves leads in memory, fakes Meta, email and Slack. See /__log for what happened.');
  process.exit(process.argv.includes('--help') ? 0 : 1);
}
const root = path.resolve(process.argv[2]);
const port = Number(process.argv[3] || 4173);
if (!fs.existsSync(path.join(root, 'index.html'))) { console.error('No index.html in ' + root); process.exit(1); }
const { createHandler } = await import(pathToFileURL(path.join(root, 'lib', 'lead.js')).href);
const routing = JSON.parse(fs.readFileSync(path.join(root, 'lib', 'routing.json'), 'utf8'));

const log = [];
const store = new Map();
const failSave = process.env.FAKE_SAVE_FAILS === '1';
const failNotice = process.env.FAKE_NOTICE_FAILS === '1';
const handler = createHandler({
  routing,
  put: async (p, body) => { if (failSave) throw new Error('fake store is down'); store.set(p, body); log.push({ saved: p }); },
  fetchFn: async (url, init) => {
    const host = new URL(url).hostname;
    const body = JSON.parse(init.body || '{}');
    if (host === 'graph.facebook.com') {
      log.push({ to: host, event: body.data && body.data[0] && { name: body.data[0].event_name, event_id: body.data[0].event_id, has_hashed_email: !!(body.data[0].user_data || {}).em }, test_event_code: body.test_event_code || null });
    } else {
      log.push({ notice_to: host, mailbox: body.to ? '(set)' : undefined, first_line: String(body.text || '').split('\n')[0] });
      if (failNotice) throw new Error('fake notice is down');
    }
    return { ok: true, status: 200, json: async () => ({ events_received: 1 }) };
  },
  env: {
    META_PIXEL_ID: process.env.META_PIXEL_ID || '123456789012345', META_CAPI_TOKEN: 'fake-token-for-local-test', META_TEST_EVENT_CODE: process.env.META_TEST_EVENT_CODE || '',
    RESEND_API_KEY: 'fake', NOTIFY_EMAIL_FROM: 'leads@fake.test', NOTIFY_EMAIL_TO: 'owner@fake.test', NOTIFY_EMAIL_TO_URGENT: 'urgent@fake.test', SLACK_WEBHOOK_URL: 'https://hooks.slack.test/fake',
  },
});
const types = { '.html': 'text/html', '.svg': 'image/svg+xml', '.png': 'image/png', '.jpg': 'image/jpeg', '.woff2': 'font/woff2', '.js': 'text/javascript', '.css': 'text/css' };

http.createServer(async (req, res) => {
  const url = new URL(req.url, 'http://localhost');
  if (url.pathname === '/__log') { res.setHeader('content-type', 'application/json'); return res.end(JSON.stringify({ log, saved: [...store.keys()], records: [...store.entries()].filter(([k]) => !k.endsWith('.status.json')).map(([, v]) => JSON.parse(v)) }, null, 2)); }
  if (url.pathname === '/api/lead') {
    const chunks = []; for await (const c of req) chunks.push(c);
    const r = await handler(new Request('http://localhost/api/lead', { method: req.method, headers: req.headers, body: req.method === 'POST' ? Buffer.concat(chunks) : undefined }));
    res.writeHead(r.status, Object.fromEntries(r.headers)); return res.end(await r.text());
  }
  const p = url.pathname.replace(/\/+$/, '') || '/index';
  if (p.startsWith('/lib') || p.startsWith('/api') || p.endsWith('.json')) { res.writeHead(404); return res.end('not found'); }
  const cands = [path.join(root, p + '.html'), path.join(root, p, 'index.html'), path.join(root, p)];
  const file = p === '/index' ? path.join(root, 'index.html') : cands.find((f) => f.startsWith(root) && fs.existsSync(f) && fs.statSync(f).isFile());
  if (!file) { res.writeHead(404); return res.end('not found'); }
  res.writeHead(200, { 'content-type': types[path.extname(file)] || 'application/octet-stream' });
  res.end(fs.readFileSync(file));
}).listen(port, () => console.log(`serving ${root} at http://localhost:${port}  (fake store, fake Meta, fake email and Slack)`));
