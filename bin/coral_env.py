"""What coral's helpers share: its settings, where the data and the project files are, and the
agent that runs the tasks.

Settings are environment variables. A `.env` file in the coral directory can hold them, so that a
shell, cron, systemd and launchd all see the same ones; a variable already in the environment wins
over the file, so it can still be set for one run. On a shared server, set them in the
environment and leave `.env` out: nothing is read when there is no file.

`.env` is `KEY=value` lines and `# comments`. A value may be quoted ('…' or "…"); an unquoted one
ends at ` #`. `export ` before a key is allowed, so the file can also be sourced by a shell.
Nothing else is interpreted: no `$VAR`, no escapes. Only coral's own variables are accepted, so
that a token can't be put there by mistake: the agent sees coral's environment, and tokens are
kept in ~/.config/coral/ (docs/boundaries.md).
"""

import importlib.util
import os
import shlex
import sys
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / '.env'
AGENTS = ROOT / 'agents'
DEFAULT_AGENT = 'claude'
VARIABLES = (
    'CORAL_PROJECTS',
    'CORAL_DATA',
    'CORAL_AGENT',
    'CORAL_AGENT_COMMAND',
    'CORAL_AGENT_ARGS',
    'CORAL_MODEL',
    'CORAL_NOTIFY',
    'CORAL_POST_RUN',
)


def parse_env(text: str) -> dict[str, str]:
    """The settings in a .env file's text. Raises ValueError, naming the line, for anything that
    isn't one."""
    settings = {}
    for number, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        key, sep, value = line.removeprefix('export ').partition('=')
        key, value = key.strip(), value.strip()
        if not sep or not key:
            raise ValueError(f'line {number}: not KEY=value')
        if key not in VARIABLES:
            raise ValueError(
                f"line {number}: {key} is not one of coral's settings ({', '.join(VARIABLES)})"
            )
        if value[:1] in ('"', "'"):
            if len(value) < 2 or value[-1] != value[0]:
                raise ValueError(f'line {number}: {key}: the quote is not closed')
            value = value[1:-1]
        else:
            value = value.partition(' #')[0].rstrip()
        settings[key] = value
    return settings


def load_env(path: Path | None = None) -> None:
    """Put the .env file's settings in the environment, under any already there. No file: nothing
    to do. A file that can't be read is an error: a run with half its settings would record in
    the wrong place."""
    path = path or ENV_FILE
    if not path.is_file():
        return
    try:
        settings = parse_env(path.read_text())
    except (OSError, UnicodeDecodeError, ValueError) as error:
        print(f'coral: {path}: {error}', file=sys.stderr)
        sys.exit(2)
    for key, value in settings.items():
        os.environ.setdefault(key, value)


def resolve(variable: str, default: str) -> Path:
    """A directory from a setting: `~` is expanded, and a relative path is from the coral
    directory. Unset or empty: the default, in the coral directory."""
    value = os.environ.get(variable)
    return (ROOT / Path(value).expanduser()).resolve() if value else ROOT / default


def data_dir() -> Path:
    """CORAL_DATA, or .data/: the runs, the ledger and the projects' clones."""
    return resolve('CORAL_DATA', '.data')


def projects_dir() -> Path:
    """CORAL_PROJECTS, or projects/: the project files and schedule.toml."""
    return resolve('CORAL_PROJECTS', 'projects')


def split_command(value: str) -> list[str]:
    """A command from a setting, as a shell would split it, with `~` expanded in the program's
    path: it is run without a shell."""
    words = shlex.split(value)
    if words:
        words[0] = os.path.expanduser(words[0])
    return words


