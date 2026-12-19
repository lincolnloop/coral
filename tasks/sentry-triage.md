# Sentry triage

Triage one environment's unresolved Sentry errors: group them by root cause, and record each
group as a finding with a verdict, in an issue a person reads and decides from. Changes no code,
and nothing in Sentry.

The checks that matter most stop a wrong diagnosis: an error that only happens on a branch
deploy, a fix that is already merged, two symptoms of one cause reported as two bugs, or one
symptom of two causes reported as one. The verdict is a recommendation to a person, never a
licence to change code: an error has no independent measure of how safe its fix is.

Suggested schedule: weekly.

## Outcome

- **One issue per environment triaged,** titled `Sentry triage (<environment>): <YYYY-MM-DD>`,
  labelled `coral`, with a section per new finding, in the format below. Production first, then
  each other environment the project file lists, unless the run's note names one.
- **No issue** for an environment with no new findings: every group is already in an open coral
  issue or PR. The summary says so.
- The summary gives each issue's link, the groups skipped as already reported, the fixable
  findings (most users first) and those that need analysis.

## Steps

1. **Fetch the unresolved issues** for the environment, over the project file's period
   (`guides/sentry.md`), and the latest event of each one you look into.
2. **Check what is already known.** List the open coral issues and PRs and their
   `coral:fingerprint` and `coral:finding` markers (`guides/github.md`). A group already in one
   is skipped, unless an investigation of it (an issue titled `Sentry investigation:
   <fingerprint>`) has been updated since: then triage it again from what the investigation
   found, and say in the new finding which issue it replaces. Read any investigation that bears
   on an error you see: its cause and verdict are evidence.
3. **Check each issue's release and history.**
   - Is the release's commit on the main branch? An error only from a branch deploy (a review
     app, a feature environment) is not a main-branch bug.
   - Has the code at the frame changed since that release? A fix may be merged and waiting for a
     deploy. Watch for an error from a release older than what is deployed now.
4. **Group by root cause,** strongest signal first: the same mechanism in different places (one
   missing guard, called from three views); the same message once the variable parts are taken
   out; one failure logged twice (the exception and the log line that reports it); the same
   external host; the same first release (a framework upgrade can re-fingerprint old errors as
   new); the same culprit. Performance issues group by the repeated query, not the URL.
5. **Look across the groups for a cause none of them shows.** One cause can surface as errors
   that look unrelated, far from where it is: a cache, a background job, a third-party callback,
   a deploy setting. Compare when they started, what paths and tasks they share, what they touch
   (a table, a cache key, a queue, an external service), and whether they rise and fall
   together. When groups line up, don't propose a fix for each: say in each which others it may
   share a cause with, and why, and give each the verdict *needs analysis*. Five plausible fixes
   for five symptoms of one problem cost more than one investigation.
6. **For each group, answer "how did this get through?"**: the step that missed it (no test for
   that path, a review that didn't check it, staging data that didn't exercise it). That is the
   seed of a fix to the process, not just the code.
7. **Give each group a fingerprint and a verdict,** and write the body (below) to the run
   directory. Then open the issue.

## Fingerprints

`<class>/<area>/<slug>`, stable across runs, so the same cause found again is recognised:
`missing-guard/shop/cancel-unknown-order-500`. The class:

| Class | What it is |
|---|---|
| `n-plus-one` | the same query repeated per row |
| `slow-query` | one query that is too slow |
| `missing-guard` | a lookup, key or attribute on something that can be absent |
| `bad-input` | input the code doesn't validate |
| `integration` | a call to another service: failures, timeouts, retries |
| `concurrency` | a race, a lock, the same work done twice |
| `configuration` | settings, the environment, the deploy |
| `data` | stored data the code doesn't expect |
| `diagnostics` | how it is logged or reported, not what fails |
| `other` | none of these |

## Verdicts

| Verdict | When | Box |
|---|---|---|
| **Fixable** | The cause is evident from the stack trace and the code (or an investigation found it), it is in this project, and a local change with a test that reproduces the error fixes it. | `- [ ] **Approve** the fix <!-- coral:approve <fingerprint> -->` |
| **Needs analysis** | The cause isn't evident, the group may share a cause with others, or the fix is too big for one PR. | `- [ ] **Investigate** <!-- coral:investigate <fingerprint> -->` |
| **Bad data** | The data is wrong; the code is right. | none: say what a person should check |
| **Not ours** | Noise (a bot, a client error the code handles), upstream (a library bug, an outage), or in another repository. | none: recommend archiving or resolving |

Be strict with *fixable*: when in doubt, it needs analysis. A fix approved on a wrong diagnosis
silences a symptom and hides the cause.

**Diagnostics gaps are findings too,** fixable when small: an f-string log message that fragments
grouping, an `ERROR` logged on every retry, retrying a 401 or 403, a retry error that hides the
original exception, a key fact truncated away, a missing `exc_info`.

**Archive or resolve** is a person's choice; recommend one. Archive noise until it escalates;
archive forever only a confirmed false positive. Resolving is cheap, since Sentry reopens a
regression.

## The body

```markdown
**5 new findings** in production, from 23 unresolved issues seen in the last 14 days
(8 already reported, 4 not ours). As of 19 December 2026, at `a1b2c3d` on `main`.

## 1. Cancelling an unknown order returns a 500
`missing-guard/shop/cancel-unknown-order-500` · **Fixable** · 212 events, 37 users in 14 days ·
[EXAMPLE-1A2](…), [EXAMPLE-1B7](…)

**Cause.** `shop/views.py:88` looks up the order with `Order.objects.get(…)` and doesn't handle
`DoesNotExist` when the link is for an order since deleted. (verified: the frame and the code)
**Release.** Seen in releases on `main` since `9f8e7d6`; the code is unchanged since.
**How it got through.** No test cancels a deleted order.
**May share a cause with:** none found.

- [ ] **Approve** the fix <!-- coral:approve missing-guard/shop/cancel-unknown-order-500 -->

<!-- coral:fingerprint missing-guard/shop/cancel-unknown-order-500 -->

## Not ours
- [EXAMPLE-2C1](…) `ConnectionResetError` from a crawler: recommend archiving until it escalates.

<!-- coral:task sentry-triage -->
Written by coral (sentry-triage, run …).
```

Each claim says whether it is verified (you saw it) or inferred (you concluded it).

## Never

- Read Sentry other than with `bin/sentry`, or copy personal data into GitHub.
- Change anything in Sentry, change code, or open a pull request.
- Report a group already in an open coral issue or PR, unless an investigation since gives it a
  new verdict.
- Call a group fixable because a fix is easy to write, when its cause isn't clear.
