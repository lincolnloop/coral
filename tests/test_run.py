import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import load

run = load('run')


class ReadSummary(unittest.TestCase):
    def test_header(self) -> None:
        header = run.read_summary(
            'status: done\nlinks: https://a/1 https://a/2\n\nDid it: see links.\nnote: not read\n'
        )
        self.assertEqual(header['status'], 'done')
        self.assertEqual(header['links'], ['https://a/1', 'https://a/2'])
        self.assertNotIn('note', header)

    def test_links_with_commas_or_none(self) -> None:
        self.assertEqual(
            run.read_summary('links: https://a/1, https://a/2')['links'],
            ['https://a/1', 'https://a/2'],
        )
        self.assertEqual(run.read_summary('status: nothing-to-do\nlinks:\n')['links'], [])

    def test_no_header(self) -> None:
        header = run.read_summary('# Summary\n\nstatus: done\n')
        self.assertNotIn('status', header)
        self.assertEqual(header['links'], [])

    def test_empty(self) -> None:
        self.assertEqual(run.read_summary(''), {'links': []})

    def test_url_is_not_a_key(self) -> None:
        self.assertEqual(run.read_summary('https://example.com\nstatus: done')['links'], [])


class Outcome(unittest.TestCase):
    def test_agent_status_is_kept(self) -> None:
        for status in run.STATUSES:
            self.assertEqual(run.outcome({'status': status}, 0), (status, None))

    def test_timeout(self) -> None:
        self.assertEqual(run.outcome({'status': 'done'}, None), ('failed', 'timed out'))

    def test_no_summary(self) -> None:
        status, reason = run.outcome(None, 0)
        self.assertEqual(status, 'failed')
        self.assertIn('no summary.md', reason)

    def test_unknown_status(self) -> None:
        status, reason = run.outcome({'status': 'finished'}, 0)
        self.assertEqual(status, 'failed')
        self.assertIn("'finished'", reason)

    def test_agent_error_wins_over_summary(self) -> None:
        self.assertEqual(run.outcome({'status': 'done'}, 1)[0], 'failed')
        self.assertEqual(run.outcome({'status': 'done'}, 0, agent_error=True)[0], 'failed')


@mock.patch('sys.stderr', new_callable=io.StringIO)
class PostRun(unittest.TestCase):
    entry = {'id': 'r1', 'task': 'sentry-triage', 'status': 'done'}

    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.tmp = Path(directory.name)
        self.hook = self.tmp / 'hook.py'

    def run_hook(self, script: str) -> None:
        self.hook.write_text(script)
        command = f'{sys.executable} -I {self.hook}'
        with mock.patch.dict('os.environ', {'CORAL_POST_RUN': command}):
            run.post_run(self.entry, self.tmp / 'run')

    def test_gets_the_ledger_line_and_run_dir(self, err: io.StringIO) -> None:
        out = self.tmp / 'out.json'
        self.run_hook(
            'import json, os, sys\n'
            f'json.dump([sys.stdin.read(), os.environ["CORAL_RUN_DIR"]], open({str(out)!r}, "w"))\n'
        )
        line, run_dir = json.loads(out.read_text())
        self.assertEqual(json.loads(line), self.entry)
        self.assertEqual(run_dir, str(self.tmp / 'run'))
        self.assertEqual(err.getvalue(), '')

    def test_failure_is_reported_not_raised(self, err: io.StringIO) -> None:
        self.run_hook('import sys\nsys.exit(3)\n')
        self.assertIn('exited 3', err.getvalue())

    def test_missing_command_is_reported(self, err: io.StringIO) -> None:
        with mock.patch.dict('os.environ', {'CORAL_POST_RUN': str(self.tmp / 'missing')}):
            run.post_run(self.entry, self.tmp)
        self.assertIn('CORAL_POST_RUN failed', err.getvalue())

    def test_timeout_is_reported(self, err: io.StringIO) -> None:
        with mock.patch.object(run, 'POST_RUN_TIMEOUT', 0.1):
            self.run_hook('import time\ntime.sleep(5)\n')
        self.assertIn('timed out', err.getvalue())

    def test_unset_does_nothing(self, err: io.StringIO) -> None:
        with (
            mock.patch.dict('os.environ', {}, clear=True),
            mock.patch.object(run.subprocess, 'run') as called,
        ):
            run.post_run(self.entry, self.tmp)
        called.assert_not_called()


FAKE_CLAUDE = """\
import json, os, pathlib
run_dir = pathlib.Path(os.environ['CORAL_RUN_DIR'])
(run_dir / 'summary.md').write_text('status: done\\nlinks: https://example.com/pr/1\\n\\nDone.\\n')
call = {'type': 'tool_use', 'id': 't1', 'name': 'Bash', 'input': {'command': 'gh pr create -t x'}}
for message in (
    {'type': 'system', 'subtype': 'init', 'claude_code_version': '9.9.9'},
    {'type': 'assistant', 'message': {'content': [call]}},
    {'type': 'result', 'total_cost_usd': 0.5, 'num_turns': 2, 'usage': {}, 'modelUsage': {}},
):
    print(json.dumps(message))
"""


