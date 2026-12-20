# Claude Code

coral's default agent (`CORAL_AGENT=claude`). This page says how coral runs it, how its
permissions implement the policy in `docs/boundaries.md`, and where they fall short.

## Setting it up

- Install [Claude Code](https://claude.com/claude-code) and log in, as the user coral runs as.
  `CORAL_AGENT_COMMAND` names the command when `claude` isn't on the `PATH`.
- `CORAL_MODEL` (or `bin/run --model`) picks the model; `CORAL_AGENT_ARGS` adds arguments after
  coral's own, e.g. `--effort low`.
- The ledger gets a cost for each run, at API prices: on a subscription it isn't what you pay,
  but it compares runs fairly.

## How coral runs it

`bin/run` starts `claude -p <prompt>` in the coral directory, with stream-json output saved as the
run's transcript, and:

- `--setting-sources project --settings agents/claude/unattended.json --strict-mcp-config`: coral's
  permissions only, with none of your own settings or MCP servers;
- `--permission-mode dontAsk`: anything not allowed is refused, never asked about;
- `--add-dir <data> --allowedTools Edit(//<data>/**) Write(//<data>/**)`: the data directory is
  writable, wherever `CORAL_DATA` puts it;
- `--add-dir <projects> --disallowedTools Edit(//<projects>/**) Write(//<projects>/**)`: the project
  files are readable, and never writable.

## How the permissions implement the policy

`unattended.json` is an **allowlist**: a command not on it is refused. It allows reading, the
project tools (`python3`, `uv`, `pip-compile`, `npm`, `make`, `docker`, `pre-commit`), `gh` and
`git`, `bin/sentry` and the web. Its deny rules cover the policy's "never" list: merging,
reviewing, deleting and transferring, force-pushing, `gh secret`, `gh variable`, `gh repo edit`,
`gh label create` and `delete`, `gh release`, logging in and out and reading tokens, reading
`~/.config/coral/`, and editing coral's tasks, guides, helpers, `AGENTS.md` and permissions.

## Preview runs

`bin/run --preview` adds deny rules for the commands that change GitHub (`coral_env.GITHUB_WRITES`:
`git push`, `gh issue create`, `gh pr comment` and the rest), which win over the allowlist.
Tested: `gh issue create` and `git push` were refused, and `gh issue list` ran. `gh api` stays
allowed, since a GraphQL query and a mutation look alike, so a write through it is caught only by
the audit.

## Where it falls short

- **The allowlisted tools run code.** `python3`, `make`, `npm` and `docker` can do anything the
  user can, including what the deny rules name. The allowlist stops mistakes, not a determined
  agent: the credentials and isolation layers (`docs/boundaries.md`) are what hold.
- **Rules match the start of a command.** `Bash(git push --force *)` is denied, but
  `git push origin --force x` puts the flag later; branch protection is what stops a force-push
  to a main branch.
- **`gh api` is allowed**, so the API can be used to do what a `gh` subcommand rule denies;
  the token's permissions are what limit it.
- **Plugins and skills still load.** `--setting-sources project` keeps your settings out, but
  Claude Code's built-in plugins and your installed skills appear in an unattended run.
  `bin/audit report` lists them under the environments.

Claude Code also has a sandbox for shell commands, limiting the files and network hosts they
reach. coral doesn't turn it on; see Claude Code's documentation for setting it up in
`unattended.json`, and test it with `check-setup`.

## What coral reads from it

Cost, tokens, turns and models come from the transcript's last `result` message; the tool calls,
what was refused, and the environment (version, model, permission mode, tools, plugins, skills,
MCP servers) from the rest. `bin/audit` checks which allow rules each call matched, close to
Claude Code's own matching.
