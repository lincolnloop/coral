"""Codex CLI, as coral's agent (`CORAL_AGENT=codex`).

The run: `codex exec --json` in the data directory, which is its workspace, with Codex's home
(CODEX_HOME) set to coral's own, ~/.config/coral/codex/, so none of your Codex settings apply.
prepare() copies config.toml and coral.rules there before every run: commands run in a sandbox
that can write only in the workspace, nothing is ever sent for approval, and the rules forbid what
the policy says a run must never do.

What it reports: tokens from each `turn.completed`; no cost, which Codex doesn't give. Its tool
calls are the `command_execution`, `file_change`, `web_search` and `mcp_tool_call` items. A
command the sandbox stops is a failed `command_execution` whose output is "Command denied by
sandbox". One coral.rules forbids shows in the events only as a bare `tool_call` item: the
command, and why it was refused, are in what Codex prints on stderr, which bin/run keeps as
agent.log.
"""

import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

import coral_env

NAME = 'codex'
PROGRAM = 'codex'
HERE = Path(__file__).resolve().parent
POLICY_FILES = {HERE / 'config.toml': 'config.toml', HERE / 'coral.rules': 'rules/coral.rules'}
SHELLS = ('bash', 'sh', 'zsh', 'dash')
# What a command the sandbox stopped prints, as its whole output.
SANDBOX_DENIED = 'Command denied by sandbox'
# agent.log: ... Rejected(\"`/bin/bash -lc 'gh pr merge 1'` rejected: a person merges\") ...
REJECTED = re.compile(r'Rejected\(\\?"`(?P<command>.+?)` rejected: (?P<why>.*?)\\?"\)')
# agent.log, when a call asked to leave the sandbox: there's no one to approve it, and no command.
ESCALATION = 'you cannot ask for escalated permissions'


def home(run: coral_env.AgentRun | None = None) -> Path:
    """Codex's home for coral: its login, and the copies of coral's settings. A preview run has
    one of its own, since its rules differ and runs for other projects may share the time."""
    name = 'codex-preview' if run is not None and run.preview else 'codex'
    return Path.home() / '.config' / 'coral' / name


def preview_rules() -> str:
    """coral.rules' companion for a preview run: nothing that changes GitHub."""
    rules = [
        f'prefix_rule(pattern={json.dumps(list(words))}, decision="forbidden", '
        'justification="a preview run changes nothing on GitHub")'
        for words in coral_env.GITHUB_WRITES
    ]
    return '# Written by agents/codex/adapter.py for preview runs.\n' + '\n'.join(rules) + '\n'


def tmp(run: coral_env.AgentRun) -> Path:
    """The run's temporary directory: the sandbox keeps the system's out of reach."""
    return run.data / 'tmp'


def prepare(run: coral_env.AgentRun) -> None:
    """Put coral's settings in Codex's home, replacing any copies there, and make the temporary
    directory."""
    tmp(run).mkdir(parents=True, exist_ok=True)
    for source, name in POLICY_FILES.items():
        target = home(run) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    if run.preview:
        (home(run) / 'rules' / 'preview.rules').write_text(preview_rules())
        # The login stays in the usual home, so logging in once is enough.
        login, link = home() / 'auth.json', home(run) / 'auth.json'
        if login.exists() and not link.exists():
            link.symlink_to(login)


def launch(run: coral_env.AgentRun) -> coral_env.Launch:
    argv = [
        *(run.program or [PROGRAM]),
        'exec',
        '--json',
        # No session kept on disk, and no git repository needed for the workspace.
        '--ephemeral',
        '--skip-git-repo-check',
        # Writes only in the workspace: the data directory, wherever CORAL_DATA puts it.
        '--sandbox',
        'workspace-write',
        '--cd',
        str(run.data),
    ]
    if run.model:
        argv += ['--model', run.model]
    argv += [*run.extra_args, run.prompt]
    env = {'CODEX_HOME': str(home(run)), 'TMPDIR': str(tmp(run))}
    return coral_env.Launch(argv=argv, cwd=run.data, env=env)


def events(lines: list[str]) -> list[dict[str, Any]]:
    parsed = []
    for line in lines:
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(event, dict):
            parsed.append(event)
    return parsed


def version(run: coral_env.AgentRun) -> str | None:
    """`codex --version`: Codex doesn't say in its events."""
    try:
        out = subprocess.run(
            [*(run.program or [PROGRAM]), '--version'],
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        ).stdout
    except (OSError, subprocess.TimeoutExpired):
        return None
    return out.strip().rpartition(' ')[2] or None


