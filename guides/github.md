# GitHub: finding and writing coral's work

coral keeps no state of its own between runs. What it did, and what a person decided, is in
GitHub, and a run finds it by searching. That works only if everything coral writes can be found
again, so every task writes the same way.

## The label

Every issue and pull request coral opens carries the `coral` label. To list them:

```sh
gh issue list -R <repo> --label coral --state open --json number,title,body,updatedAt
gh pr list -R <repo> --label coral --state all --json number,title,body,headRefName,state,mergedAt
```

## Markers

A title says what something is for a person; a marker says it for the next run. A marker is an
HTML comment in the body, invisible on GitHub, on its own line or at the end of one:

| Marker | Where | Means |
|---|---|---|
| `<!-- coral:task <task> -->` | every issue and PR | the task that opened it |
| `<!-- coral:finding <id> -->` | a PR, once per finding | the PR acts on that finding |
| `<!-- coral:fingerprint <fingerprint> -->` | a triage or investigation issue | that Sentry error is reported here |
| `<!-- coral:approve <id> -->` | an approval box | `guides/approvals.md` |
| `<!-- coral:investigate <id> -->` | an approval box | `guides/approvals.md` |

A finding's id is stable across runs, so the same thing found again is recognised: a package
name for Dependabot (`vite`, `django`), a fingerprint for Sentry
(`missing-guard/shop/cancel-unknown-order-500`).

To find work on a finding, search the bodies: `gh search prs --repo <repo> --label coral
"coral:finding vite" --json number,state,url`, or list them as above and look for the marker.
A search can lag a few minutes behind GitHub; when it matters (a PR you would duplicate), list
and read the bodies instead.

## GraphQL

Some things (Discussions, their categories) are reached only through GitHub's GraphQL API. Write
the query to a file in the run directory and pass it by name, with variables as fields:

```sh
gh api graphql -F query=@<run dir>/categories.graphql -F owner=example-org -F name=example-app
```

A query written inline, in quotes and braces, is refused by the unattended allowlist's shell
check; one in a file isn't, and the file is the record of what was asked.

## Writing for GitHub

- **An alert is `alert 123`, never `#123`.** GitHub links `#123` to the issue or pull request with
  that number, which has nothing to do with the alert. Link the alert to its own page:
  `[alert 123](https://github.com/<repo>/security/dependabot/123)`.
- **Write the body to a file in the run directory first,** then post it with `--body-file`. The
  file is the record of what was posted.
- **Replacing a body** loses the old one from view (GitHub keeps the edit history). Save the old
  body in the run directory first, as `<name>.previous.md`.
- **Say who made it.** End every body coral writes with a line saying it was written by coral,
  the task, and the run's id: `Written by coral (dependency-assessment, run
  20261219-060002-dependency-assessment-example-app).`
