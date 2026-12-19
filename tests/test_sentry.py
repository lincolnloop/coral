import io
import json
import tempfile
import unittest
from pathlib import Path
from typing import Any
from unittest import mock

from tests.helpers import load

sentry = load('sentry')
BASE = 'https://sentry.io/api/0'

EVENT = {
    'eventID': 'e1',
    'dateCreated': '2026-12-18T10:00:00Z',
    'release': {'version': 'abc123'},
    'message': 'Order 12345678 failed for ann@example.com from 10.1.2.3',
    'user': {'email': 'ann@example.com', 'ip_address': '10.1.2.3'},
    'tags': [
        {'key': 'release', 'value': 'abc123'},
        {'key': 'user', 'value': 'ann@example.com'},
        {'key': 'environment', 'value': 'production'},
    ],
    'entries': [
        {
            'type': 'request',
            'data': {'cookies': [['session', 'secret']], 'data': {'card': '4111111111111111'}},
        },
        {
            'type': 'exception',
            'data': {
                'values': [
                    {
                        'type': 'DoesNotExist',
                        'value': 'No order 98765432 for bob@example.com',
                        'stacktrace': {
                            'frames': [
                                {'filename': 'django/db.py', 'lineNo': 1, 'inApp': False},
                                {
                                    'filename': 'apps/shop/views.py',
                                    'function': 'cancel',
                                    'lineNo': 88,
                                    'inApp': True,
                                    'context': [[87, 'def cancel():'], [88, 'Order.get(id=x)']],
                                },
                            ]
                        },
                    }
                ]
            },
        },
    ],
}


def fake(pages: dict[str, tuple[Any, str]]) -> Any:
    calls: list[str] = []

    def fetch(url: str) -> tuple[Any, str]:
        calls.append(url)
        for prefix, answer in pages.items():
            if url.startswith(prefix):
                return answer
        raise sentry.SentryError(f'unexpected {url}')

    fetch.calls = calls  # type: ignore[attr-defined]
    return fetch


class Scrub(unittest.TestCase):
    def test_masks_personal_data(self) -> None:
        self.assertEqual(
            sentry.scrub('ann@example.com at 10.1.2.3 paid 1234567, ref 12345'),
            '<email> at <ip> paid <number>, ref 12345',
        )

    def test_limit_and_none(self) -> None:
        self.assertEqual(sentry.scrub('x' * 600), 'x' * 500)
        self.assertIsNone(sentry.scrub(None))


class EventSummary(unittest.TestCase):
    def test_keeps_only_what_explains_the_error(self) -> None:
        summary = sentry.event_summary(EVENT)
        text = json.dumps(summary)
        for leaked in ('ann@', 'bob@', '10.1.2.3', '12345678', '98765432', 'secret', '4111'):
            self.assertNotIn(leaked, text)
        self.assertEqual(summary['tags'], {'release': 'abc123', 'environment': 'production'})
        frames = summary['exceptions'][0]['frames']
        self.assertEqual(
            frames,
            [
                {
                    'file': 'apps/shop/views.py',
                    'function': 'cancel',
                    'line': 88,
                    'code': 'Order.get(id=x)',
                }
            ],
        )
        self.assertEqual(summary['release'], 'abc123')
        self.assertIsNone(summary['performance'])

    def test_empty_event(self) -> None:
        summary = sentry.event_summary({})
        self.assertEqual((summary['exceptions'], summary['tags']), ([], {}))


