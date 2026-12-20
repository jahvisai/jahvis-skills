// Saves a client's intake answers to a PRIVATE Vercel Blob store.
// Contract: the answers are written to storage BEFORE the reply says saved. Anything else is an error and the page keeps the draft.
import { createHash, timingSafeEqual } from 'node:crypto';
import { makeNotifier } from '../lib/notify.js';
import spec from '../lib/spec.js';

const JSON_HEADERS = { 'content-type': 'application/json', 'cache-control': 'no-store' };
const reply = (status, body) => new Response(JSON.stringify(body), { status, headers: JSON_HEADERS });
const sha = (s) => createHash('sha256').update(s).digest();
const isObj = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);

function sameCode(given, wanted) {
  return typeof given === 'string' && timingSafeEqual(sha(given), sha(wanted));
}

const MAGIC = {
  png: [[0x89, 0x50, 0x4e, 0x47]], jpg: [[0xff, 0xd8, 0xff]], jpeg: [[0xff, 0xd8, 0xff]],
  gif: [[0x47, 0x49, 0x46, 0x38]], pdf: [[0x25, 0x50, 0x44, 0x46]], webp: [[0x52, 0x49, 0x46, 0x46]],
};

function cleanFile(f, limits, allowed) {
  if (!isObj(f) || typeof f.name !== 'string' || typeof f.data_b64 !== 'string') return { error: 'A file is malformed.' };
  const name = f.name.replace(/[^A-Za-z0-9._-]/g, '_').replace(/^\.+/, '').slice(0, 80) || 'file';
  const ext = name.includes('.') ? name.split('.').pop().toLowerCase() : '';
  if (!allowed.includes(ext)) return { error: `Files of type .${ext || '?'} are not accepted.` };
  if (!/^[A-Za-z0-9+/]*={0,2}$/.test(f.data_b64)) return { error: `${name} is not valid.` };
  const bytes = Buffer.from(f.data_b64, 'base64');
  if (bytes.length === 0) return { error: `${name} is empty.` };
  if (bytes.length > limits.maxFileBytes) return { error: `${name} is over ${Math.round(limits.maxFileBytes / 1024)} KB. Put big files in the shared Drive folder.` };
  const sigs = MAGIC[ext];
  if (sigs && !sigs.some((s) => s.every((b, i) => bytes[i] === b))) return { error: `${name} does not look like a .${ext} file.` };
  return { name, bytes };
}

