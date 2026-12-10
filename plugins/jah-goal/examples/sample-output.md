# Sample output: jah-goal

The contract file for one ask. The business is made up.

`.planning/GOAL-spring-winback.md`

```markdown
# GOAL: spring-winback

## Goal
Every past customer from the last 2 years gets one spring offer email and can book a visit from it.

## Done rows
| # | Unit | Deliverable | Check |
|---|---|---|---|
| 1 | List | past-customers-spring.csv from the booking tool | Row count matches the booking tool's customer report (2 years) |
| 2 | Email | Draft in the email tool, 3 short lines, 1 booking link | Test email arrives; the link opens the booking page |
| 3 | Tracking | Booking link carries ?src=spring | A test booking shows src=spring in the booking tool |
| 4 | Whole thing | Email sent to the list | Email tool shows the send to every contact on the list, 0 bounced above 5 percent |

## Non-goals
- No new email tool. No paid ads. No text messages.

## Decisions for the user
- The discount (default: 10 percent off the first spring visit).
- The send date (default: the first Monday in March).

## Open questions
- Include customers who cancelled? (default: no)

## Plan
| Step | Model | Where it runs | Why |
|---|---|---|---|
| 1 | Smaller model | Subagent | Bulk export and count, no judgment |
| 2 | Main model | This session | Wording needs judgment |
| 3 | Main model | This session | Short dependent step |
| 4 | Main model | This session | Needs the user's yes first |

Extra review: project checks only.

## Result (2026-03-02)
| # | Verdict |
|---|---|
| 1 | PASS: 212 rows, matches the report |
| 2 | PASS |
| 3 | PASS |
| 4 | PASS: sent to 212, 3 bounced |
```
