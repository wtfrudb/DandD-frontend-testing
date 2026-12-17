"""BUG-022: adding players and several NPCs during an ongoing battle.

Run from FrontDD-main:
    python -m pytest -v tests/test_late_combatants.py

GUI tests use offscreen Qt and mocked HTTP calls; they never modify the real DB.
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QSpinBox, QMessageBox
from main import MainWindow


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['late-combatants-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.tab = 'battle'
    win.characters = [
        {'id': 'hero-old', 'name': 'Старый герой', 'max_hp': 30, 'initiative_modifier': 3},
        {'id': 'hero-new', 'name': 'Подкрепление', 'max_hp': 25, 'initiative_modifier': 2},
    ]
    win.monsters = [
        {'id': 'goblin', 'name': 'Гоблин', 'max_hp': 12, 'initiative_modifier': 1},
        {'id': 'orc', 'name': 'Орк', 'max_hp': 28, 'initiative_modifier': -1},
    ]
    win.current = {
        'id': 'live-encounter', 'status': 'in_progress',
        'title': 'Текущий бой', 'current_round': 3,
        'active_combatant_id': 'old-1', 'initiative_ties': [],
        'combatants': [
            {'id': 'old-1', 'character_id': 'hero-old', 'monster_template_id': None,
             'name': 'Старый герой', 'is_npc': False, 'current_hp': 20, 'max_hp': 30,
             'total_initiative': 18, 'turn_order': 1, 'is_defeated': False},
            {'id': 'old-2', 'character_id': None, 'monster_template_id': 'goblin',
             'name': 'Гоблин 1', 'is_npc': True, 'current_hp': 12, 'max_hp': 12,
             'total_initiative': 8, 'turn_order': 2, 'is_defeated': False},
            {'id': 'old-3', 'character_id': None, 'monster_template_id': 'goblin',
             'name': 'Гоблин 2', 'is_npc': True, 'current_hp': 12, 'max_hp': 12,
             'total_initiative': 6, 'turn_order': 3, 'is_defeated': False},
        ],
    }
    win.battle_stage = 'combat'
    win.render()
    yield win
    win.close()
    app.processEvents()


def start(window):
    window.open_late_selection()
    assert window.battle_stage == 'late_select'


def selected_label(window):
    return window.scroll.widget().findChild(QLabel, 'selectedParticipantCount').text()


def test_la01_add_button_visible_in_ongoing_combat(window):
    add = window.scroll.widget().findChild(QPushButton, 'addDuringCombat')
    assert add is not None
    assert 'Добавить участников' in add.text()
    add.click()
    assert window.battle_stage == 'late_select'
    assert window.current['id'] == 'live-encounter'
    assert window.current['current_round'] == 3


def test_la02_existing_player_cannot_be_chosen_again(window):
    start(window)
    choices = window._all_templates()
    assert [('player', c['id']) for kind, c in choices if kind == 'player'] == [
        ('player', 'hero-new')]
    assert len(window._selection_player_checks) == 1
    assert len(window._selection_npc_spins) == 2


def test_la03_npc_quantity_and_player_work_together(window):
    start(window)
    window._selection_player_checks['player:hero-new'].setChecked(True)
    window._selection_npc_spins['npc:goblin'].setValue(3)
    assert selected_label(window) == 'Выбрано: 4'
    assert window._selection_next_button.isEnabled()
    assert [(k, v['id'], n) for k, v, n in window._selected_templates()] == [
        ('player', 'hero-new', 1), ('npc', 'goblin', 3)]


def test_la04_cancel_preserves_active_battle(window):
    existing = copy.deepcopy(window.current)
    start(window)
    window._selection_npc_spins['npc:orc'].setValue(2)
    window._cancel_late_add()
    assert window.battle_stage == 'combat'
    assert window.current == existing
    assert window.scroll.widget().findChild(QPushButton, 'addDuringCombat') is not None


def test_la05_late_player_roll_is_raw_d20(window):
    start(window)
    window._selection_changed('player:hero-new', True)
    window._to_late_initiative()
    assert window.battle_stage == 'late_initiative'
    spins = window.scroll.widget().findChildren(QSpinBox)
    assert len(spins) == 1
    assert (spins[0].minimum(), spins[0].maximum()) == (1, 20)
    spins[0].setValue(19)
    assert window.rolls['player:hero-new'] == 19
    assert any('Добавить в бой' in b.text()
               for b in window.scroll.widget().findChildren(QPushButton))


def test_la06_back_to_late_selection_keeps_quantity_and_roll(window):
    start(window)
    window._selection_npc_spins['npc:goblin'].setValue(4)
    window._selection_changed('player:hero-new', True)
    window._to_late_initiative()
    window._player_roll_changed('player:hero-new', 17)
    window._to_late_selection()
    assert window._selection_npc_spins['npc:goblin'].value() == 4
    assert selected_label(window) == 'Выбрано: 5'
    window._to_late_initiative()
    assert window.rolls['player:hero-new'] == 17


def test_la07_player_is_added_to_existing_battle_not_new_one(window, monkeypatch):
    start(window)
    window._selection_changed('player:hero-new', True)
    window._player_roll_changed('player:hero-new', 19)
    window._to_late_initiative()
    calls = []
    updated = copy.deepcopy(window.current)
    updated['combatants'].append({
        'id': 'new-1', 'name': 'Подкрепление', 'character_id': 'hero-new',
        'monster_template_id': None, 'is_npc': False, 'current_hp': 25,
        'max_hp': 25, 'total_initiative': 21, 'turn_order': None,
        'is_defeated': False,
    })
    monkeypatch.setattr(window.api, 'add_character',
                        lambda eid, cid, roll: calls.append((eid, cid, roll)) or copy.deepcopy(updated))
    monkeypatch.setattr(window.api, 'encounter', lambda eid: copy.deepcopy(updated))
    monkeypatch.setattr(window.api, 'create_encounter',
                        lambda *args: pytest.fail('A new encounter must not be created'))
    monkeypatch.setattr(window.api, 'roll_initiative',
                        lambda *args: pytest.fail('Existing initiative must not be rerolled'))
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    window.add_late_combatants()
    assert calls == [('live-encounter', 'hero-new', 19)]
    assert window.battle_stage == 'combat'
    assert window.current['current_round'] == 3
    assert window.current['active_combatant_id'] == 'old-1'
    assert window.current['combatants'][-1]['turn_order'] is None
    assert 'со следующего раунда' in ' '.join(
        b.text() for b in window.scroll.widget().findChildren(QPushButton))


def test_la08_late_goblin_copies_get_unique_names(window, monkeypatch):
    start(window)
    window._selection_npc_spins['npc:goblin'].setValue(3)
    sent = []
    monkeypatch.setattr(window.api, 'add_monster',
                        lambda eid, tid, custom_name=None: sent.append((eid, tid, custom_name)) or window.current)
    monkeypatch.setattr(window.api, 'encounter', lambda eid: window.current)
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    window.add_late_combatants()
    assert sent == [
        ('live-encounter', 'goblin', 'Гоблин 3'),
        ('live-encounter', 'goblin', 'Гоблин 4'),
        ('live-encounter', 'goblin', 'Гоблин 5'),
    ]
    assert len(window.monsters) == 2, 'Do not clone template in the library'


def test_la09_new_single_npc_preserves_old_api_payload(window, monkeypatch):
    start(window)
    window._selection_npc_spins['npc:orc'].setValue(1)
    sent = []
    def add_monster(eid, tid):
        sent.append((eid, tid))
        return window.current
    monkeypatch.setattr(window.api, 'add_monster', add_monster)
    monkeypatch.setattr(window.api, 'encounter', lambda eid: window.current)
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    window.add_late_combatants()
    assert sent == [('live-encounter', 'orc')]


def test_la10_going_back_from_late_initiative_does_not_create_new_battle(window):
    start(window)
    window._selection_changed('player:hero-new', True)
    window._to_late_initiative()
    window._to_late_selection()
    assert window.battle_stage == 'late_select'
    assert window.current is not None
    window._cancel_late_add()
    assert window.battle_stage == 'combat'


def test_la11_empty_selection_does_not_submit(window, monkeypatch):
    start(window)
    assert not window._selection_next_button.isEnabled()
    monkeypatch.setattr(window, 'perform', lambda *args, **kwargs: pytest.fail('No POST expected'))
    window.add_late_combatants()
    assert window.battle_stage == 'late_select'


def test_la12_not_allowed_outside_active_encounter(window):
    window.current['status'] = 'completed'
    window.render_combat()
    assert window.scroll.widget().findChild(QPushButton, 'addDuringCombat') is None
    window.open_late_selection()
    assert window.battle_stage == 'combat'


def test_la13_partial_failure_returns_to_battle_and_explains(window, monkeypatch):
    start(window)
    window._selection_npc_spins['npc:goblin'].setValue(2)
    counter = []
    def flaky(eid, tid, custom_name=None):
        counter.append(custom_name)
        if len(counter) == 2:
            raise RuntimeError('Сбой второго добавления')
        return window.current
    monkeypatch.setattr(window.api, 'add_monster', flaky)
    monkeypatch.setattr(window.api, 'encounter', lambda eid: window.current)
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    messages = []
    monkeypatch.setattr(QMessageBox, 'warning', lambda parent, title, text: messages.append((title, text)))
    window.add_late_combatants()
    assert counter == ['Гоблин 3', 'Гоблин 4']
    assert window.battle_stage == 'combat'
    assert len(messages) == 1
    assert 'Добавлено участников: 1' in messages[0][1]


def test_la14_new_battle_still_clears_old_selection(window):
    start(window)
    window._selection_npc_spins['npc:goblin'].setValue(3)
    window.start_selection()
    assert window.battle_stage == 'select'
    assert window.current is None
    assert not window.selected
    assert not window.npc_counts


def test_la15_add_button_not_available_on_initial_selection(window):
    window.start_selection()
    assert window.scroll.widget().findChild(QPushButton, 'addDuringCombat') is None
