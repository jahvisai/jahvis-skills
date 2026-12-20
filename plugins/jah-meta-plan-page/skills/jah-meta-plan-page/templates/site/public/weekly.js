/* The Weekly report section. Every word and number goes in as plain text, never as HTML. A missing number reads "no data". */
window.weeklyReport = function (w) {
  'use strict';
  var NO = 'no data';
  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  var n = w.numbers;
  var none = function (v) { return v === null || v === undefined || v === ''; };
  var fixed = function (v, d) { return Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d }); };
  var count = function (v) { return none(v) ? NO : Number(v).toLocaleString('en-US', { maximumFractionDigits: 2 }); };
  var pct = function (v) { return none(v) ? NO : count(v) + '%'; };
  var say = function (v) { return none(v) ? NO : String(v); };
  function money(v) {
    if (none(v)) return NO;
    var t = fixed(Math.abs(v), Number.isInteger(v) ? 0 : 2);
    return (v < 0 ? '-' : '') + (w.currency === 'USD' ? '$' + t : t + (w.currency ? ' ' + w.currency : ''));
  }
  function day(iso) { var p = iso.split('-'); return (MONTHS[p[1] - 1] || p[1]) + ' ' + Number(p[2]); }
  function node(tag, cls, kids) {
    var x = document.createElement(tag); if (cls) x.className = cls;
    [].concat(kids === undefined ? [] : kids).forEach(function (k) { x.appendChild(typeof k === 'string' ? document.createTextNode(k) : k); });
    return x;
  }
  var one = w.result_word.one;
  var many = w.result_word.many.charAt(0).toUpperCase() + w.result_word.many.slice(1);
  var per = 'Cost per ' + one;

  var tiles = [['Spent', money(n.spend), 'Week before: ' + money(n.spend_before)], [many, count(n.results), 'Week before: ' + count(n.results_before)],
    [per, money(n.cost_per_result), 'Week before: ' + money(n.cost_per_result_before)], ['Our target ' + per.toLowerCase(), money(n.target_cost), 'Most we pay: ' + money(n.max_cost)]];
  var ads = [['Best ad', w.best_ad], ['Weakest ad', w.worst_ad]];
  var means = { head: ['Number', 'Last week', 'What it means', 'Change'], rows: w.meanings.map(function (m) { return [say(m.label), say(m.value), say(m.meaning), m.compare === '' ? '' : say(m.compare)]; }) };
  var weeks = { head: ['Week starting', 'Spent', many, per], rows: w.history.map(function (h) { return [day(h.week_start), money(h.spend), count(h.results), money(h.cost_per_result)]; }) };
  var all = { head: ['Number', 'Last week'], rows: [
    ['Spent', money(n.spend)], [many + ' Meta counted', count(n.results)], [many + ' in your own list', count(n.your_count)], ['Difference between the two', count(n.gap)], [per, money(n.cost_per_result)],
    ['Good ' + w.result_word.many, count(n.qualified)], ['Cost per good ' + one, money(n.cost_per_qualified_lead)], ['New customers', count(n.customers)], ['Cost per new customer', money(n.cost_per_customer)],
    ['Times the ads were shown', count(n.impressions)], ['People who saw them', count(n.reach)], ['Times each person saw an ad', count(n.frequency)], ['Cost per 1,000 views', money(n.cpm)],
    ['Taps on the link', count(n.link_clicks)], ['Views that became a tap', pct(n.link_ctr_pct)], ['Cost per tap', money(n.cost_per_link_click)], ['Times the page opened', count(n.landing_page_views)],
    ['Taps where the page opened', pct(n.lpv_rate_pct)], ['Visits that became a ' + one, pct(n.conversion_rate_pct)], ['Sales per ad dollar', count(n.roas)]] };

  function table(t, cls) {
    return node('div', 'tw' + (cls || ''), node('table', '', [node('thead', '', node('tr', '', t.head.map(function (h) { return node('th', '', h); }))),
      node('tbody', '', t.rows.map(function (r) { return node('tr', '', r.map(function (c, i) { var d = node('td', '', c); d.setAttribute('data-h', t.head[i]); return d; })); }))]));
  }
  function adFacts(a) { return [['Spent', money(a.spend)], [many, count(a.results)], [per, money(a.cost_per_result)]]; }
  function adCard(x) {
    var a = x[1];
    if (!a) return node('article', '', [node('span', 'chip', x[0]), node('p', '', NO)]);
    return node('article', '', [node('span', 'chip', x[0]), node('h4', '', a.name), node('p', '', say(a.why)),
      node('dl', 'facts', adFacts(a).map(function (f) { return node('div', '', [node('dt', '', f[0]), node('dd', '', f[1])]); }))]);
  }
  var shade = ['good', 'watch', 'over'].indexOf(w.status) < 0 ? '' : ' ' + w.status;
  var steps = w.next_steps.length ? node('ol', 'next', w.next_steps.map(function (s) { return node('li', '', s); })) : node('p', '', NO);
  var view = node('div', 'body weekly', [
    node('p', 'wk', [node('span', 'chip' + shade, w.status_label), node('span', '', w.week.label)]), node('p', 'headline', w.headline),
    node('div', 'tiles', tiles.map(function (t) { return node('div', '', [node('span', '', t[0]), node('b', '', t[1]), node('small', '', t[2])]); })),
    node('h3', '', 'What we do next'), steps,
    node('h3', '', 'Best and weakest ad'), node('div', 'phases', ads.map(adCard)),
    node('h3', '', 'What the numbers mean'), means.rows.length ? table(means) : node('p', '', NO),
    node('h3', '', 'Week by week'), weeks.rows.length ? table(weeks, ' fit') : node('p', '', NO),
    node('details', 'more', [node('summary', '', 'See every number'), table(all, ' fit')])]);

  /* downloads */
  var flat = function (s) { return String(s).replace(/\s+/g, ' ').trim(); };
  var cell = function (s) { return flat(s).replace(/\|/g, '/'); };
  function mdTable(t) { return t.rows.length ? [t.head, t.head.map(function () { return '---'; })].concat(t.rows).map(function (r) { return '| ' + r.map(cell).join(' | ') + ' |'; }).join('\n') : NO; }
  function csvRow(r) {
    return r.map(function (c) { c = flat(c); if (/^[=+@]|^-(?![\d.])/.test(c)) c = "'" + c; return /[",]/.test(c) ? '"' + c.replace(/"/g, '""') + '"' : c; }).join(',');
  }
  function csvTable(name, t) { return [name, csvRow(t.head)].concat(t.rows.map(csvRow)).join('\n') + '\n'; }
  var adTable = { head: ['Ad', 'Name', 'Spent', many, per, 'Why'], rows: ads.map(function (x) { var a = x[1]; return a ? [x[0], a.name].concat(adFacts(a).map(function (f) { return f[1]; }), say(a.why)) : [x[0], NO, NO, NO, NO, NO]; }) };
  var top = { head: ['Number', 'Last week', 'Compared with'], rows: tiles };
  var md = ['# Weekly report: ' + flat(w.week.label), '**' + flat(w.status_label) + '.** ' + flat(w.headline), mdTable(top),
    '### What we do next', w.next_steps.map(function (s, i) { return (i + 1) + '. ' + flat(s); }).join('\n') || NO, '### Best and weakest ad', mdTable(adTable),
    '### What the numbers mean', mdTable(means), '### Week by week', mdTable(weeks), '### Every number', mdTable(all)].join('\n\n') + '\n';
  var csv = [csvTable('Last week', top), csvTable('Best and weakest ad', adTable), csvTable('What the numbers mean', means), csvTable('Week by week', weeks), csvTable('Every number', all)].join('\n');
  return { view: view, md: md, csv: csv };
};
