import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { makeMedia } from './_lib/handlers.js';
import plan from './_plan-data.js';

const route = makeMedia({ env: process.env, plan, read: (name) => readFile(path.join(process.cwd(), 'private-media', name)) });
// The host calls fetch(request). A plain default function would be treated as an older (req, res) handler.
export default { fetch: route };
