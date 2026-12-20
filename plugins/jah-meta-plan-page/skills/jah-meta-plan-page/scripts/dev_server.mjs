// Try the HOSTED build on your own computer, with no hosting and no cost.
//   node dev_server.mjs <build folder> [port]
// Password: local-demo-password. Answers are saved to <build folder>/dev-answers.json (not a real store). No notice is sent.
import http from 'node:http';
import { readFile, writeFile } from 'node:fs/promises';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const dir = path.resolve(process.argv[2] || '.');
const port = Number(process.argv[3] || 8787);
const env = { PLAN_PASSWORD: 'local-demo-password', PLAN_SECRET: 'local-demo-secret-0123456789' };
const { makeLogin, makePlan, makeAnswers, makeMedia } = await import(pathToFileURL(path.join(dir, 'api/_lib/handlers.js')));
const plan = (await import(pathToFileURL(path.join(dir, 'api/_plan-data.js')))).default;
const always = Object.fromEntries(JSON.parse(await readFile(path.join(dir, 'vercel.json'), 'utf8')).headers[0].headers.map((h) => [h.key, h.value]));
const file = path.join(dir, 'dev-answers.json');
const store = {
  async save(_p, rec) {
    let all = { records: [] };
    try { all = JSON.parse(await readFile(file, 'utf8')); } catch { /* first answer */ }
    all.records.push(rec);
    await writeFile(file, JSON.stringify(all, null, 2));
  },
};
const read = (name) => readFile(path.join(dir, 'private-media', name));
const routes = { '/api/login': makeLogin({ env }), '/api/plan': makePlan({ env, plan }), '/api/answers': makeAnswers({ env, plan, store }), '/api/media': makeMedia({ env, plan, read }) };

http.createServer(async (req, res) => {
  const url = new URL(req.url, `http://localhost:${port}`);
  const chunks = [];
  for await (const c of req) chunks.push(c);
  const route = routes[url.pathname];
  if (route) {
    const r = await route(new Request(url, { method: req.method, headers: req.headers, body: ['GET', 'HEAD'].includes(req.method) ? undefined : Buffer.concat(chunks) }));
    res.writeHead(r.status, { ...always, ...Object.fromEntries(r.headers) });
    return res.end(Buffer.from(await r.arrayBuffer()));
  }
  if (url.pathname !== '/') { res.writeHead(404); return res.end('Not found'); }
  res.writeHead(200, { ...always, 'content-type': 'text/html' });
  res.end(await readFile(path.join(dir, 'public/index.html')));
}).listen(port, () => console.log(`Hosted build running at http://localhost:${port}  (password: local-demo-password)`));
