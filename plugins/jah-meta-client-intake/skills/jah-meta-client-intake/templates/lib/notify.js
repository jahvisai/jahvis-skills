// An optional short notice to YOUR inbox or Slack when a client sends the form. The answers are already saved before this runs.
// It carries counts only, never the client's answers. Turn it on with environment variables on the host. Set one way, both, or none:
//   Slack: NOTICE_SLACK_WEBHOOK
//   Email: RESEND_API_KEY, NOTICE_EMAIL_FROM, NOTICE_EMAIL_TO
export const NOTICE_TIMEOUT_MS = 4000;

export function noticeText(n) {
  return {
    subject: `${n.test ? '[TEST] ' : ''}Intake form sent: ${n.client_key}`,
    text: [`${n.answers} answers, ${n.edits} suggested edits, ${n.files} files.`, `Saved as ${n.ref}.`, 'Import the answers to read them.'].join('\n'),
  };
}

const slackSafe = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// Never throws. Returns what happened, for the server log and the tests.
export function makeNotifier({ env, send = fetch, timeoutMs = NOTICE_TIMEOUT_MS }) {
  async function post(url, headers, body) {
    const res = await send(url, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body), signal: AbortSignal.timeout(timeoutMs) });
    if (!res.ok) throw new Error(`status ${res.status}`);
  }
  return async function notify(note) {
    const { subject, text } = noticeText(note);
    const ways = [];
    if (String(env.NOTICE_SLACK_WEBHOOK || '').startsWith('https://hooks.slack.com/')) {
      ways.push(['slack', post(env.NOTICE_SLACK_WEBHOOK, {}, { text: slackSafe(`${subject}\n${text}`) })]);
    }
    if (env.RESEND_API_KEY && env.NOTICE_EMAIL_FROM && env.NOTICE_EMAIL_TO) {
      ways.push(['email', post('https://api.resend.com/emails', { authorization: `Bearer ${env.RESEND_API_KEY}` },
        { from: env.NOTICE_EMAIL_FROM, to: [env.NOTICE_EMAIL_TO], subject, text })]);
    }
    const done = await Promise.allSettled(ways.map((w) => w[1]));
    const out = { sent: [], failed: [] };
    done.forEach((d, i) => out[d.status === 'fulfilled' ? 'sent' : 'failed'].push(ways[i][0]));
    if (out.failed.length) console.error(`notice failed (the answers are saved): ${out.failed.join(', ')}`);
    return out;
  };
}
