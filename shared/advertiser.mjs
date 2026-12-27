// The one place a Node ad skill reads an advertiser's facts from. Same rules as shared/advertiser.py:
// advertiser.json first, then an old client.json; the staged layout (marketing/ads with 1-research ...) or a flat folder.
// This file is a generated copy. Edit shared/advertiser.mjs in the jahvis-skills repo, then run tools/sync_shared.py.
import fs from 'node:fs';
import path from 'node:path';

export const FACT_FILES = ['advertiser.json', 'client.json'];
const STAGED_HOMES = [
  ['research.md', '1-research/research.md'], ['research/', '1-research/'], ['picked.md', '1-research/picked.md'],
  ['kpis.json', '1-research/kpis.json'], ['kpis.md', '1-research/kpis.md'], ['reference/', '1-research/account/'],
  ['ad-strategy-reference.md', '1-research/ad-strategy-reference.md'],
  ['brief.json', '2-creative/<batch>/brief.json'], ['brief.md', '2-creative/<batch>/brief.md'],
  ['creative/', '2-creative/<batch>/drafts/'], ['plan/', '2-creative/<batch>/plan/'], ['landing/', '2-creative/<batch>/landing/'],
  ['launch-sheet.json', '3-launches/launch-sheet.json'], ['launch/', '3-launches/'], ['tracking/', '3-launches/tracking/'],
  ['change-log.md', '4-reports/change-log.md'], ['reports/', '4-reports/'],
];
const DATED = /^\d{4}-\d{2}-\d{2}-[a-z0-9][a-z0-9-]*$/;
const isDir = (p) => { try { return fs.statSync(p).isDirectory(); } catch { return false; } };
const isFile = (p) => { try { return fs.statSync(p).isFile(); } catch { return false; } };

export function locate(folder) {
  const start = path.resolve(folder);
  const cands = [path.join(start, 'marketing', 'ads'), start];
  let up = start;
  for (let i = 0; i < 3; i++) { up = path.dirname(up); cands.push(up); }
  let ads = null;
  for (const name of FACT_FILES) {
    ads = cands.find((c) => isFile(path.join(c, name))) || null;
    if (ads) break;
  }
  if (!ads) ads = isDir(cands[0]) ? cands[0] : start;
  const kind = FACT_FILES.find((n) => isFile(path.join(ads, n))) || '';
  const staged = isDir(path.join(ads, '1-research')) || isDir(path.join(ads, '2-creative'));
  return { start, ads, layout: staged ? 'staged' : 'flat', factsKind: kind, factsFile: kind ? path.join(ads, kind) : null };
}

export function batchDir(ws) {
  const base = path.join(ws.ads, '2-creative');
  const want = process.env.ADS_BATCH || '';
  if (want) return path.join(base, want);
  const found = isDir(base) ? fs.readdirSync(base).filter((n) => DATED.test(n) && isDir(path.join(base, n))).sort() : [];
  return found.length ? path.join(base, found[found.length - 1]) : path.join(base, new Date().toISOString().slice(0, 10) + '-batch');
}

// The home of a file. Give the flat path, for example "kpis.json" or "reports/2026-01-05/numbers.json".
export function fileOf(ws, rel) {
  if (ws.layout !== 'staged') return path.join(ws.ads, rel);
  for (const [old, home] of STAGED_HOMES) {
    const dir = old.endsWith('/');
    if (rel === old || rel === old.replace(/\/$/, '') || (dir && rel.startsWith(old))) {
      const rest = dir && rel.startsWith(old) ? rel.slice(old.length) : '';
      const target = home.replace('2-creative/<batch>', path.relative(ws.ads, batchDir(ws)));
      return path.join(ws.ads, target, rest);
    }
  }
  return path.join(ws.ads, rel);
}

// The facts, in the old client.json shape plus type and key. Returns null when there is no facts file.
export function load(folder) {
  const ws = folder && folder.ads ? folder : locate(folder);
  if (!ws.factsFile) return null;
  const raw = JSON.parse(fs.readFileSync(ws.factsFile, 'utf8'));
  if (!raw || typeof raw !== 'object' || Array.isArray(raw)) throw new Error(`${ws.factsKind} must be a JSON object`);
  const slug = String(raw.name || '').toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  const key = raw.key || raw.client_key || slug;
  const type = raw.type || (ws.factsKind === 'client.json' ? 'client' : 'own');
  return { ...raw, type, key, client_key: key, _source: ws.factsKind };
}
