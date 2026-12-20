# Running coral

A task is a file of instructions; anything that can start an agent in this directory with them
can run it. These are the ways that work, from the most hands-on to the least. Use whichever
suits the machine and the day; they share the same tasks and the same records.

All of them assume the setup in the README: the agent installed and logged in, `gh` with access
to the projects, and a project file for each project.

## By hand, recorded

```sh
bin/run dependency-assessment example-app
bin/run sentry-investigation example-app --note 'Why does EXAMPLE-3D4 spike on Mondays?'
```

The run is unattended (the agent asks nothing), recorded in the data directory (`.data/`, or
`CORAL_DATA`), and prints its status, cost and the summary's path. This is the way to try a task,
or a change to one. `--dry-run` shows the prompt and command without running anything.

## Previewing a task

```sh
bin/run dependency-assessment example-app --preview
```

A preview runs the task against the real project, reading everything a run reads, but changes
nothing on GitHub: each issue, pull request, comment or discussion it would post is written to
the run directory instead, and the summary lists what it would have done, with the file for
each. The scheduled runs carry on as before. Use it to polish what a task writes: edit the task,
preview again, and compare.

- It works even when the work is already published: the month's report is written again, not
  skipped.
- A task that changes code leaves its diff, `changes.diff`, and no branch.
- The agent's GitHub write commands are refused. A write through `gh api` can't always be told
  from a read, so the prompt asks for none, and if the audit finds one all the same, `bin/run`
  says so and notifies.
- The run directory's name ends in `-preview`, and its ledger line is kind `preview`: counted in
  the costs (`bin/ledger report --by kind`), never as the task having run, so `bin/run-due`
  still runs it on time.

## By hand, in conversation

Start your agent (Claude Code, or any other) in the coral directory and ask:

> Run the dependency assessment for example-app.

The agent reads `AGENTS.md` and does the task with you there: it can ask, and you can steer.
Useful when a task is new or a run went wrong. It isn't in the ledger unless you add it
(`bin/ledger add --kind manual --cost <from /cost> --note '…'`), and it runs with your own
permissions, not coral's.

## On a schedule: cron

`bin/run-due` runs whatever `schedule.toml`, in your projects directory, says is due, so the
scheduler only has to run it often. It reads coral's settings from `.env` (README, "Settings"),
so the scheduler needs none of them:

```cron
*/15 * * * * cd $HOME/coral && bin/run-due >> .data/run-due.log 2>&1
```

cron's `PATH` is short: put the directories of `claude`, `gh`, `npm` and the rest in a `PATH=`
line at the top of the crontab.

## On a schedule: systemd (Linux)

A user timer runs while you're logged in, or always with `loginctl enable-linger`:

```ini
# ~/.config/systemd/user/coral.service
[Unit]
Description=Run the coral tasks that are due

[Service]
Type=oneshot
WorkingDirectory=%h/coral
ExecStart=%h/coral/bin/run-due
Environment=PATH=%h/.local/bin:/usr/local/bin:/usr/bin:/bin
```

```ini
# ~/.config/systemd/user/coral.timer
[Unit]
Description=Run the coral tasks that are due, every 15 minutes

[Timer]
OnCalendar=*:0/15
Persistent=true

[Install]
WantedBy=timers.target
```

`systemctl --user enable --now coral.timer`; `journalctl --user -u coral` for what it printed.

## On a schedule: launchd (macOS)

```xml
<!-- ~/Library/LaunchAgents/com.example.coral.plist -->
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>com.example.coral</string>
  <key>ProgramArguments</key>
  <array><string>/Users/you/coral/bin/run-due</string></array>
  <key>WorkingDirectory</key><string>/Users/you/coral</string>
  <key>EnvironmentVariables</key>
  <dict><key>PATH</key><string>/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin</string></dict>
  <key>StartInterval</key><integer>900</integer>
  <key>StandardOutPath</key><string>/Users/you/coral/.data/run-due.log</string>
  <key>StandardErrorPath</key><string>/Users/you/coral/.data/run-due.log</string>
</dict>
</plist>
```

`launchctl load ~/Library/LaunchAgents/com.example.coral.plist`. For notifications, set
`CORAL_NOTIFY` in `.env` to a command that posts one (`terminal-notifier -message`).

## On Windows

The helpers use `fcntl`, which Windows doesn't have: run coral in WSL, and schedule it with Task
Scheduler running `wsl -e bash -lc 'cd ~/coral && bin/run-due'` every 15 minutes.

## A long-running agent

An agent session left open can be the scheduler. In Claude Code, in the coral directory:

```
/loop 15m run bin/run-due and tell me about any run that failed or needs a person
```

Each run still happens in its own unattended session, under coral's permissions, and is
recorded the same way; the long-running session only starts them and reads the summaries. It is
the easiest way to see what coral does as it does it, and it stops when the session does.

The same goes for any agent that can run a command on a timer: give it `bin/run-due` and the
summaries to read.

## Somewhere else: CI or a cloud agent

A task can run on a schedule in GitHub Actions, or as a scheduled cloud agent, rather than on
your machine. It needs the same things there: the agent with credentials, `gh` with a token, the
project's toolchain for the tasks that run tests, and the Sentry token for `bin/sentry`, all as
secrets of that environment. Two differences to plan for:

- **The records.** The data directory is gone when the job ends. Point `CORAL_DATA` at a
  checkout of a private repository and commit the ledger and summaries back to it at the end of
  each run, or upload the run directory as an artifact.
- **The clone.** Each job clones the project afresh, which is slower, but never finds one left
  dirty by an earlier run.

## With another agent

The tasks, guides and project files are plain instructions, and any agent that can read files and
run commands can follow them: point it at `AGENTS.md`, a project file and a task.

For `bin/run` to start it unattended and record what it did, coral needs an adapter for it, in
`agents/<name>/`: how to start it with coral's permissions, and how to read its usage and tool
calls from what it prints. `CORAL_AGENT=<name>` (or `bin/run --agent <name>`) uses it. Each
agent's `README.md` there says how to set it up, and how well its permissions implement the
policy in `docs/boundaries.md`.
