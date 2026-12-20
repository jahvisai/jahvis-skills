# Sample: plan page for Bright Smile Dental (made-up business)

Build the review copy:

```
python3 scripts/build_plan.py --client bright-smile-dental --review
REVIEW COPY written: bright-smile-dental/plan/site  (9 sections, 3 ideas, 2 questions, 6 ad files)
```

The client sees a sign-in page first. After the password: a dark sidebar with 9 sections and a Still Open count, and a
bar at the bottom with their name, "0 of 5 answered", Next question and Send. Each ad card shows its pictures, its words,
and **Yes**, **Change it** and **No**. Still Open lists what is left, and each line jumps to its place. One **Approve
this plan** button records the typed name and date.

The KPIs section, as the download gives it (first rows):

```
| Number | What it means | Our target | Average for other businesses | We step in when |
|---|---|---|---|---|
| Cost per lead | What we pay in ads for 1 sent form. A lead is 1 person who gave us their details. | $45 or less | $61.56 (2026) | An ad spent $225 with 0 results. Each result adds $67.50 |
| Cost per new customer | What we pay in ads to win 1 real customer. This number matters most. | $75 or less (estimate) | No fair average found yet | Over $117 each |
```

Once `reports/latest.json` exists, the same build has a Weekly report section on top (first lines of its download, with
made-up numbers):

```
HOSTED build written: bright-smile-dental/plan/site  (10 sections, 3 ideas, 2 questions, 6 ad files)

# Weekly report: Dec 14 to Dec 20
**On target.** 13 leads last week at $76.92 each. Under our $87.50 target.
| Number | Last week | Compared with |
|---|---|---|
| Spent | $1,000 | Week before: $1,000 |
| Leads | 13 | Week before: 12 |
```

After 1 test answer from the live review copy:

```
python3 scripts/export_answers.py --client bright-smile-dental --from-blob --test
TEST OK: 1 test answers arrived. Nothing was written.
```

After the client answers, `export_answers.py --from-blob` writes `plan/answers.json`:

```json
{
  "approved": {"name": "Dr. Lee", "at": "2026-12-20T11:00:00.000Z"},
  "ideas": {
    "i01": {"choice": "yes", "note": "", "by": "Dr. Lee", "at": "2026-12-20T10:00:00.000Z"},
    "i02": {"choice": "change", "note": "Say 30 days", "by": "Dr. Lee", "at": "2026-12-20T10:05:00.000Z"}
  },
  "questions": {
    "q-1a2b3c4d": {"question": "Which phone number should the booking page show?", "text": "555 0100", "by": "Dr. Lee", "at": "2026-12-20T10:07:00.000Z"}
  },
  "comments": {"kpis": {"text": "Targets look fine", "by": "Dr. Lee", "at": "2026-12-20T10:07:00.000Z"}}
}
```

and `brief.json` now says `i01`: `approved`, `i02`: `change` (with the note), `i03` still `proposed`.

A build that is refused looks like this (kpis.json had no benchmark source):

```
PLAN NOT BUILT. Fix these:
 - kpis.json: benchmarks[0].source is missing
```

Screenshot: `assets/plan-page.png`.
