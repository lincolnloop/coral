# Reading Sentry

Read Sentry only with `bin/sentry`. It fetches the token itself, so it never passes through the
session, and it returns only what explains an error: the exception, the project's own stack
frames, the release and a few tags, with email addresses, IP addresses and long numbers masked.
User, request, cookie and header data are never returned. Sentry is read, never changed.

The project file names the Sentry organisation, project and environments.

```sh
# Unresolved issues seen in one environment in the last N days, most frequent first
bin/sentry issues <org> <project> --environment production --days 14 -o <run dir>/issues.json

# One issue's detail: status, first and last release, lifetime counts
bin/sentry issue <org> <short id> -o <run dir>/issue-<short id>.json

# An issue's latest event in one environment: exception, in-app frames, release, tags
bin/sentry event <org> <short id> --environment production -o <run dir>/event-<short id>.json
```

If it says it has no token for the organisation, stop, `needs-person`: the token is set up in
`~/.config/coral/sentry.toml` (README).

## What the numbers mean

- `events` and `users` count the period you asked for; `lifetime_events` and `lifetime_users` count
  the issue's whole life. Rank and report by the period's.
- A performance issue's count is a sample once the span quota runs out, so it says little about
  how often it happens.
- A Sentry issue groups events from every environment. An error only staging sees is a different
  matter from one production sees, which is why every command takes the environment.

## Personal data

The masking is a best effort, not a guarantee. Nothing from an event goes into GitHub beyond what
explains the bug: describe the error, not the person. A test reproducing an error uses made-up
data.
