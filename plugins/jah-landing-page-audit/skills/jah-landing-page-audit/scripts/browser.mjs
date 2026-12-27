// A small driver for the Chrome you already have. No npm install: it uses Node's own WebSocket (Node 22 or newer).
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';

export const VIEWS = {
  phone: { width: 390, height: 844, deviceScaleFactor: 2, mobile: true },
  desktop: { width: 1280, height: 900, deviceScaleFactor: 1, mobile: false },
};
const PHONE_UA = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.0 Mobile/15E148 Safari/604.1';

export class Usage extends Error {}

export function findChrome() {
  const list = [process.env.CHROME_PATH,
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge',
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe'];
  for (const dir of (process.env.PATH || '').split(path.delimiter)) {
    for (const n of ['google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser']) list.push(path.join(dir, n));
  }
  const hit = list.find((p) => p && fs.existsSync(p));
  if (!hit) throw new Usage('Google Chrome was not found. Install it, or set CHROME_PATH to its file.');
  return hit;
}

// Runs at most n jobs at the same time.
export function pool(n) {
  let busy = 0; const line = [];
  return async (job) => {
    if (busy >= n) await new Promise((r) => line.push(r)); else busy++;
    try { return await job(); } finally { const next = line.shift(); if (next) next(); else busy--; }
  };
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export async function launch() {
  if (typeof WebSocket === 'undefined') throw new Usage(`Node 22 or newer is needed. You have ${process.version}.`);
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), 'page-audit-'));
  const proc = spawn(findChrome(), ['--headless=new', '--remote-debugging-port=0', `--user-data-dir=${profile}`, '--no-first-run',
    '--no-default-browser-check', '--hide-scrollbars', '--mute-audio', '--disable-gpu', '--block-new-web-contents',
    '--disable-background-timer-throttling', '--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', // several tabs work at once
    '--disable-background-networking', '--disable-component-update', '--disable-sync', '--disable-extensions',
    '--disable-site-isolation-trials', '--disable-features=IsolateOrigins,site-per-process', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
  let timer;
  const wsUrl = await new Promise((ok, no) => {
    let seen = '';
    timer = setTimeout(() => { proc.kill(); no(new Error('Chrome did not start in 30 seconds')); }, 30000);
    proc.stderr.on('data', (d) => { seen += d; const m = seen.match(/DevTools listening on (ws:\S+)/); if (m) ok(m[1]); });
    proc.on('error', no);
    proc.on('exit', () => no(new Error('Chrome closed before it was ready: ' + seen.slice(-300))));
  }).finally(() => clearTimeout(timer));
  const ws = new WebSocket(wsUrl);
  await new Promise((ok, no) => { ws.onopen = ok; ws.onerror = () => no(new Error('could not talk to Chrome')); });
  let id = 0;
  const waiting = new Map();
  const sessions = new Map();
  ws.onmessage = (m) => {
    const d = JSON.parse(m.data);
    if (d.id) { const w = waiting.get(d.id); waiting.delete(d.id); if (w) d.error ? w.no(new Error(`${w.method}: ${d.error.message}`)) : w.ok(d.result); return; }
    for (const fn of (sessions.get(d.sessionId)?.get(d.method) || [])) fn(d.params);
  };
  ws.onclose = () => { for (const w of waiting.values()) w.no(new Error('Chrome closed')); waiting.clear(); };
  const send = (method, params = {}, sessionId) => new Promise((ok, no) => {
    const n = ++id, limit = method === 'Page.navigate' ? 60000 : 30000;
    const t = setTimeout(() => { waiting.delete(n); no(new Error(`Chrome did not answer ${method} in ${limit / 1000} seconds ${String(params.expression || '').slice(0, 80)}`)); }, limit);
    waiting.set(n, { ok: (v) => { clearTimeout(t); ok(v); }, no: (e) => { clearTimeout(t); no(e); }, method }); ws.send(JSON.stringify({ id: n, method, params, sessionId }));
  });
  return {
    async page(view) {
      const { browserContextId } = await send('Target.createBrowserContext');
      const { targetId } = await send('Target.createTarget', { url: 'about:blank', browserContextId });
      const { sessionId } = await send('Target.attachToTarget', { targetId, flatten: true });
      const handlers = new Map(); sessions.set(sessionId, handlers);
      const p = {
        send: (m, a) => send(m, a, sessionId),
        on: (m, fn) => { if (!handlers.has(m)) handlers.set(m, []); handlers.get(m).push(fn); },
        async eval(fn, ...args) {
          const expression = typeof fn === 'string' ? fn : `(${fn})(...${JSON.stringify(args)})`;
          const r = await p.send('Runtime.evaluate', { expression, awaitPromise: true, returnByValue: true });
          if (r.exceptionDetails) throw new Error('page script: ' + (r.exceptionDetails.exception?.description || r.exceptionDetails.text));
          return r.result.value;
        },
        async shot(file, full = false) {
          const opt = { format: 'png' };
          if (full) {
            const { cssContentSize: s } = await p.send('Page.getLayoutMetrics');
            opt.captureBeyondViewport = true;
            opt.clip = { x: 0, y: 0, width: VIEWS[view].width, height: Math.min(Math.ceil(s.height), 12000), scale: 1 };
          }
          const { data } = await p.send('Page.captureScreenshot', opt);
          fs.writeFileSync(file, Buffer.from(data, 'base64'));
        },
        // Resolves when the page fired "load", then stayed quiet for a moment. A page that never finishes stops at maxMs.
        async goto(url, maxMs = 45000) {
          let open = new Set(), loaded = false, status = 0, main = '';
          p.on('Network.requestWillBeSent', (e) => { if (e.type !== 'EventSource' && e.type !== 'WebSocket') open.add(e.requestId); if (e.type === 'Document' && !main) main = e.requestId; });
          p.on('Network.loadingFinished', (e) => open.delete(e.requestId));
          p.on('Network.loadingFailed', (e) => open.delete(e.requestId));
          p.on('Network.responseReceived', (e) => { if (e.requestId === main) status = e.response.status; });
          p.on('Page.loadEventFired', () => { loaded = true; });
          const started = Date.now();
          const nav = await p.send('Page.navigate', { url });
          if (nav.errorText) return { status: 0, error: nav.errorText, finished: false };
          let quiet = 0;
          while (Date.now() - started < maxMs && quiet < 5) { await sleep(100); quiet = loaded && open.size === 0 ? quiet + 1 : 0; }
          return { status, error: '', finished: loaded };
        },
        close: () => send('Target.disposeBrowserContext', { browserContextId }).then(() => sessions.delete(sessionId)),
      };
      await Promise.all([p.send('Page.enable'), p.send('Network.enable'), p.send('Runtime.enable')]);
      const { width, height, deviceScaleFactor, mobile } = VIEWS[view];
      await p.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor, mobile });
      if (mobile) { await p.send('Emulation.setTouchEmulationEnabled', { enabled: true }); await p.send('Emulation.setUserAgentOverride', { userAgent: PHONE_UA }); }
      await p.send('Network.setBypassServiceWorker', { bypass: true });
      return p;
    },
    async close() {
      const gone = new Promise((r) => proc.once('exit', r));
      try { await send('Browser.close'); } catch { /* it closes the line as it quits */ }
      const t = setTimeout(() => proc.kill('SIGKILL'), 5000);
      await gone; clearTimeout(t);
      proc.stderr.destroy(); ws.close(); // a slow Chrome helper must not keep this script open
      fs.rmSync(profile, { recursive: true, force: true, maxRetries: 5, retryDelay: 100 });
    },
  };
}

