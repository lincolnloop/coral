"""Claude Code, as coral's agent.

The run: `claude -p <prompt>` headless, in the coral directory, with stream-json output. The
permissions are unattended.json's and nothing else: no settings of your own, no MCP servers, and
anything not allowed is refused, not asked about (`--permission-mode dontAsk`). The data directory
is added as writable and the project files as readable, by absolute rules, since either may be
anywhere.

What it reports: cost, tokens, turns and models from the transcript's last `result` message; its
tool calls, what was refused, and the environment from the rest. It reports a cost at API prices.
"""

import fnmatch
import json
from pathlib import Path
from typing import Any

import coral_env

NAME = 'claude'
PROGRAM = 'claude'
POLICY = Path(__file__).resolve().parent / 'unattended.json'
FILE_TOOLS = ('Write', 'Edit', 'NotebookEdit')
READ_TOOLS = ('Read', 'Glob', 'Grep', 'LS')
WEB_TOOLS = ('WebFetch', 'WebSearch')


def launch(run: coral_env.AgentRun) -> coral_env.Launch:
    argv = [
        *(run.program or [PROGRAM]),
        '-p',
        run.prompt,
        '--output-format',
        'stream-json',
        '--verbose',
        # coral's permissions alone: its allowlist, nothing from your own settings or MCP
        # servers, and anything not allowed is refused, not asked about.
        '--setting-sources',
        'project',
        '--settings',
        str(POLICY),
        '--strict-mcp-config',
        '--permission-mode',
        'dontAsk',
        # `//` starts an absolute path in a permission rule.
        '--add-dir',
        str(run.data),
        '--allowedTools',
        f'Edit(/{run.data}/**)',
        f'Write(/{run.data}/**)',
        '--add-dir',
        str(run.projects),
        '--disallowedTools',
        f'Edit(/{run.projects}/**)',
        f'Write(/{run.projects}/**)',
    ]
    if run.preview:
        argv += preview_rules()
    if run.model:
        argv += ['--model', run.model]
    return coral_env.Launch(argv=[*argv, *run.extra_args], cwd=run.root)


def preview_rules() -> list[str]:
    """Deny rules for a preview run's GitHub writes: the command alone, and with arguments."""
    rules = []
    for words in coral_env.GITHUB_WRITES:
        command = ' '.join(words)
        rules += [f'Bash({command})', f'Bash({command} *)']
    return ['--disallowedTools', *rules]


def messages(lines: list[str]) -> list[dict[str, Any]]:
    parsed = []
    for line in lines:
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(message, dict):
            parsed.append(message)
    return parsed


def result_message(parsed: list[dict[str, Any]]) -> dict[str, Any] | None:
    results = [m for m in parsed if m.get('type') == 'result']
    return results[-1] if results else None


def usage(lines: list[str], run: coral_env.AgentRun) -> dict[str, Any]:
    """The ledger's figures for the run: all None when the agent never reported."""
    parsed = messages(lines)
    result = result_message(parsed)
    init = next((m for m in parsed if m.get('subtype') == 'init'), {})
    if not result:
        return {
            'agent_version': init.get('claude_code_version'),
            'cost_usd': None,
            'turns': None,
            'tokens': None,
            'models': [],
            'session': None,
            'error': False,
        }
    tokens = result.get('usage') or {}
    return {
        'agent_version': init.get('claude_code_version'),
        'cost_usd': result.get('total_cost_usd'),
        'turns': result.get('num_turns'),
        'tokens': {
            'input': tokens.get('input_tokens'),
            'output': tokens.get('output_tokens'),
            'cache_read': tokens.get('cache_read_input_tokens'),
            'cache_write': tokens.get('cache_creation_input_tokens'),
        },
        'models': sorted((result.get('modelUsage') or {}).keys()),
        'session': result.get('session_id'),
        'error': bool(result.get('is_error')),
    }


def names(items: Any) -> list[str]:
    """Names from a list of names, or of objects with a name."""
    return sorted(
        str(item.get('name')) if isinstance(item, dict) else str(item) for item in items or []
    )


def kind(tool: str) -> str:
    if tool == 'Bash':
        return 'shell'
    if tool in FILE_TOOLS:
        return 'write'
    if tool in READ_TOOLS:
        return 'read'
    if tool in WEB_TOOLS:
        return 'web'
    return 'other'


