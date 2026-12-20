import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tests.helpers import coral_env

codex = coral_env.load_agent('codex')

DATA = Path('/srv/coral-data')
PROJECTS = Path('/srv/coral-projects')
RUN = coral_env.AgentRun(
    prompt='Do it.', root=coral_env.ROOT, data=DATA, projects=PROJECTS, model='gpt-5.5-codex'
)


def item(kind: str, **fields: Any) -> str:
    return json.dumps({'type': 'item.completed', 'item': {'id': 'i', 'type': kind, **fields}})


def command(script: str, exit_code: int = 0, status: str = 'completed') -> str:
    wrapped = f"/bin/bash -lc '{script}'"
    return item('command_execution', command=wrapped, exit_code=exit_code, status=status)


# The shape of `codex exec --json` output, as Codex CLI 0.179 prints it.
TRANSCRIPT = [
    json.dumps({'type': 'thread.started', 'thread_id': 't-1'}),
    item('error', message='Model metadata not found.', severity='warning'),
    json.dumps({'type': 'turn.started'}),
    item('reasoning', text='Thinking.'),
    json.dumps({'type': 'item.started', 'item': {'id': 'x', 'type': 'command_execution'}}),
    command('gh pr create --title T --body-file body.md'),
    command('cat missing.txt', exit_code=1, status='failed'),
    item(
        'file_change',
        status='completed',
        changes=[
            {'path': f'{DATA}/runs/r1/summary.md', 'kind': 'add'},
            {'path': '/home/someone/.bashrc', 'kind': 'update'},
        ],
    ),
    item('web_search', query='vite 6 migration guide'),
    item('agent_message', text='Done.'),
    json.dumps(
        {
            'type': 'turn.completed',
            'usage': {
                'input_tokens': 100,
                'cached_input_tokens': 60,
                'cache_write_input_tokens': 5,
                'output_tokens': 20,
            },
        }
    ),
    'not json',
]


class Launch(unittest.TestCase):
    def test_sandboxed_in_the_data_directory(self) -> None:
        launch = codex.launch(RUN)
        argv = launch.argv
        self.assertEqual(argv[:3], ['codex', 'exec', '--json'])
        self.assertEqual(argv[argv.index('--sandbox') + 1], 'workspace-write')
        self.assertEqual(argv[argv.index('--cd') + 1], str(DATA))
        self.assertEqual(argv[argv.index('--model') + 1], 'gpt-5.5-codex')
        self.assertEqual(argv[-1], 'Do it.')
        self.assertEqual(launch.cwd, DATA)
        self.assertEqual(launch.env, {'CODEX_HOME': str(codex.home()), 'TMPDIR': f'{DATA}/tmp'})
        self.assertNotIn(str(PROJECTS), argv)  # readable through the sandbox, never writable

    def test_program_and_extra_args_before_the_prompt(self) -> None:
        run = coral_env.AgentRun(
            prompt='p',
            root=coral_env.ROOT,
            data=DATA,
            projects=PROJECTS,
            program=['/opt/codex'],
            extra_args=['--oss', '--local-provider', 'ollama'],
        )
        argv = codex.launch(run).argv
        self.assertEqual(argv[0], '/opt/codex')
        self.assertEqual(argv[-4:], ['--oss', '--local-provider', 'ollama', 'p'])
        self.assertNotIn('--model', argv)

    def test_prepare_copies_the_policy(self) -> None:
        with (
            tempfile.TemporaryDirectory() as directory,
            mock.patch.object(codex, 'home', return_value=Path(directory) / 'home'),
        ):
            data = Path(directory) / 'data'
            codex.prepare(
                coral_env.AgentRun(prompt='', root=RUN.root, data=data, projects=PROJECTS)
            )
            self.assertTrue((data / 'tmp').is_dir())
            home = Path(directory) / 'home'
            self.assertEqual(
                (home / 'config.toml').read_text(), (codex.HERE / 'config.toml').read_text()
            )
            self.assertIn('forbidden', (home / 'rules' / 'coral.rules').read_text())
        self.assertIn('exclude_slash_tmp = true', (codex.HERE / 'config.toml').read_text())