// Written into every page before its own code: notes each call to the Meta pixel (fbq) and the page's speed marks.
export const PIXEL_SPY = `(() => {
  if (window.__spy) return; window.__spy = true; window.__fbq = []; window.__lcp = 0; window.__cls = 0;
  let real;
  Object.defineProperty(window, 'fbq', { configurable: true, get: () => real, set: (f) => {
    real = typeof f !== 'function' ? f : new Proxy(f, { apply(t, me, a) {
      const note = { call: String(a[0]), name: String(a[1] ?? ''), id: String((a[3] || {}).eventID || '') };
      window.__fbq.push(note); try { window.__note && window.__note(JSON.stringify(note)); } catch (e) {}
      return Reflect.apply(t, me, a); } }); } });
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) window.__lcp = e.startTime; }).observe({ type: 'largest-contentful-paint', buffered: true }); } catch (e) {}
  try { new PerformanceObserver((l) => { for (const e of l.getEntries()) if (!e.hadRecentInput) window.__cls += e.value; }).observe({ type: 'layout-shift', buffered: true }); } catch (e) {}
})()`;

export function args(argv, flags = []) {
  const out = { _: [] };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (!a.startsWith('--')) { out._.push(a); continue; }
    const k = a.slice(2);
    if (flags.includes(k)) { out[k] = true; continue; }
    if (argv[i + 1] === undefined || argv[i + 1].startsWith('--')) throw new Usage(`--${k} needs a value`);
    out[k] = argv[++i];
  }
  if (out.folder && !out.client) out.client = out.folder; // --folder and the old --client name the same ads folder
  return out;
}

// The advertiser's facts (your own business or a client): advertiser.json first, then an old client.json.
// Looks in the folder given and in its marketing/ads folder.
export const FACT_FILES = ['advertiser.json', 'client.json'];
export function readFacts(folder) {
  for (const dir of [folder, path.join(folder, 'marketing', 'ads')]) {
    for (const name of FACT_FILES) {
      const f = path.join(dir, name);
      if (fs.existsSync(f)) return readJson(f);
    }
  }
  throw new Usage(`No advertiser.json (or old client.json) in ${folder}. Make one with the jah-meta-client-intake skill (it sets up your own business too), or leave out --folder`);
}

export const readJson = (f) => {
  if (!fs.existsSync(f)) throw new Usage(`${f} was not found`);
  try { return JSON.parse(fs.readFileSync(f, 'utf8')); } catch (e) { throw new Usage(`${f} is not valid JSON: ${e.message}`); }
};

export const today = () => { const d = new Date(); return new Date(d - d.getTimezoneOffset() * 60000).toISOString().slice(0, 10); };
