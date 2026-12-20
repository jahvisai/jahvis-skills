// OPTIONAL. This is not part of the lesson steps. Copy it into your landing page project as lib/save-to-ads-db.mjs
// only if you want each new lead's tags to land in the ads database the moment the form is sent.
//
// What it saves: the record id, the date, the ad tags (campaign, ad set, ad), the click id and "new".
// What it never saves: a name, an email or a phone number. Those stay in the lead file and in your client's CRM.
//
// Setup, once:
//   1. In your landing page project run: npm install pg
//   2. In the Vercel dashboard open the Storage tab, open your database, then Projects --> Connect Project, and pick
//      the landing page project. That adds DATABASE_URL to it.
//   3. Add one setting to the landing page project: ADS_DB_CLIENT_KEY = the client_key from client.json.
//   4. In api/lead.js, wrap the save step (the lead is still saved first; a database failure never loses a lead):
//
//        import { put } from '@vercel/blob';
//        import { createHandler } from '../lib/lead.js';
//        import { withAdsDb } from '../lib/save-to-ads-db.mjs';
//        export default createHandler({ put: withAdsDb(put), log: (what, why) => console.error(what, why) });
//
// To see the lead next to Meta's count later, make your CRM export keep this record id (the event_id) in its id column,
// so the same lead is not counted twice when you import the CSV.
import pg from 'pg';

let pool;
const getPool = () => (pool ??= new pg.Pool({ connectionString: process.env.DATABASE_URL, max: 1 }));
export const closePool = async () => { if (pool) { await pool.end(); pool = undefined; } };

const clip = (v, n) => String(v ?? '').slice(0, n) || null;

// `record` is the object lib/lead.js saves. Only tags are read from it.
export async function saveLeadTags(record, { clientKey = process.env.ADS_DB_CLIENT_KEY, query } = {}) {
  if (!clientKey) throw new Error('ADS_DB_CLIENT_KEY is not set');
  const run = query || ((text, values) => getPool().query(text, values));
  await run(
    `INSERT INTO leads (client_key, record_id, lead_date, campaign, ad_set, ad_name, click_id, fbc, fbp, status)
     VALUES ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'new')
     ON CONFLICT (client_key, record_id) DO NOTHING`,
    [clientKey, clip(record.event_id, 200), String(record.created_at).slice(0, 10), clip(record.utm_campaign, 300),
      clip(record.utm_term, 300), clip(record.utm_content, 500), clip(record.fbclid, 300), clip(record.fbc, 300), clip(record.fbp, 300)],
  );
}

// Wraps the `put` that api/lead.js passes to the handler. The lead file is saved first. Then the tags go to the database.
// A test lead (test_mode true) is not saved to the database.
export function withAdsDb(put, options = {}) {
  return async (pathname, body, putOptions) => {
    const result = await put(pathname, body, putOptions);
    try {
      const record = JSON.parse(body);
      if (!record.test_mode) await saveLeadTags(record, options);
    } catch (err) {
      console.error('ads database save failed:', err && err.message ? String(err.message).slice(0, 120) : 'unknown');
    }
    return result;
  };
}
