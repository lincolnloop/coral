# Sentry investigation

Find the cause of one Sentry error the triage couldn't call fixable, and write what was found in
an issue for that error. The next triage reads it: a cause found, with a clear fix in this
project, becomes a fixable finding for a person to approve. Read-only: it changes no code and
nothing in Sentry.

Suggested schedule: daily, to pick up an investigation a person asked for. It can also be run by
hand with a brief: `bin/run sentry-investigation example-app --note 'Why does EXAMPLE-3D4 spike
every Monday?'`.

## Outcome

One of:

- **An issue** titled `Sentry investigation: <fingerprint>`, labelled `coral`, in the format
  below, and a comment on the triage issue that asked for it: `Started: <link>`. If an
  investigation issue for that fingerprint already exists, the new findings go in a comment on
  it instead, and its body is updated to match.
- **Nothing**, when no investigation is waiting. The summary says so.

## Steps

1. **Find what to investigate.** With a brief in the run's note, that. Otherwise: ticked
   `coral:investigate` boxes in open triage issues (`guides/approvals.md`), leaving out any
   fingerprint whose investigation issue was updated after the box was ticked. Take the one with
   the most users. None: end `nothing-to-do`.
2. **Read what is already known:** the triage's finding, and any earlier investigation of this
   fingerprint, or of errors it names as sharing a cause. Build on it rather than repeating it.
   If an earlier one already answers the question and nothing it rests on has changed, say so on
   it, and end `nothing-to-do`.
3. **Follow the cause, not the frame.** Read the code at the frame, then where its inputs come
   from: the callers, the data, the tasks and settings that touch it, and the history of each
   (`git log -p --follow`). Check when the error started against what was deployed then. Look
   for the other errors the same cause would explain.
4. **Test each candidate cause against the evidence,** and keep the ones you ruled out, with why:
   the next person to look will think of them too.
5. **Where the project can't settle it,** say what would: which logs, metrics, database queries
   or support reports, and what to look for in each. You may run the project's commands that
   change nothing (`--help`, a dry run, a query plan) when its `AGENTS.md` says they're safe.
6. **Write the body** (below) to the run directory, and open the issue (or comment on the
   existing one).

## The body

```markdown
**Answer.** <two or three sentences: what causes the error, how sure, and what to do.>

**Cause:** found | likely | unknown · **Recommended verdict:** fixable | needs analysis | bad data | not ours

## Evidence
- `shop/tasks.py:140`: <what it shows> (verified)
- [EXAMPLE-1A2](…) started in release `9f8e7d6`, the deploy that <…> (verified)
- <…> (inferred: <from what>)

## Ruled out
- <candidate>: <why not>

## Also explains
- `<fingerprint>` (<triage issue link>): <how>

## The fix
<only when the cause is found and the fix is clear: what to change, in which files, and the test
that would reproduce the error>

## What would settle it
<only when the cause isn't found: the data needed, and where to look>

<!-- coral:fingerprint <fingerprint> -->
<!-- coral:task sentry-investigation -->
Written by coral (sentry-investigation, run …).
```

Be as strict as the triage: *fixable* only when the cause is found. Every claim cites a file and
line, a commit, a Sentry short id or an issue, and says whether it is verified or inferred. Never
invent a figure, a date or a plan.

## Never

- Change code, branches or anything in Sentry; open a pull request.
- Copy personal data into the issue.
- Recommend *fixable* when the cause isn't found.
