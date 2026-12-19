# Dependency upgrades

Ship the easy fixes from this month's dependency assessment as one pull request. Deciding what is
easy is the assessment's job (`tasks/dependency-assessment.md`); this task applies it.

No approval is needed: the assessment calls an upgrade easy only when a released version in the
installed line fixes it, without a major bump or a forced range. That is the measure of safety,
and the pull request is where a person checks it.

Suggested schedule: daily, an hour after the assessment.

## Outcome

One of:

- **A pull request** titled `Security upgrades: <N> easy Dependabot fixes (<date>)`, labelled
  `coral`, one commit per package, in the format of `guides/pull-requests.md`. Its changes are
  two tables derived from the lockfiles: packages moved, and alerts closed, by severity. A draft
  when a check that matters ran nowhere.
- **No pull request**, when there is nothing easy left to ship, or a coral upgrade PR is still
  waiting for review. The summary says which.

## Steps

1. **Find this month's assessment issue** (`Dependency assessment: <Month YYYY>`). If there is
   none, end `nothing-to-do`: the assessment hasn't run. Take the easy packages from its body.
2. **Check it is current.** Fetch the open alerts. Alerts opened since the assessment aren't
   classified here: one assessment, in one place, is what people read. List them in the PR as
   waiting for assessment, and the next assessment picks them up.
3. **Is a coral upgrade PR already open?** Then don't add to it, and don't open a second one,
   with one exception: a **critical** easy fix it doesn't carry doesn't wait for that review. Ship
   only the critical ones, in a PR that says why, and names the PR still waiting.
   - With nothing critical, end `nothing-to-do`, naming the waiting PR.
   - If the waiting PR hasn't been updated in 14 days, its alerts have probably moved on: end
     `needs-person`, recommending it be closed so the next run can open a fresh one.
4. **Leave out what a person is already doing:** a package an open PR, made by a person, already
   moves. Name that PR under "Not in this PR".
5. **Make the branch, and check the tools** (`guides/package-upgrades.md`).
6. **Move each package,** most severe first, one commit each, and check each move landed
   (`guides/package-upgrades.md`). A transitive npm package that won't move is blocked: leave it
   out, naming the parent, and say so in the summary so the next assessment is checked.
7. **Verify:** builds for each changed lockfile, then the tests (`guides/running-tests.md`). A
   package that breaks them is reverted and left out, with why.
8. **Derive the tables** with a script comparing the lockfiles at `origin/<main>` and at the
   head (`guides/package-upgrades.md`, "Deriving the tables"). Every alert the PR says it closes
   must be in the alerts-closed table.
9. **Open the pull request** (`guides/pull-requests.md`), referring to the assessment issue.
   One `<!-- coral:finding <package> -->` marker per package it moves. "Not in this PR" lists
   every package in the assessment it doesn't carry, with its class, and the alerts waiting for
   assessment.

## Never

- Classify an alert yourself; that is the assessment's.
- Force a package past a parent's range, or bundle two packages in one commit.
- Write the tables by hand.
- Add to an open PR, or open a second upgrade PR while one waits, except for critical fixes.
