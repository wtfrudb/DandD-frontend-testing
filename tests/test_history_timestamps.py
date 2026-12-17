r"""BUG-021: consistent local history timestamps, including SQLite UTC without TZ.

Run in FrontDD-main:
    .\.venv\Scripts\python.exe -m pytest -v tests/test_history_timestamps.py

No running Backend is required. The timezone is fixed for deterministic tests.
"""
from __future__ import annotations
import os
import sys
from pathlib import Path
from datetime import datetime, timedelta, timezone

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QLabel
import main
from main import MainWindow, format_history_datetime

PLUS_THREE = timezone(timedelta(hours=3))


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-history-timestamp-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    yield win
    win.close()
    app.processEvents()


@pytest.fixture
def local_time(monkeypatch):
    original = main.format_history_datetime
    monkeypatch.setattr(main, 'format_history_datetime',
                        lambda raw: original(raw, local_tz=PLUS_THREE))


def all_labels(win):
    return [item.text() for item in win.scroll.widget().findChildren(QLabel)]


def completed_encounter(**kwargs):
    data = {
        'id': 'e-history-1', 'title': 'Битва 17.12.2026 01:55',
        'status': 'completed', 'current_round': 3,
        'combatants': [],
        'created_at': '2026-12-16T22:55:00',
        'finished_at': '2026-12-16T23:50:00+00:00',
    }
    data.update(kwargs)
    return data


def test_ht01_utc_z_timestamp_converts_across_calendar_day():
    assert format_history_datetime('2026-12-16T23:50:00Z', local_tz=PLUS_THREE) == '17.12.2026 02:50'


def test_ht02_naive_sqlite_timestamp_is_utc_not_local():
    assert format_history_datetime('2026-12-16T23:50:00', local_tz=PLUS_THREE) == '17.12.2026 02:50'


def test_ht03_explicit_timezone_offset_is_honored():
    assert format_history_datetime('2026-12-17T04:50:00+05:00', local_tz=PLUS_THREE) == '17.12.2026 02:50'


def test_ht04_fractional_seconds_do_not_leak_into_display():
    assert format_history_datetime('2026-12-16T23:50:00.901234+00:00', local_tz=PLUS_THREE) == '17.12.2026 02:50'


def test_ht05_older_dates_and_negative_offsets_are_handled():
    tz_minus_five = timezone(timedelta(hours=-5))
    assert format_history_datetime('2026-12-17T02:30:00Z', local_tz=tz_minus_five) == '16.12.2026 21:30'


def test_ht06_no_date_or_invalid_value_does_not_crash():
    assert format_history_datetime(None, local_tz=PLUS_THREE) == '—'
    assert format_history_datetime('', local_tz=PLUS_THREE) == '—'
    assert format_history_datetime('nonsense', local_tz=PLUS_THREE) == '—'


def test_ht07_python_datetime_input_is_supported():
    utc_date = datetime(2026, 12, 16, 23, 50, tzinfo=timezone.utc)
    assert format_history_datetime(utc_date, local_tz=PLUS_THREE) == '17.12.2026 02:50'


def test_ht08_history_cards_show_both_created_and_finished_in_local_time(window, local_time):
    window.encounters = [completed_encounter()]
    window.render_history()
    texts = all_labels(window)
    assert 'Создан: 17.12.2026 01:55' in texts
    assert 'Завершён: 17.12.2026 02:50' in texts


def test_ht09_details_use_identical_finished_date_and_explicit_labels(window, local_time):
    window.encounters = [completed_encounter()]
    window.history_id = 'e-history-1'
    window.render_history_details()
    texts = all_labels(window)
    assert 'Создан: 17.12.2026 01:55' in texts
    assert any('Завершён: 17.12.2026 02:50' in t and 'Раундов: 3' in t for t in texts)
    assert not any(t.startswith('Дата:') for t in texts)


def test_ht10_created_and_finished_different_days_are_labeled(window, local_time):
    window.encounters = [completed_encounter(
        title='Битва 17.12.2026 10:00',
        created_at='2026-12-17T07:00:00Z',
        finished_at='2026-12-18T02:00:00Z',
    )]
    window.render_history()
    texts = all_labels(window)
    assert 'Создан: 17.12.2026 10:00' in texts
    assert 'Завершён: 18.12.2026 05:00' in texts


def test_ht11_missing_finished_time_in_legacy_record_is_safe(window, local_time):
    window.encounters = [completed_encounter(finished_at=None, created_at=None)]
    window.render_history()
    texts = all_labels(window)
    assert 'Создан: —' in texts
    assert 'Завершён: —' in texts
