// Lead handler core. No Vercel or Meta code is imported here, so tests can pass in fakes.
// Order is the rule: 1) save the lead, 2) only then tell the CRM and Meta. If step 1 fails, nothing else happens.
import crypto from 'node:crypto';
import { readFileSync } from 'node:fs';

// One list of event names for the page builder and this function: lib/events.json.
export const EVENTS = JSON.parse(readFileSync(new URL('./events.json', import.meta.url), 'utf8'));

export const GRAPH_VERSION = 'v27.0'; // from Meta's Conversions API page, 2026-12-19. Change it here when Meta moves on.

export const sha256 = (value) => crypto.createHash('sha256').update(value, 'utf8').digest('hex');

// Meta: trim and lowercase an email before hashing.
export const normEmail = (email) => String(email || '').trim().toLowerCase();

// Meta: digits only, no leading zeros, with the country code. A 10 digit number gets the default country code.
export function normPhone(phone, defaultCountryCode = '1') {
  let digits = String(phone || '').replace(/\D/g, '').replace(/^0+/, '');
  if (digits.length === 10 && defaultCountryCode) digits = defaultCountryCode + digits;
  return digits;
}

// Meta: lowercase letters a-z only for a first name.
export const normFirstName = (name) =>
  String(name || '').trim().split(/\s+/)[0].toLowerCase().normalize('NFD').replace(/[^a-z]/g, '');

const EVENT_ID = /^[A-Za-z0-9-]{8,64}$/;
const EMAIL = /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/;
const clip = (v, n) => String(v ?? '').slice(0, n);

export function buildUserData({ lead, ip, userAgent, fbc, fbp }, defaultCountryCode) {
  const ud = {};
  const em = normEmail(lead.email);
  if (em) ud.em = [sha256(em)];
  const ph = normPhone(lead.phone, defaultCountryCode);
  if (ph.length >= 8) ud.ph = [sha256(ph)];
  const fn = normFirstName(lead.name);
  if (fn) ud.fn = [sha256(fn)];
  if (ip) ud.client_ip_address = ip; // never hashed
  if (userAgent) ud.client_user_agent = userAgent; // never hashed
  if (fbc) ud.fbc = fbc; // never hashed
  if (fbp) ud.fbp = fbp; // never hashed
  return ud;
}


// ---- Routing: each answer can send the lead to a different thank-you page, calendar or inbox. ----
// routing = { questions: ["service", ...], default: {redirect, inbox, lead_event}, rules: [{ if: [{q, eq|in|not_in}], route: {...} }] }
// The SERVER decides the route from the saved answers (the page only follows what the server says).
const clipAnswer = (v) => (Array.isArray(v) ? v.slice(0, 10).map((x) => clip(x, 200)) : clip(v, 300));

export function cleanAnswers(raw, routing) {
  const allowed = new Set((routing && routing.questions) || []);
  const out = {};
  if (raw && typeof raw === 'object') for (const k of Object.keys(raw)) if (allowed.has(k)) out[k] = clipAnswer(raw[k]);
  return out;
}

const hasValue = (a, v) => (Array.isArray(a) ? a.includes(v) : a === v);
function condOk(c, answers) {
  const a = answers[c.q];
  if ('eq' in c) return hasValue(a, c.eq);
  if ('in' in c) return (c.in || []).some((v) => hasValue(a, v));
  if ('not_in' in c) return a !== undefined && a !== '' && !(c.not_in || []).some((v) => hasValue(a, v));
  return false;
}

export function evalRoute(routing, answers) {
  const base = { name: 'default', redirect: '/thank-you', inbox: '', lead_event: true };
  const def = { ...base, ...((routing && routing.default) || {}) };
  for (const rule of (routing && routing.rules) || []) {
    if ((rule.if || []).length && rule.if.every((c) => condOk(c, answers))) {
      return { ...def, name: rule.name || 'rule', ...rule.route };
    }
  }
  return def;
}

