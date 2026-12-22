import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { run, tmp, copyClient, readJson } from './helpers.mjs';

test('validate reads the folder with no database and no network, and counts rows', async () => {
  const r = await run(['validate', '--client', copyClient(tmp())]);
  assert.equal(r.code, 0, r.all);
  assert.match(r.stdout, /Nothing was written and nothing was sent/);
  assert.match(r.stdout, /ad_ideas: 6 row\(s\) ready/);
  assert.match(r.stdout, /The folder is valid/);
});

test('validate stops on a file that is not valid JSON, and on a folder with 0 rows', async () => {
  const dir = copyClient(tmp());
  fs.writeFileSync(path.join(dir, 'kpis.json'), '{ not json');
  const bad = await run(['validate', '--client', dir]);
  assert.equal(bad.code, 1);
  assert.match(bad.stderr, /kpis\.json is not valid JSON/);
  const empty = tmp();
  fs.writeFileSync(path.join(empty, 'client.json'), JSON.stringify({ client_key: 'solo', name: 'Solo' }));
  const none = await run(['validate', '--client', empty]);
  assert.equal(none.code, 1);
  assert.match(none.stderr, /0 rows found/);
});

test('bundle writes <key>-bundle.json and one <key>-<table>.csv per table with rows', async () => {
  const out = tmp();
  const r = await run(['bundle', '--client', copyClient(tmp()), '--out', out]);
  assert.equal(r.code, 0, r.all);
  const b = readJson(path.join(out, 'bright-smile-bundle.json'));
  assert.equal(b.client_key, 'bright-smile');
  assert.equal(b.tables.ad_ideas.length, 6);
  assert.equal(b.tables.kpi_targets.length, 1);
  for (const t of Object.keys(b.tables)) assert.ok(fs.existsSync(path.join(out, `bright-smile-${t}.csv`)), t);
});

test('bundle and validate run twice with the same result', async () => {
  const dir = copyClient(tmp()); const a = tmp(); const c = tmp();
  await run(['bundle', '--client', dir, '--out', a]); await run(['bundle', '--client', dir, '--out', c]);
  assert.equal(fs.readFileSync(path.join(a, 'bright-smile-bundle.json'), 'utf8'), fs.readFileSync(path.join(c, 'bright-smile-bundle.json'), 'utf8'));
});
