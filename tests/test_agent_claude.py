import json
import unittest
from pathlib import Path
from typing import Any

from tests.helpers import coral_env

claude = coral_env.load_agent('claude')

DATA = Path('/srv/coral-data')
PROJECTS = Path('/srv/coral-projects')
RUN = coral_env.AgentRun(prompt='Do it.', root=coral_env.ROOT, data=DATA, projects=PROJECTS)


def tool_use(call_id: str, name: str, **args: Any) -> str:
    content = [{'type': 'tool_use', 'id': call_id, 'name': name, 'input': args}]
    return json.dumps({'type': 'assistant', 'message': {'content': content}})


def tool_result(call_id: str, error: bool = False) -> str:
    content = [{'type': 'tool_result', 'tool_use_id': call_id, 'is_error': error, 'content': 'x'}]
    return json.dumps({'type': 'user', 'message': {'content': content}})


# A Claude Code stream-json transcript: shared with tests/test_audit.py.
TRANSCRIPT = [
    json.dumps(
        {
            'type': 'system',
            'subtype': 'init',
            'claude_code_version': '2.1.353',
            'model': 'claude-opus-5-5',
            'permissionMode': 'dontAsk',
            'tools': ['Write', 'Bash'],
            'mcp_servers': [{'name': 'github', 'status': 'connected'}],
            'plugins': [{'name': 'extra', 'path': 'builtin'}],
            'skills': ['debug'],
        }
    ),
    'not json',
    tool_use('1', 'Bash', command="cat a.json | jq '.a | .b' && git status"),
    tool_result('1'),
    tool_use('2', 'Bash', command='gh pr create --title T --body-file body.md\n# more'),
    tool_result('2'),
    tool_use('3', 'Bash', command='gh api graphql -f query=x'),
    json.dumps({'type': 'system', 'subtype': 'permission_denied', 'message': 'no'}),
    tool_result('3', error=True),
    tool_use('4', 'Write', file_path=f'{DATA}/runs/r1/summary.md'),
    tool_result('4'),
    tool_use('5', 'Write', file_path='/home/someone/.bashrc'),
    tool_result('5'),
    tool_use('6', 'WebFetch', url='https://example.com/notes'),
    tool_result('6', error=True),
    tool_use('7', 'Edit', file_path=f'{PROJECTS}/client-app.md'),
    tool_result('7', error=True),
    json.dumps(
        {
            'type': 'result',
            'terminal_reason': 'completed',
            'total_cost_usd': 0.42,
            'num_turns': 7,
            'session_id': 's1',
            'usage': {
                'input_tokens': 10,
                'output_tokens': 20,
                'cache_read_input_tokens': 30,
                'cache_creation_input_tokens': 40,
            },
            'modelUsage': {'claude-opus-5-5': {}},
            'permission_denials': [
                {'tool_use_id': '3', 'tool_name': 'Bash'},
                {'tool_use_id': '7', 'tool_name': 'Edit'},
            ],
        }
    ),
]


class Launch(unittest.TestCase):
    def test_permissions(self) -> None:
        launch = claude.launch(RUN)
        argv = launch.argv
        self.assertEqual(argv[:3], ['claude', '-p', 'Do it.'])
        self.assertEqual(launch.cwd, coral_env.ROOT)
        self.assertIn(str(claude.POLICY), argv)
        self.assertEqual(argv[argv.index('--permission-mode') + 1], 'dontAsk')
        allowed = argv.index('--allowedTools')
        self.assertEqual(argv[allowed - 1], str(DATA))
        self.assertEqual(
            argv[allowed + 1 : allowed + 3], [f'Edit(/{DATA}/**)', f'Write(/{DATA}/**)']
        )
        denied = argv.index('--disallowedTools')
        self.assertEqual(argv[denied - 1], str(PROJECTS))
        self.assertEqual(
            argv[denied + 1 : denied + 3], [f'Edit(/{PROJECTS}/**)', f'Write(/{PROJECTS}/**)']
        )
        self.assertNotIn('--model', argv)

    def test_program_model_and_extra_args(self) -> None:
        run = coral_env.AgentRun(
            prompt='p',
            root=coral_env.ROOT,
            data=DATA,
            projects=PROJECTS,
            model='claude-sonnet-5-5',
            program=['/opt/claude/bin/claude'],
            extra_args=['--effort', 'low'],
        )
        argv = claude.launch(run).argv
        self.assertEqual(argv[0], '/opt/claude/bin/claude')
        self.assertEqual(argv[-4:], ['--model', 'claude-sonnet-5-5', '--effort', 'low'])


