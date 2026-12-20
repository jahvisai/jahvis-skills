import { makeLogin } from './_lib/handlers.js';

const login = makeLogin({ env: process.env });
// The host calls fetch(request). A plain default function would be treated as an older (req, res) handler.
export default { fetch: login };
