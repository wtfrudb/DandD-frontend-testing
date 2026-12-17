"""Visual regression tests: battle landing page action buttons."""
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QPushButton
from main import MainWindow
from theme import STYLE


@pytest.fixture(scope='session')
def app():
    instance = QApplication.instance() or QApplication(['dnd-button-style-test'])
    instance.setStyleSheet(STYLE)
    return instance


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.show()
    win.show_tab('battle')
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def _get_style_block(identifier):
    start = 'QPushButton#' + identifier + ' {'
    assert start in STYLE, f'Missing explicitly styled #{identifier} button'
    return STYLE.split(start, 1)[1].split('}', 1)[0]


def test_bs01_start_button_has_visible_gold_background_and_border():
    css = _get_style_block('battleHomeStart')
    assert 'background: #E1BC72' in css
    assert 'border: 1px solid' in css
    assert 'min-height: 35px' in css
    assert 'QPushButton#battleHomeStart:hover' in STYLE


def test_bs02_resume_button_is_outlined_and_has_hover_feedback():
    css = _get_style_block('battleHomeResume')
    assert 'background: transparent' in css
    assert 'border: 1.5px solid' in css
    assert 'min-height: 35px' in css
    assert 'QPushButton#battleHomeResume:hover' in STYLE


def test_bs03_no_active_battle_has_one_large_action_button(window):
    window.encounters = []
    window.battle_stage = 'home'
    window.render()
    page = window.scroll.widget()
    start = page.findChild(QPushButton, 'battleHomeStart')
    assert start is not None and start.isEnabled()
    assert start.width() == 280
    assert page.findChild(QPushButton, 'battleHomeResume') is None


def test_bs04_active_battle_has_two_equal_width_actions(window):
    window.encounters = [{
        'id': 'battle-1', 'status': 'in_progress', 'current_round': 2,
        'combatants': [], 'initiative_ties': [],
    }]
    window.battle_stage = 'home'
    window.render()
    page = window.scroll.widget()
    start = page.findChild(QPushButton, 'battleHomeStart')
    resume = page.findChild(QPushButton, 'battleHomeResume')
    assert start is not None and resume is not None
    assert start.width() == resume.width() == 280
    assert resume.text() == 'Продолжить текущий бой'


def test_bs05_finished_screen_keeps_its_previously_styled_buttons():
    assert 'QPushButton#finishedToHistory' in STYLE
    assert 'QPushButton#finishedNewBattle' in STYLE
    assert 'QPushButton#finishedToHistory, QPushButton#resolveTiesButton,' in STYLE
    assert 'background: transparent' in _get_style_block('finishedNewBattle')