// Returns { problems: [...] } or { answers, reviews, access, extra }.
export function validate(rec, s) {
  const problems = [];
  if (!isObj(rec)) return { problems: ['Send a JSON object.'] };
  if (rec.client_key !== s.clientKey) problems.push('This form is for a different client.');
  if (typeof rec.draft_id !== 'string' || !/^[a-z0-9-]{8,64}$/i.test(rec.draft_id)) problems.push('Missing draft id.');
  const L = s.limits;
  const answers = {};
  for (const [path, v] of Object.entries(isObj(rec.answers) ? rec.answers : {})) {
    const f = s.fields[path];
    if (!f || !Object.hasOwn(s.fields, path)) { problems.push(`Unknown question: ${path}.`); continue; }
    const val = Array.isArray(v) ? v.map(String).join('\n') : (typeof v === 'number' ? String(v) : v);
    if (typeof val !== 'string') { problems.push(`${path}: text expected.`); continue; }
    if (val.length > L.maxFieldChars) { problems.push(`${path}: too long (limit ${L.maxFieldChars} characters).`); continue; }
    if (f.type === 'number' && val.trim() !== '' && !Number.isFinite(Number(val.replace(/[$,]/g, '')))) { problems.push(`${path}: a number is needed.`); continue; }
    if (f.type === 'select' && val.trim() !== '' && !(f.options || []).includes(val.trim())) { problems.push(`${path}: pick one of the choices.`); continue; }
    answers[path] = val;
  }
  const reviews = {};
  for (const [path, r] of Object.entries(isObj(rec.reviews) ? rec.reviews : {})) {
    if (!s.known.includes(path)) { problems.push(`Unknown item: ${path}.`); continue; }
    if (!isObj(r) || !['approve', 'edit'].includes(r.decision)) { problems.push(`${path}: choose Approve or Suggest an edit.`); continue; }
    const sug = typeof r.suggestion === 'string' ? r.suggestion.trim() : '';
    if (sug.length > L.maxFieldChars) { problems.push(`${path}: edit is too long.`); continue; }
    if (r.decision === 'edit' && !sug) { problems.push(`${path}: write your edit, or choose Approve.`); continue; }
    reviews[path] = r.decision === 'edit' ? { decision: 'edit', suggestion: sug } : { decision: 'approve' };
  }
  // Server-side required check: nothing depends on the page having checked.
  for (const path of s.required) {
    if (!(answers[path] || '').trim()) problems.push(`${path}: this answer is required.`);
  }
  for (const path of s.known) {
    if (!reviews[path]) problems.push(`${path}: approve it or suggest an edit.`);
  }
  const access = {};
  for (const [id, v] of Object.entries(isObj(rec.access) ? rec.access : {})) {
    if (!s.steps.includes(id) || typeof v !== 'boolean') { problems.push(`Unknown step: ${id}.`); continue; }
    access[id] = v;
  }
  const ex = isObj(rec.extra) ? rec.extra : {};
  const notes = typeof ex.notes === 'string' ? ex.notes : '';
  if (notes.length > L.maxNoteChars) problems.push(`Notes are too long (limit ${L.maxNoteChars} characters).`);
  const links = Array.isArray(ex.links) ? ex.links : [];
  if (links.length > L.maxLinks) problems.push(`At most ${L.maxLinks} links.`);
  for (const l of links) if (typeof l !== 'string' || l.length > 500 || !/^https:\/\//i.test(l)) problems.push('Links must start with https://');
  return { problems, answers, reviews, access, extra: { notes, links: links.filter((l) => typeof l === 'string') } };
}

export function makeHandler({ put, env = process.env, s = spec, now = () => new Date(), notify = async () => {} }) {
  return async function handler(request) {
    if (request.method !== 'POST') return reply(405, { saved: false, error: 'POST only.' });
    const wanted = env.INTAKE_ACCESS_CODE;
    if (!wanted) return reply(503, { saved: false, error: 'The form is not set up yet (no access code on the server).' });
    if (!sameCode(request.headers.get('x-intake-code'), wanted)) return reply(401, { saved: false, error: 'That access code did not work.' });
    const declared = Number(request.headers.get('content-length') || 0);
    if (declared > s.limits.maxBodyBytes) return reply(413, { saved: false, error: 'That is too much to send at once.' });
    const text = await request.text();
    if (Buffer.byteLength(text) > s.limits.maxBodyBytes) return reply(413, { saved: false, error: 'That is too much to send at once.' });
    let rec;
    try { rec = JSON.parse(text); } catch { return reply(400, { saved: false, error: 'Not valid JSON.' }); }
    const v = validate(rec, s);
    const files = [];
    const list = Array.isArray(rec?.files) ? rec.files : [];
    if (list.length > s.limits.maxFiles) v.problems.push(`At most ${s.limits.maxFiles} files.`);
    for (const f of list.slice(0, s.limits.maxFiles)) {
      const c = cleanFile(f, s.limits, s.allowedExtensions);
      if (c.error) v.problems.push(c.error); else files.push(c);
    }
    if (v.problems.length) return reply(422, { saved: false, error: v.problems.slice(0, 8).join(' '), problems: v.problems.slice(0, 20) });

    const isTest = rec.test === true;
    const body = { v: 1, client_key: s.clientKey, test: isTest, draft_id: rec.draft_id, answers: v.answers, reviews: v.reviews, access: v.access, extra: v.extra };
    // The reference changes when the answers change, so a changed resubmission never overwrites an earlier one.
    const ref = `${rec.draft_id}-${createHash('sha256').update(JSON.stringify([body, files.map((f) => f.name)])).digest('hex').slice(0, 8)}`;
    const dir = isTest ? 'intake/_tests' : `intake/${s.clientKey}`;
    try {
      const saved = [];
      for (let i = 0; i < files.length; i++) {
        const path = `${dir}/files/${ref}-${i + 1}-${files[i].name}`;
        await put(path, files[i].bytes, { access: 'private', addRandomSuffix: false, allowOverwrite: true });
        saved.push({ name: files[i].name, path });
      }
      const record = { ...body, ref, received_at: now().toISOString(), files: saved.map((f) => ({ name: f.name, stored_as: f.path })) };
      await put(`${dir}/${ref}.json`, JSON.stringify(record, null, 2), { access: 'private', contentType: 'application/json', addRandomSuffix: false, allowOverwrite: true });
    } catch (e) {
      console.error('intake save failed', e && e.name);
      return reply(503, { saved: false, error: 'We could not save your answers. They are still on this page. Try again in a minute.' });
    }
    // Saved. From here on nothing may turn the reply into an error.
    try {
      await notify({ client_key: s.clientKey, test: isTest, ref, answers: Object.keys(v.answers).length, edits: Object.values(v.reviews).filter((r) => r.decision === 'edit').length, files: files.length });
    } catch { console.error('notice failed (the answers are saved)'); }
    return reply(200, { saved: true, ref });
  };
}

// The host calls fetch(request). A plain default function would be treated as an older (req, res) handler.
export default {
  async fetch(request) {
    const { put } = await import('@vercel/blob');
    return makeHandler({ put, notify: makeNotifier({ env: process.env }) })(request);
  },
};