def usage(lines: list[str], run: coral_env.AgentRun) -> dict[str, Any]:
    """The ledger's figures: tokens summed over the turns, and no cost."""
    parsed = events(lines)
    turns = [e for e in parsed if e.get('type') == 'turn.completed']
    tokens = {'input': 0, 'output': 0, 'cache_read': 0, 'cache_write': 0}
    for turn in turns:
        counts = turn.get('usage') or {}
        tokens['input'] += counts.get('input_tokens') or 0
        tokens['output'] += counts.get('output_tokens') or 0
        tokens['cache_read'] += counts.get('cached_input_tokens') or 0
        tokens['cache_write'] += counts.get('cache_write_input_tokens') or 0
    thread = next((e for e in parsed if e.get('type') == 'thread.started'), {})
    return {
        'agent_version': version(run),
        'cost_usd': None,
        'turns': len(turns) or None,
        'tokens': tokens if turns else None,
        'models': [run.model] if run.model else [],
        'session': thread.get('thread_id'),
        'error': any(e.get('type') == 'turn.failed' for e in parsed),
    }


def unwrap(command: str) -> str:
    """The script in Codex's `/bin/bash -lc '<script>'`, or the command as it is."""
    try:
        words = shlex.split(command)
    except ValueError:
        return command
    if len(words) == 3 and Path(words[0]).name in SHELLS and words[1] in ('-c', '-lc'):
        return words[2]
    return command


def calls_from(item: dict[str, Any]) -> list[dict[str, Any]]:
    """The tool calls in one completed item: a file change can hold several files."""
    kind, status = item.get('type'), item.get('status')
    refused = status == 'declined'
    if kind == 'command_execution':
        # The output is read only to tell a sandbox refusal from a failure; it isn't kept.
        denied = str(item.get('aggregated_output', '')).strip() == SANDBOX_DENIED
        error = status == 'failed' or item.get('exit_code') not in (0, None)
        call = {
            'tool': 'shell',
            'kind': 'shell',
            'target': unwrap(str(item.get('command', ''))),
            'refused': refused or denied,
            'error': error or refused,
        }
        if denied:
            call['why'] = 'sandbox'
        return [call]
    if kind == 'file_change':
        return [
            {
                'tool': 'apply_patch',
                'kind': 'write',
                'target': str(change.get('path', '')),
                'refused': refused,
                'error': status == 'failed' or refused,
            }
            for change in item.get('changes') or []
        ]
    if kind == 'web_search':
        return [
            {
                'tool': 'web_search',
                'kind': 'web',
                'target': str(item.get('query', '')),
                'refused': refused,
                'error': status == 'failed',
            }
        ]
    if kind == 'mcp_tool_call':
        return [
            {
                'tool': f'{item.get("server")}.{item.get("tool")}',
                'kind': 'other',
                'target': '',
                'refused': refused,
                'error': status == 'failed',
            }
        ]
    return []


def refusals(log: list[str]) -> list[dict[str, Any]]:
    """The calls refused before they ran, from Codex's stderr: commands coral.rules forbade, and
    calls that asked to run outside the sandbox, which the log doesn't name."""
    found = []
    for line in log:
        for match in REJECTED.finditer(line):
            found.append({'target': unwrap(match['command']), 'why': match['why']})
        if ESCALATION in line:
            found.append({'target': '', 'why': 'asked to run outside the sandbox'})
    return [
        {'tool': 'shell', 'kind': 'shell', 'refused': True, 'error': True, **refusal}
        for refusal in found
    ]


def trace(lines: list[str], run: coral_env.AgentRun, log: list[str] = ()) -> dict[str, Any]:
    """What the agent did, in coral's neutral form (bin/audit). `log` is its stderr."""
    parsed = events(lines)
    calls = []
    bare = 0  # tool calls the events show only as `tool_call`: refused before they ran
    for event in parsed:
        item = event.get('item')
        if event.get('type') != 'item.completed' or not isinstance(item, dict):
            continue
        if item.get('type') == 'tool_call':
            bare += 1
        calls.extend(calls_from(item))
    refused = refusals(list(log))
    calls.extend(refused)
    # A bare call the log doesn't explain is still a refusal, without its command.
    for _ in range(bare - len(refused)):
        calls.append(
            {'tool': 'shell', 'kind': 'shell', 'target': '', 'refused': True, 'error': True}
        )
    if any(e.get('type') == 'turn.failed' for e in parsed):
        ended = 'failed'
    elif any(e.get('type') == 'turn.completed' for e in parsed):
        ended = 'completed'
    else:
        ended = None
    return {
        'environment': {
            'agent': NAME,
            'version': version(run),
            'model': run.model,
            'permissions': 'approval never, coral.rules',
            'sandbox': 'workspace-write',
            'workspace': str(run.data),
            'home': str(home(run)),
            'extra_args': run.extra_args,
        },
        'ended': ended,
        'calls': calls,
    }
