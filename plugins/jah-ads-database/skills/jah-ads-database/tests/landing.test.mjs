import { test } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { run, withDb, q, SKILL, EXAMPLE } from './helpers.mjs';

// The optional step: the landing page's save function also writes the lead's tags to the same database.
test('optional landing page step: tags are saved, a name, email and phone are not', async () => withDb(async (d) => {
  const env = { DATABASE_URL: d.url };
  await run(['init'], { env });
  await run(['sync', '--client', EXAMPLE], { env });
  process.env.DATABASE_URL = d.url;
  process.env.ADS_DB_CLIENT_KEY = 'bright-smile';
  const mod = await import(path.join(SKILL, 'templates', 'save-to-ads-db.example.mjs'));
  const saved = [];
  const fakePut = async (pathname, body) => { saved.push(pathname); return { url: 'blob://x' }; };
  const record = {
    event_id: 'evt-0001-abcd', created_at: '2026-12-08T15:30:00.000Z', test_mode: false,
    lead: { name: 'Jane Doe', email: 'jane@example.com', phone: '555 123 4567' }, consent: { given: true, text: 'ok' },
    utm_source: 'meta', utm_campaign: 'bright-smile-lead', utm_term: 'broad-us', utm_content: 'new-patient-99 | static | v1',
    fbclid: 'FBCLID1', fbc: 'fb.1.1.FBCLID1', fbp: 'fb.1.2.3', page_url: 'https://brightsmile.example/new-patient',
  };
  try {
    const put = mod.withAdsDb(fakePut);
    await put('leads/2026-12-08/evt-0001-abcd.json', JSON.stringify(record), { access: 'private' });
    await put('leads/2026-12-08/evt-0001-abcd.json', JSON.stringify(record), { access: 'private' }); // a double click
    await put('leads/2026-12-08/test.json', JSON.stringify({ ...record, event_id: 'evt-test', test_mode: true }), {});
    assert.equal(saved.length, 3, 'the lead file is always saved first');
    const rows = await q(d.db, `select * from leads`);
    assert.equal(rows.length, 1, 'a double click and a test lead add nothing');
    assert.equal(rows[0].record_id, 'evt-0001-abcd');
    assert.equal(rows[0].ad_name, 'new-patient-99 | static | v1');
    assert.equal(rows[0].click_id, 'FBCLID1');
    assert.equal(rows[0].status, 'new');
    const dump = JSON.stringify(rows[0]) + JSON.stringify(await q(d.db, `select row_to_json(l)::text j from leads l`));
    assert.ok(!/jane|555|example\.com/i.test(dump), 'no name, email or phone in the database row');
    // a database failure never loses the lead
    const failing = mod.withAdsDb(fakePut, { query: async () => { throw new Error('database is down'); } });
    const res = await failing('leads/x.json', JSON.stringify({ ...record, event_id: 'evt-0002' }), {});
    assert.deepEqual(res, { url: 'blob://x' });
  } finally { await mod.closePool(); delete process.env.DATABASE_URL; }
}));
