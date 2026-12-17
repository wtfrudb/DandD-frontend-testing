"""BUG-017/018/019: explicit number controls and legible Russian-language dialogs.

From FrontDD-main:
    .\\.venv\\Scripts\\python.exe -m pytest -v tests/test_ui_controls_dialogs.py

These offscreen GUI tests do not require a running Backend or modify user data.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import (
    QApplication, QAbstractSpinBox, QDialog, QLabel, QMessageBox, QPushButton, QSpinBox,
)
import main
from main import MainWindow, HpChangeDialog, number_stepper, confirm_action
from theme import STYLE


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-controls-tests'])


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    yield win
    win.close()
    app.processEvents()


def test_ui01_stepper_buttons_visible_and_arrows_hidden(app):
    widget, spin = number_stepper(0, 5, 2)
    assert spin.buttonSymbols() == QAbstractSpinBox.ButtonSymbols.NoButtons
    assert widget.findChild(QPushButton, 'stepperMinus').text() == '−'
    assert widget.findChild(QPushButton, 'stepperPlus').text() == '+'
    assert widget.findChild(QPushButton, 'stepperMinus').toolTip()
    assert widget.findChild(QPushButton, 'stepperPlus').toolTip()
    widget.close()


def test_ui02_buttons_step_and_disable_at_bounds(app):
    widget, spin = number_stepper(1, 3, 2)
    minus = widget.findChild(QPushButton, 'stepperMinus')
    plus = widget.findChild(QPushButton, 'stepperPlus')
    assert minus.isEnabled() and plus.isEnabled()
    plus.click()
    assert spin.value() == 3 and not plus.isEnabled()
    minus.click()
    minus.click()
    assert spin.value() == 1 and not minus.isEnabled()
    assert plus.isEnabled()
    widget.close()


def test_ui03_keyboard_entry_and_suffix_remain_supported(app):
    widget, spin = number_stepper(0, 99, 0, suffix=' шт.', object_name='npcQuantity')
    values = []
    spin.valueChanged.connect(values.append)
    spin.setValue(23)
    assert values == [23]
    assert spin.suffix() == ' шт.'
    assert spin.objectName() == 'npcQuantity'
    assert spin.value() == 23
    widget.close()


def test_ui04_character_form_uses_steppers(window):
    window.create_form()
    form = window.scroll.widget()
    spins = form.findChildren(QSpinBox)
    assert len(spins) == 2
    assert {spin.objectName() for spin in spins} == {'modifierInput', 'maxHpInput'}
    assert all(spin.buttonSymbols() == QAbstractSpinBox.ButtonSymbols.NoButtons for spin in spins)
    assert len(form.findChildren(QPushButton, 'stepperMinus')) == 2
    assert len(form.findChildren(QPushButton, 'stepperPlus')) == 2


def test_ui05_npc_quantity_buttons_update_selection(window):
    window.characters = [{'id': 'p', 'name': 'Игрок', 'initiative_modifier': 2, 'max_hp': 20}]
    window.monsters = [{'id': 'g', 'name': 'Гоблин', 'initiative_modifier': 1, 'max_hp': 12}]
    window.tab = 'battle'
    window.start_selection()
    spin = window._selection_npc_spins['npc:g']
    stepper = spin.parentWidget()
    plus = stepper.findChild(QPushButton, 'stepperPlus')
    minus = stepper.findChild(QPushButton, 'stepperMinus')
    plus.click()
    plus.click()
    assert spin.value() == 2
    assert window.npc_counts['npc:g'] == 2
    minus.click()
    assert window.npc_counts['npc:g'] == 1


def test_ui06_initiative_d20_stepper_keeps_valid_roll(window):
    window.characters = [{'id': 'p', 'name': 'Игрок', 'initiative_modifier': 5, 'max_hp': 20}]
    window.tab = 'battle'
    window.start_selection()
    window._selection_changed('player:p', True)
    window._to_initiative()
    spin = window.scroll.widget().findChild(QSpinBox, 'initiativeD20')
    assert spin is not None and (spin.minimum(), spin.maximum()) == (1, 20)
    spin.parentWidget().findChild(QPushButton, 'stepperPlus').click()
    assert spin.value() == 11
    assert window.rolls['player:p'] == 11


def test_ui07_tie_breaker_uses_raw_d20_stepper(window):
    window.tab = 'battle'
    window.current = {
        'id': 'e', 'status': 'in_progress', 'initiative_ties': [[
            {'id': 'p1', 'name': 'Герой', 'is_npc': False, 'total_initiative': 14},
            {'id': 'p2', 'name': 'Лучник', 'is_npc': False, 'total_initiative': 14},
        ]],
        'combatants': [],
    }
    window.battle_stage = 'ties'
    window.render()
    spins = window.scroll.widget().findChildren(QSpinBox, 'tieD20')
    assert len(spins) == 2
    assert all(s.minimum() == 1 and s.maximum() == 20 for s in spins)
    spins[0].parentWidget().findChild(QPushButton, 'stepperPlus').click()
    assert window.tie_rolls['p1'] == 11


@pytest.mark.parametrize('sign,title,action', [
    (-1, 'Урон', 'Нанести урон'),
    (1, 'Исцеление', 'Исцелить'),
])
def test_ui08_hp_dialog_readable_controls(window, sign, title, action):
    dialog = HpChangeDialog(window, sign)
    assert dialog.objectName() == 'hpChangeDialog'
    assert dialog.windowTitle() == title
    assert dialog.amount.objectName() == 'hpAmount'
    assert (dialog.amount.minimum(), dialog.amount.maximum()) == (1, 100000)
    assert dialog.findChild(QPushButton, 'stepperMinus') is not None
    assert dialog.findChild(QPushButton, 'stepperPlus') is not None
    assert any(btn.text() == action for btn in dialog.findChildren(QPushButton))
    assert any(btn.text() == 'Отмена' for btn in dialog.findChildren(QPushButton))
    dialog.close()


def test_ui09_cancel_hp_dialog_does_not_send_request(window, monkeypatch):
    window.current = {'id': 'enc'}
    monkeypatch.setattr(HpChangeDialog, 'exec', lambda self: QDialog.DialogCode.Rejected)
    monkeypatch.setattr(window, 'perform', lambda *args, **kwargs: pytest.fail('No API call on cancel'))
    window.change_hp('combatant', -1)


@pytest.mark.parametrize('sign,expected', [(-1, -7), (1, 7)])
def test_ui10_hp_dialog_applies_signed_amount(window, monkeypatch, sign, expected):
    window.current = {'id': 'enc'}
    sent = []
    def fake_exec(self):
        self.amount.setValue(7)
        return QDialog.DialogCode.Accepted
    monkeypatch.setattr(HpChangeDialog, 'exec', fake_exec)
    monkeypatch.setattr(window.api, 'update_hp', lambda eid, cid, val: sent.append((eid, cid, val)) or {})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kwargs: on_ok(work()))
    monkeypatch.setattr(window, '_accept_encounter', lambda result: None)
    window.change_hp('combatant', sign)
    assert sent == [('enc', 'combatant', expected)]


def test_ui11_confirmation_has_russian_actions(window, monkeypatch):
    seen = []
    def fake_exec(self):
        captions = [b.text() for b in self.buttons()]
        seen.extend(captions)
        assert self.defaultButton().text() == 'Отмена'
        # Simulate the user's decision, without opening a modal dialog.
        next(b for b in self.buttons() if b.text() == 'Отмена').click()
        return 0
    monkeypatch.setattr(QMessageBox, 'exec', fake_exec)
    assert confirm_action(window, 'Тест', 'Подтвердить?', 'Удалить') is False
    assert 'Удалить' in seen and 'Отмена' in seen
    assert 'Yes' not in seen and 'No' not in seen


def test_ui12_cancel_delete_keeps_library_record(window, monkeypatch):
    monkeypatch.setattr(main, 'confirm_action', lambda *args: False)
    monkeypatch.setattr(window, 'perform', lambda *args, **kwargs: pytest.fail('Cancel must not delete'))
    window.delete_template('player', {'id': 'p', 'name': 'Герой'})


def test_ui13_delete_confirmation_uses_explicit_action(window, monkeypatch):
    calls = []
    monkeypatch.setattr(main, 'confirm_action', lambda *args: calls.append(args) or False)
    window.delete_template('npc', {'id': 'g', 'name': 'Гоблин'})
    assert calls[0][-1] == 'Удалить'


def test_ui14_finish_confirmation_and_cancel(window, monkeypatch):
    window.current = {'id': 'enc'}
    calls = []
    monkeypatch.setattr(main, 'confirm_action', lambda *args: calls.append(args) or False)
    monkeypatch.setattr(window, 'perform', lambda *args, **kwargs: pytest.fail('Cancel must not finish'))
    window.finish_battle()
    assert calls[0][-1] == 'Завершить бой'


def test_ui15_dialogs_have_explicit_light_theme():
    assert 'QDialog, QInputDialog, QMessageBox' in STYLE
    assert 'QDialog QLabel, QMessageBox QLabel' in STYLE
    assert 'QPushButton#stepperMinus' in STYLE
    assert 'QPushButton#stepperPlus' in STYLE


def test_ui16_npc_remove_updates_button_state_even_with_blocked_signals(window):
    window.monsters = [{'id': 'g', 'name': 'Гоблин', 'initiative_modifier': 1, 'max_hp': 12}]
    window.tab = 'battle'
    window.start_selection()
    spin = window._selection_npc_spins['npc:g']
    spin.setValue(3)
    minus = spin.parentWidget().findChild(QPushButton, 'stepperMinus')
    assert minus.isEnabled()
    # Removing the NPC uses blockSignals internally, but the button must reset.
    window._selection_changed('npc:g', False)
    assert spin.value() == 0
    assert not minus.isEnabled()
    assert spin.parentWidget().findChild(QPushButton, 'stepperPlus').isEnabled()
