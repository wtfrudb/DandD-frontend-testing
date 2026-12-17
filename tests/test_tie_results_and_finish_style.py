"""Tie-breaker results and themed finish screen (requires PySide6).

Copy into FrontDD-main/tests/, run:
    .\.venv\Scripts\python.exe -m pytest -v tests/test_tie_results_and_finish_style.py
"""
from __future__ import annotations

import copy
import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QFrame, QLabel, QPushButton, QSpinBox
from main import MainWindow, FinishBattleDialog
from theme import STYLE


@pytest.fixture(scope='session')
def app():
    return QApplication.instance() or QApplication(['tie-roll-visibility-tests'])


def pending_battle():
    return {
        'id': 'e-1', 'status': 'in_progress', 'current_round': 1,
        'title': 'Тест ничьей', 'active_combatant_id': 'a',
        'combatants': [
            {'id': 'a', 'name': 'Тьяна', 'is_npc': False,
             'total_initiative': 13, 'turn_order': 1,
             'max_hp': 20, 'current_hp': 20, 'initiative_modifier': 3},
            {'id': 'b', 'name': 'Гоблин', 'is_npc': True,
             'total_initiative': 13, 'turn_order': 2,
             'max_hp': 15, 'current_hp': 15, 'initiative_modifier': -2},
        ],
        'initiative_ties': [[
            {'id': 'a', 'name': 'Тьяна', 'is_npc': False, 'total_initiative': 13},
            {'id': 'b', 'name': 'Гоблин', 'is_npc': True, 'total_initiative': 13},
        ]],
    }


def response(*, reroll=False, with_rolls=True):
    state = copy.deepcopy(pending_battle())
    c1, c2 = state['combatants']
    c1['turn_order'] = 2
    c2['turn_order'] = 1
    if with_rolls:
        c1['tie_break_roll'] = 7
        c2['tie_break_roll'] = 16 if not reroll else 7
        c1['tie_break_total'] = c1['tie_break_roll']
        c2['tie_break_total'] = c2['tie_break_roll']
    if not reroll:
        state['initiative_ties'] = []
    return state


@pytest.fixture
def window(app, monkeypatch):
    monkeypatch.setattr(MainWindow, 'refresh_data', lambda self, after=None: None)
    win = MainWindow('http://127.0.0.1:8000')
    win.resize(1000, 670)
    win.show()
    win.tab = 'battle'
    win.current = pending_battle()
    win.battle_stage = 'ties'
    win.render()
    app.processEvents()
    yield win
    win.close()
    app.processEvents()


def label_texts(page, name):
    return [w.text() for w in page.findChildren(QLabel, name)]


def test_tr01_npc_result_waits_until_backend_roll(window):
    page = window.scroll.widget()
    assert 'Авто d20 · ожидает' in label_texts(page, 'tieAutoBadge')
    assert any('NPC бросят автоматически после нажатия' in w.text()
               for w in page.findChildren(QLabel))
    assert page.findChild(QPushButton, 'resolveTiesButton').text() == 'Выполнить переброс'


def test_tr02_players_send_raw_d20_and_npc_absent_from_payload(window, monkeypatch):
    submitted = []
    spin = window.scroll.widget().findChild(QSpinBox, 'tieD20')
    spin.setValue(7)
    monkeypatch.setattr(window.api, 'resolve_ties',
                        lambda eid, rolls: submitted.append((eid, rolls)) or response())
    monkeypatch.setattr(window, 'perform', lambda fn, cb, **kw: cb(fn()))
    window.resolve_ties()
    assert submitted == [('e-1', {'a': 7})]
    assert window.battle_stage == 'tie_results'


def test_tr03_result_screen_displays_backend_rolls_and_real_order(window):
    original = window.current['initiative_ties']
    window._accept_tie_results(response(), [
        {'initiative': 13, 'members': [{'id': p['id'], 'name': p['name']} for p in original[0]]}
    ])
    page = window.scroll.widget()
    assert window.battle_stage == 'tie_results'
    assert label_texts(page, 'tieResultRoll') == ['d20: 16', 'd20: 7']
    assert label_texts(page, 'tieResultOrder') == ['Ход №1', 'Ход №2']
    assert label_texts(page, 'tieResultName') == ['Гоблин', 'Тьяна']
    assert page.findChild(QPushButton, 'tieResultsContinue').text() == 'Перейти к бою'


def test_tr04_original_initiative_unchanged_after_reroll(window):
    original = window.current['initiative_ties']
    window._accept_tie_results(response(), [
        {'initiative': 13, 'members': [{'id': p['id'], 'name': p['name']} for p in original[0]]}
    ])
    assert all(c['total_initiative'] == 13 for c in window.current['combatants'])
    assert 'd20: 16' in label_texts(window.scroll.widget(), 'tieResultRoll')


