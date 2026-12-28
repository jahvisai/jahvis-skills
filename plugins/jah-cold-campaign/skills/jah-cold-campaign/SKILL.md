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
- Instantly without this sender: show the drafts one at a time in the chat. Save only those with a yes, with the columns email, first_name, last_name, company_name, subject_line, email_body, follow_up_body, as `instantly.csv`. Leave out everyone in `stops.csv`.
- Instantly with this sender: after the owner approves both emails in `review`, run `export-instantly`. It writes the follow-up too, in `follow_up_body`. The export refuses until `stop_sync` and `providers.instantly` are filled in. The campaign stays paused until the owner turns it on.

## 6. Show the count

Every person must be in exactly one row, and the rows must add up.

| Found | Wrong title or company | Unsure or site unreachable | Second person at the same firm | No address, or only a hidden or shared one | Address at another business | Address failed the check | No true fact | Drafts ready |
|---|---|---|---|---|---|---|---|---|

Then name anything in the target you could not check, and the next step for the owner. Three yeses, never one: yes to the list, yes to each email, yes to turning sending on.

Check the sum before you show it: the row must add up to "Found". Add the blank rate: people with no true fact, divided by people looked at for writing.

Save the count in `campaigns/<date>-<name>.md` so the next run can use the same target and skip everyone already seen.
