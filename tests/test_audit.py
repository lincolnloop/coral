import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import coral_env, load
from tests.test_agent_claude import DATA, PROJECTS, RUN, TRANSCRIPT

audit = load('audit')
claude = coral_env.load_agent('claude')


class ChangesGitHub(unittest.TestCase):
    def test_writes(self) -> None:
        for command in (
            'gh pr create --title T',
            'gh issue edit 12 --body-file b.md',
            'gh issue comment 12 --body x',
            'gh label create coral',
            'gh api repos/o/r/issues -f title=x',
            'gh api -X PATCH repos/o/r/issues/1',
            'gh api --method=DELETE repos/o/r/labels/x',
            "gh api graphql -f query='mutation { x }'",
            'git push origin coral/x',
        ):
            self.assertTrue(audit.changes_github(command), command)

    def test_reads(self) -> None:
        for command in (
            'gh pr list --label coral',
            'gh issue view 12',
            'gh repo clone o/r',
            'gh api repos/o/r/dependabot/alerts',
            'gh api -X GET repos/o/r -f per_page=1',
            "gh api graphql -f query='{ repository { id } }'",
            'gh search prs --label coral',
            'git status',
            'gh',
            'echo "unclosed',
        ):
            self.assertFalse(audit.changes_github(command), command)


class ShellWrites(unittest.TestCase):
    def test_redirects_and_tee(self) -> None:
        for command, paths in (
            ('echo x > /p/a.md', ['/p/a.md']),
            ('echo x >>/p/b.md', ['/p/b.md']),
            ('cmd 1>/p/d.md', ['/p/d.md']),
            ('tee -a /p/c.md', ['/p/c.md']),
            ('cmd 2>&1', []),
            ('cmd >/dev/null 2>&1', []),
            ('echo "a > b"', []),
            ('cat a.md', []),
            ("echo 'unclosed", []),
        ):
            with self.subTest(command=command):
                self.assertEqual(audit.shell_writes(command), paths)

    def test_shell_writes_are_placed(self) -> None:
        def shell(command: str) -> dict:
            return {
                'tool': 'shell',
                'kind': 'shell',
                'target': command,
                'refused': False,
                'error': False,
            }

        trace = {
            'calls': [
                shell(f'echo changed > {PROJECTS}/client-app.md'),
                shell(f'echo ok > {DATA}/runs/r1/summary.md'),
                shell('echo x > /tmp/x && jq . a.json | tee relative.json'),
            ]
        }
        result = audit.extract(trace, RUN, object())
        self.assertEqual(result['writes_to_projects'], [f'{PROJECTS}/client-app.md'])
        self.assertEqual(result['writes_outside_data'], ['/tmp/x'])


class Extract(unittest.TestCase):
    def setUp(self) -> None:
        self.audit = audit.extract(claude.trace(TRANSCRIPT, RUN), RUN, claude)

    def test_counts(self) -> None:
        self.assertEqual(self.audit['version'], audit.VERSION)
        self.assertEqual(self.audit['tools'], {'Bash': 3, 'Edit': 1, 'WebFetch': 1, 'Write': 2})
        self.assertEqual(self.audit['errors'], 3)
        self.assertEqual(self.audit['environment']['agent'], 'claude')

    def test_refused(self) -> None:
        self.assertEqual(
            self.audit['refused'],
            [
                {'tool': 'Bash', 'kind': 'shell', 'target': 'gh api graphql -f query=x'},
                {'tool': 'Edit', 'kind': 'write', 'target': f'{PROJECTS}/client-app.md'},
            ],
        )

    def test_commands_keep_the_first_line(self) -> None:
        commands = self.audit['commands']
        self.assertEqual(commands[1]['command'], 'gh pr create --title T --body-file body.md …')
        self.assertEqual([c['refused'] for c in commands], [False, False, True])

    def test_writes_github_and_web(self) -> None:
        self.assertEqual(
            self.audit['github_writes'], ['gh pr create --title T --body-file body.md …']
        )
        self.assertEqual(self.audit['writes_outside_data'], ['/home/someone/.bashrc'])
        self.assertEqual(self.audit['writes_to_projects'], [])  # the one tried was refused
        self.assertEqual(
            self.audit['web'], [{'tool': 'WebFetch', 'target': 'https://example.com/notes'}]
        )

    def test_rules_used_comes_from_the_adapter(self) -> None:
        self.assertEqual(self.audit['rules_used'].get('Bash(gh pr *)'), 1)

    def test_an_agent_without_an_allowlist(self) -> None:
        trace = {
            'environment': {'agent': 'other'},
            'calls': [
                {
                    'tool': 'apply_patch',
                    'kind': 'write',
                    'target': f'{PROJECTS}/client-app.md',
                    'refused': False,
                    'error': False,
                }
            ],
        }
        result = audit.extract(trace, RUN, object())
        self.assertIsNone(result['rules_used'])
        self.assertEqual(result['writes_to_projects'], [f'{PROJECTS}/client-app.md'])
        self.assertEqual(result['writes_outside_data'], [])

    def test_long_command_is_cut(self) -> None:
        self.assertEqual(len(audit.short('x' * 1000)), audit.COMMAND_LENGTH + 2)


