import { makeAnswers } from './_lib/handlers.js';
import { makeNotifier } from './_lib/notify.js';
import { blobStore } from './_lib/store.js';
import plan from './_plan-data.js';

const route = makeAnswers({ env: process.env, plan, store: blobStore(), notify: makeNotifier({ env: process.env }) });
// The host calls fetch(request). A plain default function would be treated as an older (req, res) handler.
export default { fetch: route };
