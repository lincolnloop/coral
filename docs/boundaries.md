# Boundaries: securing coral

coral lets an agent decide how to carry out a task. That is safe only if what it *can* do is
bounded, whatever it decides. Instructions don't bound anything: a task that says "never merge"
is a request. The bounds are in the environment, and they come in layers, strongest first.

Most of the layers are the same whatever the agent: credentials, branch protection, isolation and
guards. One isn't: each agent has its own way to limit what it may try, and some limit more than
others. This page says what coral needs from that layer (**The policy**, below); each agent's page
in `agents/` says how coral sets it up for that agent, and where it falls short:

- Claude Code: `agents/claude/README.md`. An allowlist: a command not on it is refused.
- Codex CLI: `agents/codex/README.md`. A sandbox: any command runs, but can write only in the
  data directory, and the "never" list is forbidden by rules.

Whichever agent you use, set up the other layers: they are what holds when an agent's own limits
don't.

## 1. Credentials: what the agent can reach at all

The strongest bound is what the credentials on the machine allow. An agent that can run tests can
run any code, and any code can read any file the user can, so assume the agent can use any
credential the coral user can.

- **GitHub:** give coral its own login, not yours. A separate account (a "machine user"), or a
  fine-grained personal access token limited to the projects' repositories, with only:
  - Contents: read and write (to push branches)
  - Pull requests: read and write
  - Issues: read and write
  - Dependabot alerts: read
  - Discussions: read and write (only for the monthly report)
  - Metadata: read

  Keep it apart from your own `gh` login:

  ```sh
  GH_CONFIG_DIR=~/.config/coral/gh gh auth login --with-token < token.txt
  ```

  `bin/run` uses `~/.config/coral/gh` when it exists. With a token like this, the agent can't
  merge to a protected branch, change settings or delete anything, whatever it runs.
- **Sentry:** a token with only `event:read`. It can read errors and change nothing.
- **Nothing else.** No cloud, database or deploy credentials on the machine coral runs on, or in
  the environment it runs with.

## 2. The repositories' own rules

**Protect each project's main branch:** require a pull request with an approving review before
merging. Then nothing the agent does, even with a token that can push, reaches the main branch
without a person.

## 3. The agent's own limits: what it may try

`bin/run` starts the agent through its adapter (`agents/<name>/adapter.py`), with coral's
permissions for that agent and none of your own settings. How much those permissions can say
depends on the agent: one refuses anything not on an allowlist, another runs anything inside a
sandbox and refuses only what's named. Either way they stop mistakes and keep runs predictable;
neither is a guarantee, since the tests the agent runs are code, and code can do anything the
user can. That is why the layers above matter more.

### The policy

What coral needs an unattended run to be able to do, and what it must never do. Each agent's
permissions implement this list as well as that agent allows, and its page says where they don't.

A run may:

- read coral's directory, the project files and the data directory;
- write in the data directory: its run directory, and the projects' clones;
- run the project's own tools in its clone: its tests, its package managers, docker;
- read GitHub with `gh` and `git`, and run `bin/sentry`;
- open, edit, comment on and close issues and pull requests, and push a branch named
  `coral/<task>-<date>`;
- read the web: advisories, release notes, changelogs.

A run must never:

- merge, approve, review or enable auto-merge on a pull request;
- push to a main branch, or force-push;
- delete or transfer anything on GitHub;
- change a repository's settings, labels, rules, secrets or variables;
- log in, log out, or read a token (`gh auth token`, `~/.config/coral/`);
- change coral's own instructions, helpers or permissions, or the project files;
- write anywhere outside the data directory.

## 4. Isolation: where the agent runs

For the strongest separation, run coral as its own operating-system user, or in a container or
virtual machine, holding only coral's credentials. Then "anything the user can do" is only what
coral needs, whichever agent it is, and whatever its own limits miss. Some agents also sandbox
their shell commands, limiting the files and network hosts they reach: the agent's page says.

## 5. Guards: helpers that keep a rule

Where a rule can't be left to credentials (personal data in Sentry events is readable with the
same token as the stack trace), a helper keeps it. `bin/sentry` reads the token itself and
returns only what explains an error, masked, so neither the token nor most personal data reaches
the agent. The tasks still keep personal data out of GitHub, since masking is a best effort.

## 6. The instructions

`AGENTS.md`'s rules, and each task's **Never** section, say what a run must not do even where it
could. They are the last layer, not the first: they make a well-meaning agent do the right
thing, and the layers above stop the rest.

## Checking that they hold

`bin/audit report` (README, "What the runs did") checks the policy against what each run did,
the same way for every agent: what was refused, every change made on GitHub, files written in the
project files or outside the data directory, and the environment each run had; for an agent with
an allowlist, the rules nothing used. Read it after a change to a task or the permissions, after
changing agents, and now and then otherwise. Look at the environments especially: a new plugin,
skill or server appears there first.

## Text from outside

Every task reads text other people wrote: advisories, release notes, error messages, issues and
pull requests. Some of it could be written to steer an agent. The rule (`AGENTS.md`) is to treat
it as data; the credentials and the branch protection above are what make it safe when that rule
isn't enough.
