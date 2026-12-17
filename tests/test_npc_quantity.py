"""Frontend: multiple independent combatants from a single NPC template.

Run from FrontDD-main:
    python -m pytest -v tests/test_npc_quantity.py
No live API or external database is used by these GUI contract tests.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QCheckBox, QLabel, QPushButton, QSpinBox
from api import ApiClient
from main import MainWindow


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-npc-count-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.characters = [
        {'id': 'hero-uuid', 'name': 'Элларин', 'type': 'player', 'initiative_modifier': 3, 'max_hp': 30},
    ]
    win.monsters = [
        {'id': 'goblin-uuid', 'name': 'Гоблин', 'type': 'npc', 'initiative_modifier': 2, 'max_hp': 12},
        {'id': 'orc-uuid', 'name': 'Орк', 'type': 'npc', 'initiative_modifier': -1, 'max_hp': 23},
    ]
    win.tab = 'battle'
    win.start_selection()
    yield win
    win.close()
    app.processEvents()


def goblin_spin(window):
    return window._selection_npc_spins['npc:goblin-uuid']


def summary(window):
    return window.scroll.widget().findChild(QLabel, 'selectedParticipantCount').text()


def test_nq01_every_npc_has_its_own_quantity_control(window):
    assert len(window._selection_npc_spins) == 2
    assert all(spin.objectName() == 'npcQuantity'
               for spin in window._selection_npc_spins.values())
    assert all(spin.minimum() == 0 and spin.maximum() == 99
               for spin in window._selection_npc_spins.values())
    assert goblin_spin(window).value() == 0
    assert window._selection_next_button.isEnabled() is False


def test_nq02_three_goblins_count_as_three_participants(window):
    spin = goblin_spin(window)
    spin.setValue(3)
    assert window.npc_counts == {'npc:goblin-uuid': 3}
    assert window.selected == {'npc:goblin-uuid'}
    assert summary(window) == 'Выбрано: 3'
    assert window._selection_next_button.isEnabled()
    assert spin is goblin_spin(window), 'Changing quantity must not rebuild/destroy the spinbox'
    assert any('Гоблин × 3' in w.text() for w in window.scroll.widget().findChildren(QLabel))


def test_nq03_changing_npc_count_to_zero_removes_it(window):
    goblin_spin(window).setValue(5)
    goblin_spin(window).setValue(0)
    assert not window.selected
    assert not window.npc_counts
    assert summary(window) == 'Выбрано: 0'
    assert not window._selection_next_button.isEnabled()


def test_nq04_players_still_have_checkbox_and_exactly_one_copy(window):
    checks = window.scroll.widget().findChildren(QCheckBox)
    assert len(checks) == 1, 'Quantity control should replace checkbox for bestiary NPCs'
    checks[0].setChecked(True)
    goblin_spin(window).setValue(3)
    assert summary(window) == 'Выбрано: 4'
    assert [(kind, item['name'], count) for kind, item, count in window._selected_templates()] == [
        ('player', 'Элларин', 1), ('npc', 'Гоблин', 3),
    ]


def test_nq05_go_back_from_initiative_keeps_quantity(window):
    goblin_spin(window).setValue(4)
    window._to_initiative()
    assert any('Гоблин × 4' in w.text() for w in window.scroll.widget().findChildren(QLabel))
    window._to_selection()
    assert goblin_spin(window).value() == 4
    assert summary(window) == 'Выбрано: 4'


def test_nq06_remove_button_clears_quantity_and_spinner(window):
    goblin_spin(window).setValue(3)
    buttons = window.scroll.widget().findChildren(QPushButton, 'removeSelectedParticipant')
    assert len(buttons) == 1
    buttons[0].click()
    assert goblin_spin(window).value() == 0
    assert not window.selected
    assert summary(window) == 'Выбрано: 0'


def test_nq07_generate_three_separate_goblins_without_library_copies(window, monkeypatch):
    goblin_spin(window).setValue(3)
    operations = []
    monkeypatch.setattr(window.api, 'create_encounter',
                        lambda name: operations.append(('create', name)) or {'id': 'enc-1'})
    monkeypatch.setattr(window.api, 'add_monster',
                        lambda eid, tid, custom_name=None: operations.append(('npc', eid, tid, custom_name)))
    monkeypatch.setattr(window.api, 'roll_initiative',
                        lambda eid: operations.append(('initiative', eid)) or {'id': eid})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    monkeypatch.setattr(window, '_accept_encounter', lambda enc: None)
    window.generate_encounter()
    assert operations[1:-1] == [
        ('npc', 'enc-1', 'goblin-uuid', 'Гоблин 1'),
        ('npc', 'enc-1', 'goblin-uuid', 'Гоблин 2'),
        ('npc', 'enc-1', 'goblin-uuid', 'Гоблин 3'),
    ]
    assert operations[-1] == ('initiative', 'enc-1')
    assert len(window.monsters) == 2  # no extra copies in library


def test_nq08_single_npc_keeps_old_api_signature(window, monkeypatch):
    goblin_spin(window).setValue(1)
    calls = []
    monkeypatch.setattr(window.api, 'create_encounter', lambda name: {'id': 'enc-1'})
    monkeypatch.setattr(window.api, 'add_monster',
                        lambda eid, tid: calls.append((eid, tid)))
    monkeypatch.setattr(window.api, 'roll_initiative', lambda eid: {'id': eid})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    monkeypatch.setattr(window, '_accept_encounter', lambda enc: None)
    window.generate_encounter()
    assert calls == [('enc-1', 'goblin-uuid')]


def test_nq09_reset_for_new_battle_clears_old_counts(window):
    goblin_spin(window).setValue(3)
    window.start_selection()
    assert window.selected == set()
    assert window.npc_counts == {}
    assert goblin_spin(window).value() == 0


def test_nq10_mixed_party_submits_player_once_and_npcs_per_count(window, monkeypatch):
    window._selection_changed('player:hero-uuid', True)
    window._npc_quantity_changed('npc:goblin-uuid', 2)
    window._npc_quantity_changed('npc:orc-uuid', 1)
    window.rolls['player:hero-uuid'] = 17
    calls = []
    monkeypatch.setattr(window.api, 'create_encounter', lambda name: {'id': 'enc-2'})
    monkeypatch.setattr(window.api, 'add_character',
                        lambda eid, cid, roll: calls.append(('player', cid, roll)))
    monkeypatch.setattr(window.api, 'add_monster',
                        lambda eid, mid, custom_name=None: calls.append(('npc', mid, custom_name)))
    monkeypatch.setattr(window.api, 'roll_initiative', lambda eid: {'id': eid})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    monkeypatch.setattr(window, '_accept_encounter', lambda enc: None)
    window.generate_encounter()
    assert calls == [
        ('player', 'hero-uuid', 17),
        ('npc', 'goblin-uuid', 'Гоблин 1'),
        ('npc', 'goblin-uuid', 'Гоблин 2'),
        ('npc', 'orc-uuid', None),
    ]


def test_nq11_api_client_preserves_old_payload_and_supports_custom_name(monkeypatch):
    api = ApiClient('http://localhost:8000')
    calls = []
    monkeypatch.setattr(api, '_request', lambda method, route, body: calls.append((method, route, body)))
    api.add_monster('enc', 'goblin')
    api.add_monster('enc', 'goblin', custom_name='Гоблин 2')
    assert calls == [
        ('POST', '/encounters/enc/combatants/monster', {'monster_template_id': 'goblin'}),
        ('POST', '/encounters/enc/combatants/monster',
         {'monster_template_id': 'goblin', 'custom_name': 'Гоблин 2'}),
    ]