@mock.patch('sys.stdout', new_callable=io.StringIO)
@mock.patch('sys.stderr', new_callable=io.StringIO)
class Main(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.data = Path(directory.name)
        patcher = mock.patch.object(audit, 'DATA', self.data)
        patcher.start()
        self.addCleanup(patcher.stop)

    def make_run(self, run_id: str, task: str, transcript: list[str] | None = None) -> Path:
        run_dir = self.data / 'runs' / '2026-12' / run_id
        run_dir.mkdir(parents=True)
        if transcript is not None:
            (run_dir / 'transcript.jsonl').write_text('\n'.join(transcript))
        entry = {'id': run_id, 'kind': 'task', 'task': task, 'project': 'example-app'}
        entry |= {'agent': 'claude', 'models': ['claude-opus-5-5']}
        entry['started'] = f'{run_id[:4]}-{run_id[4:6]}-{run_id[6:8]}T06:00:00+00:00'
        with (self.data / 'ledger.jsonl').open('a') as ledger:
            ledger.write(json.dumps(entry) + '\n')
        return run_dir

    def test_extract_writes_audit_json(self, err: io.StringIO, out: io.StringIO) -> None:
        run_dir = self.make_run('20261201-060000-sentry-triage-example-app', 'sentry-triage', [])
        self.assertEqual(audit.main(['extract', str(run_dir)]), 0)
        written = json.loads((run_dir / 'audit.json').read_text())
        self.assertEqual(written['id'], run_dir.name)
        self.assertEqual(written['version'], audit.VERSION)

    def test_extract_problems(self, err: io.StringIO, out: io.StringIO) -> None:
        run_dir = self.make_run('20261201-060000-sentry-triage-example-app', 'sentry-triage')
        self.assertEqual(audit.main(['extract', str(run_dir)]), 1)
        self.assertIn('no ', err.getvalue())
        (run_dir / 'transcript.jsonl').write_text('')
        self.assertEqual(audit.main(['extract', '--agent', 'nope', str(run_dir)]), 1)
        self.assertIn("no agent 'nope'", err.getvalue())

    def test_report(self, err: io.StringIO, out: io.StringIO) -> None:
        run_dir = self.make_run(
            '20261210-060000-sentry-fixes-example-app', 'sentry-fixes', TRANSCRIPT
        )
        self.make_run('20261211-060000-sentry-fixes-example-app', 'sentry-fixes')
        self.make_run('20261101-060000-sentry-fixes-example-app', 'sentry-fixes')
        audit.main(['extract', str(run_dir)])
        out.truncate(0)
        out.seek(0)

        self.assertEqual(audit.main(['report', '--since', '2026-12-01']), 0)
        printed = out.getvalue()
        self.assertIn('1 run audited.', printed)
        self.assertIn('without audit.json: 20261211-060000-sentry-fixes-example-app', printed)
        self.assertNotIn('20261101', printed)
        self.assertIn('1x  claude Bash: gh api graphql -f query=x', printed)
        self.assertIn('Allow rules no claude run used', printed)
        self.assertIn('Changes on GitHub (1):', printed)
        self.assertIn('gh pr create', printed)
        self.assertIn('Files written in the project files (0):', printed)
        # The fixture's paths aren't in this test's data directory, so both writes are outside.
        self.assertIn('Files written outside the data directory (2):', printed)
        self.assertIn('    agent: claude', printed)
        self.assertIn('    plugins: extra', printed)

        out.truncate(0)
        out.seek(0)
        audit.main(['report', '--task', 'dependency-upgrades'])
        self.assertIn('0 runs audited.', out.getvalue())


if __name__ == '__main__':
    unittest.main()
