import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tests.helpers import load

ledger = load('ledger')


class Ledger(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'ledger.jsonl'
        patcher = mock.patch.object(ledger, 'LEDGER', self.path)
        patcher.start()
        self.addCleanup(patcher.stop)

    def write(self, *entries: object) -> None:
        self.path.write_text('\n'.join(e if isinstance(e, str) else json.dumps(e) for e in entries))

    def test_read_skips_malformed_lines(self) -> None:
        self.write({'started': '2026-12-19'}, 'nope', '[1]', {'task': 'no start'}, '')
        self.assertEqual(len(ledger.read(self.path)), 1)

    def test_report_totals(self) -> None:
        entries = [
            {
                'task': 'a',
                'started': '2026-12-19',
                'cost_usd': 1.0,
                'duration_s': 600,
                'status': 'done',
            },
            {
                'task': 'a',
                'started': '2026-12-20',
                'cost_usd': 3.0,
                'duration_s': 1200,
                'status': 'failed',
            },
            {
                'task': 'a',
                'started': '2026-12-20',
                'kind': 'build',
                'cost_usd': 5.0,
                'minutes': 30,
                'status': 'build',
            },
            {'task': 'b', 'started': '2026-11-20', 'cost_usd': None, 'status': 'done'},
        ]
        lines = ledger.report(entries, 'task')
        self.assertIn('$9.00', lines[1])
        self.assertIn('$3.00', lines[1])
        self.assertIn('15.0', lines[1])
        self.assertIn('30', lines[1])
        self.assertIn('1 build, 1 done, 1 failed', lines[1])
        self.assertTrue(lines[2].startswith('b'))
        self.assertTrue(lines[-1].startswith('total'))
        self.assertIn('$9.00', lines[-1])
        self.assertTrue(ledger.report(entries, 'month')[1].startswith('2026-11'))

    def test_add_then_report(self) -> None:
        self.assertEqual(
            ledger.main(
                [
                    'add',
                    '--kind',
                    'build',
                    '--cost',
                    '2.5',
                    '--minutes',
                    '20',
                    '--task',
                    'a',
                    '--note',
                    'wrote a helper',
                ]
            ),
            0,
        )
        entry = json.loads(self.path.read_text())
        self.assertEqual((entry['kind'], entry['cost_usd'], entry['minutes']), ('build', 2.5, 20))
        with mock.patch('sys.stdout', new=io.StringIO()) as out:
            self.assertEqual(ledger.main(['report', '--by', 'kind']), 0)
        self.assertIn('$2.50', out.getvalue())

    def test_add_refuses_bad_input(self) -> None:
        for argv in (
            ['add', '--kind', 'task', '--note', 'x'],
            ['add', '--kind', 'build'],
            ['add', '--kind', 'build', '--note', 'x', '--cost', 'lots'],
            ['add', '--kind', 'build', '--note', 'x', '--cost', '-1'],
        ):
            with self.subTest(argv=argv), self.assertRaises(SystemExit), mock.patch('sys.stderr'):
                ledger.main(argv)
        self.assertFalse(self.path.exists())

    def test_report_with_no_ledger(self) -> None:
        with mock.patch('sys.stdout', new=io.StringIO()) as out:
            self.assertEqual(ledger.main(['report']), 0)
        self.assertIn('No runs', out.getvalue())


if __name__ == '__main__':
    unittest.main()
