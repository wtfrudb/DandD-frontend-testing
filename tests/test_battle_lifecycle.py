"""Frontend lifecycle: safe start, history deletion, single-participant removal.

Uses offscreen Qt and mocked API (no running Backend required).
Run: python -m pytest -v tests/test_battle_lifecycle.py
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QPushButton, QFrame, QLabel
import main
from main import MainWindow, ActiveBattleChoiceDialog, DestructiveActionDialog
from theme import STYLE
from api import ApiClient


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-lifecycle-tests'])


def sample_battle(state='in_progress'):
    return {
        'id': 'battle-1', 'title': 'Текущее сражение', 'status': state,
        'current_round': 3, 'active_combatant_id': 'p1',
        'initiative_ties': [],
        'combatants': [
            {'id': 'p1', 'name': 'Тьяна', 'is_npc': False,
             'character_id': 'hero', 'current_hp': 20, 'max_hp': 20,
             'total_initiative': 18, 'turn_order': 1, 'is_defeated': False},
            {'id': 'm1', 'name': 'Гоблин 1', 'is_npc': True,
             'monster_template_id': 'goblin', 'current_hp': 10, 'max_hp': 10,
             'total_initiative': 12, 'turn_order': 2, 'is_defeated': False},
            {'id': 'm2', 'name': 'Гоблин 2', 'is_npc': True,
             'monster_template_id': 'goblin', 'current_hp': 10, 'max_hp': 10,
             'total_initiative': 11, 'turn_order': 3, 'is_defeated': False},
        ],
    }


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.show()
    win.tab = 'battle'
    win.characters = [{'id': 'hero', 'name': 'Тьяна', 'max_hp': 20,
                       'initiative_modifier': 3}]
    win.monsters = [{'id': 'goblin', 'name': 'Гоблин', 'max_hp': 10,
                     'initiative_modifier': -1}]
    win.encounters = [sample_battle(), {'id': 'old', 'title': 'Прошлый',
                                        'status': 'completed', 'combatants': [],
                                        'current_round': 2}]
    win.current = sample_battle()
    win.battle_stage = 'combat'
    win.render()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def complete_now(fn, cb, **kwargs):
    cb(fn())


def test_elui01_start_dialog_explains_permanent_loss(app):
    dlg = ActiveBattleChoiceDialog(None, sample_battle())
    assert dlg.findChild(QPushButton, 'activeContinueBattle').text() == 'Продолжить бой'
    assert 'начать новый' in dlg.findChild(QPushButton, 'activeDiscardBattle').text()
    assert any('не попадёт в историю' in x.text() for x in dlg.findChildren(QLabel))
    dlg.close()


def test_elui02_home_start_with_active_prompts_and_continue(window, monkeypatch):
    window.battle_stage = 'home'
    window.current = None
    calls = []
    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec',
                        lambda self: setattr(self, 'choice', 'continue') or QDialog.DialogCode.Accepted)
    monkeypatch.setattr(window.api, 'encounter', lambda eid: calls.append(eid) or sample_battle())
    monkeypatch.setattr(window, 'perform', complete_now)
    window.start_selection()
    assert calls == ['battle-1']
    assert window.battle_stage == 'combat'
    assert window.current['id'] == 'battle-1'


def test_elui03_home_start_discard_removes_old_and_opens_selection(window, monkeypatch):
    window.battle_stage = 'home'
    window.current = None
    discarded = []
    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec',
                        lambda self: setattr(self, 'choice', 'discard') or QDialog.DialogCode.Accepted)
    monkeypatch.setattr(window.api, 'delete_encounter', lambda eid: discarded.append(eid))
    monkeypatch.setattr(window, 'perform', complete_now)
    window.start_selection()
    assert discarded == ['battle-1']
    assert window.battle_stage == 'select'
    assert window.current is None
    assert [e['id'] for e in window.encounters] == ['old']


def test_elui04_home_cancel_preserves_battle(window, monkeypatch):
    window.battle_stage = 'home'
    window.current = None
    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec',
                        lambda self: QDialog.DialogCode.Rejected)
    monkeypatch.setattr(window.api, 'delete_encounter',
                        lambda _eid: pytest.fail('deleted without confirmation'))
    window.start_selection()
    assert any(e['id'] == 'battle-1' for e in window.encounters)
    assert window.battle_stage == 'home'


def test_elui05_no_active_starts_without_prompt(window, monkeypatch):
    window.battle_stage = 'home'
    window.current = None
    window.encounters = [e for e in window.encounters if e['status'] == 'completed']
    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec',
                        lambda self: pytest.fail('prompt shown without ongoing battle'))
    window.start_selection()
    assert window.battle_stage == 'select'


def test_elui06_deleting_single_history_entry_requires_confirmation(window, monkeypatch):
    window.tab = 'history'
    window.render_history()
    calls = []
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: False)
    monkeypatch.setattr(window.api, 'delete_encounter', lambda eid: calls.append(eid))
    window.delete_history_battle('old')
    assert calls == []
    assert len(window.encounters) == 2


def test_elui07_deleting_history_preserves_active_battle_and_library(window, monkeypatch):
    window.tab = 'history'
    window.history_id = 'old'
    calls = []
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: True)
    monkeypatch.setattr(window.api, 'delete_encounter', lambda eid: calls.append(eid))
    monkeypatch.setattr(window, 'perform', complete_now)
    before_characters = copy.deepcopy(window.characters)
    window.delete_history_battle('old')
    assert calls == ['old']
    assert [e['id'] for e in window.encounters] == ['battle-1']
    assert window.history_id is None
    assert window.characters == before_characters


def test_elui08_history_has_delete_and_clear_buttons(window):
    window.tab = 'history'
    window.render_history()
    page = window.scroll.widget()
    assert page.findChild(QPushButton, 'clearHistoryButton')
    assert page.findChild(QPushButton, 'deleteHistoryBattle')
    window.open_history('old')
    assert window.scroll.widget().findChild(QPushButton, 'deleteHistoryBattleDetails')


def test_elui09_history_clear_preserves_ongoing(window, monkeypatch):
    window.tab = 'history'
    window.render_history()
    calls = []
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: True)
    monkeypatch.setattr(window.api, 'clear_history',
                        lambda: calls.append(True) or {'deleted': 1})
    monkeypatch.setattr(window, 'perform', complete_now)
    window.clear_history()
    assert calls == [True]
    assert [e['id'] for e in window.encounters] == ['battle-1']
    assert window.scroll.widget().findChild(QPushButton, 'clearHistoryButton') is None


def test_elui10_cancel_clear_history_keeps_everything(window, monkeypatch):
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: False)
    monkeypatch.setattr(window.api, 'clear_history', lambda: pytest.fail('deleted without consent'))
    window.clear_history()
    assert len(window.encounters) == 2


def test_elui11_one_remove_button_per_individual_combatant(window):
    window.render_combat()
    buttons = window.scroll.widget().findChildren(QPushButton, 'removeBattleParticipant')
    assert len(buttons) == 3
    assert all('из библиотеки не удаляется' in b.toolTip() for b in buttons)


def test_elui12_remove_one_npc_keeps_other_copy_and_library(window, monkeypatch):
    calls = []
    before_library = copy.deepcopy(window.monsters)
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: True)

    def delete_member(eid, cid):
        calls.append((eid, cid))

    def load(eid):
        result = sample_battle()
        result['combatants'] = [x for x in result['combatants'] if x['id'] != 'm1']
        return result

    monkeypatch.setattr(window.api, 'remove_combatant', delete_member)
    monkeypatch.setattr(window.api, 'encounter', load)
    monkeypatch.setattr(window, 'perform', complete_now)
    window.remove_battle_participant('m1')
    assert calls == [('battle-1', 'm1')]
    assert [x['id'] for x in window.current['combatants']] == ['p1', 'm2']
    assert window.monsters == before_library


def test_elui13_cancel_remove_does_not_change_hp_or_send_request(window, monkeypatch):
    monkeypatch.setattr(main, 'destructive_confirm', lambda *args: False)
    monkeypatch.setattr(window.api, 'remove_combatant',
                        lambda *args: pytest.fail('deleted without confirmation'))
    window.remove_battle_participant('p1')
    assert window.current['combatants'][0]['current_hp'] == 20


def test_elui14_completed_encounter_has_no_combat_remove_buttons(window):
    window.current['status'] = 'completed'
    window.render_combat()
    assert window.scroll.widget().findChildren(QPushButton, 'removeBattleParticipant') == []


def test_elui15_new_dialogs_are_branded(app):
    for dialog in (ActiveBattleChoiceDialog(None, sample_battle()),
                   DestructiveActionDialog(None, 'Удалить бой?', 'Безвозвратно', 'Удалить')):
        assert dialog.findChild(QFrame, 'finishDialogPanel')
        dialog.close()
    assert 'QDialog#activeBattleChoiceDialog' in STYLE
    assert 'QPushButton#destructiveConfirm' in STYLE
    assert 'QPushButton#removeBattleParticipant' in STYLE


def test_elui16_api_uses_existing_and_new_delete_contracts(monkeypatch):
    c = ApiClient('http://fake')
    seen = []

    def request(method, endpoint, body=None):
        seen.append((method, endpoint))
        return {'deleted': 2} if endpoint == '/encounters/history' else None

    monkeypatch.setattr(c, '_request', request)
    c.remove_combatant('e1', 'u2')
    c.delete_encounter('e1')
    assert c.clear_history() == {'deleted': 2}
    assert seen == [
        ('DELETE', '/encounters/e1/combatants/u2'),
        ('DELETE', '/encounters/e1'),
        ('DELETE', '/encounters/history'),
    ]
