# Sample output: jah-codex-review

One inspect run on a checkout change. The project, files and findings are made up.

## The command it runs

```bash
python3 "$XR" inspect --base 9c1e4f2 \
  --claim "customers are never charged twice" \
  --record .planning/INSPECTION-checkout.json
```

## The verdict

```json
{
  "verdict": "revise",
  "summary": "The double-charge claim fails on a network timeout. One minor webhook issue.",
  "findings": [
    {
      "id": "F1",
      "severity": "critical",
      "path": "checkout/pay.ts:88",
      "evidence": "On a network timeout, retry() calls createCharge() again with a new idempotency key, so a slow first charge and the retry both succeed. The claim 'customers are never charged twice' is false.",
      "fix": "Create the idempotency key once per order and pass it to every retry."
    },
    {
      "id": "F2",
      "severity": "minor",
      "path": "api/webhook.ts:41",
      "evidence": "A failed signature check is logged but the handler still returns 200, so the provider never retries.",
      "fix": "Return 400 on a failed signature check."
    }
  ],
  "inspected": ["checkout/pay.ts", "checkout/retry.ts", "api/webhook.ts", "tests/pay.test.ts"],
  "limitations": ["Did not run the tests; read-only review."]
}
```

## What Claude does next

| Finding | Sent to | Result |
|---|---|---|
| F1 critical | The session that wrote the change | Fixed, plus a test that fails on the old code |
| F2 minor | The same session | Fixed |
| Round 2 inspect | Codex | `approved`, 0 findings |
