# Changelog

What changed in what coral does, newest first. Versions come later.

## Unreleased

- `bin/run --preview` runs a task on a real project without changing GitHub: what it would post
  is written to the run directory, for review.
- Tests in Docker publish no ports, so a run can't collide with a developer working on the
  same machine.
