"""Frontend library grouping: players first, then NPCs.
Run: .\.venv\Scripts\python.exe -m pytest -v tests/test_library_sections.py
"""
from __future__ import annotations
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import pytest
from PySide6.QtWidgets import QApplication, QLabel
from main import MainWindow

@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-library-section-tests'])

@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.characters = [
        {'id': 'p1', 'name': 'Тьяна', 'max_hp': 20, 'initiative_modifier': 3,
         'description': 'Длинная история ' * 45},
        {'id': 'p2', 'name': 'Астарион', 'max_hp': 32, 'initiative_modifier': 2,
         'description': 'Разбойник'},
    ]
    win.monsters = [
        {'id': 'n1', 'name': 'Гоблин', 'max_hp': 12, 'initiative_modifier': 1,
         'description': 'Воин'},
        {'id': 'n2', 'name': 'Орк', 'max_hp': 25, 'initiative_modifier': 0,
         'description': ''},
    ]
    win.render_library()
    yield win
    win.close()
    app.processEvents()

def section_titles(window):
    return [t.text() for t in window.scroll.widget().findChildren(QLabel,
                                                'librarySectionTitle')]

def group_names(window, kind):
    return [card.property('name') for card in window._library_card_groups[kind]]

def test_ls01_players_above_npcs(window):
    assert section_titles(window) == ['Персонажи', 'NPC']
    assert window._library_sections['player'].parent() is not None
    assert window._library_sections['npc'].parent() is not None

def test_ls02_records_go_to_correct_sections(window):
    assert group_names(window, 'player') == ['Тьяна', 'Астарион']
    assert group_names(window, 'npc') == ['Гоблин', 'Орк']
    assert window._library_grids['player'].count() == 2
    assert window._library_grids['npc'].count() == 2

def test_ls03_player_search_hides_npc_section(window):
    window._search_library('ТЬЯ')
    assert window._library_grids['player'].count() == 1
    assert window._library_grids['npc'].count() == 0
    assert window._library_sections['npc'].isHidden()
    assert not window._library_sections['player'].isHidden()

def test_ls04_npc_search_hides_player_section(window):
    window._search_library('гОб')
    assert window._library_grids['npc'].count() == 1
    assert window._library_grids['player'].count() == 0
    assert window._library_sections['player'].isHidden()
    assert not window._library_sections['npc'].isHidden()

def test_ls05_search_can_show_items_hidden_by_previous_query(window):
    window._search_library('Тьяна')
    window._search_library('Орк')
    assert window._library_grids['player'].count() == 0
    assert window._library_grids['npc'].count() == 1
    window._search_library('')
    assert window._library_grids['player'].count() == 2
    assert window._library_grids['npc'].count() == 2
    assert not window._library_sections['player'].isHidden()
    assert not window._library_sections['npc'].isHidden()

def test_ls06_no_match_shows_message(window):
    window._search_library('нет такого имени')
    assert window._library_grids['player'].count() == 0
    assert window._library_grids['npc'].count() == 0
    assert not window._library_no_results.isHidden()

def test_ls07_reflow_keeps_two_independent_grids(window):
    window.reflow_cards()
    assert window._library_grids['player'] is not window._library_grids['npc']
    assert window._library_grids['player'].count() == 2
    assert window._library_grids['npc'].count() == 2

def test_ls08_long_description_stays_in_fixed_card(window):
    card = window._library_card_groups['player'][0]
    preview = card.findChild(QLabel, 'libraryDescriptionPreview')
    assert card.size().width() == 225
    assert card.size().height() == 224
    assert len(preview.text().splitlines()) <= 3
    assert preview.toolTip() == 'Длинная история ' * 45

def test_ls09_empty_library_keeps_both_headers_and_hints(window):
    window.characters = []
    window.monsters = []
    window.render_library()
    assert section_titles(window) == ['Персонажи', 'NPC']
    assert window._library_grids['player'].count() == 0
    assert window._library_grids['npc'].count() == 0
    assert not window._library_empty_groups['player'].isHidden()
    assert not window._library_empty_groups['npc'].isHidden()
