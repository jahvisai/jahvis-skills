// All the server rules live here, with the outside world passed in, so node --test can run them with no hosting.
import { isSignedIn, makeToken, safeEqual, sessionCookie } from './auth.js';

const JSON_HEADERS = { 'content-type': 'application/json', 'cache-control': 'no-store' };
export const MAX_BODY = 60000;
export const MAX_TRIES = 8;
export const WINDOW_MS = 10 * 60 * 1000;

function reply(status, body, extra = {}) {
  return new Response(JSON.stringify(body), { status, headers: { ...JSON_HEADERS, ...extra } });
}

function configured(env) {
  return Boolean(env.PLAN_PASSWORD && env.PLAN_SECRET && String(env.PLAN_SECRET).length >= 16);
}

export function makeLogin({ env, now = Date.now }) {
  const tries = new Map();
  return async function login(request) {
    if (request.method !== 'POST') return reply(405, { error: 'Use POST' });
    if (!configured(env)) return reply(500, { error: 'Not set up: PLAN_PASSWORD and PLAN_SECRET are missing' });
    const ip = (request.headers.get('x-forwarded-for') || 'unknown').split(',')[0].trim();
    const t = now();
    const recent = (tries.get(ip) || []).filter((x) => t - x < WINDOW_MS);
    if (recent.length >= MAX_TRIES) return reply(429, { error: 'Too many tries. Wait 10 minutes.' });
    let body = {};
    try { body = await request.json(); } catch { /* empty body counts as a wrong password */ }
    const ok = typeof body.password === 'string' && safeEqual(body.password, env.PLAN_PASSWORD);
    if (!ok) {
      recent.push(t);
      tries.set(ip, recent);
      return reply(401, { error: 'Wrong password' });
    }
    tries.delete(ip);
    return reply(200, { ok: true }, { 'set-cookie': sessionCookie(makeToken(env.PLAN_SECRET, t)) });
  };
}

export function makePlan({ env, plan, now = Date.now }) {
  return async function planRoute(request) {
    if (request.method !== 'GET') return reply(405, { error: 'Use GET' });
    if (!configured(env)) return reply(500, { error: 'Not set up' });
    if (!isSignedIn(request, env, now())) return reply(401, { error: 'Sign in first' });
    return reply(200, plan);
  };
}

const CHOICES = ['yes', 'change', 'no'];
export const MAX_ITEMS = 60;

export function validateAnswer(body, plan) {
  if (!body || typeof body !== 'object') return 'Body must be an object';
  const text = (v, max) => typeof v === 'string' && v.length <= max;
  if (body.by !== undefined && !text(body.by, 120)) return 'Name is too long';
  if (body.type === 'comment') {
    if (!plan.sections.some((s) => s.id === body.section)) return 'Unknown section';
    if (!text(body.text, 4000)) return 'Comment is too long';
    return '';
  }
  if (body.type === 'idea') {
    if (!plan.ideas.some((i) => i.id === body.id)) return 'Unknown idea';
    if (!CHOICES.includes(body.choice)) return 'Choice must be yes, change or no';
    if (body.note !== undefined && !text(body.note, 2000)) return 'Note is too long';
    return '';
  }
  if (body.type === 'question') {
    if (!(plan.questions || []).some((q) => q.id === body.id)) return 'Unknown question';
    if (!text(body.text, 4000)) return 'Answer is too long';
    return '';
  }
  if (body.type === 'batch') {
    if (!text(body.by, 120) || !body.by.trim()) return 'Add your name first';
    if (!Array.isArray(body.items) || !body.items.length || body.items.length > MAX_ITEMS) return 'Nothing to send';
    for (const item of body.items) {
      if (!item || !['comment', 'idea', 'question'].includes(item.type)) return 'Unknown type';
      const problem = validateAnswer(item, plan);
      if (problem) return problem;
    }
    return '';
  }
  if (body.type === 'approve') {
    if (!text(body.name, 120) || !body.name.trim()) return 'Type your name to approve';
    return '';
  }
  return 'Unknown type';
}

// Keep only the fields we know. A client's browser can send anything.
function clean(body) {
  const out = { type: body.type };
  for (const k of { comment: ['section', 'text'], idea: ['id', 'choice', 'note'], question: ['id', 'text'], batch: [], approve: [] }[body.type]) {
    if (body[k] !== undefined) out[k] = body[k];
  }
  if (body.type === 'approve') out.name = body.name.trim();
  if (body.by && body.by.trim()) out.by = body.by.trim();
  if (body.type === 'batch') out.items = body.items.map(clean);
  return out;
}

export function makeAnswers({ env, plan, store, notify = async () => {}, now = Date.now }) {
  return async function answers(request) {
    if (request.method !== 'POST') return reply(405, { error: 'Use POST' });
    if (!configured(env)) return reply(500, { error: 'Not set up' });
    if (!isSignedIn(request, env, now())) return reply(401, { error: 'Sign in first' });
    const raw = await request.text();
    if (raw.length > MAX_BODY) return reply(413, { error: 'Too big. Send fewer answers at once' });
    let body;
    try { body = JSON.parse(raw); } catch { return reply(400, { error: 'Not JSON' }); }
    const problem = validateAnswer(body, plan);
    if (problem) return reply(400, { error: problem });
    const at = new Date(now()).toISOString();
    const record = { ...clean(body), at, ...(plan.review ? { test: true } : {}) };
    try {
      await store.save(`answers/${at.replace(/[:.]/g, '-')}-${body.type}.json`, record);
    } catch (e) {
      console.error('answer not saved', e && e.name);
      return reply(503, { error: 'We could not save that' });
    }
    // Saved. From here on nothing may turn the reply into an error.
    try { await notify(record, plan); } catch { console.error('notice failed (the answer is saved)'); }
    return reply(200, { ok: true, at });
  };
}

const TYPES = { png: 'image/png', jpg: 'image/jpeg', jpeg: 'image/jpeg', webp: 'image/webp', mp4: 'video/mp4' };

// Ad pictures sit behind the same password as the plan.
export function makeMedia({ env, plan, read, now = Date.now }) {
  return async function media(request) {
    if (request.method !== 'GET') return reply(405, { error: 'Use GET' });
    if (!configured(env)) return reply(500, { error: 'Not set up' });
    if (!isSignedIn(request, env, now())) return reply(401, { error: 'Sign in first' });
    const id = new URL(request.url, 'http://localhost').searchParams.get('id');
    const file = (plan.media || []).find((m) => m === id); // only names the build wrote, so no path tricks
    if (!file) return reply(404, { error: 'No such picture' });
    const bytes = await read(file);
    return new Response(bytes, { status: 200, headers: { 'content-type': TYPES[file.split('.').pop()] || 'application/octet-stream', 'cache-control': 'private, max-age=3600', 'x-content-type-options': 'nosniff' } });
  };
}
