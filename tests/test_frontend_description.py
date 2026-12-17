"""Tests for the optional description on player and NPC library forms.

Run from the FrontDD-main directory:
    python -m pytest -v tests/test_frontend_description.py

Requires PySide6. No running Backend or network connection is necessary.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton, QPlainTextEdit, QLineEdit, QSpinBox
from main import MainWindow


@pytest.fixture(scope='session')
def app():
    instance = QApplication.instance()
    return instance if instance is not None else QApplication(['dnd-description-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    yield win
    win.close()
    app.processEvents()


def description_field(win):
    fields = win.scroll.widget().findChildren(QPlainTextEdit)
    assert len(fields) == 1, 'Expected exactly one description input'
    assert fields[0].objectName() == 'characterDescription'
    return fields[0]


def test_fd01_create_player_form_has_description(window):
    window.create_form()
    assert 'Описание' in [item.text() for item in window.scroll.widget().findChildren(QLabel)]
    field = description_field(window)
    assert field.toPlainText() == ''
    assert 'необязательно' in field.placeholderText()


def test_fd02_create_npc_form_has_description(window):
    window.create_form()
    window._choose_kind('npc')
    assert 'Описание' in [item.text() for item in window.scroll.widget().findChildren(QLabel)]
    assert description_field(window).toPlainText() == ''


@pytest.mark.parametrize('kind,description', [
    ('player', 'Эльф-разбойник\nБоится драконов.'),
    ('npc', 'Орк-стражник\nОхраняет ворота.'),
])
def test_fd03_edit_form_shows_existing_description(window, kind, description):
    window.open_edit(kind, {
        'id': f'{kind}-1', 'name': 'Тестовый', 'initiative_modifier': 3,
        'max_hp': 27, 'description': description,
    })
    assert description_field(window).toPlainText() == description


@pytest.mark.parametrize('kind', ['player', 'npc'])
def test_fd04_description_sent_on_creation(window, monkeypatch, kind):
    payloads = []
    monkeypatch.setattr(window.api, 'create_character', lambda body: payloads.append(body) or {'id': 'new'} )
    monkeypatch.setattr(window.api, 'create_monster', lambda body: payloads.append(body) or {'id': 'new'} )
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    monkeypatch.setattr(window, '_after_library_change', lambda: None)
    window.create_form()
    window._choose_kind(kind)
    description_field(window).setPlainText('Детали\nВторая строка')
    form = window.scroll.widget()
    form.findChildren(QLineEdit)[0].setText('Тестовый')
    spins = form.findChildren(QSpinBox)
    spins[0].setValue(2)
    spins[1].setValue(20)
    [btn for btn in form.findChildren(QPushButton) if btn.text() == 'Создать'][0].click()
    assert payloads == [{
        'name': 'Тестовый', 'initiative_modifier': 2, 'max_hp': 20,
        'description': 'Детали\nВторая строка', 'type': kind,
    }]


@pytest.mark.parametrize('kind', ['player', 'npc'])
def test_fd05_description_can_be_cleared_on_edit(window, monkeypatch, kind):
    updated = []
    monkeypatch.setattr(window.api, 'update_character', lambda cid, body: updated.append((cid, body)) or {'id': cid})
    monkeypatch.setattr(window.api, 'update_monster', lambda mid, body: updated.append((mid, body)) or {'id': mid})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: on_ok(work()))
    monkeypatch.setattr(window, '_after_library_change', lambda: None)
    window.open_edit(kind, {
        'id': f'{kind}-2', 'name': 'Тестовый', 'initiative_modifier': -1,
        'max_hp': 10, 'description': 'Старый текст',
    })
    description_field(window).clear()
    form = window.scroll.widget()
    [btn for btn in form.findChildren(QPushButton) if btn.text() == 'Сохранить'][0].click()
    assert updated[0][0] == f'{kind}-2'
    assert updated[0][1]['description'] == ''


def test_fd06_old_records_with_no_description_open(window):
    window.open_edit('player', {
        'id': 'old', 'name': 'Старый', 'initiative_modifier': 0, 'max_hp': 10,
    })
    assert description_field(window).toPlainText() == ''


def test_fd07_library_card_displays_description(window):
    # The compact card wraps text into lines based on font metrics; the two
    # first words may not be contiguous in QLabel.text() at every Windows DPI.
    full_text = 'Потрепанный плащ и ржавый меч'
    card = window.library_card('npc', {
        'id': 'g1', 'name': 'Гоблин', 'max_hp': 6,
        'initiative_modifier': 1, 'description': full_text,
    })
    previews = card.findChildren(QLabel, 'libraryDescriptionPreview')
    assert len(previews) == 1
    preview = previews[0]
    assert preview.text().startswith('Потр')
    assert preview.toolTip() == full_text
