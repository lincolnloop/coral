# example-app

An example project file. Copy it to `<name>.md` in your projects directory (`CORAL_PROJECTS`, or
`projects/`) for each project you look after, where `<name>` is what you call the project in
`schedule.toml` and `bin/run`. Write what an agent needs
to know that it can't easily find out for itself; leave out what it can.

## Repository

- GitHub: `example-org/example-app`
- Main branch: `main` (what is deployed to production)
- Clone: `repos/example-app` in the data directory

## Dependencies

- Python: sources `requirements/*.in`, compiled to `requirements/*.txt` with `make requirements`
  (pip-tools). `requirements/base.txt` and `requirements/deploy.txt` are installed in production;
  `requirements/dev.txt` only in development.
- npm: `frontend/` and `frontend/admin/`, each with its own `package-lock.json`, built with
  `npm run build` on the production servers. Nothing from `node_modules` is served directly.
- Not deployed: `docs/`.

## Tests

- Command: `make test`
- Tests run here: yes, with docker compose (`guides/running-tests.md`). The compose file names
  its volumes after `COMPOSE_PROJECT_NAME`, and the tests reach the database and Redis by
  service name, so they run with no ports published.
- CI: CircleCI (`.circleci/config.yml`) runs the tests and the front-end build on every pull
  request.

## Sentry

- Organisation: `example-org`, project: `example-app`
- Environments: `production`, then `staging`
- Period: the last 14 days
- The project's own code is under `apps/`; frames elsewhere are libraries.
- Related repository: `example-org/infrastructure` (deploy settings). A cause there is
  *not ours* for this project's triage: say where it belongs.

## Reports

- Dependency report: Discussions category `Dependency reports`.
- Fix-time targets: the defaults (critical 3 days, high 7, medium 30, low 90).

## Notes

Anything else worth knowing, and anything a run got wrong that the next one shouldn't:

- The admin front end (`frontend/admin`) is used only by staff, behind a login.
- `make requirements` needs Python 3.12; the system Python is older. Use the project's
  `.python-version`.
