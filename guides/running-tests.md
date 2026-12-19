# Running a project's tests

The project file says how to run the tests and build. If it doesn't, take the commands from the
project's `AGENTS.md`, README or Makefile, and say in the PR that you chose them that way.

## Where they run

The project file says whether the tests can run here (`Tests run here: yes`), or only in CI
(`no`, with why: they need a service coral doesn't have, or they can't share a machine with a
developer's). When they can't run here, CI runs them on the PR; record them as `CI`. When they
can run nowhere, the PR is a draft.

Builds (`npm run build` and the like) share nothing between checkouts, so run them here whenever
a lockfile they read has changed.

## Tests in containers

A run's tests must never use a developer's containers, volumes or database. Running from a
different directory isn't enough to keep them apart:

- **Give the run its own compose project name,** and any variable the compose file names its
  volumes or images after, on every command (`COMPOSE_PROJECT_NAME=coral-<project> docker
  compose …`). Variables exported in the shell override `.env`.
- **Check before starting anything:** `docker compose config` must show the run's names, not the
  developer's.
- Afterwards, remove what the run made: `docker compose down -v` for the run's project name.
- Files the containers wrote into the clone (`.pytest_cache`, data directories) may be owned by
  root. Remove them with a container that mounts only the clone, so the next run starts clean.

## Recording what happened

For each check, one of:

| What happened | Record it as |
|---|---|
| Ran here and passed | `passed here` |
| Not run here; CI runs it on the PR | `CI`, naming which (from the CI config) |
| Ran nowhere | `not run`, with why |

A failing check can't be recorded. Fix it, if the fix is within the task; otherwise undo the
change that broke it, and say why it was left out.