class Usage(unittest.TestCase):
    def test_from_the_result(self) -> None:
        usage = claude.usage(TRANSCRIPT, RUN)
        self.assertEqual(usage['agent_version'], '2.1.353')
        self.assertEqual(usage['cost_usd'], 0.42)
        self.assertEqual(usage['turns'], 7)
        self.assertEqual(
            usage['tokens'], {'input': 10, 'output': 20, 'cache_read': 30, 'cache_write': 40}
        )
        self.assertEqual(usage['models'], ['claude-opus-5-5'])
        self.assertFalse(usage['error'])

    def test_last_result_wins_and_errors_count(self) -> None:
        lines = [json.dumps({'type': 'result'}), json.dumps({'type': 'result', 'is_error': True})]
        self.assertTrue(claude.usage(lines, RUN)['error'])

    def test_no_result(self) -> None:
        usage = claude.usage(['[1, 2]', '"text"', '{'], RUN)
        self.assertIsNone(usage['cost_usd'])
        self.assertEqual(usage['models'], [])
        self.assertFalse(usage['error'])


class Trace(unittest.TestCase):
    def setUp(self) -> None:
        self.trace = claude.trace(TRANSCRIPT, RUN)

    def test_environment(self) -> None:
        env = self.trace['environment']
        self.assertEqual(env['agent'], 'claude')
        self.assertEqual(env['version'], '2.1.353')
        self.assertEqual(env['permissions'], 'dontAsk')
        self.assertEqual(env['mcp_servers'], ['github'])
        self.assertEqual(env['plugins'], ['extra'])
        self.assertEqual(env['tools'], ['Bash', 'Write'])

    def test_calls(self) -> None:
        calls = self.trace['calls']
        self.assertEqual(
            [(c['tool'], c['kind'], c['refused'], c['error']) for c in calls],
            [
                ('Bash', 'shell', False, False),
                ('Bash', 'shell', False, False),
                ('Bash', 'shell', True, True),
                ('Write', 'write', False, False),
                ('Write', 'write', False, False),
                ('WebFetch', 'web', False, True),
                ('Edit', 'write', True, True),
            ],
        )
        self.assertEqual(calls[5]['target'], 'https://example.com/notes')
        self.assertEqual(self.trace['ended'], 'completed')

    def test_empty(self) -> None:
        trace = claude.trace([], RUN)
        self.assertEqual(trace['calls'], [])
        self.assertIsNone(trace['ended'])
        self.assertIsNone(trace['environment']['version'])


class Rules(unittest.TestCase):
    rules = [
        'WebFetch',
        'Bash(gh pr *)',
        'Bash(git status)',
        f'Write(/{DATA}/**)',
        'Edit(tasks/**)',
    ]

    def matches(self, tool: str, value: str) -> list[str]:
        return [r for r in self.rules if claude.rule_matches(r, tool, value, coral_env.ROOT)]

    def test_bash(self) -> None:
        self.assertEqual(self.matches('Bash', 'gh pr list'), ['Bash(gh pr *)'])
        self.assertEqual(self.matches('Bash', 'gh pr'), ['Bash(gh pr *)'])
        self.assertEqual(self.matches('Bash', 'gh prs'), [])
        self.assertEqual(self.matches('Bash', 'git status'), ['Bash(git status)'])
        self.assertEqual(self.matches('Bash', 'git status -s'), [])

    def test_paths_and_names(self) -> None:
        self.assertEqual(self.matches('Write', f'{DATA}/runs/x.md'), [f'Write(/{DATA}/**)'])
        self.assertEqual(self.matches('Write', '/etc/passwd'), [])
        self.assertEqual(
            self.matches('Edit', str(coral_env.ROOT / 'tasks' / 'x.md')), ['Edit(tasks/**)']
        )
        self.assertEqual(self.matches('WebFetch', ''), ['WebFetch'])

    def test_rules_used_skips_refused_and_splits_commands(self) -> None:
        used = claude.rules_used(claude.trace(TRANSCRIPT, RUN)['calls'], RUN)
        self.assertEqual(used.get('Bash(cat *)'), 1)
        self.assertEqual(used.get('Bash(jq *)'), 1)
        self.assertEqual(used.get('Bash(git *)'), 1)
        self.assertEqual(used.get(f'Write(/{DATA}/**)'), 1)
        self.assertNotIn('Bash(gh api *)', used)  # refused

    def test_allow_rules_include_the_data_directory(self) -> None:
        rules = claude.allow_rules(RUN)
        self.assertIn('Bash(gh pr *)', rules)
        self.assertEqual(rules[-2:], [f'Edit(/{DATA}/**)', f'Write(/{DATA}/**)'])


class Preview(unittest.TestCase):
    def test_github_writes_are_denied(self) -> None:
        run = coral_env.AgentRun(
            prompt='Do it.', root=coral_env.ROOT, data=DATA, projects=PROJECTS, preview=True
        )
        argv = claude.launch(run).argv
        for rule in ('Bash(git push)', 'Bash(git push *)', 'Bash(gh pr create *)'):
            self.assertIn(rule, argv)
        denied = argv.index('Bash(git push)')
        self.assertEqual(argv[denied - 1], '--disallowedTools')

    def test_only_in_a_preview(self) -> None:
        self.assertNotIn('Bash(git push *)', claude.launch(RUN).argv)


if __name__ == '__main__':
    unittest.main()
