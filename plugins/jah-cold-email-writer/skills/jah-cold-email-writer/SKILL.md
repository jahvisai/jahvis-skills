---
name: jah-cold-email-writer
description: Write short, honest cold emails that open with one true, recent fact about the reader and offer something useful before asking for anything, then save them as drafts for the owner to approve. Use for "write my cold emails", "draft the follow-up" or "make this cold email better". Never sends.
---

# Write cold emails a stranger would answer

Version 1. No one has measured these emails on real readers yet. Treat each rule as a good guess until your own replies prove it.

## Before you write

Read the offer in `target.md` or ask: what it is, who it is for, what they can give away free, and proof that is real. Use only those facts about the owner, and only the saved fact and quote about the reader. If the fact is missing, about someone else, a past job, or a signal past its end date, leave that person blank and say why. A blank is better than a guess. Old signals are never news. A current page about what they do today counts as a standing fact, even with no date. Never write it as news.

Check the **we do** and **we do NOT do** lists in `target.md`. Never offer anything outside the first list.

**Too many blanks?** When more than 1 in 4 people on a list stay blank, do a second pass before you hand over. First look for another true fact on a second page (their services page, a public register). If there is none, use a true sentence about their kind of business, from a page you save, and mark it `segment`. Write it about the group ("Most small offices we read about..."), never as if it were about them. Still nothing? Leave them blank.

## Plan the batch first

Ten emails with one shape read like a machine wrote them. Before you write, give each person a different way in and a different closing question. Good ways in: the fact as a statement, a question about the chore, the free thing first, one line about where you saw it. Target: no more than 3 in 10 emails share almost the same subject, opening, second line or closing question. Give each way a short name and save it as `pattern`, so results can be compared later.

## Pick the link

In one sentence for yourself: this fact means they probably have this chore, and the free thing helps with it like this. If you cannot write that sentence without stretching, use another fact or leave them blank.

## First email (step 1), 50 to 90 words

1. **Subject:** 2 to 5 plain words about their world, lowercase is fine. Never "Re:" and never a trick.
2. **Line 1:** the fact, said the way a person would say it. Not praise. Say where you saw it if that could feel odd.
3. **Line 2:** the chore that often comes with it, in the words they use at work, best as a question. Example: "Files like those can mean many people to chase. Do you know right now who is waiting on you?" You do not know their day, so never state it as a fact.
4. **Who and what:** your name and company, and one useful free thing. Name the one part that fits their chore, not the whole list.
5. **Ask:** one question they can answer with "yes", or one word to send back: "Reply 'checklist' and I'll send it." No meeting, link, file, picture or calendar. Stop after the ask. No "Thanks, Sam" at the end: the sender adds the name, company, address and stop line.

Aim for about 5 short sentences in words a 12-year-old knows. The subject and first line show before anyone opens the email, so keep the offer out of both. If `target.md` has real proof that fits this reader, such as a customer in the same trade, you may add one short, humble line of it.

## Make the offer fit

Most people change line 1 and paste the same offer to everyone. Change the offer line too. Finish this for each company: "I can help you ___", in 6 to 14 words, naming something they sell or do.

- Too general: "save time". Better: "see which coffee bags make money after shipping".
- Never promise more revenue or customers unless `target.md` says so.

## Another shape: 3 ideas

Use it only when the owner has 3 different things they really build. The owner picks what idea 1, 2 and 3 are about and writes 3 examples by hand. You only add the true detail. One idea with no real detail means the whole email goes back to the normal shape.

## Follow-up (step 2), under 60 words, 3 to 4 days later

It only reaches people who did not answer. Give something they can use without replying: one real tip from the free thing. Say it is the last one, and keep that promise. Use new words: no 5 words in a row from the first email. No link here either. You may end with "If this is not your job, who should I ask?" Never write only to ask if they saw the first one.

## Check each one

- **Swap test:** put another company's name in. If it still works, write it again.
- **Phone test:** the subject and the first 100 characters show on a phone. Do they sound like a person, about the reader?
- **Title test:** a long job title never goes into a sentence. Say "you run the office", not the title from their profile. Say a trade the way people say it: "PR", not "Public Relations and Communications".
- **Proof test:** point to the words in `quote` behind every claim about them.
- **Plain test:** within two sentences, is it clear who is writing and what they want?
- **Out loud test:** say it to a friend. Change any line you would not say.
- **Batch test:** read all drafts in a row, starting with the people you know least about. That is where weak ones hide.
- **Busy reader test:** read it as someone who gets 20 of these a day. Cut the line they would skip.

## Never

- A made-up number, customer, result or deadline. A claim that you met, used or loved something when you did not.
- "I hope this finds you well", "quick question", "circling back", advert words ("act now", "limited time", "risk-free", "discount"), "free" in the subject, em dashes, blanks like [NAME].
- More than one ask. "I saw you were searching for this." A "gift" or a "usual price" that is not real.
- Retired: signing with your first name, and admitting that you have no customers yet. Older examples may still show them.
- Our lack of customers, case studies, reviews or results. Never bring it up. Leave proof out and let the useful free thing do the work. Never hint at proof that does not exist.

## Save

A JSON list in `drafts.json`. The footer and stop line are added by the sender, so leave them out.

```json
[{"email": "...", "step": 1, "subject": "...", "body": "...", "author": "claude", "fact": "...", "fact_url": "https://...", "fact_kind": "signal", "pattern": "question-first"},
 {"email": "...", "step": 2, "subject": "the same subject", "body": "...", "author": "claude"},
 {"email": "...", "skip": "no true fact after two tries"}]
```

`fact_kind` is `signal` (it just happened), `standing` (true today) or `segment` (about their kind of business). Put each blank person in the file with `skip` and the reason, so the count is right.

Put step 1 and step 2 in the same file. For step 2, repeat the step 1 subject: the sender turns it into "Re:" so both land in one thread.

Run `python3 -m coldmail add-drafts drafts.json`, fix what it turns away and rewrite the drafts it says need another look, then tell the owner to run `python3 -m coldmail review`.