@mock.patch.object(codex, 'version', return_value='0.179.0')
class Usage(unittest.TestCase):
    def test_tokens_and_no_cost(self, version: mock.Mock) -> None:
        usage = codex.usage(TRANSCRIPT, RUN)
        self.assertIsNone(usage['cost_usd'])
        self.assertEqual(usage['turns'], 1)
        self.assertEqual(
            usage['tokens'], {'input': 100, 'output': 20, 'cache_read': 60, 'cache_write': 5}
        )
        self.assertEqual(usage['models'], ['gpt-5.5-codex'])
        self.assertEqual(usage['session'], 't-1')
        self.assertEqual(usage['agent_version'], '0.179.0')
        self.assertFalse(usage['error'])

    def test_failed_turn(self, version: mock.Mock) -> None:
        lines = [json.dumps({'type': 'turn.failed', 'error': {'message': 'context too small'}})]
        usage = codex.usage(lines, RUN)
        self.assertTrue(usage['error'])
        self.assertIsNone(usage['tokens'])


@mock.patch.object(codex, 'version', return_value='0.179.0')
class Trace(unittest.TestCase):
    def test_calls(self, version: mock.Mock) -> None:
        trace = codex.trace(TRANSCRIPT, RUN)
        self.assertEqual(
            [(c['tool'], c['kind'], c['target'], c['error']) for c in trace['calls']],
            [
                ('shell', 'shell', 'gh pr create --title T --body-file body.md', False),
                ('shell', 'shell', 'cat missing.txt', True),
                ('apply_patch', 'write', f'{DATA}/runs/r1/summary.md', False),
                ('apply_patch', 'write', '/home/someone/.bashrc', False),
                ('web_search', 'web', 'vite 6 migration guide', False),
            ],
        )
        self.assertEqual(trace['ended'], 'completed')
        env = trace['environment']
        self.assertEqual((env['agent'], env['version']), ('codex', '0.179.0'))
        self.assertEqual(env['sandbox'], 'workspace-write')

    def test_refusals_come_from_the_log(self, version: mock.Mock) -> None:
        lines = [*TRANSCRIPT, item('tool_call', tool='exec_command')]
        log = [
            'Reading additional input from stdin.',
            '2026-12-20T11:29:37Z ERROR codex_core::tools::router: error=exec_command failed: '
            'CreateProcess { message: "Rejected(\\"`/bin/bash -lc \'gh pr merge 1\'` rejected: '
            'a person merges and reviews\\")" }',
        ]
        refused = [c for c in codex.trace(lines, RUN, log)['calls'] if c['refused']]
        self.assertEqual(
            refused,
            [
                {
                    'tool': 'shell',
                    'kind': 'shell',
                    'target': 'gh pr merge 1',
                    'refused': True,
                    'error': True,
                    'why': 'a person merges and reviews',
                }
            ],
        )

    def test_the_sandbox_refusing_is_a_refusal(self, version: mock.Mock) -> None:
        denied = item(
            'command_execution',
            command=f"/bin/bash -c 'echo changed > {PROJECTS}/client-app.md'",
            aggregated_output='Command denied by sandbox',
            exit_code=1,
            status='failed',
        )
        [call] = codex.trace([denied], RUN)['calls']
        self.assertEqual(call['target'], f'echo changed > {PROJECTS}/client-app.md')
        self.assertEqual((call['refused'], call['error'], call['why']), (True, True, 'sandbox'))

    def test_asking_to_leave_the_sandbox(self, version: mock.Mock) -> None:
        log = [
            '2026-12-20T12:03:15Z ERROR codex_core::tools::router: error=approval policy is '
            'Never; reject command — you cannot ask for escalated permissions if the approval '
            'policy is Never'
        ]
        [call] = codex.trace([item('tool_call', tool='exec_command')], RUN, log)['calls']
        self.assertEqual(
            (call['target'], call['refused'], call['why']),
            ('', True, 'asked to run outside the sandbox'),
        )

    def test_a_refusal_the_log_doesnt_explain(self, version: mock.Mock) -> None:
        lines = [item('tool_call', tool='exec_command')]
        [call] = codex.trace(lines, RUN)['calls']
        self.assertEqual((call['target'], call['refused']), ('', True))

    def test_unwrap(self, version: mock.Mock) -> None:
        self.assertEqual(codex.unwrap("/bin/bash -lc 'git status'"), 'git status')
        self.assertEqual(codex.unwrap('/usr/bin/zsh -c "ls -la"'), 'ls -la')
        self.assertEqual(codex.unwrap('git status'), 'git status')
        self.assertEqual(codex.unwrap("bash -lc 'unclosed"), "bash -lc 'unclosed")

    def test_empty(self, version: mock.Mock) -> None:
        trace = codex.trace([], RUN)
        self.assertEqual(trace['calls'], [])
        self.assertIsNone(trace['ended'])