def split_shell(command: str) -> list[str]:
    """The simple commands in a compound one: split on && || ; | and newlines outside quotes.
    Close to what a shell does, not the same: enough to see what each part runs."""
    parts, current, quote, i = [], [], '', 0
    while i < len(command):
        char = command[i]
        if quote:
            if char == '\\' and quote == '"' and i + 1 < len(command):
                current.append(command[i : i + 2])
                i += 2
                continue
            if char == quote:
                quote = ''
        elif char in '\'"':
            quote = char
        elif command.startswith(('&&', '||'), i):
            parts.append(''.join(current))
            current, i = [], i + 2
            continue
        elif char in ';|\n':
            parts.append(''.join(current))
            current, i = [], i + 1
            continue
        elif char == '\\' and i + 1 < len(command):
            current.append(command[i : i + 2])
            i += 2
            continue
        current.append(char)
        i += 1
    parts.append(''.join(current))
    return [part.strip() for part in parts if part.strip()]


@dataclass
class AgentRun:
    """What an adapter needs to start an agent on a task, and to read what it did."""

    prompt: str
    root: Path
    data: Path
    projects: Path
    model: str | None = None
    program: list[str] = field(default_factory=list)  # CORAL_AGENT_COMMAND, split
    extra_args: list[str] = field(default_factory=list)  # CORAL_AGENT_ARGS, split
    preview: bool = False  # bin/run --preview: nothing on GitHub may change (GITHUB_WRITES)


@dataclass
class Launch:
    """How to start the agent: the command, the directory it works in, and what it adds to the
    environment."""

    argv: list[str]
    cwd: Path
    env: dict[str, str] = field(default_factory=dict)


def agent_name() -> str:
    return os.environ.get('CORAL_AGENT') or DEFAULT_AGENT


def agent_names() -> list[str]:
    return sorted(path.parent.name for path in AGENTS.glob('*/adapter.py'))


def load_agent(name: str) -> ModuleType:
    """An agent's adapter, agents/<name>/adapter.py. Raises ValueError for one coral doesn't
    have."""
    path = AGENTS / name / 'adapter.py'
    if not name.isidentifier() or not path.is_file():
        raise ValueError(f'no agent {name!r}: coral has {", ".join(agent_names())}')
    spec = importlib.util.spec_from_file_location(f'coral_agent_{name}', path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _writes(group: tuple[str, ...], *subcommands: str) -> list[tuple[str, ...]]:
    return [(*group, subcommand) for subcommand in subcommands]


# The commands a preview run may not run, as the words they start with: each adapter refuses them
# in its own way. `gh api` writes can't all be told from reads by their first words (GraphQL
# mutations least of all), so those are left to the prompt, and to bin/audit, which reports them.
GITHUB_WRITES: list[tuple[str, ...]] = [
    ('git', 'push'),
    *_writes(('gh', 'issue'), 'create', 'edit', 'comment', 'close', 'reopen', 'delete'),
    *_writes(('gh', 'issue'), 'lock', 'unlock', 'pin', 'unpin', 'transfer', 'develop'),
    *_writes(('gh', 'pr'), 'create', 'edit', 'comment', 'close', 'reopen', 'merge', 'ready'),
    *_writes(('gh', 'pr'), 'review', 'lock', 'unlock'),
    *_writes(('gh', 'label'), 'create', 'edit', 'delete', 'clone'),
    *_writes(('gh', 'api', '-X'), 'POST', 'PUT', 'PATCH', 'DELETE'),
    *_writes(('gh', 'api', '--method'), 'POST', 'PUT', 'PATCH', 'DELETE'),
]


def agent_run(
    prompt: str,
    model: str | None = None,
    data: Path | None = None,
    projects: Path | None = None,
    preview: bool = False,
) -> AgentRun:
    """An AgentRun from coral's settings, unless the caller has the directories already."""
    return AgentRun(
        prompt=prompt,
        root=ROOT,
        data=data or data_dir(),
        projects=projects or projects_dir(),
        model=model,
        program=split_command(os.environ.get('CORAL_AGENT_COMMAND', '')),
        extra_args=shlex.split(os.environ.get('CORAL_AGENT_ARGS', '')),
        preview=preview,
    )
