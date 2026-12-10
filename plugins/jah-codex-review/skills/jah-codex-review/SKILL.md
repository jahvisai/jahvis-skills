---
name: jah-codex-review
description: "Cross-vendor review by the OpenAI Codex CLI. PLAN mode reviews a plan before building (approved, revise, blocked); INSPECT mode reviews a finished change from a base commit, untracked files included. Use before merging a diff over about 400 lines or anything touching payments, credentials, deploy paths or a claimed security mechanism. Triggers: 'codex review', 'cross-vendor review', 'second AI review', '/jah-codex-review'."
---

# jah-codex-review

Claude reviewing Claude is one model family checking itself; both share the same blind spots. This skill gets
a truly different second opinion from Codex (`codex exec`, signed in with the user's ChatGPT plan, so it uses
that plan's limits, not Claude's).

All Codex calls go through one helper next to this SKILL.md, which enforces the rules in code:

```bash
XR="<this skill's base directory>/scripts/xreview.py"
```

## When it fires

Only on a real trigger, never "to be safe":

- A diff over about 400 lines, or a plan for a build that will produce one.
- Anything touching payments, credentials or keys.
- Anything touching production deploy paths.
- Any claimed security or trust mechanism ("the lock prevents X", "the check rejects Y"). Same-family review
  misses this kind most often.

Below those triggers, the project's own checks are enough. Plan mode is worth it for payments, credentials,
production deploys or a security claim; a size-only trigger gets inspect alone. Line counts leave out
lockfiles, generated files and test fixtures.

## Run it with the Bash sandbox off

Codex starts its own sandbox and writes under `~/.codex`, so inside Claude Code's Bash sandbox it fails at
startup with `Operation not permitted`. That is the sandbox, not a broken login. Run `xreview.py` with the
sandbox off for that one command and tell the user why. The helper keeps the reviewer itself read-only (below).
It takes no secrets as arguments and never prints credentials.

## Mode 1: plan review (before building)

1. Save the plan to a file in the repo (for example `.planning/PLAN-<slug>.md`): goal, checkable acceptance
   criteria, ordered steps with the riskiest unknown first, exact proof commands, non-goals.
2. Pick 2 to 5 **claims**: the guarantees the plan promises ("the migration can be undone", "requests without
   a login are rejected"). The reviewer attacks each one. With no claims it picks its own.
3. Run a round:

```bash
python3 "$XR" plan --plan .planning/PLAN-<slug>.md --claim "<claim 1>" --claim "<claim 2>"
```

4. Read the verdict. The reply is schema-checked: `approved` cannot have a critical or major finding and must
   name what it inspected, `revise` must have a critical or major finding, `blocked` must have a finding. A
   broken, empty or unfinished reply is rejected (exit 2) and does not count as a round.
5. **Decide every finding** before the next round. The helper refuses round N+1 until each finding of round N
   is logged, accept or reject, with a reason:

```bash
python3 "$XR" arbitrate --plan .planning/PLAN-<slug>.md --finding F1 --decision accept --reason "fixed in step 3"
```

   Accepted: edit the plan. Rejected: the reason goes into the next prompt so the reviewer can drop or sharpen
   it. An unchanged plan with nothing rejected is refused.
6. Repeat from step 3. Later rounds resume the same reviewer session, so it remembers its points. **The cap is
   5 rounds.** At the cap, report the disagreement to the user with both positions; never fake agreement.
7. On `approved` the helper saves the plan's SHA256 in `<plan>.xreview.json`. Before building, run
   `python3 "$XR" check --plan <plan>`: exit 0 only if the plan is unchanged since approval.

`blocked` means a decision, access or fact is missing. Say whose it is (yours or the user's), resolve it, then
run again.

## Mode 2: inspect (after building)

1. **Before the build starts, record the base:** `git rev-parse HEAD` (or `EMPTY` for a repo with no commits).
2. After the build, with the project's checks already passing, run:

```bash
python3 "$XR" inspect --base <recorded-sha-or-EMPTY> --claim "<claim 1>" --record .planning/INSPECTION-<slug>.json
```

3. It covers tracked, staged, deleted **and untracked** files, in a fresh Codex session. The tree is
   fingerprinted before and after: if any file changed while the reviewer ran, the verdict is thrown out
   (exit 4). Run `git status` and revert if the reviewer wrote anything.
4. Later edits void it: `python3 "$XR" check --inspection .planning/INSPECTION-<slug>.json` returns 0 only if
   the whole tree still matches. If you fix code after an inspection, inspect again.

## What the helper guarantees

| Guard | How |
|---|---|
| Reviewer cannot write | `-s read-only`, approval policy never; resumed turns stay read-only. Tree fingerprint before and after catches anything else. |
| No extra tools | `--ignore-user-config` drops every MCP server in `~/.codex/config.toml`. |
| Plan billing | `OPENAI_API_KEY` and `CODEX_API_KEY` are removed from the child; a login that is not a ChatGPT plan is refused. |
| No hang | The prompt goes on stdin, and a 600 second timeout stops the whole process tree. |
| Checked verdict | `--output-schema` plus a second check in the helper (`schemas/verdict.schema.json`). Exit 0 means "valid turn", never "approved". |
| Nothing left in the repo | Prompt, events and logs go under `$JAH_XREVIEW_HOME` (default: the system temp folder); only a small record file sits next to the plan. |

Exit codes: 0 valid turn, 1 `check` says not approved, 2 invalid turn, 3 refused before running (cap,
undecided findings, bad input), 4 tree or plan changed during the review.

Both prompts end with a hunt beyond the claims: race conditions, unchecked error paths, security bypasses,
resource leaks, tests that cannot fail, and any place a comment or doc promises a mechanism the code does not
have. The wording lives in `plan_prompt` and `inspect_prompt` inside `xreview.py`.

## Routing the findings

- Inspect findings go back to the session that WROTE the change, with its context: "Fix findings 1 to N. For
  each: the fix, a test that would have caught it, or if you dispute it, the concrete argument."
- A writer never silently drops a finding. In plan mode the `arbitrate` log is that record.
- Every fixed finding gets a test that would have caught it.
- If the fix was big, run inspect on the NEW change before merging. **Cap: 2 inspect rounds per change**; after
  that, report the open findings to the user with both positions.
- Never accept a "fixed" claim without re-running the project's checks yourself.

## If the helper cannot run

Run the review by hand: `codex exec --sandbox read-only --ignore-user-config "<prompt>" < /dev/null`. Keep
the `< /dev/null`, say "Do not modify files" in the prompt, keep the hunt-beyond-the-claims line, and check
`git status --porcelain` afterward (a changed tree means the run does not count). The helper's own tests:
`python3 "<this skill's base directory>/scripts/test_xreview.py"`.

## Setup

- Install: `npm install -g @openai/codex`. Sign in: `codex login` (ChatGPT account). Check:
  `codex login status` should say "Logged in using ChatGPT". Never print tokens or the contents of
  `~/.codex/auth.json`.
- If the browser sign-in ends on a page that cannot load `localhost:1455/auth/callback?...`, copy that full
  address and run `curl "<the address, with 127.0.0.1 in place of localhost>"` in a terminal. The sign-in
  then completes.
- Billing: the ChatGPT plan, NOT a metered `OPENAI_API_KEY`.
- Design adapted from chaseai-yt/claudex-loop (MIT); no code copied.
