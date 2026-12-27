// advertiser.json first, an old client.json as the fallback, and the staged folder layout. No database, no network.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { run, tmp, copyClient, readJson, writeJson, EXAMPLE } from './helpers.mjs';

const KEY = 'north-loop-yoga';
const JSON_FILES = ['kpis.json', 'brief.json', 'launch-sheet.json', 'launch/ad-package.json', 'tracking/proof.json', 'reference/numbers.json'];

function retag(dir) {
  for (const f of JSON_FILES) {
    const file = path.join(dir, f);
    if (fs.existsSync(file)) fs.writeFileSync(file, fs.readFileSync(file, 'utf8').replaceAll('bright-smile', KEY));
  }
}

function ownFlat() {
  const dir = copyClient(tmp());
  fs.rmSync(path.join(dir, 'client.json'));
  writeJson(path.join(dir, 'advertiser.json'), { schema: 1, type: 'own', key: KEY, name: 'North Loop Yoga Club', business_type: 'creator, community or membership' });
  retag(dir);
  return dir;
}

test('an own-business advertiser.json syncs under its own key, with no client.json', async () => {
  const dir = ownFlat();
  const v = await run(['validate', '--folder', dir]);
  assert.equal(v.code, 0, v.all);
  assert.match(v.stdout, new RegExp(`Checked "${KEY}" \\(advertiser\\.json\\)`));
  const out = tmp();
  const b = await run(['bundle', '--folder', dir, '--out', out]);
  assert.equal(b.code, 0, b.all);
  const bundle = readJson(path.join(out, `${KEY}-bundle.json`));
  assert.equal(bundle.client_key, KEY);
  assert.equal(bundle.tables.ad_ideas.length, 6);
  assert.equal(bundle.tables.clients[0].profile.type, 'own');
  assert.equal(bundle.tables.clients[0].profile._source, undefined);
});

test('advertiser.json wins over an old client.json in the same folder', async () => {
  const dir = ownFlat();
  writeJson(path.join(dir, 'client.json'), readJson(path.join(EXAMPLE, 'client.json')));
  const v = await run(['validate', '--client', dir]);
  assert.equal(v.code, 0, v.all);
  assert.match(v.stdout, new RegExp(`Checked "${KEY}"`));
});

test('advertiser.json may name its key as client_key', async () => {
  const dir = ownFlat();
  writeJson(path.join(dir, 'advertiser.json'), { type: 'client', client_key: KEY, name: 'North Loop Yoga Club' });
  const v = await run(['validate', '--folder', dir]);
  assert.equal(v.code, 0, v.all);
  assert.match(v.stdout, new RegExp(`Checked "${KEY}"`));
});

test('an old folder with only client.json still works as before', async () => {
  const v = await run(['validate', '--client', copyClient(tmp())]);
  assert.equal(v.code, 0, v.all);
  assert.match(v.stdout, /Checked "bright-smile" \(client\.json\)/);
});

test('a staged folder is read from its stage homes, kpis.json in 1-research included', async () => {
  const root = tmp();
  const ads = path.join(root, 'marketing', 'ads');
  const src = ownFlat();
  const put = (from, to) => { const t = path.join(ads, to); fs.mkdirSync(path.dirname(t), { recursive: true }); fs.cpSync(path.join(src, from), t, { recursive: true }); };
  put('advertiser.json', 'advertiser.json');
  put('kpis.json', '1-research/kpis.json');
  put('research/ranked.json', '1-research/ranked.json');
  put('research/ads-raw.json', '1-research/ads-raw.json');
  put('reference/numbers.json', '1-research/account/numbers.json');
  put('brief.json', '2-creative/2026-12-01-first-test/brief.json');
  put('launch-sheet.json', '3-launches/launch-sheet.json');
  put('launch/ad-package.json', '3-launches/ad-package.json');
  put('tracking/proof.json', '3-launches/tracking/proof.json');
  put('reports', '4-reports');
  put('change-log.md', '4-reports/change-log.md');
  put('decisions', 'decisions');
  const out = tmp();
  const b = await run(['bundle', '--folder', root, '--out', out]);
  assert.equal(b.code, 0, b.all);
  assert.doesNotMatch(b.stdout, /No data[^\n]*kpis\.json/);
  const bundle = readJson(path.join(out, `${KEY}-bundle.json`));
  assert.equal(bundle.tables.kpi_targets.length, 1);
  assert.equal(bundle.tables.ad_ideas.length, 6);
  assert.equal(bundle.tables.reports.length, 2);
  assert.ok(bundle.tables.change_log.length > 0);
});

test('no facts file names both files and the setup skill', async () => {
  const empty = tmp();
  const r = await run(['validate', '--folder', empty]);
  assert.equal(r.code, 1);
  assert.match(r.stderr, /No advertiser\.json \(or old client\.json\)/);
  assert.match(r.stderr, /jah-meta-client-intake/);
  assert.doesNotMatch(r.stderr, /the intake skill/);
});