class Client(unittest.TestCase):
    def test_issues_follow_pages_on_the_same_host(self) -> None:
        issue = {
            'id': 1,
            'shortId': 'APP-1',
            'title': 'Error for ann@example.com',
            'count': '5',
            'userCount': 2,
        }
        following = f'<{BASE}/organizations/org/issues/?cursor=2>; rel="next"; results="true"'
        last = f'<{BASE}/x>; rel="next"; results="false"'
        fetch = fake(
            {
                f'{BASE}/organizations/org/issues/?cursor=2': ([issue], last),
                f'{BASE}/organizations/org/issues/?': ([issue], following),
            }
        )
        found = sentry.Client('https://sentry.io', 'org', fetch).issues(
            'app', 'production', 14, 300
        )
        self.assertEqual(len(found), 2)
        self.assertEqual(found[0]['title'], 'Error for <email>')
        self.assertEqual((found[0]['events'], found[0]['users']), (5, 2))
        self.assertIn('environment=production', fetch.calls[0])
        self.assertIn('statsPeriod=14d', fetch.calls[0])

    def test_refuses_a_next_page_elsewhere(self) -> None:
        following = '<https://evil.example/steal>; rel="next"; results="true"'
        fetch = fake({f'{BASE}/organizations/org/issues/': ([], following)})
        with self.assertRaises(sentry.SentryError):
            sentry.Client('https://sentry.io', 'org', fetch).issues('app', 'production', 14, 300)

    def test_refuses_bad_slugs(self) -> None:
        fetch = fake({})
        with self.assertRaises(sentry.SentryError):
            sentry.Client('https://sentry.io', '../org', fetch)
        client = sentry.Client('https://sentry.io', 'org', fetch)
        for call in (
            lambda: client.issues('a/b', 'production', 14, 1),
            lambda: client.event('APP-1/../x', None),
        ):
            with self.assertRaises(sentry.SentryError):
                call()
        self.assertEqual(fetch.calls, [])

    def test_event_by_short_id(self) -> None:
        fetch = fake(
            {
                f'{BASE}/organizations/org/shortids/APP-1/': ({'groupId': 42}, ''),
                f'{BASE}/organizations/org/issues/42/events/latest/': (EVENT, ''),
            }
        )
        event = sentry.Client('https://sentry.io', 'org', fetch).event('APP-1', 'production')
        self.assertEqual(event['event_id'], 'e1')
        self.assertIn('environment=production', fetch.calls[1])

    def test_issue_detail_counts_are_lifetime(self) -> None:
        detail = {
            'id': 42,
            'shortId': 'APP-1',
            'count': '900',
            'userCount': 80,
            'firstRelease': {'version': 'a'},
            'lastRelease': None,
            'status': 'unresolved',
        }
        fetch = fake({f'{BASE}/organizations/org/issues/42/': (detail, '')})
        issue = sentry.Client('https://sentry.io', 'org', fetch).issue('42', None)
        self.assertEqual(
            (issue['lifetime_events'], issue['first_release'], issue['last_release']),
            (900, 'a', None),
        )


class Settings(unittest.TestCase):
    def config(self, text: str) -> Path:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        path = Path(directory.name) / 'sentry.toml'
        path.write_text(text)
        return path

    def test_token_command_and_file(self) -> None:
        self.assertEqual(sentry.token({'token_command': 'echo abc'}), 'abc')
        token_file = self.config('xyz\n')
        self.assertEqual(sentry.token({'token_file': str(token_file)}), 'xyz')

    def test_token_failures(self) -> None:
        for org_settings in (
            {},
            {'token_command': 'false'},
            {'token_command': 'true'},
            {'token_file': '/nonexistent/token'},
        ):
            with self.subTest(settings=org_settings), self.assertRaises(sentry.SentryError):
                sentry.token(org_settings)

    def test_settings_errors(self) -> None:
        with self.assertRaises(sentry.SentryError):
            sentry.settings('org', Path('/nonexistent/sentry.toml'))
        with self.assertRaises(sentry.SentryError):
            sentry.settings('org', self.config('not toml ['))
        with self.assertRaises(sentry.SentryError):
            sentry.settings('org', self.config('[other]\ntoken_file = "x"\n'))
        self.assertEqual(
            sentry.settings('org', self.config('[org]\ntoken_file = "x"\n')), {'token_file': 'x'}
        )


class Main(unittest.TestCase):
    def test_writes_output_file(self) -> None:
        fetch = fake({f'{BASE}/organizations/org/issues/42/events/latest/': (EVENT, '')})
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / 'run' / 'event.json'
            self.assertEqual(sentry.main(['event', 'org', '42', '-o', str(out)], fetch=fetch), 0)
            self.assertEqual(json.loads(out.read_text())['event_id'], 'e1')

    def test_errors_are_reported_not_raised(self) -> None:
        with mock.patch('sys.stderr', new=io.StringIO()) as err:
            self.assertEqual(
                sentry.main(
                    ['issues', 'org', 'app', '--environment', 'production', '--days', '365'],
                    fetch=fake({}),
                ),
                1,
            )
            self.assertIn('--days', err.getvalue())


if __name__ == '__main__':
    unittest.main()
