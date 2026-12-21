# Deploy and prove it

Do this only after the person says yes. It creates things in your Vercel account.

1. `cd landing && npm install`.
2. Create a private Blob store (Vercel CLI 50.20 or newer): `vercel blob create-store <name> --access private --yes`, then connect it to the project (Storage tab, or `vercel link` first).
3. Add variables in Vercel (Project, Settings, Environment Variables): `META_PIXEL_ID`, `META_CAPI_TOKEN` (the server key from Events Manager), and optional `CRM_WEBHOOK_URL`, `DEFAULT_COUNTRY_CODE`, `REQUIRE_PHONE`. Do not commit values.
4. `vercel deploy` (a preview), then open the preview link.
5. **Test mode.** In Events Manager, Test Events tab, copy the test code. Add `META_TEST_EVENT_CODE` to the preview environment, redeploy, open the page, submit the form with a real-looking test name and email. Events Manager must show one event (the name `build` printed as "Meta event", usually `Lead`) from the browser and one from the server, joined as one (deduplicated).
6. **Clean up.** Remove `META_TEST_EVENT_CODE`. Test events still count as real events. Delete the test leads from the store.
7. Promote to production. Open the page from a real ad preview link and submit once more with the code off, then check the lead file and Events Manager.

The Vercel steps above were not run for this skill (it never deploys on its own). The local test server and the node tests were.


## Notices (optional)

Add `RESEND_API_KEY`, `NOTIFY_EMAIL_FROM`, `NOTIFY_EMAIL_TO` (and `NOTIFY_EMAIL_TO_<INBOX>` for routes with an inbox) and/or `SLACK_WEBHOOK_URL[_<INBOX>]` in the host's variables. Submit one test lead and confirm the notice arrived. If it did not, the lead is still saved: read the `.status.json` file next to the lead. Real email and Slack sends were not tested in this plugin (they are faked in the tests).

## Local test of routing

`node scripts/dev_server.mjs landing`, open `http://localhost:4173/?utm_source=meta&fbclid=test`, click each answer path and check the address you land on, then open `/__log`.
