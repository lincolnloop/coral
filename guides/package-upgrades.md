# Package upgrades: reading, moving and checking versions

How to read what a project actually installs, and how to move a package without breaking the
project's lockfiles. The project file says where the manifests are and how they are compiled.

## Reading what is installed

Read from `origin/<main>`, never the working tree. An alert's own version field isn't always
there, and a package can be installed at more than one version.

- **pip:** the pinned line (`name==version`) in each compiled requirements file. Note whether it
  is pinned in a source file (`.in`, `pyproject.toml`) or only transitive: the `# via` lines under
  it say what pulls it in.
- **npm:** `packages["node_modules/<name>"].version` in `package-lock.json`, *and* every nested
  copy (`packages["node_modules/<parent>/node_modules/<name>"]`), which can be at other versions.
  Note whether `package.json` lists it directly.

## Release lines and end of life

A *release line* is the first two numbers of a version: Django `5.1`, `0.10`. The question for an
alert is whether any patched version is in the installed line. If none is, the line was never
patched: it is end-of-life, and will keep generating alerts until the project moves off it. In
Dependabot's interface that looks like "fixed in 5.2.16", but it needs a different follow-up from
an easy upgrade.

A calendar version (`certifi` `2025.1.31` → `2026.10.18`) has no release lines: a new year says
nothing about compatibility, so moving it is never a major bump.

## Check the tools before changing anything

A broken toolchain otherwise shows up halfway through, or not at all.

- **pip:** recompile every compiled file with no source changed. A working compile reproduces the
  files exactly: `git status --porcelain` shows nothing. An error, or a changed file, means a
  broken or different tool: read the diff, and stop if you can't explain it.
- **The project's commit hooks:** `git hook run --ignore-missing pre-commit`. With nothing
  staged, a working hook passes at once; one that can't start fails here, not at the first commit.

You may make a throwaway virtualenv in the run directory with the versions the project pins
(its Python, its `pip-tools`, its `pre-commit`), and put it first on `PATH` for the run. Say so
in the PR. Never fix the project's own environment.

## Moving a package

- **pip, pinned in a source file:** edit the pin, then compile as the project does.
- **pip, transitive:** move it without adding a pin, which would outlive its reason:
  `pip-compile --upgrade-package '<name>==<version>'` on each compiled file that has it, with the
  options the project's compile command uses (read its Makefile or script), in the order the
  project compiles them. Keep each file's header as the project writes it. Add a pin, with a
  comment saying why, only if it won't move otherwise.
- **npm, direct:** edit the version in `package.json` (not `npm install <pkg>@<ver>`, which
  rewrites the whole file), then `npm install --package-lock-only` in that directory.
- **npm, transitive:** `npm update <name> --package-lock-only`. If the version doesn't move, a
  parent's range is holding it back: the package is *blocked*, not easy. Leave it out, and name
  the parent.
- **Never force a package past a parent's range** (npm `overrides`, a pip constraint). That needs
  a person.

## Check the result, not the exit status

A compile wrapper can swallow a failure and still exit 0, leaving the source edited and the
compiled file unchanged. After each move:

- `git diff -U0` on the compiled files or lockfile must show the package at its new version
  everywhere it should have moved;
- `git diff --stat` should touch only the files that move needed. Investigate any other change
  before committing.

## Commits

One commit per package, `Upgrade <name> to <version>`, so each can be reverted alone. One bump can
move another flagged package for free; the derived tables will show it, so don't make an empty
commit for it.

## Deriving the tables

The tables in a pull request come from a script that compares the lockfiles at `origin/<main>`
and at the branch's head, never from the list of what you meant to change:

- **Packages:** each package whose installed version changed, in each manifest: from, to.
- **Alerts closed:** each open alert whose vulnerable copies are all at or above a patched version
  in their line at the head. An alert that was already fixed before the change isn't the change's
  to claim.

If an alert you expected to close doesn't, find out why before opening the PR.
