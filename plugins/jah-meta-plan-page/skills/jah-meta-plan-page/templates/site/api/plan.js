import { makePlan } from './_lib/handlers.js';
import plan from './_plan-data.js';

const route = makePlan({ env: process.env, plan });
// The host calls fetch(request). A plain default function would be treated as an older (req, res) handler.
export default { fetch: route };
