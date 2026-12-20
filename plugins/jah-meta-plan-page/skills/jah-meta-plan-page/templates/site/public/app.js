(function () {
  'use strict';
  var MODE = window.PLAN_MODE || 'hosted';
  var app = document.getElementById('app');
  var plan = null;
  var ui = null; // what this person typed, kept on this device until it is sent
  var $ = function (id) { return document.getElementById(id); };
  var calm = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;

  function load() {
    ui = { by: '', votes: {}, answers: {}, comments: {}, approved: null, records: [] };
    try { Object.assign(ui, JSON.parse(localStorage.getItem('plan-ui-2:' + plan.title)) || {}); } catch (e) { /* first visit */ }
  }
  function save() { try { localStorage.setItem('plan-ui-2:' + plan.title, JSON.stringify(ui)); } catch (e) { /* private mode */ } }

  function el(tag, attrs, kids) {
    var n = document.createElement(tag);
    Object.keys(attrs || {}).forEach(function (k) {
      if (k === 'text') n.textContent = attrs[k];
      else if (k === 'html') n.innerHTML = attrs[k];
      else if (k.slice(0, 2) === 'on') n.addEventListener(k.slice(2), attrs[k]);
      else n.setAttribute(k, attrs[k]);
    });
    (kids || []).forEach(function (c) { if (c) n.appendChild(c); });
    return n;
  }
  // The weekly report arrives as data. Its view and its downloads are made here, from plain text.
  var weekly = null;
  function openPlan(p) {
    plan = p; load();
    var s = plan.weekly_report && plan.sections.find(function (x) { return x.id === 'weekly'; });
    if (s) { weekly = window.weeklyReport(plan.weekly_report); s.md = weekly.md; s.csv = weekly.csv; }
    render();
  }
  function btn(text, cls, fn) { return el('button', { type: 'button', class: cls || '', text: text, onclick: fn }); }

  /* ---------- saving ---------- */
  function post(record) {
    if (MODE === 'offline') {
      record.at = new Date().toISOString();
      ui.records.push(record); save();
      return Promise.resolve(record);
    }
    return fetch('/api/answers', { method: 'POST', credentials: 'same-origin', headers: { 'content-type': 'application/json' }, body: JSON.stringify(record) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (b) { return { r: r, b: b }; }); })
      .then(function (x) {
        if (x.r.status === 401) throw new Error('You were signed out. Reload the page and sign in');
        if (!x.r.ok) throw new Error(x.b.error || 'We could not save that');
        record.at = x.b.at; return record;
      }, function () { throw new Error('No connection'); });
  }
  var KEPT = '. Nothing was lost: it is still on this page. Try again.';
  function tell(node, text, kind) { node.textContent = text; node.className = 'status ' + (kind || ''); }
  var savedWord = function () { return MODE === 'offline' ? 'Saved on this device only (offline demo)' : 'Saved ' + new Date().toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' }); };

  // Everything typed or chosen that the server does not have yet.
  function unsent() {
    var out = [];
    Object.keys(ui.votes).forEach(function (id) { var v = ui.votes[id]; if (v.choice && v.sent !== v.choice + '|' + v.note) out.push({ type: 'idea', id: id, choice: v.choice, note: v.note }); });
    Object.keys(ui.answers).forEach(function (id) { var a = ui.answers[id]; if (a.text.trim() !== (a.sent || '')) out.push({ type: 'question', id: id, text: a.text.trim() }); });
    Object.keys(ui.comments).forEach(function (id) { var c = ui.comments[id]; if (c.text.trim() !== (c.sent || '')) out.push({ type: 'comment', section: id, text: c.text.trim() }); });
    return out.filter(function (i) {
      return i.type === 'idea' ? plan.ideas.some(function (x) { return x.id === i.id; }) : i.type === 'question' ? plan.questions.some(function (x) { return x.id === i.id; }) : true;
    });
  }
  function markSent(items) {
    items.forEach(function (i) {
      if (i.type === 'idea') ui.votes[i.id].sent = i.choice + '|' + (i.note || '');
      else if (i.type === 'question') ui.answers[i.id].sent = i.text;
      else ui.comments[i.section].sent = i.text;
    });
    save(); refresh();
  }
  function sendAll() {
    var items = unsent();
    if (!items.length) return Promise.resolve(0);
    return post({ type: 'batch', by: ui.by.trim(), items: items }).then(function () { markSent(items); return items.length; });
  }

  /* ---------- progress ---------- */
  function todo() {
    return plan.ideas.map(function (i) { return { id: 'idea-' + i.id, done: !!(ui.votes[i.id] || {}).choice, text: 'Choose: ' + i.title, sec: 'creatives', who: '', sent: function () { var v = ui.votes[i.id] || {}; return v.sent === v.choice + '|' + v.note; } }; })
      .concat(plan.questions.map(function (q) { var a = ui.answers[q.id] || {}; return { id: q.id, done: !!(a.text || '').trim(), text: q.question, sec: q.section, who: q.owner, due: q.due, sent: function () { return (a.text || '').trim() === a.sent; } }; }))
      .sort(function (a, b) { return order(a.sec) - order(b.sec); });
  }
  function order(id) { return plan.sections.findIndex(function (s) { return s.id === id; }); }
  function secTitle(id) { return plan.sections[order(id)].title; }
  function refresh() {
    var list = todo(); var left = list.filter(function (t) { return !t.done; }).length;
    document.querySelectorAll('[data-open-count]').forEach(function (n) { n.textContent = left + plan.notes.length; n.hidden = !(left + plan.notes.length); });
    if ($('count')) $('count').textContent = (list.length - left) + ' of ' + list.length + ' answered';
    if ($('next')) $('next').disabled = !left;
    list.forEach(function (t) {
      var row = document.querySelector('[data-row="' + t.id + '"]');
      if (row) { row.textContent = !t.done ? 'Open' : t.sent() ? 'Done' : 'Not sent yet'; row.className = 'os' + (t.done ? (t.sent() ? ' ok' : ' wait') : ''); }
      var q = t.id.slice(0, 2) === 'q-' && $(t.id);
      if (q) { q.classList.toggle('done', t.done); q.querySelector('.chip').textContent = !t.done ? (t.due ? 'Needed by ' + t.due : 'Question') : t.sent() ? 'Answered' : 'Press Send'; }
    });
    var n = unsent().length;
    if ($('send')) $('send').textContent = n ? 'Send (' + n + ')' : 'Send';
  }

  /* ---------- moving around ---------- */
  function jump(id) {
    var t = $(id); if (!t) return;
    var d = t.tagName === 'DETAILS' ? t : t.closest('details'); if (d) d.open = true;
    t.scrollIntoView({ behavior: calm ? 'auto' : 'smooth', block: t.offsetHeight > innerHeight * 0.7 ? 'start' : 'center' });
    t.classList.add('flash'); setTimeout(function () { t.classList.remove('flash'); }, 2200);
    var f = t.querySelector('textarea') && t.tagName === 'DETAILS' ? t.querySelector('textarea') : null;
    if (f) f.focus({ preventScroll: true });
  }
  var lastNext = '';
  function nextQuestion() {
    var open = todo().filter(function (t) { return !t.done; }); if (!open.length) return;
    var at = open.findIndex(function (t) { return t.id === lastNext; });
    lastNext = open[(at + 1) % open.length].id; jump(lastNext);
  }

  /* ---------- downloads ---------- */
  function slug() { return plan.title.toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, ''); }
  function fileDown(name, text, type) {
    var a = el('a', { href: URL.createObjectURL(new Blob([text], { type: type })), download: name });
    document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(a.href); a.remove(); }, 800);
  }
  var WORD = { yes: 'Yes', change: 'Change it', no: 'No' };
  function secMd(s) {
    var out = s.md;
    if (s.id === 'creatives') plan.ideas.forEach(function (i) { var v = ui.votes[i.id]; out += '\n' + i.md + (v && v.choice ? '- Your choice: ' + WORD[v.choice] + (v.note ? '. ' + v.note : '') + '\n' : ''); });
    plan.questions.filter(function (q) { return q.section === s.id; }).forEach(function (q) { var a = (ui.answers[q.id] || {}).text; out += '\nQuestion for ' + q.owner + ': ' + q.question + '\n' + (a ? 'Answer: ' + a + '\n' : ''); });
    var c = (ui.comments[s.id] || {}).text; if (c) out += '\nYour feedback: ' + c + '\n';
    return out;
  }
  function printOut(sec) {
    var shut = [].filter.call(document.querySelectorAll('details.more'), function (d) { return !d.open; });
    shut.forEach(function (d) { d.open = true; });
    if (sec) { document.body.classList.add('one'); sec.classList.add('pr'); }
    var done = function () { document.body.classList.remove('one'); if (sec) sec.classList.remove('pr'); shut.forEach(function (d) { d.open = false; }); removeEventListener('afterprint', done); };
    addEventListener('afterprint', done); window.print(); setTimeout(done, 1500);
  }
  function dlMenu(s) {
    var d;
    var go = function (fn) { return function () { d.open = false; fn(); }; };
    var items = [btn('Text (Markdown)', '', go(function () { fileDown(slug() + '-' + s.id + '.md', secMd(s), 'text/markdown'); }))];
    if (s.csv) items.push(btn('Tables (CSV, for Excel)', '', go(function () { fileDown(slug() + '-' + s.id + '.csv', s.csv, 'text/csv'); })));
    items.push(btn('Save as PDF', '', go(function () { printOut($(s.id)); })));
    d = el('details', { class: 'dl' }, [el('summary', { text: 'Download' }), el('div', { class: 'menu' }, items)]);
    return d;
  }

  /* ---------- pieces ---------- */
  function feedback(s) {
    var c = ui.comments[s.id] || { text: '' };
    var ta = el('textarea', { 'aria-label': 'Feedback on ' + s.title, placeholder: 'What should we change here?' });
    ta.value = c.text;
    ta.addEventListener('input', function () { ui.comments[s.id] = { text: ta.value, sent: (ui.comments[s.id] || {}).sent }; save(); refresh(); });
    return el('details', { class: 'fb', id: 'fb-' + s.id }, [el('summary', { text: 'Feedback on ' + s.title }), ta, el('p', { class: 'hint', text: 'Press Send at the bottom of the page when you are done.' })]);
  }
  function questionCard(q) {
    var ta = el('textarea', { 'aria-label': q.question, placeholder: 'Type your answer' });
    ta.value = (ui.answers[q.id] || {}).text || '';
    ta.addEventListener('input', function () { ui.answers[q.id] = { text: ta.value, sent: (ui.answers[q.id] || {}).sent }; save(); refresh(); });
    return el('details', { class: 'qd', id: q.id }, [
      el('summary', {}, [el('span', { class: 'chip' }), el('span', { class: 'act', text: 'Answer' }), el('b', { text: q.question }), el('span', { class: 'who', text: 'For ' + q.owner })]),
      el('div', { class: 'qb' }, [ta, el('p', { class: 'hint', text: 'Press Send at the bottom of the page when you are done.' })])]);
  }
  function noteBox(n) {
    return el('div', { class: 'pend', id: n.id }, [el('b', { text: 'We are on it. ' }), el('span', { text: n.question + (n.due ? ' Due ' + n.due + '.' : '') })]);
  }
  function ideaCard(idea) {
    var st = el('span', { class: 'status', role: 'status' });
    var note = el('textarea', { 'aria-label': 'Your note on ' + idea.title, placeholder: 'Add a note. For "Change it", say what to change.' });
    var cur = ui.votes[idea.id] || { choice: '', note: '' };
    note.value = cur.note;
    var btns = [['yes', 'Yes'], ['change', 'Change it'], ['no', 'No']].map(function (c) {
      var b = btn(c[1], '', function () { push(c[0]); });
      b.setAttribute('data-c', c[0]); b.setAttribute('aria-pressed', String(cur.choice === c[0]));
      return b;
    });
    function push(choice) {
      var v = ui.votes[idea.id] = { choice: choice, note: note.value.trim(), sent: (ui.votes[idea.id] || {}).sent };
      btns.forEach(function (b) { b.setAttribute('aria-pressed', String(b.getAttribute('data-c') === choice)); });
      save(); refresh(); tell(st, 'Saving...');
      var item = { type: 'idea', id: idea.id, choice: v.choice, note: v.note };
      post(Object.assign(ui.by.trim() ? { by: ui.by.trim() } : {}, item)).then(function () {
        markSent([item]); tell(st, choice === 'change' && !v.note ? savedWord() + '. Now tell us what to change.' : savedWord(), 'ok');
        if (choice === 'change' && !v.note) note.focus({ preventScroll: true });
      }).catch(function (e) { tell(st, e.message + KEPT, 'err'); });
    }
    note.addEventListener('change', function () { var v = ui.votes[idea.id]; if (v && v.choice && note.value.trim() !== v.note) push(v.choice); });
    return el('article', { class: 'idea', id: 'idea-' + idea.id }, [el('div', { class: 'ibody', html: idea.html }),
      el('div', { class: 'vote' }, [el('b', { text: 'Run this ad?' }), el('div', { class: 'choices', role: 'group', 'aria-label': 'Your answer on ' + idea.title }, btns), note, st])]);
  }
  function openList() {
    var rows = todo().map(function (t) {
      return el('li', {}, [el('a', { href: '#' + t.id, 'data-jump': t.id, text: t.text }), el('span', { class: 'where', text: secTitle(t.sec) }),
        el('span', { class: 'where', text: t.who ? 'For ' + t.who + (t.due ? ', by ' + t.due : '') : 'For you' }), el('span', { class: 'os', 'data-row': t.id })]);
    }).concat(plan.notes.map(function (n) {
      return el('li', {}, [el('a', { href: '#' + n.id, 'data-jump': n.id, text: n.question }), el('span', { class: 'where', text: secTitle(n.section) }), el('span', { class: 'where', text: 'For us' }), el('span', { class: 'os', text: 'We are on it' })]);
    }));
    return rows.length ? el('ul', { class: 'olist' }, rows) : el('p', { text: 'Nothing is open.' });
  }
  function approveBox() {
    var box = el('div', { class: 'approve', id: 'approve' });
    function done() {
      box.replaceChildren(el('h3', { text: 'Plan approved' }), el('p', { text: 'Approved by ' + ui.approved.name + ' on ' + new Date(ui.approved.at).toLocaleDateString('en-US', { year: 'numeric', month: 'long', day: 'numeric' }) + '.' }));
      box.classList.add('yes');
    }
    if (ui.approved) { done(); return box; }
    var name = el('input', { type: 'text', id: 'ap-name', autocomplete: 'name' });
    name.value = ui.by;
    name.addEventListener('input', function () { name.setAttribute('data-typed', '1'); });
    var st = el('span', { class: 'status', role: 'status' });
    var go = btn('Approve this plan', 'go', function () {
      var n = name.value.trim(); if (!n) { tell(st, 'Type your full name first', 'err'); name.focus(); return; }
      var left = plan.ideas.filter(function (i) { return !(ui.votes[i.id] || {}).choice; }).length;
      if (!confirm('Approve this plan as ' + n + '? This records your name and today\'s date.' + (left ? ' ' + left + ' ad ideas have no answer from you yet.' : ''))) return;
      if (!ui.by.trim()) { ui.by = n; if ($('by')) $('by').value = n; }
      go.disabled = true; tell(st, 'Saving...');
      sendAll().then(function () { return post({ type: 'approve', name: n }); })
        .then(function (r) { ui.approved = { name: n, at: r.at }; save(); done(); })
        .catch(function (e) { go.disabled = false; tell(st, e.message + KEPT, 'err'); });
    });
    box.append(el('h3', { text: 'Approve the plan' }), el('p', { text: 'When your answers are final, type your name and press Approve. It records your name and the date.' }),
      el('label', { for: 'ap-name', text: 'Your full name' }), el('div', { class: 'row' }, [name, go]), st);
    return box;
  }
  function dock() {
    var by;
    if (plan.people.length) {
      by = el('select', { id: 'by' }, [el('option', { value: '', text: 'Pick your name' })].concat(plan.people.map(function (p) { return el('option', { value: p, text: p }); })));
    } else by = el('input', { type: 'text', id: 'by', autocomplete: 'name', placeholder: 'Type your name' });
    by.value = ui.by; if (by.value !== ui.by) by.value = '';
    by.addEventListener('input', function () { ui.by = by.value; by.classList.remove('bad'); save(); var ap = $('ap-name'); if (ap && !ap.hasAttribute('data-typed')) ap.value = ui.by; });
    var st = el('span', { class: 'status', role: 'status' });
    var go = btn('Send', 'go', function () {
      if (!unsent().length) { tell(st, 'Nothing new to send. Answer a question or leave feedback first.'); return; }
      if (!ui.by.trim()) { tell(st, 'Add your name first', 'err'); by.classList.add('bad'); by.focus(); return; }
      go.disabled = true; tell(st, 'Sending...');
      sendAll().then(function (n) { tell(st, (MODE === 'offline' ? 'Saved on this device only: ' : 'Sent: ') + n + (n === 1 ? ' answer' : ' answers') + '. Thank you.', 'ok'); })
        .catch(function (e) { tell(st, e.message + KEPT, 'err'); }).then(function () { go.disabled = false; refresh(); });
    });
    go.id = 'send';
    var next = btn('Next question', '', nextQuestion); next.id = 'next';
    return el('div', { class: 'dock' }, [el('label', { for: 'by', text: 'Your name' }), by, st, el('span', { id: 'count' }), next, go]);
  }

  /* ---------- the page ---------- */
  function render() {
    var nav = el('ul'); var main = el('main');
    plan.sections.forEach(function (s, i) {
      nav.appendChild(el('li', {}, [el('a', { href: '#' + s.id }, [el('span', { text: s.title }), s.id === 'open' ? el('span', { class: 'cnt', 'data-open-count': '' }) : null])]));
      var body = el('section', { class: 'sec', id: s.id }, [el('div', { class: 'shead' }, [el(i === 0 ? 'h1' : 'h2', { text: s.title }), dlMenu(s)]), s.id === 'weekly' && weekly ? weekly.view : el('div', { class: 'body', html: s.html })]);
      if (s.id === 'creatives') plan.ideas.forEach(function (idea) { body.appendChild(ideaCard(idea)); });
      plan.notes.filter(function (n) { return n.section === s.id; }).forEach(function (n) { body.appendChild(noteBox(n)); });
      var mine = plan.questions.filter(function (q) { return q.section === s.id; });
      if (mine.length) body.appendChild(el('div', { class: 'asks' }, mine.map(questionCard)));
      if (s.id === 'open') { body.appendChild(openList()); body.appendChild(approveBox()); } else body.appendChild(feedback(s));
      main.appendChild(body);
    });
    var foot = [btn('Download full plan', '', function () { fileDown(slug() + '.md', plan.sections.map(secMd).join('\n\n---\n\n'), 'text/markdown'); }), btn('Save full plan as PDF', '', function () { printOut(null); })];
    if (MODE === 'offline') foot.push(btn('Download my answers', '', function () { fileDown('answers-offline.json', JSON.stringify({ mode: 'offline', records: ui.records }, null, 2), 'application/json'); }));
    var side = el('nav', { class: 'side', id: 'side', 'aria-label': 'Sections' }, [window.PLAN_LOGO ? el('img', { class: 'logo', src: window.PLAN_LOGO, alt: '' }) : null, el('div', { class: 'name', text: plan.title }), nav, el('div', { class: 'sfoot' }, foot)]);
    var menu = el('button', { type: 'button', 'aria-controls': 'side', 'aria-expanded': 'false' }, [el('span', { text: 'Sections' }), el('span', { class: 'cnt', 'data-open-count': '' })]);
    function shutMenu() { side.classList.remove('open'); menu.setAttribute('aria-expanded', 'false'); }
    menu.addEventListener('click', function (e) { e.stopPropagation(); menu.setAttribute('aria-expanded', String(side.classList.toggle('open'))); });
    side.addEventListener('click', function (e) { if (e.target.closest('a')) shutMenu(); });
    app.replaceChildren(el('div', { class: 'topbar' }, [el('b', { text: plan.title }), menu]), side, main, dock());
    document.body.classList.add('in'); document.title = plan.title;
    document.addEventListener('click', function (e) {
      if (!side.contains(e.target)) shutMenu();
      document.querySelectorAll('details.dl[open]').forEach(function (d) { if (!d.contains(e.target)) d.open = false; });
      var a = e.target.closest('a[data-jump]'); if (a) { e.preventDefault(); jump(a.getAttribute('data-jump')); }
    });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape') { shutMenu(); document.querySelectorAll('details.dl[open]').forEach(function (d) { d.open = false; }); } });
    var links = [].slice.call(nav.querySelectorAll('a')); var tick = 0;
    function mark() {
      tick = 0; var cur = 0;
      [].forEach.call(main.children, function (s, i) { if (s.getBoundingClientRect().top <= 160) cur = i; });
      if (innerHeight + scrollY >= document.documentElement.scrollHeight - 4) cur = links.length - 1;
      links.forEach(function (a, i) { if (i === cur) a.setAttribute('aria-current', 'true'); else a.removeAttribute('aria-current'); });
    }
    addEventListener('scroll', function () { if (!tick) tick = requestAnimationFrame(mark); }, { passive: true });
    mark(); refresh();
    if (location.hash.length > 1) setTimeout(function () { jump(decodeURIComponent(location.hash.slice(1))); }, 200);
  }

  function login() {
    var pw = el('input', { type: 'password', id: 'pw', autocomplete: 'current-password' });
    var msg = el('p', { class: 'status err', role: 'alert' });
    var go = el('button', { type: 'submit', class: 'go', text: 'Open the plan' });
    var form = el('form', { class: 'login' }, [window.PLAN_LOGO ? el('img', { class: 'logo', src: window.PLAN_LOGO, alt: '' }) : null,
      el('h1', { text: document.title }), el('p', { text: 'Enter the password you were sent.' }), el('label', { for: 'pw', text: 'Password' }), pw, go, msg]);
    form.addEventListener('submit', function (e) {
      e.preventDefault(); go.disabled = true; msg.textContent = '';
      fetch('/api/login', { method: 'POST', credentials: 'same-origin', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ password: pw.value }) })
        .then(function (r) { return r.json().then(function (b) { return { r: r, b: b }; }); })
        .then(function (x) { if (x.r.ok) return start(); msg.textContent = x.b.error || 'Could not sign in'; go.disabled = false; })
        .catch(function () { msg.textContent = 'No connection. Try again.'; go.disabled = false; });
    });
    app.replaceChildren(el('div', { class: 'gate' }, [form])); pw.focus();
  }

  function start() {
    if (MODE === 'offline') { openPlan(JSON.parse($('plan-data').textContent)); return Promise.resolve(); }
    return fetch('/api/plan', { credentials: 'same-origin' }).then(function (r) {
      if (r.status === 401) return login();
      if (!r.ok) { app.replaceChildren(el('p', { class: 'boot', text: 'The plan could not load (error ' + r.status + '). Tell the person who sent you this link.' })); return; }
      return r.json().then(openPlan);
    }).catch(function () { app.replaceChildren(el('p', { class: 'boot', text: 'No connection. Reload to try again.' })); });
  }
  start();
}());
