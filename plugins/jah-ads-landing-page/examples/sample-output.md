# Sample output: Bright Smile Dental (a made-up business)

You say: "Make a landing page for Bright Smile Dental. The ad promises a new patient exam, X-rays and a cleaning for $99."

Claude looks up "dentist" in `library/index.json`: best template Book a Visit (style A), runner-up Local Voucher. It copies the sample into the client folder and replaces the sample facts:

```
python3 scripts/build_page.py init --client example/bright-smile --template visit --style a
python3 scripts/build_page.py build --client example/bright-smile --idea new-patient-99 --pixel-id 123456789012345 --regulated-ok
```

`--regulated-ok` is there because a dentist is a regulated business: the owner read the warning list and said yes first. Without it:

```
STOP: template 'visit' is for a regulated business (health, legal, money or housing). Show the owner the warning list in SKILL.md, get a yes, then build again with --regulated-ok
```

```
OK: built example/bright-smile/landing (template visit, style a, questions: reason, patient)
headline match with the ad: 100%
```

The folder it makes:

```
landing/
  index.html                the page and the form (CSS and the small form script are inside)
  thank-you/index.html      the default thank-you page
  thank-you/urgent/index.html   where "tooth pain" goes
  api/lead.js               the one Vercel function
  lib/lead.js               save, route, notify, hash and send
  lib/routing.json          which answer goes where
  fonts/  assets/hero.jpg
  vercel.json  package.json  .env.example
```

Routing in this page: "Tooth pain or a broken tooth" goes to `/thank-you/urgent` and tells the urgent inbox. Every other answer goes to `/thank-you`.

When the headline drifts from the ad:

```
STOP: message match 0%: the page headline 'Welcome to our website' does not repeat the ad promise. Needs 70%.
```

When a regulated page has no disclaimer, or a sample photo is left in a real page:

```
STOP: this template is regulated: add a disclaimer section
STOP: the hero uses a library sample photo. Use the client's own photo
```

Two leads on the local test server (fake store, fake Meta, fake email and Slack):

```
saved  leads/2026-12-19/<event_id>.json         route: default
to     graph.facebook.com   Lead   same event_id   hashed email: yes
notice email: sent   slack: sent
saved  leads/2026-12-19/<event_id>.json         route: urgent   notice to: urgent inbox
```

Then the browser opened `/thank-you` (first lead) and `/thank-you/urgent` (second).
