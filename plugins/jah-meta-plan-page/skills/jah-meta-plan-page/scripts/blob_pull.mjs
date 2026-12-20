// Prints every saved answer from the private store as {"records":[...]}. Run by export_answers.py, inside plan/site.
import { createRequire } from 'node:module';
import path from 'node:path';

// The package is installed in plan/site, not beside this script, so look for it there.
const { list, get } = createRequire(path.join(process.cwd(), 'package.json'))('@vercel/blob');

const records = [];
let cursor;
do {
  const page = await list({ prefix: 'answers/', cursor });
  for (const b of page.blobs) {
    const file = await get(b.pathname, { access: 'private', useCache: false });
    if (!file || file.statusCode !== 200) throw new Error(`could not read ${b.pathname}`);
    records.push(JSON.parse(await new Response(file.stream).text()));
  }
  cursor = page.hasMore === false ? undefined : page.cursor;
} while (cursor);
console.log(JSON.stringify({ records }));