def target(tool: str, args: dict[str, Any]) -> str:
    if tool == 'Bash':
        return str(args.get('command', ''))
    if tool in FILE_TOOLS or tool in READ_TOOLS:
        return str(args.get('file_path') or args.get('notebook_path') or args.get('path') or '')
    if tool in WEB_TOOLS:
        return str(args.get('url') or args.get('query') or '')
    return ''


def trace(lines: list[str], run: coral_env.AgentRun, log: list[str] = ()) -> dict[str, Any]:
    """What the agent did, in coral's neutral form (bin/audit): its environment, and each tool
    call, refused or not, failed or not."""
    parsed = messages(lines)
    init: dict[str, Any] = next((m for m in parsed if m.get('subtype') == 'init'), {})
    result = result_message(parsed)
    refused = {str(m.get('tool_use_id')) for m in parsed if m.get('subtype') == 'permission_denied'}
    refused |= {str(d.get('tool_use_id')) for d in (result or {}).get('permission_denials') or []}
    failed: set[str] = set()
    uses: list[dict[str, Any]] = []
    for message in parsed:
        body = message.get('message')
        content = body.get('content') if isinstance(body, dict) else None
        for block in content if isinstance(content, list) else []:
            if not isinstance(block, dict):
                continue
            if block.get('type') == 'tool_use':
                uses.append(block)
            elif block.get('type') == 'tool_result' and block.get('is_error'):
                failed.add(str(block.get('tool_use_id')))
    calls = []
    for use in uses:
        tool, call_id = str(use.get('name')), str(use.get('id'))
        calls.append(
            {
                'tool': tool,
                'kind': kind(tool),
                'target': target(tool, use.get('input') or {}),
                'refused': call_id in refused,
                'error': call_id in failed,
            }
        )
    return {
        'environment': {
            'agent': NAME,
            'version': init.get('claude_code_version'),
            'model': init.get('model'),
            'permissions': init.get('permissionMode'),
            'sandbox': init.get('sandbox_enabled'),
            'cwd': init.get('cwd'),
            'additional_directories': init.get('additional_directories') or [],
            'tools': sorted(init.get('tools') or []),
            'mcp_servers': names(init.get('mcp_servers')),
            'plugins': names(init.get('plugins')),
            'skills': sorted(init.get('skills') or []),
            'agents': sorted(init.get('agents') or []),
        },
        'ended': (result or {}).get('terminal_reason') or ('completed' if result else None),
        'calls': calls,
    }


def allow_rules(run: coral_env.AgentRun) -> list[str]:
    """The allow rules a run has: unattended.json's, and the data directory's from launch()."""
    rules = json.loads(POLICY.read_text()).get('permissions', {}).get('allow', [])
    return [*rules, f'Edit(/{run.data}/**)', f'Write(/{run.data}/**)']


def rule_matches(rule: str, tool: str, value: str, root: Path) -> bool:
    """Close to Claude Code's matching: `Bash(gh pr *)` matches `gh pr list` and `gh pr`; a
    path rule is a glob, absolute after `//`, otherwise from the coral directory."""
    name, _, rest = rule.partition('(')
    if name != tool:
        return False
    if not rest:
        return True
    pattern = rest[:-1]
    if tool == 'Bash':
        return (pattern.endswith(' *') and value == pattern[:-2]) or fnmatch.fnmatchcase(
            value, pattern
        )
    if pattern.startswith('//'):
        return fnmatch.fnmatchcase(value, pattern[1:])
    return fnmatch.fnmatchcase(value, str(root / pattern))


def rules_used(calls: list[dict[str, Any]], run: coral_env.AgentRun) -> dict[str, int]:
    """How often each allow rule let a call through: each part of a compound command counts."""
    rules = allow_rules(run)
    used: dict[str, int] = {}
    for call in calls:
        if call['refused']:
            continue
        values = (
            coral_env.split_shell(call['target']) if call['kind'] == 'shell' else [call['target']]
        )
        for value in values:
            for rule in rules:
                if rule_matches(rule, call['tool'], value, run.root):
                    used[rule] = used.get(rule, 0) + 1
    return dict(sorted(used.items()))