// ---- Which Meta event, and its value. The SERVER decides both. The browser only repeats what the server says. ----
// routing.event = { name, currency, amount_field, amounts: {"25": 25}, other_value, custom: {field, min, max}, value, amount_param }
// A value is never read from the browser. It must be a fixed number from routing.json, one of the listed amounts, or a custom amount inside min and max.
export function resolveEvent(routing, answers) {
  const cfg = (routing && routing.event) || {};
  const name = EVENTS.on_save.includes(cfg.name) && !cfg.browser_only ? cfg.name : EVENTS.default; // a saved form never reports Purchase or Donate, or an event that belongs to a tap
  const out = { ok: true, name, value: null, currency: null };
  let value = null;
  if (cfg.amount_field) {
    const raw = answers[cfg.amount_field];
    if (cfg.amounts && Object.prototype.hasOwnProperty.call(cfg.amounts, raw)) value = Number(cfg.amounts[raw]);
    else if (cfg.other_value !== undefined && raw === cfg.other_value && cfg.custom) {
      const t = String(answers[cfg.custom.field] ?? '').trim().replace(/^\$/, '');
      const n = /^\d{1,6}(\.\d{1,2})?$/.test(t) ? Number(t) : NaN;
      if (!(n >= cfg.custom.min && n <= cfg.custom.max)) return { ok: false, error: 'amount_invalid' };
      value = n;
    } else return { ok: false, error: 'amount_invalid' };
  } else if (typeof cfg.value === 'number' && cfg.value >= 0) value = cfg.value;
  if (value !== null) {
    out.value = Math.round(value * 100) / 100;
    out.currency = /^[A-Z]{3}$/.test(cfg.currency || '') ? cfg.currency : 'USD';
  }
  return out;
}

export function withAmount(redirect, cfg, value) {
  if (!cfg || !cfg.amount_param || value === null || !/^https:\/\//.test(redirect)) return redirect;
  return redirect + (redirect.includes('?') ? '&' : '?') + encodeURIComponent(cfg.amount_param) + '=' + encodeURIComponent(String(value));
}

const INBOX = (name) => (name ? '_' + String(name).toUpperCase().replace(/[^A-Z0-9]/g, '_') : '');

export function noticeText(record, route) {
  const l = record.lead;
  const lines = [`New lead: ${l.name}`, `Phone: ${l.phone || '(none)'}`, `Email: ${l.email}`, `OK to text: ${record.sms_consent && record.sms_consent.given ? 'yes' : 'no'}`, `Route: ${route.name}`];
  for (const [k, v] of Object.entries(record.answers || {})) lines.push(`${k}: ${Array.isArray(v) ? v.join(', ') : v}`);
  lines.push(`Source: ${record.utm_source || '-'} / ${record.utm_campaign || '-'} / ${record.utm_content || '-'}`);
  return lines.join('\n');
}

// Optional notice to the business. Email through Resend, or a Slack incoming webhook. A failure here never loses the lead.
export async function sendNotice({ record, route, env, fetchFn }) {
  const out = { email: 'not_configured', slack: 'not_configured' };
  const suffix = INBOX(route.inbox);
  const to = env['NOTIFY_EMAIL_TO' + suffix] || env.NOTIFY_EMAIL_TO;
  const slack = env['SLACK_WEBHOOK_URL' + suffix] || env.SLACK_WEBHOOK_URL;
  const text = noticeText(record, route);
  if (to && env.RESEND_API_KEY && env.NOTIFY_EMAIL_FROM) {
    try {
      const r = await fetchFn('https://api.resend.com/emails', {
        method: 'POST',
        headers: { 'content-type': 'application/json', authorization: `Bearer ${env.RESEND_API_KEY}` }, // key in a header, never in the address
        body: JSON.stringify({ from: env.NOTIFY_EMAIL_FROM, to: to.split(',').map((x) => x.trim()).filter(Boolean), subject: `New lead: ${record.lead.name}`, text }),
      });
      out.email = r.ok ? 'sent' : `failed_${r.status}`;
    } catch { out.email = 'failed'; }
  }
  if (slack) {
    try {
      const r = await fetchFn(slack, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ text }) });
      out.slack = r.ok ? 'sent' : `failed_${r.status}`;
    } catch { out.slack = 'failed'; }
  }
  return out;
}

