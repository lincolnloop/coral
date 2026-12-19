# Sentry fixes

Fix one Sentry error a person approved, as one pull request: a test that reproduces the error,
then the fix for its cause. Only for an approved finding: an error has no independent measure of
how safe its fix is, so a person's approval is the measure.

Suggested schedule: daily.

## Outcome

One of:

- **A pull request** titled `Fix: <what users stop seeing>`, labelled `coral`, with the test and
  the fix, in the format of `guides/pull-requests.md`. Its Effect section says which Sentry
  issues should go quiet once it is deployed, with their counts. A comment on the triage issue
  links it.
- **No pull request**, when no approved fix is waiting, or the one taken no longer holds, or
  needs more than was approved. The summary says which.

## Steps

1. **Find the approved fixes:** ticked `coral:approve` boxes in open triage issues
   (`guides/approvals.md`), leaving out any already in a coral PR. None: end `nothing-to-do`.
2. **Take one:** the most users. Fixes for different findings don't touch the same code, so
   several fix PRs may be open at once; the project file may set a limit.
3. **Check it still holds,** at `origin/<main>`: has the code at the frame changed since the
   triage? Does it still do what the finding says? Fetch the latest event again
   (`guides/sentry.md`). If it no longer holds, change nothing: end `nothing-to-do`, saying why,
   so the person can untick it.
4. **If the fix needs more than the finding describes** (another cause, a wider change, a data
   migration), stop: end `needs-person`, recommending an investigation instead.
5. **Make the branch, and write a test that reproduces the error first,** from the event's
   frames, with made-up data. See it fail. A fix without one can't be told apart from a fix that
   silences the symptom.
6. **Fix the cause.** An `except` that swallows the error is not a fix. Keep the change to what
   the finding describes.
7. **Verify** the new test and the project's tests (`guides/running-tests.md`).
8. **Open the pull request** (`guides/pull-requests.md`) with `<!-- coral:finding <fingerprint>
   -->`, referring to the triage issue. Then comment on the triage issue: `Started: <PR link>`.

## Never

- Fix a finding nobody approved, or two in one PR.
- Copy personal data into code, tests, commits or the PR.
- Silence an error instead of fixing its cause, or fix without a test that reproduces it.
- Change anything in Sentry.
