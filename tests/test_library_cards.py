"""Visual structure tests for compact library cards; no live Backend needed.
Run from FrontDD-main: python -m pytest -v tests/test_library_cards.py
"""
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
    return QApplication.instance() or QApplication(['dnd-library-tests'])

@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    yield win
    win.close()
    app.processEvents()

def make_data(name='Тьяна', description=''):
    return {'id': name, 'name': name, 'initiative_modifier': 3,
            'max_hp': 20, 'description': description}

def find_preview(card):
    matches = card.findChildren(QLabel, 'libraryDescriptionPreview')
    assert len(matches) == 1
    return matches[0]

def test_lc01_same_card_size_with_short_and_long_descriptions(window):
    short = window.library_card('player', make_data(description='Храбрый эльф'))
    long = window.library_card('player', make_data(description='Очень долгий рассказ ' * 60))
    empty = window.library_card('npc', make_data(description=''))
    assert short.size() == long.size() == empty.size()
    assert short.width() == 225 and short.height() == 224
    assert find_preview(short).height() == find_preview(long).height() == 55

def test_lc02_long_description_has_three_lines_ellipsis_and_tooltip(window):
    original = 'Слишком длинное описание персонажа ' * 70
    card = window.library_card('player', make_data(description=original))
    preview = find_preview(card)
    assert len(preview.text().splitlines()) <= 3
    assert preview.text().endswith('…')
    assert preview.toolTip() == original

def test_lc03_unbroken_text_is_truncated_without_widening_card(window):
    original = 'абвгд' * 100
    card = window.library_card('npc', make_data(description=original))
    preview = find_preview(card)
    assert card.width() == 225
    assert len(preview.text().splitlines()) <= 3
    assert preview.text().endswith('…')

def test_lc04_no_dummy_portrait_and_edit_buttons_preserved(window):
    card = window.library_card('npc', make_data(description='Охраняет ворота'))
    labels = card.findChildren(QLabel)
    assert len(labels) == 4  # name, stats, description heading, preview
    assert any('Охраняет' in item.text() for item in labels)
    assert len([btn for btn in card.findChildren(__import__('PySide6.QtWidgets', fromlist=['QPushButton']).QPushButton)]) == 2

def test_lc05_empty_description_is_clear(window):
    card = window.library_card('player', make_data(description=''))
    assert find_preview(card).text() == 'Описание не добавлено'
