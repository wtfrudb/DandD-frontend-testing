r"""Guard against button flashes when saving library edits on Windows.

Run from FrontDD-main:
    .\.venv\Scripts\python.exe -m pytest -v tests/test_library_save_flicker.py

No Backend required; uses offscreen Qt and a controlled worker pool.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QPushButton
from main import MainWindow


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-library-flicker-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    yield win
    win.close()
    app.processEvents()


def _pause_workers(window, monkeypatch):
    waiting = []
    monkeypatch.setattr(window.pool, 'start', waiting.append)
    return waiting


def test_flicker01_library_request_keeps_scroll_enabled(window, monkeypatch):
    waiting = _pause_workers(window, monkeypatch)
    window.create_form()
    form = window.scroll.widget()
    steppers = form.findChildren(QPushButton, 'stepperPlus')
    assert len(steppers) == 2
    window.perform(lambda: {'ok': True}, lambda _: None)
    assert len(waiting) == 1
    assert window.scroll.isEnabled(), 'Library should not restyle all steppers on save'
    assert not window._library_busy_shield.isHidden()
    assert all(control.isEnabled() for control in steppers)
    waiting[0].signals.completed.emit()
    assert window._library_busy_shield.isHidden()
    assert window.scroll.isEnabled()


def test_flicker02_busy_request_cannot_be_submitted_twice(window, monkeypatch):
    waiting = _pause_workers(window, monkeypatch)
    window.create_form()
    window.perform(lambda: {'ok': True}, lambda _: None)
    window.perform(lambda: {'ok': True}, lambda _: None)
    assert len(waiting) == 1
    waiting[0].signals.completed.emit()
    assert not window._busy


def test_flicker03_battle_requests_preserve_old_locking(window, monkeypatch):
    waiting = _pause_workers(window, monkeypatch)
    window.tab = 'battle'
    window.render()
    window.perform(lambda: {'ok': True}, lambda _: None)
    assert len(waiting) == 1
    assert not window.scroll.isEnabled(), 'Combat actions should still lock input'
    assert window._library_busy_shield.isHidden()
    waiting[0].signals.completed.emit()
    assert window.scroll.isEnabled()


def test_flicker04_library_busy_shield_covers_viewport(window, monkeypatch):
    waiting = _pause_workers(window, monkeypatch)
    window.perform(lambda: None, lambda _: None)
    assert window._library_busy_shield.geometry() == window.scroll.viewport().rect()
    assert not window._library_busy_shield.isHidden()
    waiting[0].signals.completed.emit()
