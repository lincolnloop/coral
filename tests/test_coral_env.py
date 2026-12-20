import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import coral_env


class ParseEnv(unittest.TestCase):
    def test_settings(self) -> None:
        text = (
            '# coral\n'
            '\n'
            'CORAL_PROJECTS=~/coral-projects\n'
            'export CORAL_DATA = /srv/coral data   # a comment\n'
            "CORAL_NOTIFY='notify-send coral # not a comment'\n"
            'CORAL_POST_RUN="bin/hook"\n'
            'CORAL_MODEL=\n'
        )
        self.assertEqual(
            coral_env.parse_env(text),
            {
                'CORAL_PROJECTS': '~/coral-projects',
                'CORAL_DATA': '/srv/coral data',
                'CORAL_NOTIFY': 'notify-send coral # not a comment',
                'CORAL_POST_RUN': 'bin/hook',
                'CORAL_MODEL': '',
            },
        )

    def test_nothing_is_expanded(self) -> None:
        self.assertEqual(coral_env.parse_env('CORAL_DATA=$HOME/x')['CORAL_DATA'], '$HOME/x')

    def test_errors_name_the_line(self) -> None:
        for text, message in (
            ('# ok\nCORAL_DATA', 'line 2: not KEY=value'),
            ('=x', 'line 1: not KEY=value'),
            ('GH_TOKEN=abc', "line 1: GH_TOKEN is not one of coral's settings"),
            ('CORAL_PROJECT=~/p', 'CORAL_PROJECT is not one of'),
            ("CORAL_NOTIFY='notify-send", 'line 1: CORAL_NOTIFY: the quote is not closed'),
            ('CORAL_NOTIFY="', 'the quote is not closed'),
        ):
            with self.subTest(text=text), self.assertRaises(ValueError) as raised:
                coral_env.parse_env(text)
            self.assertIn(message, str(raised.exception))


class LoadEnv(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / '.env'

    def test_environment_wins(self) -> None:
        self.path.write_text('CORAL_DATA=/from/file\nCORAL_PROJECTS=/from/file\n')
        with mock.patch.dict('os.environ', {'CORAL_DATA': '/from/env'}, clear=True):
            coral_env.load_env(self.path)
            self.assertEqual(os.environ['CORAL_DATA'], '/from/env')
            self.assertEqual(os.environ['CORAL_PROJECTS'], '/from/file')

    def test_no_file_is_nothing_to_do(self) -> None:
        with mock.patch.dict('os.environ', {}, clear=True):
            coral_env.load_env(self.path)
            self.assertEqual(dict(os.environ), {})

    @mock.patch('sys.stderr', new_callable=io.StringIO)
    def test_bad_file_stops(self, err: io.StringIO) -> None:
        self.path.write_text('ANTHROPIC_API_KEY=sk-x\n')
        with mock.patch.dict('os.environ', {}, clear=True), self.assertRaises(SystemExit) as stop:
            coral_env.load_env(self.path)
        self.assertEqual(stop.exception.code, 2)
        self.assertIn('ANTHROPIC_API_KEY is not one of', err.getvalue())

    def test_default_file(self) -> None:
        self.assertFalse(coral_env.ENV_FILE.exists())  # tests/helpers.py keeps a real one out


class SplitShell(unittest.TestCase):
    def test_operators_outside_quotes(self) -> None:
        self.assertEqual(
            coral_env.split_shell('cat a | jq \'.a | .b\' && ls; echo "x;y" || true\nwc'),
            ['cat a', "jq '.a | .b'", 'ls', 'echo "x;y"', 'true', 'wc'],
        )

    def test_escapes(self) -> None:
        self.assertEqual(coral_env.split_shell(r'echo a\;b "c\"|d"'), [r'echo a\;b "c\"|d"'])


class SplitCommand(unittest.TestCase):
    def test_home_is_expanded_in_the_program_only(self) -> None:
        with mock.patch.dict('os.environ', {'HOME': '/home/someone'}):
            self.assertEqual(
                coral_env.split_command("~/bin/hook --log '~/x y'"),
                ['/home/someone/bin/hook', '--log', '~/x y'],
            )
        self.assertEqual(coral_env.split_command(''), [])


class Agents(unittest.TestCase):
    def test_load(self) -> None:
        self.assertEqual(coral_env.load_agent('claude').NAME, 'claude')
        self.assertIn('claude', coral_env.agent_names())

    def test_unknown(self) -> None:
        for name in ('nope', '../bin', ''):
            with self.subTest(name=name), self.assertRaises(ValueError):
                coral_env.load_agent(name)

    def test_default_and_setting(self) -> None:
        with mock.patch.dict('os.environ', {}, clear=True):
            self.assertEqual(coral_env.agent_name(), 'claude')
        with mock.patch.dict('os.environ', {'CORAL_AGENT': 'codex'}):
            self.assertEqual(coral_env.agent_name(), 'codex')

    def test_agent_run_from_settings(self) -> None:
        env = {'CORAL_AGENT_COMMAND': '~/bin/claude --x', 'CORAL_AGENT_ARGS': "--effort 'low'"}
        with mock.patch.dict('os.environ', env | {'HOME': '/home/someone'}, clear=True):
            agent_run = coral_env.agent_run('p', 'm')
        self.assertEqual(agent_run.program, ['/home/someone/bin/claude', '--x'])
        self.assertEqual(agent_run.extra_args, ['--effort', 'low'])
        self.assertEqual(agent_run.model, 'm')
        self.assertEqual(agent_run.data, coral_env.ROOT / '.data')


class Directories(unittest.TestCase):
    def resolve(self, variable: str, value: str | None) -> Path:
        env = {'HOME': '/home/someone'} | ({variable: value} if value is not None else {})
        with mock.patch.dict('os.environ', env, clear=True):
            return coral_env.data_dir() if variable == 'CORAL_DATA' else coral_env.projects_dir()

    def test_defaults(self) -> None:
        self.assertEqual(self.resolve('CORAL_DATA', None), coral_env.ROOT / '.data')
        self.assertEqual(self.resolve('CORAL_DATA', ''), coral_env.ROOT / '.data')
        self.assertEqual(self.resolve('CORAL_PROJECTS', None), coral_env.ROOT / 'projects')

    def test_absolute_home_and_relative(self) -> None:
        self.assertEqual(self.resolve('CORAL_DATA', '/srv/coral-data'), Path('/srv/coral-data'))
        self.assertEqual(
            self.resolve('CORAL_PROJECTS', '~/team/projects'), Path('/home/someone/team/projects')
        )
        self.assertEqual(
            self.resolve('CORAL_DATA', '../coral-data'), coral_env.ROOT.parent / 'coral-data'
        )


class GitHubWrites(unittest.TestCase):
    def test_writes_are_listed_and_reads_are_not(self) -> None:
        writes = coral_env.GITHUB_WRITES
        for words in (('git', 'push'), ('gh', 'issue', 'comment'), ('gh', 'pr', 'create')):
            self.assertIn(words, writes)
        for words in (('gh', 'issue', 'list'), ('gh', 'pr', 'view'), ('gh', 'api')):
            self.assertNotIn(words, writes)

    def test_a_preview_run(self) -> None:
        self.assertTrue(coral_env.agent_run('Do it.', preview=True).preview)
        self.assertFalse(coral_env.agent_run('Do it.').preview)


if __name__ == '__main__':
    unittest.main()
