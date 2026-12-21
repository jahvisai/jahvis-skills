/* jah-ads-landing-page form engine. Plain JavaScript, no libraries, about 4 KB.
   Reads the steps from the form's HTML. Saves the lead through /api/lead, then follows the route the SERVER sends back.
   Order that makes the Lead event true: save first, then the pixel Lead (same event_id the server used), then the redirect. */
(function () {
  // Pages with no form (a store button): the browser tells Meta the visitor went to checkout. This is a click, not a sale.
  [].slice.call(document.querySelectorAll('[data-browser-event]')).forEach(function (a) {
    a.addEventListener('click', function (e) {
      if (!window.fbq || a.hasAttribute('data-sent')) return;
      a.setAttribute('data-sent', '1');
      fbq('track', a.getAttribute('data-browser-event'));
      var href = a.getAttribute('href');
      if (href && href.charAt(0) !== '#' && !e.metaKey && !e.ctrlKey && a.target !== '_blank') { e.preventDefault(); setTimeout(function () { location.href = href; }, 200); }
    });
  });

  var form = document.getElementById('start');
  if (!form || form.tagName !== 'FORM') return;
  var sample = form.hasAttribute('data-sample');
  var steps = [].slice.call(form.querySelectorAll('[data-step]'));
  var answers = {}, at = 0, busy = false;
  var KEYS = ['utm_source', 'utm_medium', 'utm_campaign', 'utm_term', 'utm_content', 'fbclid'];
  var q = new URLSearchParams(location.search), tags = {};
  try { tags = JSON.parse(sessionStorage.getItem('adtags') || '{}'); } catch (e) {}
  KEYS.forEach(function (k) { if (q.get(k)) tags[k] = q.get(k); });
  try { sessionStorage.setItem('adtags', JSON.stringify(tags)); } catch (e) {}
  var cookie = function (n) { var m = document.cookie.match(new RegExp('(?:^|; )' + n + '=([^;]*)')); return m ? decodeURIComponent(m[1]) : ''; };

  function ok(c, a) { // one show_if condition
    var v = a[c.q];
    var has = function (x) { return Array.isArray(v) ? v.indexOf(x) > -1 : v === x; };
    if ('eq' in c) return has(c.eq);
    if ('in' in c) return c.in.some(has);
    if ('not_in' in c) return v !== undefined && v !== '' && !c.not_in.some(has);
    return true;
  }
  function shown(s) { var c = s.getAttribute('data-show'); return !c || ok(JSON.parse(c), answers); }
  function read(s) {
    var o = {}; [].slice.call(s.querySelectorAll('input[type=radio]:checked,input[type=checkbox]:checked')).forEach(function (i) {
      if (i.type === 'checkbox') (o[i.name] = o[i.name] || []).push(i.value); else o[i.name] = i.value;
    });
    [].slice.call(s.querySelectorAll('input[type=text],input[type=search],select')).forEach(function (i) { if (i.name && i.value.trim()) o[i.name] = i.value.trim(); });
    return o;
  }
  function visible() { return steps.filter(shown); }
  function paint() {
    steps.forEach(function (s, i) { s.hidden = i !== at; });
    var v = visible(), n = v.indexOf(steps[at]) + 1;
    var c = form.querySelector('.flow-count'); if (c) c.textContent = v.length > 1 ? 'Step ' + n + ' of ' + v.length : '';
    var bar = form.querySelector('.flow-bar i'); if (bar) bar.style.width = (v.length > 1 ? n / v.length * 100 : 100) + '%';
    form.setAttribute('data-at', n);
  }
  function go(dir) {
    var i = at + dir; while (steps[i] && !shown(steps[i])) i += dir;
    if (!steps[i]) return; at = i; paint();
    var f = steps[at].querySelector('input:not([type=hidden]):not([tabindex="-1"]),select'); if (f && !steps[at].querySelector('.opt')) f.focus({ preventScroll: true });
    var h = form.getBoundingClientRect(); if (h.top < 0) form.scrollIntoView({ block: 'start' });
  }
  function err(s, msg) { var e = s.querySelector('.err'); if (e) { e.textContent = msg; e.hidden = !msg; } busy = false; var b = form.querySelector('[type=submit]'); if (b) b.disabled = false; }
  function valid(s) {
    var bad = null;
    [].slice.call(s.querySelectorAll('[data-req]')).forEach(function (i) { if (!bad && !i.value.trim()) bad = i; });
    if (!bad) { var r = s.querySelector('.opts[data-req]'); if (r && !s.querySelector('input:checked')) bad = r; }
    if (bad) { err(s, bad.getAttribute('data-msg') || 'Please fill this in.'); if (bad.focus) bad.focus(); return false; }
    var em = s.querySelector('input[type=email]');
    if (em && !/^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(em.value.trim())) { err(s, 'Please add a valid email.'); em.focus(); return false; }
    err(s, ''); return true;
  }
  form.addEventListener('click', function (e) {
    var t = e.target.closest('[data-next],[data-back]'); if (!t) return;
    e.preventDefault();
    if (t.hasAttribute('data-back')) return go(-1);
    var s = steps[at]; if (!valid(s)) return;
    Object.assign(answers, read(s)); go(1);
  });
  form.addEventListener('change', function (e) { // a single-choice step moves on by itself
    var s = steps[at];
    if (e.target.type === 'radio' && s.hasAttribute('data-auto')) { Object.assign(answers, read(s)); setTimeout(function () { go(1); }, 140); }
  });
  form.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && e.target.tagName === 'INPUT' && e.target.type !== 'checkbox') {
      var n = steps[at].querySelector('[data-next]'); if (n) { e.preventDefault(); n.click(); }
    }
  });

  function route(r, a) { // sample pages only: show where this answer would send the lead
    var out = Object.assign({ name: 'default', redirect: '/thank-you', lead_event: true }, r.default || {});
    (r.rules || []).some(function (rule) { if ((rule.if || []).length && rule.if.every(function (c) { return ok(c, a); })) { out = Object.assign({}, out, { name: rule.name }, rule.route); return true; } });
    return out;
  }
  function finish(d) {
    var to = d.redirect || '/thank-you';
    if (!/^(\/[^\/]|https:\/\/)/.test(to)) to = '/thank-you';
    // The server names the event and sets any value, so the pixel and the Conversions API cannot disagree.
    if (d.fire_lead !== false && d.event_id && d.event_name && window.fbq) {
      var custom = (typeof d.value === 'number' && d.currency) ? { value: d.value, currency: d.currency } : {};
      fbq('track', d.event_name, custom, { eventID: d.event_id });
    }
    setTimeout(function () { location.href = to; }, 300);
  }
  form.addEventListener('submit', function (e) {
    e.preventDefault(); if (busy) return;
    var s = steps[at]; if (!valid(s)) return;
    Object.assign(answers, read(s));
    var f = form.elements;
    if (!f.consent.checked) return err(s, 'Please tick the box so we can contact you.');
    busy = true; var b = form.querySelector('[type=submit]'); b.disabled = true;
    if (sample) {
      var rt = JSON.parse(document.getElementById('routing').textContent), r = route(rt, answers);
      var box = form.querySelector('.sample-done');
      box.textContent = 'Sample page: nothing was sent. On a live page this lead would be saved, then go to ' + r.redirect + (r.inbox ? ' and notify the "' + r.inbox + '" inbox' : '') + (r.lead_event === false ? ', without a Meta event' : ' with one ' + ((rt.event && rt.event.name) || 'Lead') + ' event') + '. Route: ' + r.name + '.';
      box.hidden = false; b.disabled = false; busy = false; return;
    }
    var eid = (window.crypto && crypto.randomUUID) ? crypto.randomUUID() : String(Date.now()) + '-' + Math.random().toString(16).slice(2, 10);
    var body = { name: f.name.value, email: f.email.value, phone: f.phone ? f.phone.value : '', consent: true,
      sms_consent: !!(f.sms_consent && f.sms_consent.checked && f.phone && f.phone.value.trim()),
      sms_consent_text: f.sms_consent ? form.querySelector('.sms-consent span').textContent : '',
      consent_text: form.querySelector('.consent span').textContent, company_website: f.company_website.value,
      answers: answers, event_id: eid, _fbc: cookie('_fbc'), _fbp: cookie('_fbp'), page_url: location.href, referrer: document.referrer };
    KEYS.forEach(function (k) { body[k] = tags[k] || ''; });
    fetch('/api/lead', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify(body) })
      .then(function (r) { return r.json().catch(function () { return {}; }).then(function (d) { return { ok: r.ok && d.ok, d: d }; }); })
      .then(function (x) { if (!x.ok) return err(s, form.getAttribute('data-error') || 'Something went wrong. Please try again or call us.'); finish(x.d); })
      .catch(function () { err(s, form.getAttribute('data-error') || 'Something went wrong. Please try again or call us.'); });
  });
  paint();

  // tiny estimator (calculator section)
  [].slice.call(document.querySelectorAll('[data-calc]')).forEach(function (box) {
    var cfg = JSON.parse(box.getAttribute('data-calc')), out = box.querySelector('.calc-n');
    function val(id) { var el = document.getElementById('c_' + id); return el ? el.value : 0; }
    function calc() {
      var t = cfg.base; cfg.terms.forEach(function (x) { t += x.map ? (x.map[val(x.input)] || 0) : Number(val(x.input)) * x.rate; });
      var lo = Math.round(t * (1 - cfg.spread) / cfg.round) * cfg.round, hi = Math.round(t * (1 + cfg.spread) / cfg.round) * cfg.round;
      out.textContent = '$' + lo.toLocaleString('en-US') + ' to $' + hi.toLocaleString('en-US');
      [].slice.call(box.querySelectorAll('.rv')).forEach(function (r) { r.textContent = val(r.getAttribute('data-for')); });
    }
    box.addEventListener('input', calc); calc();
  });
})();
