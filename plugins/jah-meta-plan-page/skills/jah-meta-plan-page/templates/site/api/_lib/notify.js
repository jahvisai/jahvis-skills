// An optional short notice to YOUR inbox or Slack when the client answers. The answer is already saved before this runs.
// Turn it on with environment variables on the host. Set one way, both ways, or none:
//   Slack: NOTICE_SLACK_WEBHOOK
//   Email: RESEND_API_KEY, NOTICE_EMAIL_FROM, NOTICE_EMAIL_TO
export const NOTICE_TIMEOUT_MS = 4000;

const CHOICE = { yes: 'Yes', change: 'Change it', no: 'No' };
const cut = (v, n) => String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, n);

function line(item, plan) {
  if (item.type === 'idea') {
    const idea = plan.ideas.find((i) => i.id === item.id);
    return `${CHOICE[item.choice]}: ad "${cut(idea ? idea.title : item.id, 80)}"${item.note ? `. Note: ${cut(item.note, 300)}` : ''}`;
  }
  if (item.type === 'question') {
    const q = (plan.questions || []).find((x) => x.id === item.id);
    return `Answer to "${cut(q ? q.question : item.id, 120)}": ${cut(item.text, 300)}`;
  }
  if (item.type === 'comment') return `Comment on ${item.section}: ${cut(item.text, 300)}`;
  return `APPROVED the plan: ${cut(item.name, 120)}`;
}

export function noticeText(record, plan) {
  const items = record.type === 'batch' ? record.items : [record];
  const who = record.type === 'approve' ? record.name : record.by;
  const subject = `${record.test ? '[TEST] ' : ''}${cut(plan.title, 80)}: ${record.type === 'approve' ? 'plan approved' : 'new answer'}`;
  const shown = items.slice(0, 12).map((i) => `- ${line(i, plan)}`);
  if (items.length > 12) shown.push(`- and ${items.length - 12} more`);
  return { subject, text: [`From: ${who || 'name not given'}`, ...shown, 'Export the answers to see everything.'].join('\n') };
}

const slackSafe = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

// Never throws. Returns what happened, for the server log and the tests.
export function makeNotifier({ env, send = fetch, timeoutMs = NOTICE_TIMEOUT_MS }) {
  async function post(url, headers, body) {
    const res = await send(url, { method: 'POST', headers: { 'content-type': 'application/json', ...headers }, body: JSON.stringify(body), signal: AbortSignal.timeout(timeoutMs) });
    if (!res.ok) throw new Error(`status ${res.status}`);
  }
  return async function notify(record, plan) {
    // A plain Yes is saved but sends nothing: 8 ads would mean 8 messages. A Yes with a note still sends.
    if (record.type === 'idea' && record.choice === 'yes' && !String(record.note || '').trim()) return { sent: [], failed: [], skipped: true };
    const ways = [];
    try {
      const { subject, text } = noticeText(record, plan);
      if (String(env.NOTICE_SLACK_WEBHOOK || '').startsWith('https://hooks.slack.com/')) {
        ways.push(['slack', post(env.NOTICE_SLACK_WEBHOOK, {}, { text: slackSafe(`${subject}\n${text}`) })]);
      }
      if (env.RESEND_API_KEY && env.NOTICE_EMAIL_FROM && env.NOTICE_EMAIL_TO) {
        ways.push(['email', post('https://api.resend.com/emails', { authorization: `Bearer ${env.RESEND_API_KEY}` },
          { from: env.NOTICE_EMAIL_FROM, to: [env.NOTICE_EMAIL_TO], subject, text })]);
      }
    } catch {
      return { failed: ['notice'] };
    }
    const done = await Promise.allSettled(ways.map((w) => w[1]));
    const out = { sent: [], failed: [] };
    done.forEach((d, i) => out[d.status === 'fulfilled' ? 'sent' : 'failed'].push(ways[i][0]));
    if (out.failed.length) console.error(`notice failed (the answer is saved): ${out.failed.join(', ')}`);
    return out;
  };
}
