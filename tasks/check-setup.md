# Check setup

Check that coral can do its work for a project, before the first scheduled run and whenever
something has changed: a new token, a new machine, a new project. Changes nothing, anywhere.

## Outcome

A summary with one line per check below, each `ok`, `missing` or `broken`, with what was found
and, for anything not ok, what a person should do. Status `done` when every check is ok,
`needs-person` otherwise. Nothing is created or changed, in GitHub or Sentry.

## Checks

Skip the checks for anything the project file doesn't mention (no Sentry section: no Sentry
check).

1. **The project file** names the repository and its main branch, and says how to run the tests.
2. **GitHub access:** `gh` can see the repository, and which login it is using.
3. **The `coral` label** exists in the repository.
4. **The clone:** `repos/<name>` in the data directory exists, is a clone of the repository, is
   clean, and fetches. If it doesn't exist, say so: the first run clones it. Don't clone it here.
5. **Dependabot alerts** can be read (one page is enough).
6. **Pull requests:** the login can push a branch and open a pull request. Don't try it: read the
   login's permission on the repository (`gh api repos/<repo> --jq .permissions`).
7. **Sentry:** `bin/sentry issues` answers for the project's first environment, over one day.
8. **Tools:** each tool the project file names is on the PATH and runs (`--version`): Python and
   pip-tools, npm, docker, make.
9. **Discussions:** when the project file names a category for reports, it exists
   (`guides/github.md`, "GraphQL").
