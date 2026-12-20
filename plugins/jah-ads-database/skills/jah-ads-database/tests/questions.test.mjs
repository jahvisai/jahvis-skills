// The four ready questions, run on a made-up data set of 2 clients. The data goes in through the real commands
// (sync, pull-days with a fake Meta, leads). The expected answers below were worked out by hand.
//
// bright-smile (USD). Goal: lead. Targets: 25 each lead, 40 at most, valid from 2026-12-01.
//   ad "new-patient-99 | static | v1" (idea new-patient-99)
//     week of 12-07: 12-08 spend 100 leads 4, 12-09 spend 100 leads 6      -> 200 spend, 10 leads
//     week of 12-14: 12-15 spend 150 leads 5, 12-16 spend 150 leads 5      -> 300 spend, 10 leads
//   ad "saturday-open | static | v1" (idea saturday-open)
//     week of 12-07: 12-08 spend 60 leads 0, 12-10 spend 40 leads 0        -> 100 spend, 0 leads
//     week of 12-14: 12-15 spend 50 leads 0                                -> 50 spend, 0 leads
//   ad "Untracked ad" (not on the launch sheet): 12-17 spend 30, Meta sent no result data (empty, not 0)
//   Week totals: 12-07: spend 300, leads 10, cost 30.00. 12-14: spend 380, leads 10, 1 row with no data, cost 38.00.
//   Against 25 / 40: both weeks "above target".
//   Own records (CSV): 8 leads dated in the week of 12-07, 12 leads in the week of 12-14.
// harbor-yoga (EUR). Goal: lead. Targets: 50 each lead, 55 at most, valid from 2026-12-15 (so none applies to the week of 12-07).
//   ad "i1 | static | v1" (idea i1): 12-09 spend 90 leads 3, 12-10 spend 90 leads 3, 12-16 spend 200 leads 4
//   ad "No idea ad": 12-17 spend 100 leads 1
//   Week totals: 12-07: spend 180, leads 6, cost 30.00, "no target saved". 12-14: spend 300, leads 5, cost 60.00, "over the maximum".
//   Own records: 5 leads in the week of 12-07, none saved for the week of 12-14.
//
// 1 cost_per_result_by_week: the 4 week rows above.
// 2 spend_with_no_results: only bright-smile "saturday-open" (150 spend). The untracked ad has no result data, so it is left out.
// 3 best_idea_by_cost_per_lead (10+ leads): new-patient-99 500/20 = 25.00, then i1 380/10 = 38.00. saturday-open has 0 leads: out.
// 4 meta_leads_vs_own_records: bright-smile 12-07 meta 10 own 8 gap 2; 12-14 meta 10 own 12 gap -2;
//                              harbor-yoga 12-07 meta 6 own 5 gap 1; 12-14 meta 5 own no data.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { run, withDb, tmp, copyClient, writeJson, readJson, startMeta, insightRow, EXAMPLE, META_TOKEN } from './helpers.mjs';

function leadsCsv(prefix, days) {
  return 'record id,date,utm_content,status\n' + days.map((d, i) => `${prefix}-${i + 1},${d},ad,new`).join('\n') + '\n';
}

