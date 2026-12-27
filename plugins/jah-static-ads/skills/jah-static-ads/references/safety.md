# What this skill refuses, and why (checked 2026-12-19)

The script enforces these in `scripts/rules.py`. Laws and Meta's policies change: open each source before you rely on it. This is not legal advice.

| Refused | Why | Source |
|---|---|---|
| A fake customer, patient, reviewer or testimonial (an AI person saying "I used this") | The FTC rule on fake reviews and testimonials makes it illegal to create or sell a testimonial that misrepresents that the person exists or that they used the product. | [1] [2] |
| A review that is not real, or a quote not copied from your own file | An endorsement must reflect the honest experience of someone who tried the product. | [2] |
| A generated result, or any before and after made with AI | Results shown must be real. Meta's Health and Wellness policy does not allow weight-loss or wrinkle and filler side-by-side images, and lists teeth whitening and dental, food, fitness and non-permanent beauty as exempt. Read the live page for your category. | [3] |
| A product that looks or does something it does not | The picture is made from a reference photo and compared with the real thing. Meta lists deceptive claims among prohibited commercial practices. | [4] |
| A real person who is not put forward by the advertiser, a stranger shown as a real person, a public figure, or an invented founder, customer or reviewer | Use of a person's likeness needs their permission (right of publicity and impersonation rules vary by place). The skill shows only people listed in advertiser.json `people`, made from their own reference photos. A written OK file is asked for only when the advertiser's `rules.md` switches it on. | none official read: your decision |
| A child in an AI picture (default) | Off unless the advertiser's `rules.md` says `- Children: yes` under `## AI pictures`. | your decision |
| Invented numbers, awards, ratings, prices, deadlines | A stat needs a named source and a link. Every number on the picture must be in the offer, proof or facts in advertiser.json (or an old client.json). | [2] |
| Stripping AI labels or picture metadata | Meta labels ads made or significantly edited with its AI tools as "AI info", and says it also uses industry signals to detect AI in third-party content. Do not remove provenance data such as SynthID or C2PA. | [5] [6] |

What the skill does about labels: the original AI picture is kept untouched in `creative/<idea>/source/`. Each finished PNG gets a text note (`ai-disclosure`). The launch row has an `ai` block (engine, model, who confirmed the likeness, whether a made-up person is shown). Gemini and Google images carry SynthID by design.

## Sources

1. FTC, Rule on the Use of Consumer Reviews and Testimonials, 16 CFR Part 465: https://www.ecfr.gov/current/title-16/chapter-I/subchapter-D/part-465
2. FTC, Endorsement Guides: What People Are Asking: https://www.ftc.gov/business-guidance/resources/ftcs-endorsement-guides-what-people-are-asking
3. Meta Advertising Standards, Health and Wellness (version dated 2026-07-22): https://transparency.meta.com/policies/ad-standards/restricted-goods-services/health-wellness
4. Meta Advertising Standards, Prohibited commercial practices: https://transparency.meta.com/policies/ad-standards/
5. Meta, Expanding GenAI transparency for Meta's ads products: https://about.fb.com/news/2025/02/gen-ai-transparency-metas-ads-products/
6. Meta, Our approach to labeling AI-generated content: https://about.fb.com/news/2024/04/metas-approach-to-labeling-ai-generated-content-and-manipulated-media/

Not confirmed from an official page when this was written: a rule that requires a "this is AI" disclosure on a virtual presenter, and Meta's own page on unrealistic outcomes (it did not load). The skill treats both cautiously.

## What one advertiser can change

In that advertiser's `rules.md`, never in the skill: AI pictures of listed people (default yes), a written OK file before a real person is shown (default no), the product only from a real photo (default no), children (default no). The honesty rows above (fake reviews and quotes, AI before and after, invented numbers, AI labels) cannot be switched off.

The check on an AI person's role reads words: a listed kind of person (customer, member, staff and the like), a word that ties the person to the business or calls them real ("our", "real", "loyal"), and the business's own name. No word list is complete, so it is a net under the rule, not the rule. Never write a role that presents a made-up person as tied to the business, whatever words it uses.
