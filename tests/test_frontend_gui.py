"""Frontend PySide6 smoke/GUI tests. Copy into FrontDD-main/tests.

Run from FrontDD-main:
    python -m pytest -v tests/test_api.py tests/test_frontend_gui.py

No real Backend is used. Network startup is disabled with monkeypatch.
"""
from __future__ import annotations

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QLabel, QPushButton

from main import MainWindow, format_date, sort_combatants


@pytest.fixture(scope="session")
def app():
    instance = QApplication.instance()
    return instance if instance is not None else QApplication(["dnd-gui-tests"])


@pytest.fixture
def window(app, monkeypatch):
    # The window's __init__ normally loads live HTTP data. GUI smoke tests
    # deliberately don't need network; separate integration tests do.
    monkeypatch.setattr(MainWindow, "refresh_data", lambda self, after=None: None)
    win = MainWindow("http://127.0.0.1:8000")
    yield win
    win.close()
    app.processEvents()


def test_fg01_initial_page_is_library(window):
    assert window.tab == "library"
    assert {"library", "battle", "history"}.issubset(window.navs)


def test_fg02_library_create_opens_form(window):
    window.create_form()
    assert window.edit_type == "player"
    assert window.edit_obj is None
    assert window.scroll.widget() is not None


def test_fg03_switch_to_battle_tab(window, app):
    window.navs["battle"].click()
    app.processEvents()
    assert window.tab == "battle"
    assert window.battle_stage == "home"


def test_fg04_switch_to_history_tab(window, app):
    window.navs["history"].click()
    app.processEvents()
    assert window.tab == "history"
    assert window.history_id is None


def test_fg05_search_filters_library_items_case_insensitively(window):
    window.characters = [
        {"id": "p1", "name": "Маша", "type": "player", "max_hp": 20, "initiative_modifier": 0},
        {"id": "p2", "name": "Дмитрий", "type": "player", "max_hp": 18, "initiative_modifier": 0},
    ]
    window.monsters = [{"id": "m1", "name": "Гоблин", "type": "npc", "max_hp": 5, "initiative_modifier": 0}]
    window.library_filter = "МАШ"
    matches = window.library_items()
    assert len(matches) == 1 and matches[0][1]["name"] == "Маша"


def test_fg06_initiative_order_sorts_by_turn_order():
    data = {"combatants": [
        {"name": "Второй", "turn_order": 2},
        {"name": "Первый", "turn_order": 1},
        {"name": "Без порядка", "turn_order": None},
    ]}
    assert [c["name"] for c in sort_combatants(data)] == ["Первый", "Второй", "Без порядка"]


def test_fg07_iso_date_with_z_is_formatted_for_user():
    assert format_date("2026-12-17T00:02:03Z") == "17.12.2026"


def test_fg08_new_battle_selection_resets_previous_state(window):
    window.show_tab("battle")
    window.selected.add("player:old")
    window.rolls["player:old"] = 19
    window.tie_rolls["id"] = 3
    window.start_selection()
    assert window.battle_stage == "select"
    assert window.selected == set() and window.rolls == {} and window.tie_rolls == {}


def test_fg09_library_player_and_monster_are_both_available(window):
    window.characters = [{"id": "p1", "name": "Герой"}]
    window.monsters = [{"id": "m1", "name": "Тролль"}]
    assert [k for k, _ in window._all_templates()] == ["player", "npc"]


def test_fg10_monster_form_has_description_input(window):
    """New frontend issue: monster description exists in API but not in Qt form."""
    window.open_edit("npc", {"id": "m1", "name": "Гоблин", "initiative_modifier": 0, "max_hp": 12,
                             "description": "Старое описание"})
    captions = [widget.text().strip().casefold()
                for widget in window.scroll.widget().findChildren(QLabel)]
    assert "описание" in captions, (
        "Frontend: в форме монстра отсутствует поле 'Описание' (функция не доступна из интерфейса)"
    )