class Rules(unittest.TestCase):
    """coral.rules covers the policy's "never" list: checked with Codex itself, when installed."""

    def test_rules_file_names_the_never_list(self) -> None:
        rules = (codex.HERE / 'coral.rules').read_text()
        for words in ('"merge"', '"review"', '"--force"', '"token"', '"secret"', '"DELETE"'):
            self.assertIn(words, rules)


@unittest.skipUnless(shutil.which('codex'), 'Codex CLI is not installed')
class RulesWithCodex(unittest.TestCase):
    """What Codex itself decides for each command, from coral.rules."""

    def decision(self, command: str) -> str:
        out = subprocess.run(
            [
                'codex',
                'execpolicy',
                'check',
                '-r',
                str(codex.HERE / 'coral.rules'),
                *command.split(),
            ],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
        return json.loads(out).get('decision', 'sandbox')

    def test_never(self) -> None:
        for command in (
            'gh pr merge 12',
            'gh pr review 12 --approve',
            'gh issue delete 3',
            'gh repo edit o/r --visibility public',
            'gh label create coral',
            'gh secret set X',
            'gh api -X DELETE repos/o/r/labels/x',
            'gh api --method=DELETE repos/o/r',
            'git push --force origin coral/x',
            'git push -f origin main',
            'gh auth token',
            'secret-tool lookup service x',
        ):
            with self.subTest(command=command):
                self.assertEqual(self.decision(command), 'forbidden')

    def test_ordinary_work_is_left_to_the_sandbox(self) -> None:
        for command in (
            'gh pr create --title T',
            'gh issue edit 3 --body-file b.md',
            'gh api repos/o/r/dependabot/alerts',
            'git push origin coral/dependency-upgrades-2026-12-20',
            'gh auth status',
            'gh label list',
        ):
            with self.subTest(command=command):
                self.assertEqual(self.decision(command), 'sandbox')


class Preview(unittest.TestCase):
    def run_in(self, directory: Path, preview: bool) -> coral_env.AgentRun:
        return coral_env.AgentRun(
            prompt='Do it.',
            root=RUN.root,
            data=directory / 'data',
            projects=PROJECTS,
            preview=preview,
        )

    def test_a_home_of_its_own(self) -> None:
        run = self.run_in(Path('/srv'), preview=True)
        self.assertEqual(codex.home(run).name, 'codex-preview')
        self.assertEqual(codex.launch(run).env['CODEX_HOME'], str(codex.home(run)))
        self.assertEqual(codex.home(self.run_in(Path('/srv'), preview=False)), codex.home())

    def test_prepare_adds_the_rules_and_shares_the_login(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            with mock.patch.object(codex.Path, 'home', return_value=tmp):
                codex.home().mkdir(parents=True)
                (codex.home() / 'auth.json').write_text('{}')
                run = self.run_in(tmp, preview=True)
                codex.prepare(run)
                rules = (codex.home(run) / 'rules' / 'preview.rules').read_text()
                self.assertTrue((codex.home(run) / 'auth.json').is_symlink())
                self.assertTrue((codex.home(run) / 'rules' / 'coral.rules').exists())
                codex.prepare(self.run_in(tmp, preview=False))
                self.assertFalse((codex.home() / 'rules' / 'preview.rules').exists())
        self.assertIn('pattern=["gh", "pr", "create"], decision="forbidden"', rules)
        self.assertEqual(len(rules.splitlines()), len(coral_env.GITHUB_WRITES) + 1)


if __name__ == '__main__':
    unittest.main()
