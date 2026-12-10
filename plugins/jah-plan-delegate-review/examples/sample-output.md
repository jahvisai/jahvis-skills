# Sample output: jah-plan-delegate-review

The plan and final report from one run. The project and files are made up.

## The plan (written before any code)

```
Task: add a reschedule link to the booking confirmation email.

1. lib/links.ts: add rescheduleUrl(booking) that returns
   https://<site>/reschedule?t=<booking.token>. Use the signed token, never the id.
2. lib/email/confirmation.ts: in buildConfirmation(), add a line under the time:
   "Need a new time? Reschedule here: <rescheduleUrl>".
3. tests/confirmation.test.ts: assert the email body holds the reschedule URL
   with the token.

Check command: npm test
```

## The final report

```
Planned: 3 steps (link helper, email line, test).
Helper did: changed lib/links.ts and lib/email/confirmation.ts, added
  tests/confirmation.test.ts.
Fixed in review: rescheduleUrl used booking.id instead of booking.token
  (step 1 said token). Changed it and updated the test.
Check: npm test -> 42 passed, 0 failed.
```
