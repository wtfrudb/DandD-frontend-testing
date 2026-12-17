r"""BUG-020/024/025: battle layout, persistent actions and themed completion.

Run from FrontDD-main:
    .\.venv\Scripts\python.exe -m pytest -v tests/test_battle_layout.py

All GUI tests are offscreen and use mock encounter data; no Backend is needed.
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QFrame, QLabel, QPushButton, QDialog
import main
from main import MainWindow, FinishBattleDialog
from theme import STYLE


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-battle-layout-tests'])


def encounter(amount=10):
    combatants = []
    for number in range(amount):
        combatants.append({
            'id': f'unit-{number}',
            'name': f'Участник {number + 1}',
            'is_npc': number > 0,
            'current_hp': 10,
            'max_hp': 20,
            'total_initiative': 20 - number,
            'turn_order': number + 1,
            'is_defeated': False,
        })
    return {
        'id': 'battle-layout-test',
        'title': 'Битва с подкреплением',
        'status': 'in_progress',
        'current_round': 3,
        'active_combatant_id': 'unit-0',
        'combatants': combatants,
        'initiative_ties': [],
    }


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.resize(1000, 620)
    win.show()
    win.tab = 'battle'
    win.current = encounter()
    win.focus_id = 'unit-0'
    win.battle_stage = 'combat'
    win.render()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def test_bl01_footer_outside_scroll_and_visible_in_battle(window):
    footer = window.findChild(QFrame, 'combatFooter')
    assert footer is not None and footer.parentWidget() is window.content_host
    assert not footer.isHidden()
    assert not footer.isAncestorOf(window.scroll)
    assert window.scroll.widget().findChild(QPushButton, 'nextTurnButton') is None
    assert footer.findChild(QPushButton, 'nextTurnButton') is not None
    assert footer.findChild(QPushButton, 'finishBattleButton') is not None


def test_bl02_many_combatants_still_have_always_visible_turn_actions(window, app):
    window.current = encounter(35)
    window.render_combat()
    app.processEvents()
    scrollbar = window.scroll.verticalScrollBar()
    assert scrollbar.maximum() > 0, 'Test must actually be scrollable'
    scrollbar.setValue(scrollbar.maximum())
    app.processEvents()
    assert not window.combat_footer.isHidden()
    assert window.combat_next_button.isVisible()
    assert window.combat_finish_button.isVisible()


def test_bl03_next_turn_keeps_scroll_position(window, app):
    window.current = encounter(35)
    window.render_combat()
    app.processEvents()
    bar = window.scroll.verticalScrollBar()
    assert bar.maximum() > 40
    wanted = max(20, bar.maximum() // 2)
    bar.setValue(wanted)
    updated = copy.deepcopy(window.current)
    updated['active_combatant_id'] = 'unit-2'
    window._accept_encounter(updated)
    app.processEvents()
    assert window.scroll.verticalScrollBar().value() == min(
        wanted, window.scroll.verticalScrollBar().maximum())
    assert window.current['active_combatant_id'] == 'unit-2'
    assert 'Раунд 3' in window.combat_footer_status.text()


def test_bl04_selecting_person_keeps_scroll_position(window, app):
    window.current = encounter(30)
    window.render_combat()
    app.processEvents()
    bar = window.scroll.verticalScrollBar()
    bar.setValue(bar.maximum())
    initial = bar.value()
    window._focus('unit-14')
    app.processEvents()
    assert window.focus_id == 'unit-14'
    assert window.scroll.verticalScrollBar().value() == min(
        initial, window.scroll.verticalScrollBar().maximum())
    assert window.scroll.widget().findChild(QLabel, 'combatSelectedName').text() == 'Участник 15'


def test_bl05_compact_rows_do_not_contain_old_golden_separator_lines(window):
    roster = window.scroll.widget().findChild(QFrame, 'combatRoster')
    assert roster is not None
    rows = roster.findChildren(QFrame, 'combatantRow')
    assert len(rows) == 10
    assert roster.findChildren(QFrame, 'rowLine') == []
    assert len(roster.findChildren(QPushButton, 'combatantSelect')) == 10


def test_bl06_current_combatant_and_waiting_reinforcement_are_distinguishable(window):
    window.current['combatants'][0]['turn_order'] = 1
    window.current['combatants'][3]['turn_order'] = None
    window.render_combat()
    roster = window.scroll.widget().findChild(QFrame, 'combatRoster')
    rows = roster.findChildren(QFrame, 'combatantRow')
    assert sum(bool(row.property('active')) for row in rows) == 1
    assert sum(bool(row.property('waiting')) for row in rows) == 1
    assert any('со следующего раунда' in button.text()
               for button in roster.findChildren(QPushButton, 'combatantSelect'))


def test_bl07_footer_hides_when_switching_to_library(window):
    assert not window.combat_footer.isHidden()
    window.show_tab('library')
    assert window.combat_footer.isHidden()
    assert window.tab == 'library'


def test_bl08_footer_hides_on_tie_breaker_screen(window):
    window.battle_stage = 'ties'
    window.current['initiative_ties'] = [[
        {'id': 'unit-0', 'name': 'Участник 1', 'is_npc': False,
         'total_initiative': 15},
        {'id': 'unit-1', 'name': 'Участник 2', 'is_npc': False,
         'total_initiative': 15},
    ]]
    window.render()
    assert window.combat_footer.isHidden()


def test_bl09_no_footer_for_completed_encounter(window):
    window.current['status'] = 'completed'
    window.render_combat()
    assert window.combat_footer.isHidden()
    assert window.scroll.widget().findChild(QPushButton, 'addDuringCombat') is None


def test_bl10_footer_button_performs_next_turn(window, monkeypatch):
    sent = []
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: sent.append(work))
    monkeypatch.setattr(window.api, 'next_turn', lambda eid: ('next', eid))
    window.combat_next_button.click()
    assert len(sent) == 1
    assert sent[0]() == ('next', 'battle-layout-test')


def test_bl11_finish_dialog_has_readable_russian_actions(window):
    dlg = FinishBattleDialog(window)
    assert dlg.objectName() == 'finishBattleDialog'
    assert dlg.windowTitle() == 'Завершить бой'
    assert dlg.findChild(QLabel, 'finishDialogTitle').text() == 'Завершить сражение?'
    assert dlg.findChild(QPushButton, 'finishConfirm').text() == 'Завершить бой'
    assert dlg.findChild(QPushButton, 'finishCancel').text() == 'Отмена'
    dlg.findChild(QPushButton, 'finishCancel').click()
    assert dlg.result() == QDialog.DialogCode.Rejected
    dlg.close()


def test_bl12_confirm_action_uses_custom_dialog_for_finishing(window, monkeypatch):
    calls = []
    monkeypatch.setattr(FinishBattleDialog, 'exec', lambda self: calls.append(self.objectName())
                        or QDialog.DialogCode.Accepted)
    assert main.confirm_action(window, 'Завершить бой', 'Текст', 'Завершить бой')
    assert calls == ['finishBattleDialog']


def test_bl13_completed_screen_restores_original_design(window):
    window.current['status'] = 'completed'
    window.battle_stage = 'finished'
    window.render()
    page = window.scroll.widget()
    assert page.findChild(QFrame, 'finishedBattleCard') is None
    assert any(label.text() == 'Бой завершён!' for label in page.findChildren(QLabel))
    assert any(label.text() == 'Сражение сохранено в историю.'
               for label in page.findChildren(QLabel))
    assert page.findChild(QPushButton, 'finishedToHistory') is not None
    assert page.findChild(QPushButton, 'finishedNewBattle') is not None
    assert window.combat_footer.isHidden()


def test_bl14_new_fight_starts_at_top_without_combat_footer(window, app):
    window.current = encounter(30)
    window.render_combat()
    app.processEvents()
    window.scroll.verticalScrollBar().setValue(window.scroll.verticalScrollBar().maximum())
    window.start_selection()
    app.processEvents()
    assert window.battle_stage == 'select'
    assert window.current is None
    assert window.combat_footer.isHidden()
    assert window.scroll.verticalScrollBar().value() == 0


def test_bl15_empty_combat_disables_next_but_allows_finishing(window):
    window.current['combatants'] = []
    window.render_combat()
    assert window.combat_next_button.isEnabled() is False
    assert window.combat_finish_button.isEnabled() is True
    assert not window.combat_footer.isHidden()


def test_bl16_theme_has_dedicated_combat_and_finish_styles():
    assert 'QFrame#combatFooter' in STYLE
    assert 'QFrame#combatRoster' in STYLE
    assert 'QDialog#finishBattleDialog' in STYLE
    # The old, uncluttered finished-battle screen is intentionally restored.
    assert 'QFrame#finishedBattleCard' not in STYLE
    assert 'QFrame#selectionSummaryItem' in STYLE
    assert 'QFrame#tieGroupCard' in STYLE
