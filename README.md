# coral

Maintaining applications is mostly routine: clearly defined steps, typically done on a schedule, 
with a predictable result (a report, an issue, a pull request). Those steps can be written as 
software, or written down plainly, and given to an agent to carry out. coral does the latter:

- **A task is a markdown file:** the outcome, exactly; the steps that matter, and why. The agent
  is the interpreter. How it gets there is up to it, as long as the outcome is the same every
  time.
- **A schedule says when.** A small script runs what's due.
- **The environment sets the bounds.** Scoped tokens, protected branches and an allowlist of
  commands decide what an agent *can* do. The instructions say what it *should* do.
- **The repository holds the state.** What was done is in issues and pull requests; what a 
  person decided is a ticked box. There is no database.
- **Every run is recorded,** with what it cost, so you can see what the agent's flexibility 
  costs and whether a helper script would pay for itself.

It's easy to read, review and change: to change what a task does, edit a paragraph.

## What's here

```
AGENTS.md                 the rules every run follows (CLAUDE.md links to it)
tasks/                    what to do: one file per task
guides/                   how to do the steps several tasks share
projects/                 the examples: a project file, and the schedule (your own go elsewhere)
bin/run                   run one task for one project, and record it
bin/run-due               run every task that's due
bin/ledger                what the runs cost
bin/audit                 what the runs did: refusals, changes on GitHub, the agent's environment
bin/sentry                read Sentry without the token or personal data reaching the agent
agents/                   one folder per agent: how to run it, and its permissions
docs/running.md           running it by hand, from cron, systemd, launchd, or a long-running agent
docs/boundaries.md        what keeps an unattended agent in bounds
.env.example              coral's settings, with their defaults; copy to .env
.data/                    the runs, the ledger and the clones, unless CORAL_DATA says elsewhere
```

## The tasks

| Task | Suggested schedule | Makes | Acts on |
|---|---|---|---|
| `check-setup` | by hand | a summary of what works | |
| `dependency-assessment` | daily | the month's assessment issue | Dependabot alerts |
| `dependency-upgrades` | daily | a PR of easy upgrades | the assessment's easy packages |
| `dependency-major-upgrades` | daily | a PR for one major upgrade | an approved box in the assessment |
| `dependency-report` | monthly | a Discussions post | the alert history |
| `sentry-triage` | weekly | a triage issue per environment | Sentry's unresolved errors |
| `sentry-investigation` | daily, or by hand | an investigation issue | an approved box in a triage, or a brief |
| `sentry-fixes` | daily | a PR for one fix | an approved box in a triage |

**Approvals are ticked boxes.** The assessment and the triage propose; you tick the box under a
proposal on GitHub; the next run of the task that acts on it makes the pull request or the
investigation (`guides/approvals.md`). Easy upgrades need no approval: a released version in the
installed line is the measure of safety, and the pull request is where you check it. Nothing is
ever merged by coral.

## Getting started

