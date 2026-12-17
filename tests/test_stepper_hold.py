r"""Проверки удержания +/− в числовых полях Frontend.

Запуск из FrontDD-main:
    .\.venv\Scripts\python.exe -m pytest -v tests/test_stepper_hold.py

Используется offscreen Qt; Backend не требуется.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPushButton
from main import number_stepper


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-hold-tests'])


def _stepper(minimum=0, maximum=99, value=5):
    wrapper, spin = number_stepper(minimum, maximum, value)
    wrapper.show()
    QApplication.processEvents()
    minus = wrapper.findChild(QPushButton, 'stepperMinus')
    plus = wrapper.findChild(QPushButton, 'stepperPlus')
    return wrapper, spin, minus, plus


def test_hold01_both_buttons_have_safe_autorepeat_configuration(app):
    widget, _spin, minus, plus = _stepper()
    try:
        for control in (minus, plus):
            assert control.autoRepeat()
            assert 200 <= control.autoRepeatDelay() <= 500
            assert 50 <= control.autoRepeatInterval() <= 150
    finally:
        widget.close()


def test_hold02_short_click_changes_by_exactly_one(app):
    widget, spin, minus, plus = _stepper(value=5)
    try:
        QTest.mouseClick(plus, Qt.MouseButton.LeftButton)
        assert spin.value() == 6
        QTest.mouseClick(minus, Qt.MouseButton.LeftButton)
        assert spin.value() == 5
    finally:
        widget.close()


def test_hold03_press_and_hold_plus_repeats_then_stops(app):
    widget, spin, _minus, plus = _stepper(value=5)
    try:
        QTest.mousePress(plus, Qt.MouseButton.LeftButton)
        QTest.qWait(650)  # Longer than the repeat delay plus several intervals.
        QTest.mouseRelease(plus, Qt.MouseButton.LeftButton)
        assert spin.value() >= 7, 'Удержание + должно увеличивать более чем на один шаг'
        after_release = spin.value()
        QTest.qWait(240)
        assert spin.value() == after_release, 'После отпускания значение должно остановиться'
    finally:
        widget.close()


def test_hold04_press_and_hold_minus_repeats_then_stops(app):
    widget, spin, minus, _plus = _stepper(value=50)
    try:
        QTest.mousePress(minus, Qt.MouseButton.LeftButton)
        QTest.qWait(650)
        QTest.mouseRelease(minus, Qt.MouseButton.LeftButton)
        assert spin.value() <= 48, 'Удержание − должно уменьшать более чем на один шаг'
        after_release = spin.value()
        QTest.qWait(240)
        assert spin.value() == after_release
    finally:
        widget.close()


def test_hold05_buttons_respect_minimum_and_maximum(app):
    widget, spin, minus, plus = _stepper(minimum=1, maximum=3, value=2)
    try:
        QTest.mousePress(plus, Qt.MouseButton.LeftButton)
        QTest.qWait(650)
        QTest.mouseRelease(plus, Qt.MouseButton.LeftButton)
        assert spin.value() == 3
        assert not plus.isEnabled()
        assert minus.isEnabled()
        QTest.mousePress(minus, Qt.MouseButton.LeftButton)
        QTest.qWait(650)
        QTest.mouseRelease(minus, Qt.MouseButton.LeftButton)
        assert spin.value() == 1
        assert not minus.isEnabled()
        assert plus.isEnabled()
    finally:
        widget.close()
