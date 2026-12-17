"""UI follow-up: fixed HP actions, grouped selection/ties, classic finish page.

Run from FrontDD-main:
    .\\.venv\\Scripts\\python.exe -m pytest -v tests/test_battle_followup.py
No live Backend is required; run with QT_QPA_PLATFORM=offscreen.
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QFrame, QCheckBox, QLabel, QPushButton, QSpinBox
from main import MainWindow, FinishBattleDialog
from theme import STYLE


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['dnd-ui-followup'])


def encounter(amount=16):
    return {
        'id': 'e-1', 'title': 'Тестовое сражение', 'status': 'in_progress',
        'current_round': 2, 'active_combatant_id': 'unit-0',
        'initiative_ties': [],
        'combatants': [
            {'id': f'unit-{i}', 'name': f'Гоблин {i+1}', 'is_npc': True,
             'current_hp': 13, 'max_hp': 16, 'total_initiative': 20-i,
             'turn_order': i+1, 'is_defeated': False}
            for i in range(amount)
        ],
    }


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.resize(960, 680)
    win.show()
    win.tab = 'battle'
    win.characters = [
        {'id': 'hero', 'name': 'Тьяна', 'initiative_modifier': 3, 'max_hp': 20},
        {'id': 'bard', 'name': 'Володя', 'initiative_modifier': 1, 'max_hp': 18},
    ]
    win.monsters = [
        {'id': 'goblin', 'name': 'Гоблин', 'initiative_modifier': -2, 'max_hp': 16},
    ]
    win.current = encounter()
    win.focus_id = 'unit-0'
    win.battle_stage = 'combat'
    win.render()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def test_follow01_hp_actions_are_inside_the_persistent_footer(window):
    footer = window.findChild(QFrame, 'combatFooter')
    quick = footer.findChild(QFrame, 'combatQuickActions')
    assert quick is not None and quick.parentWidget() is footer
    assert quick.findChild(QPushButton, 'quickDamage').text() == '−HP'
    assert quick.findChild(QPushButton, 'quickHeal').text() == '+HP'
    assert window.scroll.widget().findChild(QPushButton, 'quickDamage') is None
    assert window.scroll.widget().findChild(QPushButton, 'quickHeal') is None


def test_follow02_hp_controls_remain_visible_after_scrolling(window, app):
    window.current = encounter(35)
    window.render_combat()
    app.processEvents()
    bar = window.scroll.verticalScrollBar()
    assert bar.maximum() > 0
    bar.setValue(bar.maximum())
    app.processEvents()
    assert window.combat_quick_damage.isVisible()
    assert window.combat_quick_heal.isVisible()
    assert window.combat_next_button.isVisible()


def test_follow03_focus_changes_quick_hp_target(window, monkeypatch):
    events = []
    monkeypatch.setattr(window, 'change_hp', lambda cid, sign: events.append((cid, sign)))
    window._focus('unit-7')
    assert window.findChild(QLabel, 'quickCombatantName').text() == 'Гоблин 8'
    assert window.findChild(QLabel, 'quickCombatantHP').text() == 'HP: 13/16'
    window.findChild(QPushButton, 'quickDamage').click()
    window.findChild(QPushButton, 'quickHeal').click()
    assert events == [('unit-7', -1), ('unit-7', 1)]


def test_follow04_quick_hp_reflects_updated_backend_data(window):
    updated = copy.deepcopy(window.current)
    updated['combatants'][0]['current_hp'] = 7
    window._accept_encounter(updated)
    assert window.combat_quick_hp.text() == 'HP: 7/16'


def test_follow05_empty_battle_hides_hp_but_keeps_finish_control(window):
    window.current['combatants'] = []
    window.render_combat()
    assert window.combat_quick.isHidden()
    assert window.combat_finish_button.isVisible()
    assert not window.combat_next_button.isEnabled()


def test_follow06_selection_has_separate_sections(window):
    window.start_selection()
    page = window.scroll.widget()
    titles = [el.text() for el in page.findChildren(QLabel, 'selectionGroupTitle')]
    assert titles == ['Персонажи', 'NPC']
    assert len(page.findChildren(QFrame, 'selectionItem')) == 3
    assert len(page.findChildren(QCheckBox)) == 2
    assert len(page.findChildren(QSpinBox, 'npcQuantity')) == 1


def test_follow07_selection_has_no_old_row_dividers(window):
    window.start_selection()
    page = window.scroll.widget()
    assert page.findChild(QFrame, 'selectionAvailablePanel')
    assert page.findChild(QFrame, 'selectionSummaryPanel')
    assert page.findChildren(QFrame, 'rowLine') == []
    assert 'QFrame#selectionItem' in STYLE


def test_follow08_selection_summary_remains_interactive(window):
    window.start_selection()
    window._selection_player_checks['player:hero'].setChecked(True)
    window._selection_npc_spins['npc:goblin'].setValue(4)
    page = window.scroll.widget()
    assert page.findChild(QLabel, 'selectedParticipantCount').text() == 'Выбрано: 5'
    assert len(page.findChildren(QFrame, 'selectionSummaryItem')) == 2
    assert window._selection_next_button.isEnabled()
    page.findChildren(QPushButton, 'removeSelectedParticipant')[-1].click()
    assert window._selection_npc_spins['npc:goblin'].value() == 0
    assert window.selected == {'player:hero'}
    # Removed items must disappear immediately, not only after processing
    # deferred Qt deleteLater() events.
    assert len(page.findChildren(QFrame, 'selectionSummaryItem')) == 1


def test_follow09_selection_search_hides_irrelevant_category(window):
    window.start_selection()
    page = window.scroll.widget()
    from PySide6.QtWidgets import QLineEdit
    field = page.findChild(QLineEdit, 'selectionSearch')
    groups = page.findChildren(QFrame, 'selectionGroup')
    field.setText('гоблин')
    assert groups[0].isHidden()
    assert not groups[1].isHidden()
    field.setText('тьяна')
    assert not groups[0].isHidden()
    assert groups[1].isHidden()


def test_follow10_ties_use_separate_cards_and_auto_badges(window):
    window.current['initiative_ties'] = [
        [
            {'id': 'p', 'name': 'Тьяна', 'is_npc': False, 'total_initiative': 12},
            {'id': 'n1', 'name': 'Гоблин 1', 'is_npc': True, 'total_initiative': 12},
        ],
        [
            {'id': 'n2', 'name': 'Гоблин 2', 'is_npc': True, 'total_initiative': 10},
            {'id': 'n3', 'name': 'Гоблин 3', 'is_npc': True, 'total_initiative': 10},
        ],
    ]
    window.battle_stage = 'ties'
    window.render()
    page = window.scroll.widget()
    assert len(page.findChildren(QFrame, 'tieGroupCard')) == 2
    assert len(page.findChildren(QFrame, 'tieMemberRow')) == 4
    assert len(page.findChildren(QLabel, 'tieAutoBadge')) == 3
    assert len(page.findChildren(QSpinBox, 'tieD20')) == 1
    assert page.findChildren(QFrame, 'rowLine') == []


def test_follow11_tie_player_d20_still_submits_raw_value(window, monkeypatch):
    window.current['initiative_ties'] = [[
        {'id': 'p', 'name': 'Тьяна', 'is_npc': False, 'total_initiative': 10},
        {'id': 'n', 'name': 'Гоблин', 'is_npc': True, 'total_initiative': 10},
    ]]
    window.battle_stage = 'ties'
    window.render()
    spin = window.scroll.widget().findChild(QSpinBox, 'tieD20')
    spin.setValue(19)
    calls = []
    monkeypatch.setattr(window.api, 'resolve_ties',
                        lambda eid, rolls: calls.append((eid, rolls)) or {})
    monkeypatch.setattr(window, 'perform', lambda work, on_ok, **kw: work())
    window.scroll.widget().findChild(QPushButton, 'resolveTiesButton').click()
    assert calls == [('e-1', {'p': 19})]


def test_follow12_finished_screen_restored_not_card(window):
    window.current['status'] = 'completed'
    window.battle_stage = 'finished'
    window.render()
    page = window.scroll.widget()
    assert page.findChild(QFrame, 'finishedBattleCard') is None
    assert 'Бой завершён!' in [lbl.text() for lbl in page.findChildren(QLabel)]
    assert 'Сражение сохранено в историю.' in [lbl.text() for lbl in page.findChildren(QLabel)]
    assert page.findChild(QPushButton, 'finishedToHistory')
    assert page.findChild(QPushButton, 'finishedNewBattle')


def test_follow13_confirm_dialog_is_still_the_new_styled_one(window):
    dialog = FinishBattleDialog(window)
    assert dialog.objectName() == 'finishBattleDialog'
    assert dialog.findChild(QPushButton, 'finishConfirm').text() == 'Завершить бой'
    assert dialog.findChild(QPushButton, 'finishCancel').text() == 'Отмена'
    dialog.close()


def test_follow14_fixed_footer_hides_on_other_pages(window):
    assert window.combat_quick.isVisible()
    previous = window.current
    window.start_selection()
    assert window.combat_footer.isHidden()
    window.current = previous
    window.focus_id = 'unit-0'
    window.battle_stage = 'combat'
    window.render()
    assert not window.combat_footer.isHidden()