export function createHandler(deps) {
  const {
    put, // async (pathname, body, options) => saves a private file. Throws on failure.
    fetchFn = fetch,
    env = process.env,
    now = () => Date.now(),
    log = () => {},
    routing = { questions: [], default: {}, rules: [] },
    rate = new Map(), // ip -> [timestamps]. One map per function instance (see README: use a Vercel Firewall rule for more)
  } = deps;
  const limit = Number(env.RATE_LIMIT_MAX || 5);
  const windowMs = Number(env.RATE_LIMIT_WINDOW_MS || 10 * 60 * 1000);
  const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json', 'cache-control': 'no-store' } });

  return async function handler(request) {
    if (request.method !== 'POST') return json(405, { ok: false, error: 'method_not_allowed' });

    const ip = (request.headers.get('x-forwarded-for') || '').split(',')[0].trim() || request.headers.get('x-real-ip') || '';
    const userAgent = request.headers.get('user-agent') || '';

    let body;
    try {
      const text = await request.text();
      if (text.length > 10_000) return json(413, { ok: false, error: 'too_large' });
      body = JSON.parse(text);
    } catch {
      return json(400, { ok: false, error: 'bad_json' });
    }
    if (!body || typeof body !== 'object') return json(400, { ok: false, error: 'bad_json' });

    // Spam trap: a field people never see. A bot fills it. Pretend it worked, save nothing, fire nothing.
    if (clip(body.company_website, 200)) return json(200, { ok: true, event_id: null, skipped: true });

    // Rate limit per IP.
    const t = now();
    const key = ip || 'unknown';
    const recent = (rate.get(key) || []).filter((x) => t - x < windowMs);
    if (recent.length >= limit) return json(429, { ok: false, error: 'too_many_requests' });
    recent.push(t);
    rate.set(key, recent);

    const name = clip(body.name, 100).trim();
    const email = clip(body.email, 200).trim();
    const phone = clip(body.phone, 40).trim();
    if (!name) return json(400, { ok: false, error: 'name_required' });
    if (!EMAIL.test(email)) return json(400, { ok: false, error: 'email_invalid' });
    if ((env.REQUIRE_PHONE === '1' || routing.require_phone) && normPhone(phone, env.DEFAULT_COUNTRY_CODE ?? '1').length < 8) return json(400, { ok: false, error: 'phone_required' });
    if (body.consent !== true) return json(400, { ok: false, error: 'consent_required' });

    const answers = cleanAnswers(body.answers, routing);
    const route = evalRoute(routing, answers);
    const ev = resolveEvent(routing, answers);
    if (!ev.ok) return json(400, { ok: false, error: ev.error }); // bad amount: nothing saved, nothing sent
    const redirect = withAmount(route.redirect, routing.event, ev.value);
    const eventId = EVENT_ID.test(String(body.event_id || '')) ? String(body.event_id) : crypto.randomUUID();
    const testCode = (env.META_TEST_EVENT_CODE || '').trim();
    const testMode = testCode.length > 0;
    const fbclid = clip(body.fbclid, 300);
    const fbc = clip(body._fbc, 300) || (fbclid ? `fb.1.${t}.${fbclid}` : '');
    const fbp = clip(body._fbp, 300);
    const created = new Date(t).toISOString();

    const record = {
      event_id: eventId, created_at: created, test_mode: testMode,
      lead: { name, email, phone },
      answers, route: route.name,
      consent: { given: true, text: clip(body.consent_text, 500) },
      // Text messages: a separate, optional box. Given only if it was ticked AND a phone number came with it. The exact wording and the time are saved.
      sms_consent: {
        given: body.sms_consent === true && normPhone(phone, env.DEFAULT_COUNTRY_CODE ?? '1').length >= 8,
        text: clip(body.sms_consent_text, 500), at: created,
        text_matches_page: routing.sms_consent_text ? clip(body.sms_consent_text, 500) === routing.sms_consent_text : null,
      },
      event: { name: ev.name, value: ev.value, currency: ev.currency },
      utm_source: clip(body.utm_source, 200), utm_medium: clip(body.utm_medium, 200), utm_campaign: clip(body.utm_campaign, 200),
      utm_term: clip(body.utm_term, 200), utm_content: clip(body.utm_content, 200),
      fbclid, fbc, fbp,
      page_url: clip(body.page_url, 500), referrer: clip(body.referrer, 500),
    };
    const day = created.slice(0, 10);
    const path = `leads/${day}/${eventId}.json`;

    // 1) SAVE FIRST.
    try {
      await put(path, JSON.stringify(record, null, 2), { access: 'private', contentType: 'application/json', addRandomSuffix: false });
    } catch (err) {
      if (/already exists|exists/i.test(String(err && err.message))) {
        return json(200, { ok: true, event_id: eventId, duplicate: true, redirect, fire_lead: false, event_name: ev.name }); // double click: already saved and already sent
      }
      log('save_failed', String(err && err.message));
      return json(500, { ok: false, error: 'save_failed' });
    }

    const status = { event_id: eventId, saved_at: created, crm: 'not_configured', capi: 'not_configured' };

    // 2) CRM webhook (optional). A failure is written down but never loses the lead.
    if (env.CRM_WEBHOOK_URL) {
      try {
        const r = await fetchFn(env.CRM_WEBHOOK_URL, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(record) });
        status.crm = r.ok ? 'sent' : `failed_${r.status}`;
      } catch {
        status.crm = 'failed';
      }
    }

    // 3) Conversions API Lead event, same event_id as the page's pixel.
    if (route.lead_event !== false && env.META_PIXEL_ID && env.META_CAPI_TOKEN) {
      const event = {
        event_name: ev.name, // the same name the browser is told to use
        event_time: Math.floor(t / 1000),
        event_id: eventId,
        action_source: 'website',
        event_source_url: record.page_url || undefined,
        user_data: buildUserData({ lead: record.lead, ip, userAgent, fbc, fbp }, env.DEFAULT_COUNTRY_CODE ?? '1'),
      };
      if (ev.value !== null) event.custom_data = { value: ev.value, currency: ev.currency };
      const payload = { data: [event], access_token: env.META_CAPI_TOKEN }; // the key goes in the body, never in the web address
      if (testMode) payload.test_event_code = testCode; // beside `data`, only in test mode
      try {
        const r = await fetchFn(`https://graph.facebook.com/${GRAPH_VERSION}/${env.META_PIXEL_ID}/events`, {
          method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(payload),
        });
        const out = await r.json().catch(() => ({}));
        status.capi = r.ok ? 'sent' : 'failed';
        if (!r.ok) status.capi_error = clip((out.error && out.error.message) || `http_${r.status}`, 300);
        if (out.fbtrace_id) status.fbtrace_id = out.fbtrace_id;
      } catch (err) {
        status.capi = 'failed';
        status.capi_error = clip(err && err.message, 300);
      }
    }

    status.notice = await sendNotice({ record, route, env, fetchFn }); // after the save, so a failed notice never loses a lead

    try {
      await put(`leads/${day}/${eventId}.status.json`, JSON.stringify(status, null, 2), { access: 'private', contentType: 'application/json', addRandomSuffix: false });
    } catch (err) {
      log('status_save_failed', String(err && err.message));
    }
    return json(200, { ok: true, event_id: eventId, capi: status.capi, redirect, fire_lead: route.lead_event !== false, event_name: ev.name, value: ev.value, currency: ev.currency });
  };
}
