"""HTTP integration contract tests without a running backend or PySide6."""
import io
import json
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from api import ApiClient, ApiError


class FakeResponse:
    def __init__(self, payload):
        self.content = json.dumps(payload).encode('utf-8')

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return None

    def read(self):
        return self.content


class ApiContractTests(unittest.TestCase):
    def setUp(self):
        self.api = ApiClient('http://localhost:8000/')

    def test_get_characters(self):
        with patch('urllib.request.urlopen', return_value=FakeResponse([{'name': 'Элларин'}])) as call:
            result = self.api.characters()
        self.assertEqual(result[0]['name'], 'Элларин')
        request = call.call_args.args[0]
        self.assertEqual(request.full_url, 'http://localhost:8000/api/v1/characters/')
        self.assertEqual(request.get_method(), 'GET')

    def test_player_is_added_with_d20(self):
        with patch('urllib.request.urlopen', return_value=FakeResponse({'ok': True})) as call:
            self.api.add_character('encounter-id', 'player-id', 17)
        request = call.call_args.args[0]
        self.assertEqual(request.full_url, 'http://localhost:8000/api/v1/encounters/encounter-id/combatants/character')
        self.assertEqual(json.loads(request.data), {'character_id': 'player-id', 'initiative_roll': 17})

    def test_ties_use_player_rolls(self):
        with patch('urllib.request.urlopen', return_value=FakeResponse({'ok': True})) as call:
            self.api.resolve_ties('encounter-id', {'player-uuid': 8})
        self.assertEqual(json.loads(call.call_args.args[0].data), {'player_rolls': {'player-uuid': 8}})

    def test_finish_status(self):
        with patch('urllib.request.urlopen', return_value=FakeResponse({'status': 'completed'})) as call:
            self.api.finish_encounter('encounter-id')
        request = call.call_args.args[0]
        self.assertEqual(request.get_method(), 'PATCH')
        self.assertEqual(json.loads(request.data), {'status': 'completed'})

    def test_http_error_is_readable(self):
        response = io.BytesIO(b'{"detail":"something went wrong"}')
        with patch('urllib.request.urlopen', side_effect=HTTPError('some-url', 400, 'Bad Request', {}, response)):
            with self.assertRaisesRegex(ApiError, 'something went wrong'):
                self.api.encounters()

    def test_disconnected_server_is_readable(self):
        with patch('urllib.request.urlopen', side_effect=URLError('offline')):
            with self.assertRaisesRegex(ApiError, 'FastAPI'):
                self.api.encounters()


if __name__ == '__main__':
    unittest.main()
