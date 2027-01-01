---
name: jah-cold-list
description: Build a small list of the right people for cold email from public records, maps, job posts or company sites, with a true fact, a source page and a checked address for each. Works free, and can use Clay or another paid finder for the gaps. Use for "find leads", "build my cold email list" or "who should I email". Not for writing the emails.
---

# Build a small, checked list

Goal: 20 good people beat 500 weak ones. Every row is a real person who still works there, with a page that proves it.

## Find

1. **Target:** use `target.md` and `signals.json`. If there is no target, ask for business type, area, size and job title.
2. **Start with companies that show a signal now.** Then fill up from a source anyone may use: state licence files, a public register, Google Maps, or a trade group's public member page. With Clay connected, its people and company search is a good free start. Never buy or trade a ready-made list. Skip pages behind a login and pages that say the list may not be used for selling.
3. **Find the decision maker** and one true fact about the company or their work, with its page and date. Two kinds count: a **signal** (something that just happened, only until its end date) and a **standing fact** (what they do now, from a page that is still current). A signal past its end date is not a signal any more. It only counts if a live page still shows it is true today, and then it is a standing fact. Never use a past job or an undated page as news. Copy the sentence that proves it into `quote`.

## Clean before you pay

4. Drop titles that do not buy, chains, and companies outside the area. If you cannot tell the size or the owner, mark the row "unsure" and let the owner decide.
5. Fix names: remove licence codes and letters after the name (PA, CRS, MBA), "Inc" and "LLC", and capitals.
6. Keep one person per company: the job title that `target.md` names first, or else the most senior.

## Find the address

7. **Free first:** an address the person or company shows openly on a public page. Save the page. If a page hides the address from robots, do not decode it: leave it for the owner to read by eye, or use step 8. A shared inbox (info@, office@) is fine only when the owner runs a tiny firm and agrees.
8. **Then a paid finder, only for the gaps,** if the owner has one. Say the price as "up to" and wait for a yes. With 10 people or fewer, one yes covers all of them: 7 people is fine, you never need 10. With more, run 10 first and show the result before paying for the rest.
9. **Never guess** an address from a pattern.
10. **Match check, every row:** the part after the @ must be the same business as the company in the row. A different business is a wrong match, so drop it. A solo owner who shows a free address (such as gmail.com) on their own official site is "unsure": ask the owner before you keep or drop it.

## Save and check

11. Save `list.csv`: `email,first_name,last_name,company,title,city,source_url`. Save `facts.json`: `{"email", "fact", "quote", "fact_url", "fact_date", "kind": "signal or standing", "signal", "signal_ends"}`.
12. Run `python3 -m coldmail add-people list.csv --source "where it came from"`.
13. Run `to-check to-check.csv`, let the owner upload it to an address checker (Reoon gives 20 free checks a day, checked December 2026), save the results as `results.csv` with a column named `email` and one named `status` or `result`, then run `add-checks results.csv`. Only `ok`, `safe`, `valid` and `deliverable` pass. A catch-all or unknown result does not.

On a first list, stop at 5 people. Ask the owner to open each source page and say if the fact is true. When a row is wrong, fix `target.md`, not the row. Then build the rest.

Every company you looked at ends in one place: on the list, dropped with a reason, or "unsure or site unreachable".

Tell the owner how many you looked at and why each one was dropped. Do not print the addresses.
