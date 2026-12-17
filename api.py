"""Typed-ish, dependency-free HTTP adapter for the teammate's FastAPI backend.
No backend source code is modified by this frontend.
"""
from __future__ import annotations
import json
import urllib.error
import urllib.request
from typing import Any


class ApiError(Exception):
    pass


class ApiClient:
    def __init__(self, base_url: str = 'http://127.0.0.1:8000'):
        self.base = base_url.rstrip('/') + '/api/v1'

    def _request(self, method: str, endpoint: str, body: dict | None = None) -> Any:
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode('utf-8')
        request = urllib.request.Request(
            self.base + endpoint,
            data=payload,
            headers={'Content-Type': 'application/json', 'Accept': 'application/json'},
            method=method,
        )
        try:
            with urllib.request.urlopen(request, timeout=8) as response:
                raw = response.read()
                return json.loads(raw.decode('utf-8')) if raw else None
        except urllib.error.HTTPError as exc:
            try:
                detail = json.loads(exc.read().decode('utf-8')).get('detail', exc.reason)
            except (ValueError, UnicodeError, AttributeError):
                detail = exc.reason
            if isinstance(detail, list):
                detail = '; '.join(str(item.get('msg', item)) for item in detail)
            raise ApiError(f'Ошибка API ({exc.code}): {detail}') from exc
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ApiError(
                f'Не удалось связаться с backend по адресу {self.base.removesuffix("/api/v1")}.'
                '\nПроверьте, что FastAPI и PostgreSQL запущены.'
            ) from exc
        except (ValueError, UnicodeError) as exc:
            raise ApiError('Backend вернул некорректный JSON.') from exc

    def characters(self) -> list[dict]:
        return self._request('GET', '/characters/')

    def monsters(self) -> list[dict]:
        return self._request('GET', '/monsters/')

    def encounters(self) -> list[dict]:
        return self._request('GET', '/encounters/')

    def encounter(self, encounter_id: str) -> dict:
        return self._request('GET', f'/encounters/{encounter_id}')

    def create_character(self, payload: dict) -> dict:
        return self._request('POST', '/characters/', payload)

    def create_monster(self, payload: dict) -> dict:
        return self._request('POST', '/monsters/', payload)

    def update_character(self, template_id: str, payload: dict) -> dict:
        return self._request('PATCH', f'/characters/{template_id}', payload)

    def update_monster(self, template_id: str, payload: dict) -> dict:
        return self._request('PATCH', f'/monsters/{template_id}', payload)

    def delete_character(self, template_id: str) -> None:
        self._request('DELETE', f'/characters/{template_id}')

    def delete_monster(self, template_id: str) -> None:
        self._request('DELETE', f'/monsters/{template_id}')

    def create_encounter(self, title: str) -> dict:
        return self._request('POST', '/encounters/', {'title': title})

    def add_character(self, encounter_id: str, template_id: str, roll: int) -> dict:
        return self._request('POST', f'/encounters/{encounter_id}/combatants/character',
                             {'character_id': template_id, 'initiative_roll': roll})

    def add_monster(self, encounter_id: str, template_id: str,
                    custom_name: str | None = None) -> dict:
        payload = {'monster_template_id': template_id}
        if custom_name is not None:
            payload['custom_name'] = custom_name
        return self._request('POST', f'/encounters/{encounter_id}/combatants/monster', payload)

    def roll_initiative(self, encounter_id: str) -> dict:
        return self._request('POST', f'/combat/{encounter_id}/roll-initiative')

    def resolve_ties(self, encounter_id: str, player_rolls: dict[str, int]) -> dict:
        return self._request('POST', f'/combat/{encounter_id}/resolve-ties',
                             {'player_rolls': player_rolls})

    def update_hp(self, encounter_id: str, combatant_id: str, amount: int) -> dict:
        return self._request('POST', f'/combat/{encounter_id}/combatants/{combatant_id}/hp',
                             {'amount': amount})

    def next_turn(self, encounter_id: str) -> dict:
        return self._request('POST', f'/combat/{encounter_id}/next-turn')

    def finish_encounter(self, encounter_id: str) -> dict:
        return self._request('PATCH', f'/encounters/{encounter_id}/status',
                             {'status': 'completed'})

    def remove_combatant(self, encounter_id: str, combatant_id: str) -> None:
        self._request('DELETE', f'/encounters/{encounter_id}/combatants/{combatant_id}')

    def delete_encounter(self, encounter_id: str) -> None:
        self._request('DELETE', f'/encounters/{encounter_id}')

    def clear_history(self) -> dict:
        return self._request('DELETE', '/encounters/history')

    def export_encounter(self, encounter_id: str) -> dict:
        return self._request('GET', f'/encounters/{encounter_id}/export')
