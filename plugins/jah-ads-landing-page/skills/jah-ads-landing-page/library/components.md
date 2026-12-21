# Section components you can swap

Every page is a list of sections in `landing/page.json`. Change a section's `"c"` to swap it. All are our own code (`scripts/components.py`, styled in `shared/sections.css`). The first section must be a `hero.*`.

| Component | Use it for | Notes |
|---|---|---|
| `hero.quote` | address first, price fast | form inline in the hero |
| `hero.visit` | book a visit | reason first |
| `hero.quiz` | quiz | one question per screen |
| `hero.poster` | full photo, big type | trial, gym |
| `hero.statement` | text-led, formal | consultation |
| `hero.product` | one product | picker + price |
| `hero.app` | software | product screen |
| `hero.event` | event | date and place first |
| `hero.voucher` | local offer | coupon card |
| `hero.donate` | donation | amount step in the hero; the gift is finished on the donation page |
| `hero.phone` | app waitlist | phone mock plus https store buttons |
| `funds`, `gifts` | donate | funds `pct` add to 100; both need a `source` on real builds |
| `screens` | app | up to 3 mini phone screens |
| `signature` | any | added by the builder from `design-brief.json`, not written by hand |
| `ticker`, `steps`, `agenda`, `features`, `tabs` | explain | `tabs` is CSS only, max 4 |
| `proof.band`, `proof.stats`, `proof.credentials`, `tiles`, `team` | proof | needs a `source` on real builds |
| `comparison`, `gallery`, `calculator`, `pricing`, `schedule`, `info`, `faq`, `cta` | decide | `calculator` has a slider |
| `disclaimer` | regulated | required for visit, quiz, consult |

Sticky bar: set `"sticky": {"mode": "phone" | "cta" | "both"}`. Phone first: on a phone the call and the main button stay in reach.

## Forms (the "flow")

- **Layouts:** inline (address first), steps (one question each).
- **Question types:** `choice` (tap to go on), `text`, `select`. The contact step is always last.
- **Conditional questions:** `"show_if": {"q": "job", "in": ["repair"]}`.
- **Routing:** in `routing.rules`. Each rule has `if` (a list, all must match; use `eq`, `in` or `not_in`) and a `route`: `redirect` (a page on your site like `/thank-you/urgent`, or an https calendar link), `inbox` (which mailbox or Slack channel is told) and `lead_event: false` (save the lead but do not count it as a Lead in Meta, for people who are "just planning"). First match wins. The server decides the route, not the browser.
- **Notices:** set the variables in `.env.example` and the business gets an email, a Slack message, or both when a lead is saved. If the notice fails, the lead is still saved.