@mock.patch('sys.stdout', new_callable=io.StringIO)
@mock.patch('sys.stderr', new_callable=io.StringIO)
class FullRun(unittest.TestCase):
    """bin/run with a stand-in for claude: the ledger line, then audit.json, then the hook."""

    def test_records_audits_and_hands_on(self, err: io.StringIO, out: io.StringIO) -> None:
        data, tmp = self.full_run([])
        [line] = (data / 'ledger.jsonl').read_text().splitlines()
        entry = json.loads(line)
        self.assertEqual(entry['kind'], 'task')
        self.assertEqual(entry['status'], 'done')
        self.assertEqual(entry['cost_usd'], 0.5)
        self.assertEqual(entry['agent'], 'claude')
        self.assertEqual(entry['agent_version'], '9.9.9')
        [run_dir] = (data / 'runs').glob('*/*')
        written = json.loads((run_dir / 'audit.json').read_text())
        self.assertEqual(written['environment']['version'], '9.9.9')
        self.assertEqual(written['github_writes'], ['gh pr create -t x'])
        self.assertEqual((tmp / 'hook-saw-audit').read_text(), 'True')
        self.assertNotIn('changed GitHub', err.getvalue())

    def test_a_preview_that_changed_github_says_so(
        self, err: io.StringIO, out: io.StringIO
    ) -> None:
        data, _ = self.full_run(['--preview'])
        entry = json.loads((data / 'ledger.jsonl').read_text())
        self.assertEqual(entry['kind'], 'preview')
        self.assertTrue(entry['id'].endswith('-preview'))
        self.assertIn('the preview changed GitHub', err.getvalue())

    def full_run(self, extra: list[str]) -> tuple[Path, Path]:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        tmp = Path(directory.name)
        data = tmp / 'data'
        fake = tmp / 'claude'
        fake.write_text(f'#!{sys.executable}\n' + FAKE_CLAUDE)
        fake.chmod(0o755)
        hook = tmp / 'hook.py'
        hook.write_text(
            'import os, pathlib\n'
            'run_dir = pathlib.Path(os.environ["CORAL_RUN_DIR"])\n'
            f'pathlib.Path({str(tmp / "hook-saw-audit")!r}).write_text('
            'str((run_dir / "audit.json").exists()))\n'
        )
        env = {
            'CORAL_AGENT': 'claude',
            'CORAL_AGENT_COMMAND': str(fake),
            'CORAL_POST_RUN': f'{sys.executable} -I {hook}',
        }
        with mock.patch.object(run, 'DATA', data), mock.patch.dict('os.environ', env):
            code = run.main(['sentry-triage', 'example-app', *extra])
        self.assertEqual(code, run.OK)
        return data, tmp


@mock.patch('sys.stdout', new_callable=io.StringIO)
@mock.patch('sys.stderr', new_callable=io.StringIO)
class Main(unittest.TestCase):
    def test_unknown_task_or_project(self, err: io.StringIO, out: io.StringIO) -> None:
        self.assertEqual(run.main(['no-such-task', 'example-app', '--dry-run']), run.USAGE)
        self.assertEqual(run.main(['sentry-triage', 'no-such-project', '--dry-run']), run.USAGE)

    def test_dry_run(self, err: io.StringIO, out: io.StringIO) -> None:
        self.assertEqual(run.main(['sentry-triage', 'example-app', '--dry-run']), run.OK)
        self.assertIn('agent: claude', out.getvalue())
        self.assertIn(f'Task: {run.ROOT}/tasks/sentry-triage.md', out.getvalue())

    def test_dry_run_preview(self, err: io.StringIO, out: io.StringIO) -> None:
        self.assertEqual(run.main(['sentry-triage', 'example-app', '--dry-run', '--preview']), 0)
        printed = out.getvalue()
        self.assertIn('-sentry-triage-example-app-preview\n', printed)
        self.assertIn('This is a preview run', printed)
        self.assertIn("'Bash(gh pr create *)'", printed)

    def test_unknown_agent(self, err: io.StringIO, out: io.StringIO) -> None:
        args = ['sentry-triage', 'example-app', '--dry-run', '--agent', 'nope']
        self.assertEqual(run.main(args), run.USAGE)
        self.assertIn("no agent 'nope'", err.getvalue())

    def test_dry_run_gives_the_agent_the_data_directory(
        self, err: io.StringIO, out: io.StringIO
    ) -> None:
        with mock.patch.object(run, 'DATA', Path('/srv/coral-data')):
            self.assertEqual(run.main(['sentry-triage', 'example-app', '--dry-run']), run.OK)
        printed = out.getvalue()
        self.assertIn('run directory: /srv/coral-data/runs/', printed)
        self.assertIn('Data directory: /srv/coral-data', printed)
        self.assertIn('--add-dir /srv/coral-data', printed)
        self.assertIn("'Edit(//srv/coral-data/**)' 'Write(//srv/coral-data/**)'", printed)

    def test_project_files_elsewhere_are_read_only(
        self, err: io.StringIO, out: io.StringIO
    ) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        projects = Path(directory.name)
        (projects / 'client-app.md').write_text('# client-app\n')
        with mock.patch.object(run, 'PROJECTS', projects):
            self.assertEqual(run.main(['sentry-triage', 'example-app', '--dry-run']), run.USAGE)
            self.assertIn(f'no {projects}/example-app.md', err.getvalue())
            self.assertEqual(run.main(['sentry-triage', 'client-app', '--dry-run']), run.OK)
        printed = out.getvalue()
        self.assertIn(f'Project: {projects}/client-app.md', printed)
        self.assertIn(f'--add-dir {projects} --disallowedTools', printed)
        self.assertIn(f"'Edit(/{projects}/**)' 'Write(/{projects}/**)'", printed)


if __name__ == '__main__':
    unittest.main()