You need an agent coral can run (`agents/`: [Claude Code](https://claude.com/claude-code) by
default), [`gh`](https://cli.github.com), git, Python 3.11 or later, and whatever your projects
need to build and test (pip-tools, npm, docker, make). Each agent's page in `agents/` says how to
set it up.

1. **Get coral, and somewhere for your projects.** Clone coral; `git pull` brings in
   improvements to the tasks later. Your project files and schedule don't go in it: they name
   your clients and how their applications run. Keep them in a directory of their own, ideally a
   private repository your team shares, and point `CORAL_PROJECTS` at it ("Your projects", below).

   ```sh
   git clone <this repository> ~/coral && cd ~/coral
   mkdir ~/coral-projects            # or clone your team's private repository here
   cp .env.example .env              # and set CORAL_PROJECTS=~/coral-projects in it
   ```

   `.env` holds coral's settings, so that your shell and the scheduler see the same ones
   ("Settings", below).

   If you change the tasks themselves, fork coral, or push your clone to a repository of your
   own with this one as `upstream`. GitHub doesn't allow a private fork of a public repository:
   for a private copy, push a clone to a new private repository.

2. **Give coral its own GitHub access** (`docs/boundaries.md`): a fine-grained token, or a
   separate account, kept apart from your own login:

   ```sh
   GH_CONFIG_DIR=~/.config/coral/gh gh auth login --with-token < token.txt
   ```

   Without it, runs use your own `gh` login. That works for trying coral, but gives the agent
   everything you can do. Protect each project's main branch, so a pull request needs a review.

3. **Add the `coral` label** to each project's repository:

   ```sh
   gh label create coral -R example-org/example-app --color 5319e7 --description 'Opened by coral'
   ```

4. **Sentry** (if you use the Sentry tasks): make a token with the `event:read` scope, keep it
   where a command can print it, and tell `bin/sentry` how to get it, in
   `~/.config/coral/sentry.toml`:

   ```toml
   [example-org]
   token_command = 'secret-tool lookup service sentry-example-org'
   # token_file = '~/.config/coral/sentry-example-org.token'   # or this, chmod 600
   # url = 'https://de.sentry.io'                                # for a regional or self-hosted Sentry
   ```

5. **Describe each project:** copy `projects/example-app.md` to `<name>.md` in your projects
   directory, and fill it in. Write what an agent can't easily work out for itself: which
   manifests are deployed, how to run the tests, what a run got wrong last time.

6. **Check it:** `bin/run check-setup <name>`. It changes nothing, and says what's missing. Then
   try a task by hand, and read what it did:

   ```sh
   bin/run dependency-assessment <name>
   cat .data/runs/<YYYY-MM>/<run id>/summary.md   # bin/run prints the path
   ```

7. **Schedule it:** copy `projects/schedule.example.toml` to `schedule.toml` in your projects
   directory, change the project names and times, and run `bin/run-due` every 15 minutes
   (`docs/running.md`: cron, systemd, launchd, or a long-running agent). `bin/run-due --dry-run`
   shows what it would run now. Set `CORAL_NOTIFY` in `.env` to a command (`notify-send coral`)
   to hear about a run that failed or needs you.

## Settings

coral's settings are environment variables, all optional: `CORAL_PROJECTS`, `CORAL_DATA`,
`CORAL_AGENT`, `CORAL_AGENT_COMMAND`, `CORAL_AGENT_ARGS`, `CORAL_MODEL`, `CORAL_NOTIFY` and
`CORAL_POST_RUN`. `.env.example` says what each
does and what it defaults to.

Keep them in `.env`, in the coral directory: the helpers read it on start, so a run from your
shell, from cron, systemd or launchd, all use the same data directory and project files. A
setting missed in one of them would otherwise split the records, with the scheduled runs in one
ledger and the ones by hand in another. A variable already in the environment wins over `.env`,
so one run can differ (`CORAL_PROJECTS=~/client-x bin/run …`).

On a **shared server**, or anywhere the environment is managed for you, set the variables there
and don't create `.env`: without the file, nothing is read.

`.env` is for these settings only, and anything else in it is refused: the agent sees coral's
environment, so tokens stay in `~/.config/coral/` (`docs/boundaries.md`).

## Your projects

A project file, and the schedule, say which clients you work for, where their code and errors
are, and how their applications are built and deployed. None of it is a secret (the tokens are
in `~/.config/coral/`), but it is confidential, and it is your team's, not coral's. So it lives
in a directory of its own, which `CORAL_PROJECTS` points to:

```
~/coral-projects/
  schedule.toml           when each task runs, for each project
  client-app.md           one file per project
  client-api.md
```

Make that directory a **private repository** your team shares. Access is whatever GitHub gives
each person; a change to a project file can be a pull request someone reviews; and coral itself
holds nothing about your clients, so it can stay public and be updated with a `git pull`. For
stricter separation, keep one repository per client, and set `CORAL_PROJECTS` per run.

Without `CORAL_PROJECTS`, coral uses its own `projects/`, where `.gitignore` keeps everything but
the examples out of git. That is fine for trying coral, and for one person on one machine.

Some alternatives, and why they aren't the default:

- **Committed in a private copy of coral:** simple, but every update to coral is a merge into a
  repository full of client details, and everyone with access to the copy sees every client.
- **Encrypted in the repository** (git-crypt, SOPS, age): for files that must sit where many
  people can read the repository. Keys to hand out and rotate, and diffs no one else can read.
- **In each project's own repository** (say `.github/coral.md`): exactly the people who can see
  the project see its file. Good for your own projects; less so for a client's, who can read your
  notes on it, and where each change is a pull request in their repository.

The agent may read the project files, wherever they are, and never change them: `bin/run` gives
it read access to `CORAL_PROJECTS` and denies writing there.

## A run

`bin/run <task> <project>`:

1. makes a run directory, `runs/<YYYY-MM>/<run id>/` in the data directory;
2. starts the agent (`CORAL_AGENT`, by default Claude Code) unattended, with a prompt naming
   `AGENTS.md`, the project file, the task and the run directory, and coral's permissions for
   that agent (`agents/<agent>/`);
3. the agent does the task, keeping what it reads and makes in the run directory, and finishes
   by writing `summary.md`: a status (`done`, `nothing-to-do`, `needs-person`, `failed`), the
   links to what it made, and what a person needs to know;
4. `bin/run` saves the transcript, and appends a line to `ledger.jsonl`: the status, links,
   cost, tokens, turns, time, and the commit of coral's instructions it ran with.

Only one run per project at a time. A run that takes longer than `--timeout` (2 hours) is
stopped, and recorded as failed.

### After a run

Set `CORAL_POST_RUN` to a command, and `bin/run` starts it after every run, whatever the
status, once the ledger line is written. The command gets that line, as JSON, on its standard
input, and `CORAL_RUN_DIR` holds the run directory's full path, so it can read `summary.md` or
the transcript too. It runs in the coral directory, with your environment, not the agent's
allowlist.

This is where everything coral doesn't do itself goes: a line in a journal, a message to a
channel, copying the run's records somewhere safe. One command keeps it simple; to do several
things, point it at a script of your own that does them:

```sh
# .env
CORAL_POST_RUN=~/bin/coral-post-run
```

```sh
#!/bin/sh
# ~/bin/coral-post-run: the ledger line is on stdin.
line=$(cat)
echo "$line" | jq -r '"\(.task) \(.project): \(.status)"' >> "$HOME/coral-runs.log"
```

The hook can't change the run: it is already recorded, and a hook that fails, or takes more
than 5 minutes, is reported on stderr and otherwise ignored. The project's lock is held while
the hook runs, so another run for the same project is refused until it ends.

The agent's own hooks, in your personal settings, don't fire in an unattended run: `bin/run`
loads only coral's settings, so the agent's permissions are coral's alone.

## Records and costs

Everything coral does is kept in the data directory: `.data/` in the coral directory, or wherever
`CORAL_DATA` points (an absolute path, `~/…`, or a path relative to the coral directory). It
holds:

- `ledger.jsonl`: one line per run: status, links, cost, tokens, turns and time.
- `runs/<YYYY-MM>/<run id>/`: each run's prompt, summary, transcript, the scripts the agent
  wrote and the data it downloaded.
- `repos/`: the projects' clones.
- `locks/`: which runs are active.

None of it is committed to coral: it holds your projects' code, error details and what the runs
cost. What happens to it is yours to decide: back it up, make it a private repository of its own,
archive each month, or delete old runs. `CORAL_POST_RUN` (above) is the place to do it after every
run. Keep `ledger.jsonl` and the summaries, at least: the ledger is how `bin/run-due` knows what
has run, and the two together are how you tell whether a task, or a helper, is worth its cost.

The agent may read and write the data directory, wherever it is: its adapter gives it access when
`bin/run` starts it.

`bin/ledger report` totals the costs, `--by task`, `project`, `month`, `status` or `kind`. For
example:

```
task                   runs  cost    avg cost  avg min  person min  statuses
dependency-assessment  31    $7.44   $0.24     2.1      -           12 done, 19 nothing-to-do
dependency-upgrades    31    $21.70  $0.70     6.3      -           4 done, 27 nothing-to-do
```

The figures are what the runs would cost at API prices. On a subscription that isn't what you
pay, but it compares runs and tasks fairly.

### What the runs did

At the end of every run, `bin/run` has `bin/audit` write `audit.json` in the run directory: the
environment the agent had (which agent, its version, model and permissions, and what it loaded:
plugins, skills, servers), every shell command, what was refused, what it changed on GitHub, the
files it wrote in the project files or outside the data directory, what it fetched from the web,
and, for an agent with an allowlist, the rules its calls matched. The agent's adapter reads its
transcript; the audit is the same for every agent. It keeps commands and
paths, not what they returned, so it is small and can stay after the transcript is deleted.

`bin/audit report` reads them all, `--since`, `--task` or `--project`:

- **Refused**: what the agent tried and its permissions stopped. A command refused again and
  again is a rule missing, or a task asking for something it shouldn't.
- **Allow rules no run used**, for an agent with an allowlist: candidates for taking out.
- **Changes on GitHub**: every command that created, edited or pushed, by run, to check against
  rule 2.
- **Files written in the project files, or outside the data directory**: there should be none.
- **Environments**: each distinct set of version, plugins, skills and servers the agent ran with.
  A new one means something changed underneath coral.

A file written from the shell counts as a command, not a file (`bin/audit --help`). For runs
from before `bin/run` wrote audits, `bin/audit extract <run dir>...` makes them from the
transcript.

### Do helpers pay for themselves?

An agent working from plain instructions spends tokens working out *how*, every time. A helper
script can save that, but it costs something to build and to keep. To find out which way it goes:

1. Run a task as it is for a while; the ledger gives its cost per run.
2. Look at the scripts the agent wrote in its run directories. A step it scripts the same way
   every run is a candidate.
3. Build the helper (in `bin/`, small, standard-library Python, with tests), and record what that
   cost: `bin/ledger add --kind build --task <task> --cost <from /cost> --minutes <your time>
   --note 'bin/<helper>'`.
4. Change the task to use it, run it for a while, and compare:
   `bin/ledger report --task <task> --by month`, or `--by kind`.

A helper pays once (cost per run before − after) × runs exceeds what it cost to build. Guards,
like `bin/sentry`, are different: they exist to keep a rule, whatever they cost.

## Changing coral

- **A task:** edit its file. Say the outcome exactly, the checks that matter, and why; leave the
  commands to the agent. `bin/run <task> <project> --preview` tries it on a real project
  without posting anything (`docs/running.md`, "Previewing a task").
- **A new task:** a new file in `tasks/`, starting with its **Outcome**. Add it to your
  `schedule.toml`.
- **A guide:** for a procedure more than one task needs.
- **A helper:** only for a guard, or when the ledger shows a shortcut would pay.
- **What a run may do:** the agent's permissions in `agents/<agent>/`, against the policy in
  `docs/boundaries.md`. A summary that says a command was refused is the signal.
- **Another agent:** a folder in `agents/` with an `adapter.py` (see `agents/claude/` for the
  shape: start it, read its usage, read its tool calls), its permissions, and a `README.md` that
  says how they implement the policy and where they fall short.

Run the helpers' tests with `python3 -m unittest discover -s tests`, and lint with `ruff check .
bin/* && ruff format --check . bin/*`.

## Status

An experiment, started December 2026 to replace mason, a Python tool that did the same work in
software. The Dependabot and Sentry tasks here are mason's workflows, rewritten as instructions,
to run alongside it and see which works better.
