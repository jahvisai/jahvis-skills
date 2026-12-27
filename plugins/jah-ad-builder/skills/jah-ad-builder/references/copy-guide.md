# Write the ad copy

Write in the advertiser's own voice (their `reference/voice.md` or brand voice file when there is one) and use only their facts: `advertiser.json` (or an old `client.json`), the offer and proof sheets. Brackets in a template are questions to ask, never blanks to invent.

## What to produce for each ad

- **Primary text:** up to 5 options. The first line is the hook. Meta can cut long text, so put the point in the first 125 characters.
- **Headlines:** up to 5. Two default numbers: over 27 characters is a note (Facebook feed on a phone cuts there), over 40 fails (most placements cut there). The advertiser's `rules.md` can change either one (`- Headline max characters: 60`, `- Headline warn characters: 30`). The validator prints which set it used.
- **Descriptions:** up to 5, short, optional.
- **Button:** one of the CLI's values: APPLY_NOW, BOOK_TRAVEL, BUY_NOW, CONTACT_US, DOWNLOAD, GET_OFFER, GET_QUOTE, LEARN_MORE, NO_BUTTON, OPEN_LINK, SHOP_NOW, SIGN_UP, SUBSCRIBE, WATCH_MORE.
- **Address:** the landing page with 5 tags: `utm_source=meta`, `utm_medium=paid`, `utm_campaign=<campaign>`, `utm_term=<ad set>`, `utm_content=<ad name>`.

## Four shapes that work for most offers

1. **Result first.** Result, number, time. "Whiter teeth in 1 visit for $199." or "Read music in 30 days, $19 a month." Then proof, then the next step.
2. **Problem first.** Name the problem in the buyer's words. Say what changes. Offer the next step.
3. **Risk first.** Lead with the guarantee. "Not happy? You get your money back." Then what they get.
4. **Proof first.** A real number or name, then the offer. "212 members practise with us every week. Join for $25 a month."

Across the options for one ad, use at least one that talks about what the buyer gains and one about what they avoid losing. Three rewrites of the same pitch are one option, not three.

## Rules

- Lead with the result the buyer gets, not how you make it. "Saves 20 hours a week" beats "AI-powered". Show the how after the result, or not at all.
- Say "when you", not "if you": "when you join, your first class is live tonight" beats "if you sign up".  Talk about the action, never the buyer's personal situation in health, money or housing ads.
- Add "(Results vary.)" to any ad that quotes a customer's result. Only real results, with the customer's OK: never a made-up review or quote.
- Urgency must be real: an actual date or an actual limit. No invented countdowns.
- Plain words, short sentences, digits for numbers.
- No dashes used as punctuation and no hype words, by default. Both are defaults an advertiser's `rules.md` can change (`- Dashes allowed: yes`, `- Hype words allowed: yes`).
- Obey the advertiser's `rules.md` (every line in it) and the old `rules[]` list in `advertiser.json` or `client.json`. Health, money and housing ads have extra limits: never describe the reader's personal situation, and never promise a medical or money outcome.
- Name the one thing you want the person to do, once.

## Name the format of each ad

Say which format each ad is. It tells you what the account is missing. If the last 4 ads were all talking heads, the untested format is the gap.

| Format | Job | Note |
|---|---|---|
| Comparison static | Conversion | Us against the pricier or older way, with claims a reader can check |
| Transformation (before and after) | Conversion | Not for health or body claims: Meta rejects them |
| Sale or offer static | Conversion | Price first, with a real deadline |
| Meme static | Top of funnel | Cheap attention |
| Founder talking head | Consideration | Origin and what makes you different. A phone video is fine |
| Pain-point talking head | Conversion | Name the problem, then the product as the fix |
| Explainer on a green screen | Consideration | Explain the problem, then the fix |
| Unboxing from the buyer's point of view | Consideration | Looks real, not polished |

## Name things the same way every time

- Campaign: `<Offer> | <Result> | <YYYY-MM>`
- Ad set: `<Audience> | <Result> | <YYYY-MM>`
- Ad: `<idea> | <format> | v<number>`

Good names are what make the account readable in 3 months.