def test_tr05_repeated_tie_is_explained_and_requires_new_roll(window):
    original = window.current['initiative_ties']
    window._accept_tie_results(response(reroll=True), [
        {'initiative': 13, 'members': [{'id': p['id'], 'name': p['name']} for p in original[0]]}
    ])
    page = window.scroll.widget()
    assert len(page.findChildren(QLabel, 'tieRepeatBadge')) == 2
    assert page.findChild(QPushButton, 'tieResultsContinue').text().startswith('Повторить бросок')
    page.findChild(QPushButton, 'tieResultsContinue').click()
    assert window.battle_stage == 'ties'
    assert window.scroll.widget().findChild(QPushButton, 'resolveTiesButton')


def test_tr06_resolved_tie_goes_to_combat_only_after_result_ack(window):
    original = window.current['initiative_ties']
    window._accept_tie_results(response(), [
        {'initiative': 13, 'members': [{'id': p['id'], 'name': p['name']} for p in original[0]]}
    ])
    assert window.battle_stage == 'tie_results'
    window.scroll.widget().findChild(QPushButton, 'tieResultsContinue').click()
    assert window.battle_stage == 'combat'
    assert not window.combat_footer.isHidden()


def test_tr07_older_backend_does_not_invent_npc_roll(window):
    original = window.current['initiative_ties']
    window._accept_tie_results(response(with_rolls=False), [
        {'initiative': 13, 'members': [{'id': p['id'], 'name': p['name']} for p in original[0]]}
    ])
    page = window.scroll.widget()
    assert label_texts(page, 'tieResultRoll') == ['d20: нет данных'] * 2
    assert page.findChild(QLabel, 'tieRollsMissingNotice') is not None


def test_tr08_dialog_uses_branded_panel_not_blank_white(window):
    dialog = FinishBattleDialog(window)
    assert dialog.findChild(QFrame, 'finishDialogPanel') is not None
    assert dialog.findChild(QLabel, 'finishDialogMark') is not None
    assert dialog.findChild(QLabel, 'finishDialogTitle').text() == 'Завершить сражение?'
    assert 'QFrame#finishDialogPanel' in STYLE
    assert 'QPushButton#finishConfirm' in STYLE
    assert 'QPushButton#finishCancel' in STYLE
    dialog.close()


def test_tr09_dialog_cancel_is_still_safe(window):
    dialog = FinishBattleDialog(window)
    dialog.findChild(QPushButton, 'finishCancel').click()
    assert dialog.result() == QDialog.DialogCode.Rejected
    dialog.close()


def test_tr10_dialog_confirm_still_accepts(window):
    dialog = FinishBattleDialog(window)
    dialog.findChild(QPushButton, 'finishConfirm').click()
    assert dialog.result() == QDialog.DialogCode.Accepted
    dialog.close()


def test_tr11_finished_page_has_button_styles_and_visible_controls(window):
    window.current['status'] = 'completed'
    window.battle_stage = 'finished'
    window.render()
    page = window.scroll.widget()
    history = page.findChild(QPushButton, 'finishedToHistory')
    new = page.findChild(QPushButton, 'finishedNewBattle')
    assert history is not None and new is not None
    assert history.minimumWidth() >= 200
    assert new.minimumWidth() >= 200
    assert 'QPushButton#finishedToHistory' in STYLE
    assert 'QPushButton#finishedNewBattle' in STYLE


def test_tr12_multiple_ties_show_separate_results_and_no_fake_rolls(window):
    result = response()
    result['combatants'].extend([
        {'id': 'c', 'name': 'Орк', 'is_npc': True, 'total_initiative': 8,
         'turn_order': 3, 'tie_break_roll': 18},
        {'id': 'd', 'name': 'Огр', 'is_npc': True, 'total_initiative': 8,
         'turn_order': 4, 'tie_break_roll': 5},
    ])
    window._accept_tie_results(result, [
        {'initiative': 13, 'members': [{'id': 'a', 'name': 'Тьяна'}, {'id': 'b', 'name': 'Гоблин'}]},
        {'initiative': 8, 'members': [{'id': 'c', 'name': 'Орк'}, {'id': 'd', 'name': 'Огр'}]},
    ])
    page = window.scroll.widget()
    assert len(page.findChildren(QFrame, 'tieGroupCard')) == 2
    assert label_texts(page, 'tieResultRoll') == ['d20: 16', 'd20: 7', 'd20: 18', 'd20: 5']
