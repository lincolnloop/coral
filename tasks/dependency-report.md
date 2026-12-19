# Dependency report

A monthly report for the people a project answers to: a client, a manager, an auditor. It shows
that vulnerabilities are being found and fixed promptly, and is honest about what is still open
and why.

Suggested schedule: monthly, on the 2nd, for the month before.

## Outcome

- **A post in the project's GitHub Discussions,** in the category the project file names, titled
  `Dependency report: <Month YYYY>`, for the last complete month (or the month the run's note
  names). Its body is in the format below.
- **Never a second post** for a month that has one, and never an edit to one already posted: a
  correction is a comment a person writes. If the month is already reported, end
  `nothing-to-do` with its link.
- If the category doesn't exist, end `needs-person`: a person creates it.

## Steps

1. **Fetch the alert history:** every alert, open, fixed and dismissed, every page
   (`state=open,fixed,dismissed`), into the run directory.
2. **Count it with a script,** saved in the run directory, for the month and for the year to
   date:
   - vulnerabilities and alerts fixed in the month, by severity;
   - open at the month's end, by severity, and how many of those are in production, in what is
     built for production, in development tools, or not deployed (the project file's manifest
     groups; when it has none, Dependabot's own runtime or development label, and say so);
   - time to fix each alert fixed, against the project file's targets (by default: critical 3
     days, high 7, medium 30, low 90), and the alerts open past their target.

   A month is counted in UTC, as it stood at its end: an alert fixed after the month is open in
   it. Every figure in the post comes from this script's output, copied as it is.
3. **Write what's still open:** a few paragraphs for someone who needs to know whether the
   project is under control, without dropping the detail an engineer would check.
   - Group the open alerts by cause, not by package: what will go away together (everything one
     old build tool holds back, every alert on one end-of-life line).
   - For each group: what it is in plain words, where it runs, and the plan as it was recorded at
     the month's end, with a link to the issue or PR. Start from the month's assessment issue.
     If nothing tracked it, say "no work was scheduled". Never invent a plan or a date.
   - Then, only if something has happened since, one paragraph starting **Since <the day after
     the month>:** with each later fix, its link and the date it merged.
   - Under 300 words. No headings or tables of your own; nothing about how the report was made.
4. **Post it** to the category, from a body written to the run directory first. Discussions are
   reached through GitHub's GraphQL API (`guides/github.md`, "GraphQL").

## The body

```markdown
**December 2026: 9 vulnerabilities fixed, 3 still open (none in production).**

| | Critical | High | Medium | Low |
|---|---|---|---|---|
| Fixed this month | 1 | 4 | 3 | 1 |
| Open at month's end | 0 | 1 | 2 | 0 |
| Fixed within target | 1 of 1 | 3 of 4 | 3 of 3 | 1 of 1 |

Year to date: 61 fixed, median time to fix 4 days.

## What's still open

<the notes>

| Package | Severity | Where | Open since | Tracked |
|---|---|---|---|---|

Written by coral (dependency-report, run …).
```

## Never

- Count, date or compute anything except with the script.
- Name people, or quote their comments.
- Describe a plan that isn't written down in the project's issues or pull requests.
