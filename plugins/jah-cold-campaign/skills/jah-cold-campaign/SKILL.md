---
name: jah-cold-campaign
description: Run a whole cold email campaign from one target customer, step by step, from "who is it for" to drafts waiting for the owner's approval. Use for "build me a campaign", "find leads that fit and write to them", "turn my ideal customer into a campaign" or "run it again for a new area". Never sends.
---

# Build one campaign, start to finish

This skill runs the others in order and keeps count. It stops at drafts. The owner approves and sends.

## 1. Agree the target (one question at a time)

Ask only what `target.md` does not already answer. Never fill in an answer yourself.

1. Who is the buyer? Exact job titles, and titles that look right but never buy.
2. Which companies? Type, size and where.
3. Where are the people based?
4. How many good leads? Suggest 20 for a first campaign.
5. Who must never be emailed? Customers, competitors, big chains, friends.
6. What do you offer, what can you give free, and what proof is real?
7. What do you NOT do? This list stops false promises later.

Then test the offer, because a weak offer beats good writing. Say which of these is true and suggest one fix for each: it is boring, it is the same as everyone else's, it promises too much without proof, or a stranger can't say what it is after one read. The best free thing is a small service that others charge for, done for this one reader: a check, a list, a rewrite. An ebook, a template or a case study is weaker. It must fit the thing you sell.

Say it back in one short paragraph. Wait for a yes. Save it as `target.md` (shape: `examples/target.example.md`).

Test it on 5 real companies the owner knows, 3 good fits and 2 bad ones. Say yes or no for each, with the reason. If one is wrong, fix the target first.

## 2. Pick the reasons to write now

Run `jah-cold-signals`. The owner picks one to three signals.

Testing two kinds of companies? Give each its own `--source` name, so `results` can show them apart.

## 3. Build the list in rounds

Run `jah-cold-list` for the exact target first (round 1). If it falls short, say how many you found and ask which one rule to loosen: area, size, type or signal. Each change is a new round with its own label. Never loosen a rule without asking.

Before anything that costs money, give the full price as "up to" and wait for a yes. The real price can end up higher than the listed one, so check the balance before and after. With more than 10 people, run 10 first and show what came back.

## 4. Write

Want to know if the emails work at all? Before writing, offer to leave some people out by chance: `holdout "<the --source name>" --percent 20`. They get no email, so you can compare later.

Run `jah-cold-email-writer` on people who passed the address check. It mixes the openings and asks across the batch. If more than 1 in 4 people stay blank, it does its second pass before you go on.

## 5. Load as drafts

- Own sender: `add-people`, `add-checks`, `add-drafts`, then ask the owner to run `review`.
- Instantly without this sender: show the drafts one at a time in the chat. Save only those with a yes, with the columns Email, First Name, Last Name, Company Name, Subject_line, Email_body, Follow_up_body, as `instantly.csv`. Leave out everyone in `stops.csv`.
- Instantly with this sender: after the owner approves both emails in `review`, run `export-instantly`. It writes the follow-up too, in `Follow_up_body`. The export refuses until `stop_sync` and `providers.instantly` are filled in. The campaign stays paused until the owner turns it on.
- A longer sequence, only in Instantly: after 200 people got 2 emails without a complaint, offer emails 3 to 10 in `sequence.json`. Each one gives something new. Run `check-sequence` and show each one to the owner. The rules are in `instantly/README.md`.
- Outgrown this sender? "Move from the starter" in `instantly/README.md` keeps the domain and mailboxes.

## 6. Show the count

Every person must be in exactly one row, and the rows must add up.

| Found | Wrong title or company | Unsure or site unreachable | Second person at the same firm | No address, or only a hidden or shared one | Address at another business | Address failed the check | No true fact | Drafts ready |
|---|---|---|---|---|---|---|---|---|

Then name anything in the target you could not check, and the next step for the owner. Three yeses, never one: yes to the list, yes to each email, yes to turning sending on.

Check the sum before you show it: the row must add up to "Found". Add the blank rate: people with no true fact, divided by people looked at for writing.

Save the count in `campaigns/<date>-<name>.md` so the next run can use the same target and skip everyone already seen.
