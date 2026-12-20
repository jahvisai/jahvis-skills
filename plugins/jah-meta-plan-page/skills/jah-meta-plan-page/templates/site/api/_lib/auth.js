import { createHash, createHmac, timingSafeEqual } from 'node:crypto';

export const COOKIE = 'plan_session';
export const TTL_SECONDS = 60 * 60 * 24 * 7;

function digest(value) {
  return createHash('sha256').update(String(value)).digest();
}

// Compare two strings without leaking where they differ.
export function safeEqual(a, b) {
  return timingSafeEqual(digest(a), digest(b));
}

export function makeToken(secret, nowMs) {
  const exp = Math.floor(nowMs / 1000) + TTL_SECONDS;
  const mac = createHmac('sha256', secret).update(String(exp)).digest('hex');
  return `${exp}.${mac}`;
}

export function verifyToken(secret, token, nowMs) {
  if (!secret || !token || typeof token !== 'string') return false;
  const [exp, mac] = token.split('.');
  if (!exp || !mac || !/^\d+$/.test(exp)) return false;
  if (Number(exp) < Math.floor(nowMs / 1000)) return false;
  const want = createHmac('sha256', secret).update(exp).digest('hex');
  return safeEqual(mac, want);
}

export function readCookie(header, name) {
  for (const part of String(header || '').split(';')) {
    const i = part.indexOf('=');
    if (i > -1 && part.slice(0, i).trim() === name) return part.slice(i + 1).trim();
  }
  return '';
}

export function sessionCookie(token) {
  return `${COOKIE}=${token}; HttpOnly; Secure; SameSite=Strict; Path=/; Max-Age=${TTL_SECONDS}`;
}

export function isSignedIn(request, env, nowMs) {
  const token = readCookie(request.headers.get('cookie'), COOKIE);
  return verifyToken(env.PLAN_SECRET, token, nowMs);
}
