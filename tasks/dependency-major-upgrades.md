# Major dependency upgrades

Make one major upgrade a person approved, as one pull request: a major version, or a move off an
end-of-life release line, which the assessment proposes for critical and high alerts. A major
upgrade can change behaviour, so version numbers are no measure of its safety: a person's
approval is.

Suggested schedule: daily, after the easy upgrades.

## Outcome

One of:

- **A pull request** titled `Upgrade <package> from <major> to <major>`, labelled `coral`, with
  the upgrade in one commit and each code change it needs in a commit of its own, in the format
  of `guides/pull-requests.md`. Its Changes section lists each breaking change between the two
  versions, and what it changed in the project. A comment on the assessment issue links it.
- **No pull request**, when no approved upgrade is waiting, or the one taken no longer holds, or
  turned out bigger than approved. The summary says which.

## Steps

1. **Find the approved upgrades:** ticked `coral:approve` boxes in the open assessment issues,
   this month's and any earlier one still open (`guides/approvals.md`). Leave out any already in
   a coral PR, and any in a PR a person made. None left: end `nothing-to-do`.
2. **Take one:** the most severe, then the most alerts. One package per run, and never bundled
   with the easy upgrades, which go on shipping while it waits for review.
3. **Check it still holds.** Are its alerts still open? Is the package still at the version the
   assessment saw, on the main branch? If not, change nothing: end `nothing-to-do`, saying why,
   so the person can untick it.
4. **Read what changes:** the package's release notes, changelog and upgrade guide for every
   major version in between. List each breaking change, and search the project for the places
   it touches. That list is the work.
   If the upgrade needs more than one package moving (another major moves with it, a data
   migration, a rewrite of part of the project), stop: end `needs-person`, saying what it would
   take, for a person to decide.
5. **Make the branch, check the tools, move the package** (`guides/package-upgrades.md`), and
   commit it as `Upgrade <package> to <version>`.
6. **Adapt the code** to each breaking change, a commit each, saying which change it answers. Fix
   the cause: pinning a compatibility shim or silencing a deprecation is not adapting.
7. **Verify** (`guides/running-tests.md`). This is where tests matter most. If it can't be made
   to pass, change nothing: end `failed`, naming the breaking change that defeated it.
8. **Derive the tables** as the easy upgrades do, and **open the pull request**
   (`guides/pull-requests.md`) with `<!-- coral:finding <package> -->`. Then comment on the
   assessment issue: `Started: <PR link>`.

## Never

- Make an upgrade nobody approved, or two in one PR.
- Change more than the upgrade needs.
- Force a package past a parent's range.
