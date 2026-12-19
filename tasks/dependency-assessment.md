# Dependency assessment

Decide what to do about every open Dependabot alert, and write it down in the month's assessment
issue, where people read it and the upgrade tasks act on it. Changes no code.

Suggested schedule: daily, before `dependency-upgrades`.

## Outcome

- **One open issue for the month,** titled `Dependency assessment: <Month YYYY>` (`Dependency
  assessment: December 2026`), labelled `coral`. Its body is the current assessment, in the
  format below.
- The first run in a month opens it, and closes the previous month's issue with a comment linking
  the new one.
- **When the assessment changed** since the body was last written, the body is replaced and a
  comment says what changed: alerts opened, closed or reclassified, and any ticked approval that
  has nothing left to act on. **When nothing changed,** the issue is left alone: no edit, no
  comment.
- The summary gives the headline (open alerts by class), the issue's link, the major upgrades
  waiting for approval, and the end-of-life lines and major bumps nobody is tracking.

## Steps

1. **Fetch every open alert** for the repository, every page, into `alerts.json` in the run
   directory (`gh api --paginate 'repos/<repo>/dependabot/alerts?state=open&per_page=100'`). That
   file is the source of truth for the rest of the run. With no open alerts, the assessment says
   so: it is still the month's record.
2. **Find what is installed** for each package, in each manifest, on the main branch
   (`guides/package-upgrades.md`, "Reading what is installed").
3. **Classify each package.** Work through these in order; the first that applies wins. Write a
   script for the version comparisons, and save it in the run directory.
   1. **Already fixed:** every vulnerable copy is at or above a patched version. Dependabot hasn't
      caught up yet.
   2. **No fix:** the advisory has no patched version.
   3. **End-of-life:** no patched version is in the installed release line
      (`guides/package-upgrades.md`). It isn't "fixed in X": the project has to move off the line.
   4. **Blocked:** a fix exists in the line, but a parent package requires a range that excludes
      it. Show the parent's requirement from the lockfile. Without that evidence, it's easy: the
      upgrade task will find out.
   5. **Major:** a direct dependency that needs a major version (`^5` → `^6`).
   6. **Easy:** everything left.

   The wrong class is the main risk: an end-of-life line called "no fix" never gets planned, and
   a blocked range called "easy" fails every upgrade run.
4. **Look for tracked work** on every end-of-life, major and blocked package: issues and pull
   requests in the repository that mention it, open or recently closed. Give each its link, state
   and how many days since it was updated. A stale open PR for an end-of-life package is worth
   saying in its own right. Without this, a stalled upgrade is described as new every day.
5. **Write the body** (below) to the run directory. Check with your script that every open alert
   is in it exactly once.
6. **Publish it.** Find this month's issue (by its title, labelled `coral`, open or closed).
   - None yet: open it, then close last month's open assessment issue with a comment linking the
     new one.
   - It exists: compare the new body with the current one, ignoring the "As of" line. If they
     differ, keep the person's ticks (`guides/approvals.md`), replace the body, and comment on
     what changed. If not, leave it alone, and end `nothing-to-do`.

## The body

```markdown
**14 open alerts in 6 packages:** 3 easy, 1 major, 1 end-of-life, 1 blocked.
As of 19 December 2026, at `a1b2c3d` on `main`.

## Easy

The upgrade task applies these.

| Package | Ecosystem | Installed | Fixed in | Alerts | Severity | Manifests |
|---|---|---|---|---|---|---|
| `requests` | pip | 2.31.0 | 2.32.4 | [alert 41](…), [alert 44](…) | high | `requirements/base.txt` |

## Major upgrades and end-of-life lines

### `vite`: 5.4 is end-of-life
Build tool for the admin front end (`frontend/admin/package.json`, direct). The advisories are
fixed only in 6.x. 5 alerts, 1 critical: [alert 52](…), …. Tracked: no issue or PR mentions it.

- [ ] **Approve** the upgrade of `vite` from 5.4 to 6.3 <!-- coral:approve vite -->

## Blocked

### `nanoid`: held at 3.3.6 by `postcss` 8.4.12
`postcss` requires `nanoid@^3.3.6`, and the fix is in 3.3.8 … [alert 47](…).

## No fix yet

## Already fixed

Dependabot hasn't closed these yet: [alert 30](…).

<!-- coral:task dependency-assessment -->
Written by coral (dependency-assessment, run …).
```

- An approval box goes under each end-of-life or major package with a critical or high alert.
  `dependency-major-upgrades` acts on it once ticked. The version to move to is the oldest
  supported line that fixes every alert.
- Leave a section out when it has nothing in it.
- Alerts are `alert N`, linked, never `#N` (`guides/github.md`).

## Never

- Change code, open a pull request, or dismiss an alert.
- Open a second issue for a month that has one.
- Leave an alert out of the body, or put it in two packages.