test('the 4 ready questions give the hand-checked answers on 2 clients', async () => withDb(async (d) => {
  const root = tmp();
  // client 1: the finished example folder, with its targets valid from 2026-12-01
  const a = copyClient(path.join(root, 'bright-smile'));
  writeJson(path.join(a, 'kpis.json'), { ...readJson(path.join(a, 'kpis.json')), built: '2026-12-01' });
  fs.writeFileSync(path.join(a, '.env'), `META_ACCESS_TOKEN=${META_TOKEN}\nMETA_AD_ACCOUNT_ID=act_111\n`);
  // client 2: a small folder with real file shapes
  const b = path.join(root, 'harbor-yoga');
  fs.mkdirSync(b);
  writeJson(path.join(b, 'client.json'), { client_key: 'harbor-yoga', name: 'Harbor Yoga', website: 'https://harbor.example', goal: { result: 'lead', monthly_target: 20 } });
  writeJson(path.join(b, 'kpis.json'), { client_key: 'harbor-yoga', built: '2026-12-15', goal_event: 'lead', target_cost_per_result: 50, max_cost_per_result: 55, benchmarks: [], rules: { stop_base_multiple: 5 } });
  const brief = readJson(path.join(EXAMPLE, 'brief.json'));
  writeJson(path.join(b, 'brief.json'), { client_key: 'harbor-yoga', built: '2026-12-10', offer_score: { total: 3, weakest: 'proof' }, ideas: [{ ...brief.ideas[0], id: 'i1', name: 'Free first class' }] });
  writeJson(path.join(b, 'launch-sheet.json'), [{ ad_name: 'i1 | static | v1', idea: 'i1', format: 'static', cta: 'SIGN_UP', url: 'https://harbor.example', utm: {}, approved: true }]);
  fs.writeFileSync(path.join(b, '.env'), `META_ACCESS_TOKEN=${META_TOKEN}\nMETA_AD_ACCOUNT_ID=act_222\n`);

  const rowsA = [
    insightRow('a1', 'new-patient-99 | static | v1', '2026-12-08', 100, 4), insightRow('a1', 'new-patient-99 | static | v1', '2026-12-09', 100, 6),
    insightRow('a1', 'new-patient-99 | static | v1', '2026-12-15', 150, 5), insightRow('a1', 'new-patient-99 | static | v1', '2026-12-16', 150, 5),
    insightRow('a2', 'saturday-open | static | v1', '2026-12-08', 60, 0), insightRow('a2', 'saturday-open | static | v1', '2026-12-10', 40, 0),
    insightRow('a2', 'saturday-open | static | v1', '2026-12-15', 50, 0),
    insightRow('a3', 'Untracked ad', '2026-12-17', 30, null),
  ];
  const rowsB = [
    insightRow('b1', 'i1 | static | v1', '2026-12-09', 90, 3), insightRow('b1', 'i1 | static | v1', '2026-12-10', 90, 3),
    insightRow('b1', 'i1 | static | v1', '2026-12-16', 200, 4), insightRow('b2', 'No idea ad', '2026-12-17', 100, 1),
  ];
  const meta = await startMeta((req, url) => {
    const acct = /act_(\d+)/.exec(url.pathname)?.[1];
    if (!acct) return [404, {}];
    if (url.pathname.endsWith('/insights')) return [200, { data: acct === '111' ? rowsA : rowsB }];
    return acct === '111' ? [200, { id: 'act_111', currency: 'USD', timezone_name: 'America/New_York' }] : [200, { id: 'act_222', currency: 'EUR', timezone_name: 'Europe/London' }];
  });
  try {
    const env = { DATABASE_URL: d.url, META_API_BASE: meta.base, ADS_DB_TODAY: '2026-12-21' };
    for (const args of [['init'], ['sync', '--client', a], ['sync', '--client', b],
      ['pull-days', '--client', a, '--days', '14'], ['pull-days', '--client', b, '--days', '14']]) {
      const r = await run(args, { env });
      assert.equal(r.code, 0, args.join(' ') + '\n' + r.all);
    }
    const w1 = ['2026-12-07', '2026-12-08', '2026-12-09', '2026-12-10', '2026-12-10', '2026-12-11', '2026-12-12', '2026-12-13'];
    const w2 = ['2026-12-14', '2026-12-15', '2026-12-15', '2026-12-16', '2026-12-17', '2026-12-18', '2026-12-19', '2026-12-20', '2026-12-14', '2026-12-15', '2026-12-16', '2026-12-17'];
    fs.writeFileSync(path.join(root, 'a.csv'), leadsCsv('a', [...w1, ...w2]));
    fs.writeFileSync(path.join(root, 'b.csv'), leadsCsv('b', ['2026-12-08', '2026-12-09', '2026-12-10', '2026-12-11', '2026-12-12']));
    assert.equal((await run(['leads', '--client', a, '--csv', path.join(root, 'a.csv')], { env })).code, 0);
    assert.equal((await run(['leads', '--client', b, '--csv', path.join(root, 'b.csv')], { env })).code, 0);

    const ask = async (name) => {
      const r = await run(['query', '--question', name, '--format', 'json'], { env });
      assert.equal(r.code, 0, r.all);
      return JSON.parse(r.stdout);
    };
    const pick = (rows, keys) => rows.map((r) => Object.fromEntries(keys.map((k) => [k, /^(spend|results|cost_per_result|target|maximum|leads|cost_per_lead|meta_leads|own_leads|gap|rows_with_no_result_data|days_with_no_result_data|ads)$/.test(k) && r[k] !== null ? Number(r[k]) : r[k]])));

    assert.deepEqual(pick(await ask('cost_per_result_by_week'), ['client_key', 'week_start', 'currency', 'spend', 'results', 'cost_per_result', 'target', 'maximum', 'against_target', 'rows_with_no_result_data']), [
      { client_key: 'bright-smile', week_start: '2026-12-07', currency: 'USD', spend: 300, results: 10, cost_per_result: 30, target: 25, maximum: 40, against_target: 'above target', rows_with_no_result_data: 0 },
      { client_key: 'bright-smile', week_start: '2026-12-14', currency: 'USD', spend: 380, results: 10, cost_per_result: 38, target: 25, maximum: 40, against_target: 'above target', rows_with_no_result_data: 1 },
      { client_key: 'harbor-yoga', week_start: '2026-12-07', currency: 'EUR', spend: 180, results: 6, cost_per_result: 30, target: null, maximum: null, against_target: 'no target saved', rows_with_no_result_data: 0 },
      { client_key: 'harbor-yoga', week_start: '2026-12-14', currency: 'EUR', spend: 300, results: 5, cost_per_result: 60, target: 50, maximum: 55, against_target: 'over the maximum', rows_with_no_result_data: 0 },
    ]);

    assert.deepEqual(pick(await ask('spend_with_no_results'), ['client_key', 'ad_name', 'spend', 'results', 'first_day', 'last_day', 'days_with_no_result_data']), [
      { client_key: 'bright-smile', ad_name: 'saturday-open | static | v1', spend: 150, results: 0, first_day: '2026-12-08', last_day: '2026-12-15', days_with_no_result_data: 0 },
    ]);

    assert.deepEqual(pick(await ask('best_idea_by_cost_per_lead'), ['client_key', 'idea_id', 'idea', 'ads', 'spend', 'leads', 'cost_per_lead']), [
      { client_key: 'bright-smile', idea_id: 'new-patient-99', idea: 'New patient special', ads: 1, spend: 500, leads: 20, cost_per_lead: 25 },
      { client_key: 'harbor-yoga', idea_id: 'i1', idea: 'Free first class', ads: 1, spend: 380, leads: 10, cost_per_lead: 38 },
    ]);

    assert.deepEqual(pick(await ask('meta_leads_vs_own_records'), ['client_key', 'week_start', 'meta_leads', 'own_leads', 'gap']), [
      { client_key: 'bright-smile', week_start: '2026-12-07', meta_leads: 10, own_leads: 8, gap: 2 },
      { client_key: 'bright-smile', week_start: '2026-12-14', meta_leads: 10, own_leads: 12, gap: -2 },
      { client_key: 'harbor-yoga', week_start: '2026-12-07', meta_leads: 6, own_leads: 5, gap: 1 },
      { client_key: 'harbor-yoga', week_start: '2026-12-14', meta_leads: 5, own_leads: null, gap: null },
    ]);

    // the plain-text table shows "no data" for an empty number, never 0
    const table = await run(['query', '--question', 'meta_leads_vs_own_records'], { env });
    assert.match(table.stdout, /harbor-yoga\s+2026-12-14\s+5\s+no data\s+no data/);
  } finally { await meta.stop(); }
}));
