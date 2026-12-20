# Codex CLI

`CORAL_AGENT=codex`. This page says how coral runs Codex, how its permissions implement the policy
in `docs/boundaries.md`, and where they fall short.

## Setting it up

- Install [Codex CLI](https://github.com/openai/codex) (`npm install -g @openai/codex`), as the
  user coral runs as. `CORAL_AGENT_COMMAND` names the command when `codex` isn't on the `PATH`.
- coral gives Codex a home of its own, `~/.config/coral/codex/` (`CODEX_HOME`), so none of your
  Codex settings apply to a run. Log in there once:

  ```sh
  CODEX_HOME=~/.config/coral/codex codex login
  ```

- `CORAL_MODEL` (or `bin/run --model`) picks the model; `CORAL_AGENT_ARGS` adds arguments, e.g.
  `--oss --local-provider ollama` for a local model through [Ollama](https://ollama.com), which
  needs no account. A local model needs a context of 16k tokens or more
  (`OLLAMA_CONTEXT_LENGTH=16384`): Codex's own instructions are about 8k.
- Codex reports tokens, not a cost: the ledger's cost is empty for its runs.

## How coral runs it

Before every run, `bin/run` copies `config.toml` and `coral.rules` from this folder into Codex's
home: change them here, not there. Then it starts
`codex exec --json --ephemeral --skip-git-repo-check --sandbox workspace-write --cd <data> <prompt>`
in the data directory, with `CODEX_HOME` and `TMPDIR` set:

- `--sandbox workspace-write`, with `config.toml`: commands run in Codex's sandbox, which can
  write only in the workspace, the data directory. Coral's own files, the project files and the
  rest of the system are read-only. `/tmp` and `$TMPDIR` are left out too; the run's temporary
  directory is `<data>/tmp`. The network is on, for `gh`, `git` and package managers.
- `approval_policy = "never"`: nothing is sent to a person to approve; what isn't allowed fails.
- `coral.rules`: Codex execpolicy rules forbidding what the policy says a run must never do,
  whatever the sandbox would allow. Check a command against them with
  `codex execpolicy check -r agents/codex/coral.rules gh pr merge 12`.
- `--ephemeral`: no session is kept in Codex's home; the transcript is coral's, in the run
  directory.

## How the permissions implement the policy

Codex works the other way round from an allowlist: **any command runs, inside the sandbox**,
except those `coral.rules` forbids. So:

- "write only in the data directory", and never in coral's files or the project files: the
  sandbox. Tested: a write to a project file, and one to `/tmp`, were both denied.
- the "never" list: `coral.rules` forbids merging and reviewing, deleting and transferring,
  changing repository settings, labels, secrets, variables, releases and rulesets, `gh api` with
  `DELETE`, force-pushing and deleting branches, logging in or out, reading a token, and
  `secret-tool`. Tested: `gh pr merge` and `git push --force` were both refused, inside Codex's
  `bash -c` wrapper.

## Preview runs

`bin/run --preview` uses a second home, `~/.config/coral/codex-preview/`, so a preview and a
scheduled run can happen at once with different rules. Its rules are `coral.rules` and
`preview.rules`, which forbids the commands that change GitHub (`coral_env.GITHUB_WRITES`). It
uses the login in the usual home, through a link, so you log in once. Not yet tested with Codex
itself: check `preview.rules` with `codex execpolicy check` before relying on it.

## Where it falls short

- **Anything not named runs.** Claude Code refuses a command that isn't on its allowlist; Codex
  runs it in the sandbox. A new way to do a forbidden thing isn't stopped unless the sandbox or
  the credentials stop it.
- **Rules match the start of a command**, as with Claude Code: `git push origin --force x` puts
  the flag later. `gh api` with other methods is allowed, so the API can do what a `gh`
  subcommand rule forbids. Branch protection and the token's permissions are what limit these.
- **The sandbox can read everything the user can**, including `~/.config/coral/`: the Sentry
  token, the `gh` login, and Codex's own login. Claude Code's allowlist denies reading
  `~/.config/coral/`; Codex can't. Run coral as its own user, with only its own credentials
  (`docs/boundaries.md`, "Isolation"), if that matters.
- **The network is open** to the sandbox, so anything read could be sent anywhere.

## What coral reads from it

Tokens come from each `turn.completed` event, and the version from `codex --version`. The tool
calls are the `command_execution`, `file_change`, `web_search` and `mcp_tool_call` items, with
Codex's `bash -c` wrapper taken off. A command the sandbox stopped is a failed command whose
output is "Command denied by sandbox". One `coral.rules` forbade shows in the events only as a
bare `tool_call`: its command and reason are in Codex's stderr, which `bin/run` keeps as the run's
`agent.log`, and `bin/audit` reads both. Codex has no allowlist, so the audit has no "allow
rules no run used" for it.

Tested with Codex CLI 0.179 and a local model (qwen3:8b through Ollama), not with OpenAI's
models: the event format and the sandbox are the same, but how well Codex does coral's tasks
depends on the model, and is untested.
