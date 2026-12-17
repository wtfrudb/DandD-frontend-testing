"""One-time finished screen and the battle landing page.

Run from FrontDD-main:
    .\\.venv\\Scripts\\python.exe -m pytest -v tests/test_battle_home_navigation.py
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QDialog

from main import MainWindow, ActiveBattleChoiceDialog


def finished_battle():
    return {
        'id': 'e-complete', 'title': 'Завершённый бой', 'status': 'completed',
        'current_round': 3, 'active_combatant_id': None,
        'initiative_ties': [], 'combatants': [],
    }


def active_battle():
    return {
        'id': 'e-active', 'title': 'Ещё не закончился', 'status': 'in_progress',
        'current_round': 2, 'active_combatant_id': None,
        'initiative_ties': [], 'combatants': [],
    }


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-battle-navigation-tests'])


@pytest.fixture
def window(app, monkeypatch):
    # No HTTP request, DB, or Backend is necessary for navigation testing.
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.show()
    win.show_tab('battle')
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def _finished_text_present(win):
    return any('Бой завершён!' in obj.text()
               for obj in win.scroll.widget().findChildren(QLabel))


def _complete_now(win):
    encounter = finished_battle()
    win._accept_encounter(encounter)
    return encounter


def test_bn01_completion_immediately_shows_one_time_result(window):
    encounter = _complete_now(window)
    assert window.tab == 'battle'
    assert window.battle_stage == 'finished'
    assert window.current['id'] == encounter['id']
    assert _finished_text_present(window)
    assert window.scroll.widget().findChild(QPushButton, 'finishedToHistory')
    assert window.scroll.widget().findChild(QPushButton, 'finishedNewBattle')


def test_bn02_leaving_finished_for_library_dismisses_result(window):
    _complete_now(window)
    window.show_tab('library')
    assert window.tab == 'library'
    assert window.battle_stage == 'home'
    assert window.current is None
    window.show_tab('battle')
    assert window.battle_stage == 'home'
    assert not _finished_text_present(window)
    assert window.scroll.widget().findChild(QPushButton, 'battleHomeStart')


def test_bn03_leaving_finished_for_history_dismisses_result(window):
    encounter = _complete_now(window)
    window.show_tab('history')
    assert window.battle_stage == 'home'
    assert window.current is None
    assert any(e['id'] == encounter['id'] for e in window.encounters)
    window.show_tab('battle')
    assert window.battle_stage == 'home'
    assert window.scroll.widget().findChild(QPushButton, 'battleHomeStart')


def test_bn04_finished_history_button_uses_normal_navigation(window):
    _complete_now(window)
    go = window.scroll.widget().findChild(QPushButton, 'finishedToHistory')
    go.click()
    assert window.tab == 'history'
    assert window.battle_stage == 'home'
    window.show_tab('battle')
    assert window.scroll.widget().findChild(QPushButton, 'battleHomeStart')


def test_bn05_home_has_no_redundant_history_button(window):
    home = window.scroll.widget()
    assert home.findChild(QPushButton, 'battleHomeStart')
    assert not any(b.text() == 'Открыть из истории'
                   for b in home.findChildren(QPushButton))
    assert 'history' in window.navs
    window.show_tab('history')
    assert window.tab == 'history'


def test_bn06_unfinished_battle_still_prompts_before_new_battle(window, monkeypatch):
    window.current = None
    window.encounters = [active_battle()]
    window.battle_stage = 'home'
    window.render()
    assert window.scroll.widget().findChild(QPushButton, 'battleHomeResume')
    called = []

    def reject_choice(self):
        called.append(True)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec', reject_choice)
    window.scroll.widget().findChild(QPushButton, 'battleHomeStart').click()
    assert called == [True]
    assert window.battle_stage == 'home'
    assert window.encounters[0]['status'] == 'in_progress'


def test_bn07_finished_battle_does_not_trigger_active_warning(window, monkeypatch):
    _complete_now(window)
    window.show_tab('library')
    window.show_tab('battle')
    monkeypatch.setattr(ActiveBattleChoiceDialog, 'exec',
                        lambda self: pytest.fail('A completed battle is not active'))
    window.start_selection()
    assert window.battle_stage == 'select'


def test_bn08_switching_away_from_live_battle_does_not_discard_it(window):
    window.current = active_battle()
    window.encounters = [window.current]
    window.battle_stage = 'combat'
    window.render()
    window.show_tab('library')
    window.show_tab('battle')
    assert window.battle_stage == 'combat'
    assert window.current['id'] == 'e-active'


def test_bn09_new_battle_button_on_result_still_works(window):
    _complete_now(window)
    new = window.scroll.widget().findChild(QPushButton, 'finishedNewBattle')
    new.click()
    assert window.battle_stage == 'select'
    assert window.current is None
