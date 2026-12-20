#!/usr/bin/env node
// Two practice pages for a made-up dentist, with a pretend lead list and a pretend Meta. Nothing leaves your computer.
//   node sample_server.mjs [port]
//   http://localhost:4180/good/   a page that passes      http://localhost:4180/bad/   the same offer with planted faults
//   http://localhost:4180/__log   what was saved and sent
import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import crypto from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';

const ROOT = path.join(path.dirname(fileURLToPath(import.meta.url)), '..', 'sample');

// A 3 MB picture made on the fly, so the bad page is truly heavy and the skill folder stays small.
function heavyPicture(w = 1280, h = 800) {
  const size = 54 + w * h * 3, b = Buffer.alloc(size);
  b.write('BM'); b.writeUInt32LE(size, 2); b.writeUInt32LE(54, 10); b.writeUInt32LE(40, 14); b.writeInt32LE(w, 18); b.writeInt32LE(h, 22);
  b.writeUInt16LE(1, 26); b.writeUInt16LE(24, 28);
  for (let y = 0, i = 54; y < h; y++) for (let x = 0; x < w; x++) { b[i++] = 190 + (y >> 5); b[i++] = 170 + (x >> 5); b[i++] = 150 + ((x + y) >> 6); }
  return b;
}

export function createSample() {
  const saved = [], sent = [], notices = [];
  let picture;
  const readBody = async (req) => { const c = []; for await (const x of req) c.push(x); try { return JSON.parse(Buffer.concat(c)); } catch { return null; } };
  const server = http.createServer(async (req, res) => {
    const url = new URL(req.url, 'http://localhost');
    const json = (code, body) => { res.writeHead(code, { 'content-type': 'application/json' }); res.end(JSON.stringify(body)); };
    if (url.pathname === '/__log') return json(200, { saved, sent_to_meta: sent, notices });
    if (url.pathname === '/good/api/lead' && req.method === 'POST') {
      const b = await readBody(req);
      if (!b || b.company_website) return json(b ? 200 : 400, { ok: !!b });
      if (!b.name || !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(b.email || '') || b.consent !== true) return json(400, { ok: false });
      if (!saved.some((s) => s.event_id === b.event_id)) { // the same id twice is one lead
        saved.push(b); sent.push({ event: 'Lead', event_id: b.event_id }); notices.push({ to: 'front desk', about: b.email });
      }
      return json(200, { ok: true, event_id: b.event_id });
    }
    if (url.pathname === '/bad/api/lead' && req.method === 'POST') { // planted: takes anything, makes its own id, tells nobody
      const b = await readBody(req) || {}; saved.push(b); sent.push({ event: 'Lead', event_id: crypto.randomUUID() });
      return json(200, { ok: true });
    }
    if (url.pathname === '/bad/hero.bmp') { res.writeHead(200, { 'content-type': 'image/bmp' }); return res.end(picture ??= heavyPicture()); }
    if (url.pathname === '/fbevents.js') { res.writeHead(200, { 'content-type': 'text/javascript' }); return res.end('/* pretend Meta script */'); }
    const rel = decodeURIComponent(url.pathname).replace(/\/+$/, '') || '/good';
    const file = [path.join(ROOT, rel, 'index.html'), path.join(ROOT, rel + '.html')].find((f) => f.startsWith(ROOT + path.sep) && fs.existsSync(f));
    if (!file) { res.writeHead(404); return res.end('not found'); }
    res.writeHead(200, { 'content-type': 'text/html; charset=utf-8' }); res.end(fs.readFileSync(file));
  });
  return { server, saved, sent, notices, listen: (port = 0) => new Promise((ok, no) => { server.once('error', no); server.listen(port, '127.0.0.1', () => ok(`http://localhost:${server.address().port}`)); }) };
}

if (process.argv[1] && import.meta.url === pathToFileURL(fs.realpathSync(process.argv[1])).href) {
  if (process.argv.includes('--help')) { console.log('usage: node sample_server.mjs [port]   (default 4180)\nServes /good/ and /bad/. Nothing leaves your computer.'); process.exit(0); }
  const at = await createSample().listen(Number(process.argv[2] || 4180));
  console.log(`good page: ${at}/good/\nbad page:  ${at}/bad/\nlead list: ${at}/__log\nStop it with Ctrl+C.`);
}
