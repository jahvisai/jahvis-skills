// The one Vercel function. It saves the lead to a private Blob store, then tells Meta and (optionally) the business.
import { readFileSync } from 'node:fs';
import { put } from '@vercel/blob';
import { createHandler } from '../lib/lead.js';

const routing = JSON.parse(readFileSync(new URL('../lib/routing.json', import.meta.url), 'utf8'));
export default createHandler({ put, routing, log: (what, why) => console.error(what, why) });
