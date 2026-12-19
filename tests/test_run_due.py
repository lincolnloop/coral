import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from tests.helpers import load

run_due = load('run-due')
TZ = dt.timezone(dt.timedelta(hours=-5))


def at(text: str) -> dt.datetime:
    return dt.datetime.fromisoformat(text).replace(tzinfo=TZ)


class LatestSlot(unittest.TestCase):
    def test_daily(self) -> None:
        # 2026-12-19 is a Saturday.
        self.assertEqual(
            run_due.latest_slot('daily 06:00', at('2026-12-19 07:00')), at('2026-12-19 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('daily 06:00', at('2026-12-19 05:59')), at('2026-12-18 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('daily 06:00', at('2026-12-19 06:00')), at('2026-12-19 06:00')
        )

    def test_weekdays_skip_the_weekend(self) -> None:
        self.assertEqual(
            run_due.latest_slot('weekdays 06:00', at('2026-12-20 12:00')), at('2026-12-18 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('weekdays 06:00', at('2026-12-21 06:30')), at('2026-12-21 06:00')
        )

    def test_weekly(self) -> None:
        self.assertEqual(
            run_due.latest_slot('mon 08:00', at('2026-12-19 12:00')), at('2026-12-14 08:00')
        )
        self.assertEqual(
            run_due.latest_slot('SAT 08:00', at('2026-12-19 12:00')), at('2026-12-19 08:00')
        )
        self.assertEqual(
            run_due.latest_slot('sat 13:00', at('2026-12-19 12:00')), at('2026-12-12 13:00')
        )

    def test_monthly(self) -> None:
        self.assertEqual(
            run_due.latest_slot('monthly 2 06:00', at('2026-12-19 12:00')), at('2026-12-02 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('monthly 2 06:00', at('2026-12-01 12:00')), at('2026-11-02 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('monthly 28 06:00', at('2027-03-01 00:00')), at('2027-02-28 06:00')
        )
        self.assertEqual(
            run_due.latest_slot('monthly 15 06:00', at('2027-01-03 00:00')), at('2026-12-15 06:00')
        )

    def test_malformed(self) -> None:
        now = at('2026-12-19 12:00')
        for when in (
            '',
            'daily',
            'daily 6am',
            'daily 25:00',
            'hourly 06:00',
            'monthly 31 06:00',
            'monthly x 06:00',
            'monthly 06:00',
            'mon 08:00 extra',
        ):
            with self.subTest(when=when), self.assertRaises(run_due.ScheduleError):
                run_due.latest_slot(when, now)


class Due(unittest.TestCase):
    entries = [
        {'project': 'app', 'task': 'a', 'when': 'daily 06:00'},
        {'project': 'app', 'task': 'b', 'when': 'daily 05:00'},
        {'project': 'app', 'task': 'c', 'when': 'daily 04:00', 'enabled': False},
    ]

    def test_never_run_is_due_oldest_first(self) -> None:
        todo = run_due.due(self.entries, {}, at('2026-12-19 07:00'))
        self.assertEqual([entry['task'] for _, entry in todo], ['b', 'a'])

    def test_run_since_the_slot_is_not_due(self) -> None:
        runs = {('a', 'app'): at('2026-12-19 06:01'), ('b', 'app'): at('2026-12-18 05:00')}
        todo = run_due.due(self.entries, runs, at('2026-12-19 07:00'))
        self.assertEqual([entry['task'] for _, entry in todo], ['b'])

    def test_missed_days_run_once(self) -> None:
        runs = {('a', 'app'): at('2026-12-10 06:00'), ('b', 'app'): at('2026-12-19 05:00')}
        todo = run_due.due(self.entries, runs, at('2026-12-19 07:00'))
        self.assertEqual(len(todo), 1)


class Files(unittest.TestCase):
    def file(self, text: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'file'
        path.write_text(text)
        return path

    def test_example_schedule_is_valid(self) -> None:
        path = Path(__file__).resolve().parent.parent / 'projects' / 'schedule.example.toml'
        entries = run_due.read_schedule(path)
        self.assertTrue(entries)
        for entry in entries:
            run_due.latest_slot(entry['when'], at('2026-12-19 12:00'))

    def test_schedule_errors(self) -> None:
        for text in ('[[run]]\nproject = "a"\ntask = "b"\n', 'not toml ['):
            with self.subTest(text=text), self.assertRaises(run_due.ScheduleError):
                run_due.read_schedule(self.file(text))
        with self.assertRaises(run_due.ScheduleError):
            run_due.read_schedule(Path('/nonexistent/schedule.toml'))

    def test_last_runs_skips_bad_lines_and_other_kinds(self) -> None:
        lines = [
            json.dumps(
                {
                    'kind': 'task',
                    'task': 'a',
                    'project': 'app',
                    'started': '2026-12-18T06:00:00-05:00',
                }
            ),
            json.dumps(
                {
                    'kind': 'task',
                    'task': 'a',
                    'project': 'app',
                    'started': '2026-12-19T06:00:00-05:00',
                }
            ),
            json.dumps(
                {
                    'kind': 'build',
                    'task': 'a',
                    'project': 'app',
                    'started': '2026-12-20T06:00:00-05:00',
                }
            ),
            json.dumps({'kind': 'task', 'task': 'b'}),
            json.dumps({'kind': 'task', 'task': 'b', 'project': 'app', 'started': 'yesterday'}),
            'not json',
            '[]',
        ]
        runs = run_due.last_runs(self.file('\n'.join(lines)))
        self.assertEqual(runs, {('a', 'app'): at('2026-12-19 06:00')})


if __name__ == '__main__':
    unittest.main()
