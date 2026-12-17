"""D&D Combat Assistant — PySide6 desktop frontend.
Run: python main.py [--api-url http://127.0.0.1:8000]
"""
from __future__ import annotations
import argparse
import json
import random
import sys
from datetime import datetime, timezone
from functools import partial
from pathlib import Path
from PySide6.QtCore import QObject, QRunnable, QThreadPool, QTimer, Qt, QSize, Signal
from PySide6.QtGui import QIcon, QPixmap, QFont
from PySide6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QFrame, QScrollArea, QHBoxLayout,
    QVBoxLayout, QGridLayout, QLabel, QPushButton, QLineEdit, QSpinBox,
    QCheckBox, QButtonGroup, QSizePolicy, QProgressBar, QDialog,
    QAbstractSpinBox, QMessageBox, QFileDialog, QSpacerItem, QPlainTextEdit
)
from api import ApiClient, ApiError
from theme import (STYLE, ASSETS, BACKGROUND, GOLD, NAVY, RED, TEAL,
                   MUTED, LIGHT_GOLD, DARK_GOLD)


class WorkerSignals(QObject):
    success = Signal(object)
    failure = Signal(str)
    completed = Signal()


class Worker(QRunnable):
    def __init__(self, fn):
        super().__init__()
        self.fn = fn
        self.signals = WorkerSignals()

    def run(self):
        try:
            self.signals.success.emit(self.fn())
        except Exception as exc:
            self.signals.failure.emit(str(exc))
        finally:
            self.signals.completed.emit()


def icon(name):
    return QIcon(str(ASSETS / 'icons' / name))


def label(text='', style=None, wrap=False):
    obj = QLabel(str(text))
    if style:
        obj.setObjectName(style)
    obj.setWordWrap(wrap)
    return obj


def button(text, style='gold', on_click=None, image=None, size=22):
    obj = QPushButton(text)
    obj.setObjectName(style)
    obj.setCursor(Qt.CursorShape.PointingHandCursor)
    if image:
        obj.setIcon(icon(image))
        obj.setIconSize(QSize(size, size))
    if on_click:
        obj.clicked.connect(on_click)
    return obj




def refresh_stepper_buttons(spin):
    """Sync +/- buttons after value changes, including signal-blocked updates."""
    parent = spin.parentWidget()
    if parent is None:
        return
    minus = parent.findChild(QPushButton, 'stepperMinus')
    plus = parent.findChild(QPushButton, 'stepperPlus')
    if minus is not None:
        minus.setEnabled(spin.value() > spin.minimum())
    if plus is not None:
        plus.setEnabled(spin.value() < spin.maximum())


def number_stepper(minimum=0, maximum=100, value=0, *, object_name='',
                   suffix='', spin_width=78):
    """Explicit, accessible +/- buttons; return (wrapper, live QSpinBox).

    The QSpinBox remains a normal editable field, so keyboard entry,
    validation and all existing valueChanged callbacks continue to work.
    """
    wrapper = QWidget()
    wrapper.setObjectName('numericStepper')
    row = QHBoxLayout(wrapper)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(5)
    spin = QSpinBox(wrapper)
    spin.setObjectName(object_name)
    spin.setRange(minimum, maximum)
    spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
    spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
    spin.setFixedWidth(spin_width)
    spin.setValue(value)
    if suffix:
        spin.setSuffix(suffix)
    minus = button('−', 'stepperMinus', spin.stepDown)
    plus = button('+', 'stepperPlus', spin.stepUp)
    # QAbstractButton automatically repeats its clicked signal while held.
    # A short click still changes the value by exactly one step.
    for step_button in (minus, plus):
        step_button.setAutoRepeat(True)
        step_button.setAutoRepeatDelay(320)
        step_button.setAutoRepeatInterval(90)
    minus.setToolTip('Уменьшить значение')
    plus.setToolTip('Увеличить значение')
    minus.setAccessibleName('Уменьшить значение')
    plus.setAccessibleName('Увеличить значение')
    minus.setFixedSize(33, 36)
    plus.setFixedSize(33, 36)
    row.addWidget(minus)
    row.addWidget(spin)
    row.addWidget(plus)

    spin.valueChanged.connect(lambda _value: refresh_stepper_buttons(spin))
    refresh_stepper_buttons(spin)
    return wrapper, spin


def confirm_action(parent, title, message, action_text):
    """Show a non-native, Russian-language confirmation dialog."""
    if action_text == 'Завершить бой':
        return FinishBattleDialog(parent).exec() == QDialog.DialogCode.Accepted
    dlg = QMessageBox(parent)
    dlg.setObjectName('confirmationDialog')
    dlg.setIcon(QMessageBox.Icon.Question)
    dlg.setWindowTitle(title)
    dlg.setText(message)
    yes = dlg.addButton(action_text, QMessageBox.ButtonRole.AcceptRole)
    no = dlg.addButton('Отмена', QMessageBox.ButtonRole.RejectRole)
    yes.setObjectName('gold')
    no.setObjectName('outline')
    dlg.setDefaultButton(no)
    dlg.exec()
    return dlg.clickedButton() is yes


class FinishBattleDialog(QDialog):
    """Branded, explicit confirmation before completing a battle."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName('finishBattleDialog')
        self.setWindowTitle('Завершить бой')
        self.setMinimumWidth(440)
        self.setModal(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(15, 15, 15, 15)
        outer.setSpacing(0)

        panel = QFrame()
        panel.setObjectName('finishDialogPanel')
        content = QVBoxLayout(panel)
        content.setContentsMargins(25, 22, 25, 22)
        content.setSpacing(13)

        top = QHBoxLayout()
        mark = label('!', 'finishDialogMark')
        mark.setObjectName('finishDialogMark')
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setFixedSize(38, 38)
        top.addWidget(mark)
        title = label('Завершить сражение?', 'sectionTitle')
        title.setObjectName('finishDialogTitle')
        top.addWidget(title, 1)
        content.addLayout(top)

        hint = label('Текущий бой будет завершён и сохранён в историю. '
                     'Вернуться к его ходам после завершения нельзя.', 'muted', True)
        hint.setObjectName('finishDialogHint')
        content.addWidget(hint)
        content.addSpacing(8)

        actions = QHBoxLayout()
        actions.setSpacing(12)
        actions.addStretch()
        cancel = button('Отмена', 'outline', self.reject)
        cancel.setObjectName('finishCancel')
        actions.addWidget(cancel)
        confirm = button('Завершить бой', 'danger', self.accept)
        confirm.setObjectName('finishConfirm')
        actions.addWidget(confirm)
        content.addLayout(actions)
        outer.addWidget(panel)
        cancel.setDefault(True)
        cancel.setFocus()


class ActiveBattleChoiceDialog(QDialog):
    """Explicit decision before replacing a stored, unfinished encounter."""

    def __init__(self, parent, encounter):
        super().__init__(parent)
        self.setObjectName('activeBattleChoiceDialog')
        self.setWindowTitle('Незавершённый бой')
        self.setMinimumWidth(495)
        self.choice = None
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        panel = QFrame()
        panel.setObjectName('finishDialogPanel')
        inner = QVBoxLayout(panel)
        inner.setContentsMargins(25, 23, 25, 22)
        inner.setSpacing(14)
        inner.addWidget(label('Уже есть незавершённый бой', 'sectionTitle'))
        title = str(encounter.get('title') or 'Без названия')
        inner.addWidget(label(title, 'muted', True))
        info = label('Можно продолжить текущий бой. Если начать новый, '
                     'незавершённый бой будет безвозвратно удалён '
                     'и не попадёт в историю.', 'muted', True)
        inner.addWidget(info)
        inner.addSpacing(8)
        resume = button('Продолжить бой', 'gold', lambda: self.choose('continue'))
        resume.setObjectName('activeContinueBattle')
        inner.addWidget(resume)
        discard = button('Удалить текущий и начать новый', 'danger',
                         lambda: self.choose('discard'))
        discard.setObjectName('activeDiscardBattle')
        inner.addWidget(discard)
        cancel = button('Назад', 'outline', self.reject)
        cancel.setObjectName('activeCancelNew')
        inner.addWidget(cancel)
        outer.addWidget(panel)
        resume.setDefault(True)

    def choose(self, result):
        self.choice = result
        self.accept()


class DestructiveActionDialog(QDialog):
    """Branded Russian confirmation for removing battle/history entries."""

    def __init__(self, parent, title, message, action_text):
        super().__init__(parent)
        self.setObjectName('destructiveActionDialog')
        self.setWindowTitle(title)
        self.setMinimumWidth(450)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 14)
        panel = QFrame()
        panel.setObjectName('finishDialogPanel')
        inner = QVBoxLayout(panel)
        inner.setContentsMargins(24, 21, 24, 21)
        inner.setSpacing(14)
        inner.addWidget(label(title, 'sectionTitle'))
        inner.addWidget(label(message, 'muted', True))
        actions = QHBoxLayout()
        actions.addStretch()
        cancel = button('Отмена', 'outline', self.reject)
        cancel.setObjectName('destructiveCancel')
        actions.addWidget(cancel)
        confirm = button(action_text, 'danger', self.accept)
        confirm.setObjectName('destructiveConfirm')
        actions.addWidget(confirm)
        inner.addLayout(actions)
        outer.addWidget(panel)
        cancel.setDefault(True)
        cancel.setFocus()


def destructive_confirm(parent, title, message, action_text):
    return DestructiveActionDialog(parent, title, message, action_text).exec() == QDialog.DialogCode.Accepted


class HpChangeDialog(QDialog):
    """Readable, themed replacement for the native integer-input dialog."""
    def __init__(self, parent, sign):
        super().__init__(parent)
        self.setObjectName('hpChangeDialog')
        self.setWindowTitle('Исцеление' if sign > 0 else 'Урон')
        self.setMinimumWidth(385)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(26, 24, 26, 24)
        outer.setSpacing(18)
        outer.addWidget(label('Исцеление' if sign > 0 else 'Нанести урон', 'sectionTitle'))
        outer.addWidget(label('На сколько изменить HP?'))
        field, self.amount = number_stepper(1, 100000, 1, object_name='hpAmount',
                                            suffix=' HP', spin_width=105)
        outer.addWidget(field, alignment=Qt.AlignmentFlag.AlignHCenter)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button('Отмена', 'outline', self.reject))
        submit = button('Исцелить' if sign > 0 else 'Нанести урон',
                        'teal' if sign > 0 else 'danger', self.accept)
        submit.setAccessibleName('hpConfirm')
        submit.setDefault(True)
        actions.addWidget(submit)
        outer.addLayout(actions)
        self.amount.setFocus()
        self.amount.selectAll()

def spacer(height=0):
    w = QWidget()
    w.setFixedHeight(height)
    return w


def horizontal_line():
    w = QFrame()
    w.setObjectName('rowLine')
    w.setFixedHeight(1)
    return w


def compact_description(text, metrics, max_width=195, max_lines=3):
    """Display up to max_lines without relying on a fixed number of characters.

    Words are wrapped using the label's actual font width; very long words
    are wrapped character-by-character. An ellipsis indicates hidden text.
    The original description remains available in the tooltip and edit form.
    """
    remaining = ' '.join(str(text or '').split())
    if not remaining:
        return ''
    lines = []
    while remaining and len(lines) < max_lines:
        if metrics.horizontalAdvance(remaining) <= max_width:
            lines.append(remaining)
            remaining = ''
            break

        # Longest fragment that fits into one rendered line.
        left, right, fit = 1, len(remaining), 0
        while left <= right:
            mid = (left + right) // 2
            if metrics.horizontalAdvance(remaining[:mid]) <= max_width:
                fit = mid
                left = mid + 1
            else:
                right = mid - 1
        fit = max(1, fit)

        # Prefer word boundaries, but don't waste most of a line on a long word.
        last_space = remaining.rfind(' ', 0, fit + 1)
        cut = last_space if last_space >= max(1, fit // 2) else fit
        fragment = remaining[:cut].rstrip()
        lines.append(fragment)
        remaining = remaining[cut:].lstrip()

    if remaining and lines:
        last = lines[-1]
        while last and metrics.horizontalAdvance(last.rstrip() + '…') > max_width:
            last = last[:-1]
        lines[-1] = last.rstrip() + '…'
    return '\n'.join(lines)


def avatar(width=150, height=150):
    widget = QLabel()
    pix = QPixmap(str(ASSETS / 'portrait_placeholder.png'))
    widget.setPixmap(pix.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatio,
                               Qt.TransformationMode.SmoothTransformation))
    widget.setFixedSize(width, height)
    widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
    widget.setStyleSheet('border: none; border-radius: 9px; background: #D8D9DB;')
    return widget


def page_column(*, margins=(36, 60, 40, 48), spacing=20):
    page = QWidget()
    page.setObjectName('root')
    outer = QVBoxLayout(page)
    outer.setContentsMargins(*margins)
    outer.setSpacing(spacing)
    return page, outer


def header(text, go_back=None, right=None):
    top = QHBoxLayout()
    top.setSpacing(18)
    if go_back:
        back = button('⟵', 'plain', go_back)
        back.setFixedWidth(60)
        top.addWidget(back)
    top.addWidget(label(text, 'pageTitle'))
    top.addStretch(1)
    if right:
        top.addWidget(right)
    return top


def centered(layout, widget):
    r = QHBoxLayout()
    r.addStretch()
    r.addWidget(widget)
    r.addStretch()
    layout.addLayout(r)


def format_date(raw):
    if not raw:
        return '—'
    try:
        return datetime.fromisoformat(raw.replace('Z', '+00:00')).strftime('%d.%m.%Y')
    except ValueError:
        return raw[:10]


def format_history_datetime(raw, *, local_tz=None):
    """Show Backend UTC timestamps as the computer's local date AND time.

    SQLite can return a naive ISO timestamp even when the SQLAlchemy model
    requests timezone-aware DateTime. In this application such timestamps are
    stored in UTC (SQLite CURRENT_TIMESTAMP / datetime.now(timezone.utc)).
    Treating naive timestamps as local time would shift dates near midnight.

    local_tz is injectable for deterministic tests; None uses the OS timezone.
    """
    if raw is None or raw == '':
        return '—'
    try:
        instant = (raw if isinstance(raw, datetime)
                   else datetime.fromisoformat(str(raw).strip().replace('Z', '+00:00')))
        if instant.tzinfo is None:
            instant = instant.replace(tzinfo=timezone.utc)
        return instant.astimezone(local_tz).strftime('%d.%m.%Y %H:%M')
    except (TypeError, ValueError, OverflowError):
        return '—'


def sort_combatants(encounter):
    return sorted(encounter.get('combatants', []),
                  key=lambda c: (c.get('turn_order') is None,
                                 c.get('turn_order') or 9999,
                                 c.get('name', '').lower()))


class MainWindow(QMainWindow):
    def __init__(self, api_url: str):
        super().__init__()
        self.api = ApiClient(api_url)
        self.pool = QThreadPool.globalInstance()
        self._workers = set()
        self.characters = []
        self.monsters = []
        self.encounters = []
        self.current = None
        self.selected = set()
        # Quantity is stored only for NPC templates from the bestiary.
        # Each copy becomes its own combatant; the template is not duplicated.
        self.npc_counts = {}
        self._selection_npc_spins = {}
        self._selection_player_checks = {}
        self._selection_summary_label = None
        self._selection_rows = None
        self._selection_next_button = None
        self.rolls = {}
        self.tie_rolls = {}
        self.tie_result_groups = []
        self.focus_id = None
        self.battle_stage = 'home'
        self.tab = 'library'
        self.library_filter = ''
        self.history_filter = ''
        self.edit_type = None
        self.edit_obj = None
        self.history_id = None
        self._cards = []
        self._grid = None
        self._load_failed = False
        self._busy = False

        self.setWindowTitle('D&D Combat Assistant')
        self.resize(1440, 950)
        self.setMinimumSize(860, 600)
        central = QWidget()
        central.setObjectName('root')
        self.setCentralWidget(central)
        base = QHBoxLayout(central)
        base.setSpacing(0)
        base.setContentsMargins(0, 0, 0, 0)

        self.sidebar = QFrame()
        self.sidebar.setObjectName('sidebar')
        nav = QVBoxLayout(self.sidebar)
        nav.setContentsMargins(0, 65, 0, 18)
        nav.setSpacing(20)
        self.navs = {}
        for key, text, black, white in (
            ('library', 'Библиотека', 'book_dark.png', 'book_white.png'),
            ('battle', 'Битва', 'battle_dark.png', 'battle_white.png'),
            ('history', 'История', 'history_dark.png', 'history_white.png'),
        ):
            entry = button(text, 'navButton', partial(self.show_tab, key))
            entry.setMinimumHeight(64)
            entry.setIconSize(QSize(35, 35))
            entry.setProperty('black', black)
            entry.setProperty('white', white)
            self.navs[key] = entry
            nav.addWidget(entry)
        nav.addStretch()
        self.connection = label('Подключаемся…', 'muted', True)
        self.connection.setStyleSheet('color: #5C522F; font-size: 12px; padding: 10px;')
        nav.addWidget(self.connection)
        base.addWidget(self.sidebar)

        # Dedicated content column: the battle actions live below the scroll
        # viewport, so they remain reachable with dozens of combatants.
        self.content_host = QWidget()
        self.content_host.setObjectName('contentHost')
        content_layout = QVBoxLayout(self.content_host)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(0)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content_layout.addWidget(self.scroll, 1)

        self.combat_footer = QFrame()
        self.combat_footer.setObjectName('combatFooter')
        footer_layout = QVBoxLayout(self.combat_footer)
        footer_layout.setContentsMargins(26, 9, 26, 10)
        footer_layout.setSpacing(8)

        # All combat interaction is reachable without scrolling to the details
        # card.  The focus id is looked up *when the button is clicked*, so a
        # newly selected combatant is always the target of an HP change.
        self.combat_quick = QFrame()
        self.combat_quick.setObjectName('combatQuickActions')
        quick_row = QHBoxLayout(self.combat_quick)
        quick_row.setContentsMargins(12, 5, 12, 5)
        quick_row.setSpacing(12)
        self.combat_quick_name = label('', 'sectionTitle')
        self.combat_quick_name.setObjectName('quickCombatantName')
        self.combat_quick_name.setMaximumWidth(250)
        quick_row.addWidget(self.combat_quick_name, 1)
        self.combat_quick_hp = label('', 'sectionTitle')
        self.combat_quick_hp.setObjectName('quickCombatantHP')
        self.combat_quick_hp.setMinimumWidth(75)
        quick_row.addWidget(self.combat_quick_hp)
        self.combat_quick_damage = button('−HP', 'danger',
                                          lambda: self.change_hp(self.focus_id, -1))
        self.combat_quick_damage.setObjectName('quickDamage')
        quick_row.addWidget(self.combat_quick_damage)
        self.combat_quick_heal = button('+HP', 'teal',
                                        lambda: self.change_hp(self.focus_id, 1))
        self.combat_quick_heal.setObjectName('quickHeal')
        quick_row.addWidget(self.combat_quick_heal)
        footer_layout.addWidget(self.combat_quick)

        footer_buttons = QHBoxLayout()
        footer_buttons.setSpacing(12)
        self.combat_footer_status = label('', 'muted')
        self.combat_footer_status.setObjectName('combatFooterStatus')
        footer_buttons.addWidget(self.combat_footer_status)
        footer_buttons.addStretch(1)
        self.combat_finish_button = button('Завершить бой', 'dangerOutline', self.finish_battle)
        self.combat_finish_button.setObjectName('finishBattleButton')
        footer_buttons.addWidget(self.combat_finish_button)
        self.combat_next_button = button('Следующий ход  →', 'gold', self.next_turn)
        self.combat_next_button.setObjectName('nextTurnButton')
        footer_buttons.addWidget(self.combat_next_button)
        footer_layout.addLayout(footer_buttons)
        content_layout.addWidget(self.combat_footer)
        self.combat_footer.hide()
        base.addWidget(self.content_host, 1)
        # Block input while loading, but avoid globally disabling the library.
        # Disabling the scroll area used to turn every styled +/- button gray
        # twice during save + refresh, which looked like repeated flashing.
        self._library_busy_shield = QWidget(self.scroll.viewport())
        self._library_busy_shield.setObjectName('libraryBusyShield')
        self._library_busy_shield.setAttribute(
            Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self._library_busy_shield.setAutoFillBackground(False)
        self._library_busy_shield.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._library_busy_shield.hide()
        self._update_nav()
        self.render()
        self.refresh_data()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.sidebar.setFixedWidth(max(170, min(275, round(self.width() * 0.208))))
        if self._library_busy_shield.isVisible():
            self._library_busy_shield.setGeometry(self.scroll.viewport().rect())
        if self.tab == 'library' and self._grid:
            QTimer.singleShot(0, self.reflow_cards)

    def perform(self, work, on_ok, *, reload=False):
        if self._busy:
            return
        self._busy = True
        # During library save/delete we used to disable the *whole* QScrollArea
        # for the write and again for refresh_data(). Qt then repainted every
        # +/- button using :disabled styles, producing visible flicker.
        # Instead, cover the viewport with an invisible mouse/keyboard shield:
        # inputs are still blocked, but their visual state does not change.
        library_request = self.tab == 'library'
        if library_request:
            shield = self._library_busy_shield
            shield.setGeometry(self.scroll.viewport().rect())
            shield.raise_()
            shield.show()
            shield.setFocus()
        else:
            self.scroll.setEnabled(False)
        self.connection.setText('⏳ Выполняется запрос…')
        worker = Worker(work)
        self._workers.add(worker)
        worker.signals.success.connect(on_ok)
        worker.signals.failure.connect(self._error)

        def finish():
            self._workers.discard(worker)
            self._busy = False
            if library_request:
                self._library_busy_shield.hide()
            else:
                self.scroll.setEnabled(True)
            self.connection.setText('● API: подключено' if not self._load_failed else '○ API: нет соединения')
        worker.signals.completed.connect(finish)
        self.pool.start(worker)

    def _error(self, reason):
        if 'Не удалось связаться с backend' in reason:
            self._load_failed = True
        QMessageBox.warning(self, 'Ошибка', reason)

    def refresh_data(self, after=None):
        def load():
            return (self.api.characters(), self.api.monsters(), self.api.encounters())

        def receive(items):
            self.characters, self.monsters, self.encounters = items
            self._load_failed = False
            if after:
                after()
            else:
                self.render()
        self.perform(load, receive)

    def show_tab(self, name):
        if self._busy:
            return
        # The completion screen is a one-time result, not a persistent battle
        # page.  Show it immediately after finishing, but after leaving it
        # return to the ordinary start page when the Battle tab is opened.
        if self.tab == 'battle' and self.battle_stage == 'finished':
            self.battle_stage = 'home'
            self.current = None
            self.focus_id = None
        self.tab = name
        self.edit_type = None
        self.edit_obj = None
        self.history_id = None
        self._update_nav()
        self.render()
        if name == 'history':
            self.refresh_data()

    def _update_nav(self):
        for key, obj in self.navs.items():
            active = key == self.tab
            obj.setProperty('active', 'true' if active else 'false')
            obj.setIcon(icon(obj.property('white') if active else obj.property('black')))
            obj.style().unpolish(obj)
            obj.style().polish(obj)

    def show_page(self, content, *, preserve_scroll=False):
        self._grid = None
        self._cards = []
        previous_scroll = self.scroll.verticalScrollBar().value() if preserve_scroll else 0
        self.combat_footer.hide()
        self.scroll.setWidget(content)
        if preserve_scroll:
            # setWidget() can recalculate page size on the next Qt layout pass.
            # Restore again after layout, but only if this page is still current.
            def restore_scroll():
                if self.scroll.widget() is content:
                    bar = self.scroll.verticalScrollBar()
                    bar.setValue(min(previous_scroll, bar.maximum()))
            restore_scroll()
            QTimer.singleShot(0, restore_scroll)
        else:
            self.scroll.verticalScrollBar().setValue(0)

    def render(self):
        if self.tab == 'library':
            self.render_form() if self.edit_type else self.render_library()
        elif self.tab == 'history':
            self.render_history_details() if self.history_id else self.render_history()
        else:
            {
                'home': self.render_battle_home,
                'select': self.render_selection,
                'late_select': self.render_selection,
                'initiative': self.render_initiative,
                'late_initiative': self.render_initiative,
                'ties': self.render_ties,
                'tie_results': self.render_tie_results,
                'combat': self.render_combat,
                'finished': self.render_finished,
            }.get(self.battle_stage, self.render_battle_home)()

    # -------------------- LIBRARY --------------------
    def library_items(self):
        items = [('player', c) for c in self.characters]
        items += [('npc', m) for m in self.monsters]
        term = self.library_filter.strip().casefold()
        return [(kind, item) for kind, item in items
                if term in item.get('name', '').casefold()]

    def render_library(self):
        page, layout = page_column(margins=(48, 57, 45, 36), spacing=35)
        top = QHBoxLayout()
        top.setSpacing(20)
        search = QLineEdit(self.library_filter)
        search.setPlaceholderText('⌕  Поиск')
        search.setMaximumWidth(400)
        search.textChanged.connect(self._search_library)
        top.addWidget(search)
        top.addStretch()
        top.addWidget(button('＋ Создать', 'plain', self.create_form))
        layout.addLayout(top)

        # Display character templates and bestiary NPCs in separate sections.
        # Cards are created for ALL records, not only matches of the current
        # search, so changing a search query can reveal previous hidden items.
        card_groups = {
            'player': [self.library_card('player', item) for item in self.characters],
            'npc': [self.library_card('npc', item) for item in self.monsters],
        }
        sections = {}
        grids = {}
        empty_groups = {}
        for kind, title in (('player', 'Персонажи'), ('npc', 'NPC')):
            section = QWidget()
            section.setObjectName(f'librarySection_{kind}')
            section_layout = QVBoxLayout(section)
            section_layout.setContentsMargins(0, 0, 0, 0)
            section_layout.setSpacing(16)

            heading = label(title, 'sectionTitle')
            heading.setObjectName('librarySectionTitle')
            section_layout.addWidget(heading)
            section_layout.addWidget(horizontal_line())

            grid = QGridLayout()
            grid.setHorizontalSpacing(24)
            grid.setVerticalSpacing(24)
            grid.setAlignment(Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft)
            section_layout.addLayout(grid)

            empty_text = label(
                'Пока нет персонажей.' if kind == 'player' else 'Пока нет NPC.',
                'muted', True)
            section_layout.addWidget(empty_text)
            layout.addWidget(section)
            sections[kind] = section
            grids[kind] = grid
            empty_groups[kind] = empty_text

        no_results = label('По запросу ничего не найдено.', 'muted', True)
        layout.addWidget(no_results)
        layout.addStretch(1)

        self.show_page(page)
        self._grid = grids['player']  # compatibility with the resize handler
        self._library_grids = grids
        self._library_sections = sections
        self._library_card_groups = card_groups
        self._library_empty_groups = empty_groups
        self._library_no_results = no_results
        self._cards = card_groups['player'] + card_groups['npc']
        self.reflow_cards()

    def _search_library(self, text):
        self.library_filter = text
        # Reflow the existing cards without recreating the focused search box.
        self.reflow_cards()

    def library_card(self, kind, data):
        # No avatar: the API has no character image, so it only wastes space.
        # A fixed-height card and a three-line preview prevent text overlap.
        box = QFrame()
        box.setObjectName('card')
        box.setProperty('name', data['name'])
        box.setFixedSize(225, 224)
        inside = QVBoxLayout(box)
        inside.setContentsMargins(14, 12, 14, 11)
        inside.setSpacing(6)

        full_name = str(data['name'])
        name = label('', 'libraryCardName')
        name.setStyleSheet(f'font-size: 19px; color: {NAVY}; border: none;')
        name.setTextFormat(Qt.TextFormat.PlainText)
        name.setFixedHeight(27)
        name.ensurePolished()
        name.setText(name.fontMetrics().elidedText(
            full_name, Qt.TextElideMode.ElideRight, 195))
        name.setToolTip(full_name)
        inside.addWidget(name)

        type_label = 'Персонаж' if kind == 'player' else 'NPC'
        info_text = (f"Мод: {int(data.get('initiative_modifier', 0)):+d} · "
                     f"HP: {data.get('max_hp', 0)} · {type_label}")
        info = label('', 'muted')
        info.setStyleSheet(f'font-size: 12px; color: {MUTED}; border: none;')
        info.setTextFormat(Qt.TextFormat.PlainText)
        info.setFixedHeight(19)
        info.ensurePolished()
        info.setText(info.fontMetrics().elidedText(
            info_text, Qt.TextElideMode.ElideRight, 195))
        info.setToolTip(info_text)
        inside.addWidget(info)

        heading = label('Описание', 'muted')
        heading.setStyleSheet(f'font-size: 12px; color: {MUTED}; border: none;')
        heading.setFixedHeight(18)
        inside.addWidget(heading)

        # Keep the exact original for the tooltip, including trailing spaces.
        # Only the three-line preview is normalized by compact_description().
        value = data.get('description')
        full_description = str(value) if value is not None else ''
        preview = label('', 'libraryDescriptionPreview')
        preview.setTextFormat(Qt.TextFormat.PlainText)
        preview.setStyleSheet(f'font-size: 13px; color: {MUTED}; border: none;')
        preview.setFixedHeight(55)
        preview.setWordWrap(False)  # compact_description inserts exact line breaks.
        preview.ensurePolished()
        preview.setText(compact_description(
            full_description, preview.fontMetrics(), max_width=195, max_lines=3)
            if full_description.strip() else 'Описание не добавлено')
        preview.setToolTip(full_description)
        inside.addWidget(preview, alignment=Qt.AlignmentFlag.AlignTop)

        inside.addStretch(1)
        actions = QHBoxLayout()
        actions.setSpacing(8)
        edit = button('', 'plain', partial(self.open_edit, kind, data), 'pencil.png', 25)
        delete = button('', 'plain', partial(self.delete_template, kind, data), 'trash.png', 26)
        edit.setFixedSize(38, 34)
        delete.setFixedSize(38, 34)
        edit.setToolTip(f'Редактировать: {full_name}')
        delete.setToolTip(f'Удалить: {full_name}')
        actions.addWidget(edit)
        actions.addStretch()
        actions.addWidget(delete)
        inside.addLayout(actions)
        return box

    def reflow_cards(self):
        if not self._grid or not getattr(self, '_library_grids', None):
            return
        term = self.library_filter.strip().casefold()
        width = max(225, self.scroll.viewport().width() - 110)
        cols = max(1, min(5, (width + 24) // (225 + 24)))
        total_visible = 0

        for kind in ('player', 'npc'):
            grid = self._library_grids[kind]
            cards = self._library_card_groups[kind]
            matches = [card for card in cards
                       if term in card.property('name').casefold()]
            total_visible += len(matches)

            # QGridLayout.takeAt removes positions but does not destroy cards.
            while grid.count():
                grid.takeAt(0)
            for i, card in enumerate(matches):
                grid.addWidget(card, i // cols, i % cols)
                card.show()
            for card in cards:
                if card not in matches:
                    card.hide()

            # Empty sections remain labelled when the search is blank.
            # While searching, hide sections with no matching entries.
            self._library_empty_groups[kind].setVisible(not cards and not term)
            self._library_sections[kind].setVisible(bool(matches) or not term)

        self._library_no_results.setVisible(bool(term) and total_visible == 0)

    def create_form(self):
        self.edit_type = 'player'
        self.edit_obj = None
        self.render_form()

    def open_edit(self, kind, data):
        self.edit_type = kind
        self.edit_obj = data
        self.render_form()

    def render_form(self):
        editing = self.edit_obj is not None
        title = 'Редактирование' if editing else 'Создание игрока'
        page, layout = page_column(margins=(65, 90, 50, 40), spacing=40)
        layout.addLayout(header(title, self._close_form))
        panel = QFrame()
        panel.setMaximumWidth(740)
        form = QGridLayout(panel)
        form.setContentsMargins(18, 10, 18, 10)
        form.setHorizontalSpacing(36)
        form.setVerticalSpacing(20)
        form.addWidget(label('Тип'), 0, 0)
        kind_row = QHBoxLayout()
        kind_player = button('Персонаж', 'gold', partial(self._choose_kind, 'player'))
        kind_npc = button('NPC', 'outline', partial(self._choose_kind, 'npc'))
        self._kind_player, self._kind_npc = kind_player, kind_npc
        kind_row.addWidget(kind_player)
        kind_row.addWidget(kind_npc)
        kind_row.addStretch()
        form.addLayout(kind_row, 0, 1)
        name = QLineEdit(self.edit_obj.get('name', '') if editing else '')
        name.setMaxLength(100)
        modifier_field, modifier = number_stepper(
            -99, 99, int(self.edit_obj.get('initiative_modifier', 0)) if editing else 0,
            object_name='modifierInput', spin_width=78)
        hp_field, hp = number_stepper(
            1, 100000, int(self.edit_obj.get('max_hp', 20)) if editing else 20,
            object_name='maxHpInput', spin_width=96)
        for row, (caption, field) in enumerate((('Имя', name), ('Модиф.', modifier_field),
                                                ('Макс. HP', hp_field)), 1):
            form.addWidget(label(caption), row, 0)
            form.addWidget(field, row, 1)
        description = QPlainTextEdit()
        description.setObjectName('characterDescription')
        description.setPlaceholderText('Внешность, характер, история и другие особенности (необязательно)')
        description.setPlainText(str(self.edit_obj.get('description') or '') if editing else '')
        description.setMinimumHeight(100)
        description.setMaximumHeight(150)
        description.setTabChangesFocus(True)
        form.addWidget(label('Описание'), 4, 0, alignment=Qt.AlignmentFlag.AlignTop)
        form.addWidget(description, 4, 1)
        actions = QHBoxLayout()
        actions.addStretch()
        actions.addWidget(button('Отмена', 'outline', self._close_form))
        actions.addWidget(button('Сохранить' if editing else 'Создать', 'gold',
                                 lambda: self.save_template(name.text(), modifier.value(), hp.value(),
                                                            description.toPlainText())))
        form.addLayout(actions, 5, 1)
        layout.addWidget(panel, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch()
        self.show_page(page)
        self._choose_kind(self.edit_type)
        if editing:
            kind_player.setEnabled(False)
            kind_npc.setEnabled(False)

    def _choose_kind(self, kind):
        self.edit_type = kind
        self._kind_player.setObjectName('gold' if kind == 'player' else 'outline')
        self._kind_npc.setObjectName('gold' if kind == 'npc' else 'outline')
        for w in (self._kind_player, self._kind_npc):
            w.style().unpolish(w)
            w.style().polish(w)

    def _close_form(self):
        self.edit_type = None
        self.edit_obj = None
        self.render_library()

    def save_template(self, name, modifier, hp, description=''):
        name = name.strip()
        if not name:
            QMessageBox.information(self, 'Проверь ввод', 'Укажи имя персонажа.')
            return
        all_items = self.characters + self.monsters
        current_id = self.edit_obj.get('id') if self.edit_obj else None
        if any(c['name'].casefold() == name.casefold() and c['id'] != current_id for c in all_items):
            QMessageBox.information(self, 'Имя занято', 'Такое имя уже есть в библиотеке.')
            return
        kind = self.edit_type
        payload = {'name': name, 'initiative_modifier': modifier, 'max_hp': hp,
                   'description': description}
        old = self.edit_obj

        def save():
            if old:
                return (self.api.update_character(old['id'], payload) if kind == 'player'
                        else self.api.update_monster(old['id'], payload))
            return (self.api.create_character({**payload, 'type': 'player'}) if kind == 'player'
                    else self.api.create_monster({**payload, 'type': 'npc'}))
        self.perform(save, lambda _: self._after_library_change())

    def _after_library_change(self):
        self.edit_type = None
        self.edit_obj = None
        # A refresh runs once the current request's worker completes.
        QTimer.singleShot(30, self.refresh_data)

    def delete_template(self, kind, data):
        if not confirm_action(self, 'Удалить персонажа',
                              f"Удалить «{data['name']}» из библиотеки?", 'Удалить'):
            return
        def work():
            return (self.api.delete_character(data['id']) if kind == 'player'
                    else self.api.delete_monster(data['id']))
        self.perform(work, lambda _: QTimer.singleShot(30, self.refresh_data))

    # -------------------- HISTORY --------------------
    def render_history(self):
        page, layout = page_column(margins=(65, 58, 68, 45), spacing=35)
        top = QHBoxLayout()
        search = QLineEdit(self.history_filter)
        search.setPlaceholderText('⌕  Поиск')
        search.setMaximumWidth(390)
        search.textChanged.connect(self._search_history)
        top.addWidget(search)
        top.addStretch()
        completed = [e for e in self.encounters if e.get('status') == 'completed']
        if completed:
            clear_button = button('Очистить историю', 'dangerOutline', self.clear_history)
            clear_button.setObjectName('clearHistoryButton')
            clear_button.setToolTip('Удалить все завершённые бои, не трогая текущий')
            top.addWidget(clear_button)
        layout.addLayout(top)
        self._history_cards = []
        for e in completed:
            card = QFrame()
            card.setObjectName('panel')
            card.setMaximumWidth(820)
            row = QHBoxLayout(card)
            row.setContentsMargins(16, 12, 14, 12)
            row.addWidget(QLabel('⚔'), 0)
            description = QVBoxLayout()
            description.addWidget(label(e['title']))
            description.addWidget(label(f"Создан: {format_history_datetime(e.get('created_at'))}", 'muted'))
            description.addWidget(label(f"Завершён: {format_history_datetime(e.get('finished_at'))}", 'muted'))
            row.addLayout(description, 1)
            row.addWidget(label(f"Раундов: {e.get('current_round',1)}", 'muted'))
            row.addWidget(button('➜', 'plain', partial(self.open_history, e['id'])))
            remove = button('Удалить', 'dangerOutline',
                            partial(self.delete_history_battle, e['id']))
            remove.setObjectName('deleteHistoryBattle')
            remove.setToolTip('Безвозвратно удалить эту запись из истории')
            row.addWidget(remove)
            layout.addWidget(card)
            self._history_cards.append((e['title'], card))
        if not completed:
            layout.addWidget(label('Завершённых сражений пока нет.', 'muted'))
        layout.addStretch()
        self.show_page(page)
        self._search_history(self.history_filter)

    def _search_history(self, text):
        self.history_filter = text
        for title, card in getattr(self, '_history_cards', []):
            card.setVisible(text.casefold() in title.casefold())

    def open_history(self, id):
        self.history_id = id
        self.render_history_details()

    def render_history_details(self):
        e = next((e for e in self.encounters if e['id'] == self.history_id), None)
        if e is None:
            self.history_id = None
            self.render_history()
            return
        page, layout = page_column(margins=(65, 58, 65, 36), spacing=30)
        actions = QWidget()
        action_row = QHBoxLayout(actions)
        action_row.setContentsMargins(0, 0, 0, 0)
        action_row.setSpacing(9)
        action_row.addWidget(button('Экспорт JSON', 'outline',
                                    partial(self.export_history, e['id'])))
        remove = button('Удалить', 'dangerOutline',
                        partial(self.delete_history_battle, e['id']))
        remove.setObjectName('deleteHistoryBattleDetails')
        action_row.addWidget(remove)
        layout.addLayout(header('История', lambda: self._back_history(), actions))
        layout.addWidget(label('⚔  ' + e['title'], 'sectionTitle'))
        layout.addWidget(label(f"Создан: {format_history_datetime(e.get('created_at'))}", 'muted'))
        layout.addWidget(label(f"Завершён: {format_history_datetime(e.get('finished_at'))}    ·    Раундов: {e.get('current_round', 1)}", 'muted'))
        columns = QHBoxLayout()
        columns.setSpacing(35)
        card = QFrame()
        card.setObjectName('panel')
        left = QVBoxLayout(card)
        left.setContentsMargins(15, 15, 15, 15)
        left.addWidget(label('Участники сражения', 'sectionTitle'))
        left.addWidget(horizontal_line())
        for person in sort_combatants(e):
            left.addWidget(label(f"{'✦' if not person.get('is_npc') else '⚔'}  {person['name']}    {person.get('current_hp',0)}/{person.get('max_hp',0)} HP"))
            left.addWidget(horizontal_line())
        left.addStretch()
        right_card = QFrame()
        right_card.setObjectName('panel')
        right = QVBoxLayout(right_card)
        right.setContentsMargins(15, 15, 15, 15)
        right.addWidget(label('Порядок ходов (инициатива)', 'sectionTitle'))
        right.addWidget(horizontal_line())
        for i, person in enumerate(sort_combatants(e), 1):
            right.addWidget(label(f"{i}.  {person['name']}       {person.get('total_initiative') if person.get('total_initiative') is not None else '—'}"))
            right.addWidget(horizontal_line())
        right.addStretch()
        columns.addWidget(card, 1)
        columns.addWidget(right_card, 1)
        layout.addLayout(columns)
        layout.addStretch()
        self.show_page(page)

    def _back_history(self):
        self.history_id = None
        self.render_history()

    def delete_history_battle(self, encounter_id):
        record = next((e for e in self.encounters
                       if str(e.get('id')) == str(encounter_id)
                       and e.get('status') == 'completed'), None)
        if record is None:
            return
        if not destructive_confirm(
            self, 'Удалить бой из истории?',
            f"Бой «{record.get('title', 'Без названия')}» будет удалён безвозвратно. "
            'Библиотека персонажей и NPC сохранится.', 'Удалить бой'
        ):
            return

        def removed(_):
            self.encounters = [e for e in self.encounters
                               if str(e.get('id')) != str(encounter_id)]
            if self.history_id == encounter_id:
                self.history_id = None
            self.render_history()

        self.perform(lambda: self.api.delete_encounter(encounter_id), removed)

    def clear_history(self):
        completed = [e for e in self.encounters if e.get('status') == 'completed']
        if not completed:
            return
        count = len(completed)
        if not destructive_confirm(
            self, 'Очистить всю историю?',
            f'Будут безвозвратно удалены {count} завершённых боёв. '
            'Незавершённые бои и библиотека не затрагиваются.', 'Очистить историю'
        ):
            return

        def removed(_):
            self.encounters = [e for e in self.encounters
                               if e.get('status') != 'completed']
            self.history_id = None
            self.render_history()

        self.perform(self.api.clear_history, removed)

    def export_history(self, encounter_id):
        def saved(data):
            path, _ = QFileDialog.getSaveFileName(self, 'Сохранить историю боя',
                                                  f'бой_{encounter_id[:8]}.json', 'JSON (*.json)')
            if path:
                try:
                    Path(path).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
                    QMessageBox.information(self, 'Готово', 'История боя сохранена в JSON.')
                except OSError as exc:
                    self._error(f'Не удалось записать файл: {exc}')
        self.perform(lambda: self.api.export_encounter(encounter_id), saved)

    # -------------------- BATTLE --------------------
    def render_battle_home(self):
        page, layout = page_column(margins=(40, 65, 40, 40), spacing=14)
        layout.addStretch(1)
        image = QLabel()
        image.setPixmap(QPixmap(str(ASSETS / 'icons' / 'battle_blue.png')).scaled(
            76, 76, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
        image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centered(layout, image)
        centered(layout, label('Битва', 'heroTitle'))
        ongoing = next((e for e in self.encounters if e.get('status') == 'in_progress'), None)
        if ongoing:
            hint_text = 'Продолжите незавершённый бой или начните новое сражение'
        else:
            hint_text = 'Начните новое сражение и управляйте порядком ходов'
        hint = label(hint_text, wrap=True)
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centered(layout, hint)
        layout.addSpacing(38)
        start = button('Начать бой', 'gold', self.start_selection)
        start.setObjectName('battleHomeStart')
        start.setFixedWidth(280)
        centered(layout, start)
        # История уже доступна в постоянной боковой панели.  Вторая кнопка
        # здесь только переключала вкладку, не открывая конкретный бой.
        if ongoing:
            resume = button('Продолжить текущий бой', 'outline', partial(self.resume_encounter, ongoing))
            resume.setObjectName('battleHomeResume')
            resume.setFixedWidth(280)
            centered(layout, resume)
        layout.addStretch(2)
        self.show_page(page)

    def start_selection(self):
        # The real 'Start battle' action is on the home screen. Do not silently
        # drop a stored in-progress encounter, even across app restarts.
        if self._busy:
            return
        if self.battle_stage == 'home':
            active = (self.current if self.current and
                      self.current.get('status') == 'in_progress' else None)
            if active is None:
                active = next((e for e in self.encounters
                               if e.get('status') == 'in_progress'), None)
            if active is not None:
                dialog = ActiveBattleChoiceDialog(self, active)
                if dialog.exec() != QDialog.DialogCode.Accepted:
                    return
                if dialog.choice == 'continue':
                    # Reload to avoid restoring an old in-memory round.
                    self.perform(lambda: self.api.encounter(active['id']),
                                 self.resume_encounter)
                    return
                if dialog.choice != 'discard':
                    return
                eid = active['id']

                def discarded(_):
                    self.encounters = [e for e in self.encounters
                                       if e.get('id') != eid]
                    if self.current and self.current.get('id') == eid:
                        self.current = None
                    self._begin_selection()

                # Only discard after explicit consent, and enter selection
                # only after the backend confirms deletion.
                self.perform(lambda: self.api.delete_encounter(eid), discarded)
                return
        self._begin_selection()

    def _begin_selection(self):
        self.selected.clear()
        self.npc_counts.clear()
        self.rolls.clear()
        self.tie_rolls.clear()
        self.tie_result_groups.clear()
        self.current = None
        self.focus_id = None
        self.battle_stage = 'select'
        self.render()

    def resume_encounter(self, encounter):
        self.current = encounter
        self.battle_stage = 'combat'
        self.focus_id = encounter.get('active_combatant_id')
        self.render()

    def _all_templates(self):
        players = self.characters
        if self.battle_stage in ('late_select', 'late_initiative') and self.current:
            # A player already participating must not be added twice from the library.
            present_ids = {
                str(member['character_id'])
                for member in self.current.get('combatants', [])
                if member.get('character_id')
            }
            players = [c for c in players if str(c['id']) not in present_ids]
        return [('player', c) for c in players] + [('npc', m) for m in self.monsters]

    @staticmethod
    def _key(kind, item):
        return f"{kind}:{item['id']}"

    def _selected_templates(self):
        """Return selected (kind, template, quantity); players always have 1."""
        result = []
        for kind, item in self._all_templates():
            key = self._key(kind, item)
            if key not in self.selected:
                continue
            count = self.npc_counts.get(key, 1) if kind == 'npc' else 1
            if count > 0:
                result.append((kind, item, count))
        return result

    def _selection_changed(self, key, checked):
        """Checkbox/removal action; keep NPC spinbox and preview in sync."""
        if checked:
            self.selected.add(key)
        else:
            self.selected.discard(key)
        if key.startswith('npc:'):
            if checked:
                self.npc_counts[key] = max(1, self.npc_counts.get(key, 0))
            else:
                self.npc_counts.pop(key, None)
            spin = self._selection_npc_spins.get(key)
            if spin is not None:
                value = self.npc_counts.get(key, 0)
                if spin.value() != value:
                    spin.blockSignals(True)
                    spin.setValue(value)
                    spin.blockSignals(False)
                    refresh_stepper_buttons(spin)
        else:
            check = self._selection_player_checks.get(key)
            if check is not None and check.isChecked() != checked:
                check.blockSignals(True)
                check.setChecked(checked)
                check.blockSignals(False)
        self._update_selection_summary()

    def _npc_quantity_changed(self, key, count):
        """NPC 0 means unselected, any positive quantity means selected."""
        if count > 0:
            self.selected.add(key)
            self.npc_counts[key] = count
        else:
            self.selected.discard(key)
            self.npc_counts.pop(key, None)
        self._update_selection_summary()

    def _update_selection_summary(self):
        # Refresh only the right sidebar, keeping spinbox focus while typing.
        rows = self._selection_rows
        if rows is None:
            return
        while rows.count():
            child = rows.takeAt(0)
            old_widget = child.widget()
            if old_widget is not None:
                # Detach immediately so stale summary rows are not searchable or
                # clickable before Qt processes deferred widget destruction.
                old_widget.setParent(None)
                old_widget.deleteLater()
        selected = self._selected_templates()
        total = sum(quantity for _, _, quantity in selected)
        if self._selection_summary_label is not None:
            self._selection_summary_label.setText(f'Выбрано: {total}')
        if self._selection_next_button is not None:
            self._selection_next_button.setEnabled(total > 0)
        if not selected:
            rows.addWidget(label('Пока никого не выбрали', 'muted'))
        for kind, item, quantity in selected:
            key = self._key(kind, item)
            entry = QFrame()
            line = QHBoxLayout(entry)
            line.setContentsMargins(10, 7, 10, 7)
            line.setSpacing(8)
            text = item['name'] + (f' × {quantity}' if kind == 'npc' and quantity > 1 else '')
            title = label(text)
            title.setToolTip(text)
            line.addWidget(title, 1)
            remove = button('×', 'plain', partial(self._selection_changed, key, False))
            remove.setObjectName('removeSelectedParticipant')
            remove.setToolTip(f'Убрать: {item["name"]}')
            line.addWidget(remove)
            entry.setObjectName('selectionSummaryItem')
            rows.addWidget(entry)

    def render_selection(self):
        """Two readable groups with compact selection and summary cards."""
        late = self.battle_stage == 'late_select'
        page, layout = page_column(margins=(32, 24, 32, 25), spacing=15)
        layout.addLayout(header('Добавление в текущий бой' if late else 'Выбор участников',
                                self._cancel_late_add if late else self._to_battle_home))
        if late:
            layout.addWidget(label(
                'Выберите подкрепление: новые участники начнут ходить со следующего раунда.',
                'muted', True))

        body = QHBoxLayout()
        body.setSpacing(18)
        available_panel = QFrame()
        available_panel.setObjectName('selectionAvailablePanel')
        left = QVBoxLayout(available_panel)
        left.setContentsMargins(16, 16, 16, 16)
        left.setSpacing(14)
        filter_box = QLineEdit()
        filter_box.setObjectName('selectionSearch')
        filter_box.setPlaceholderText('⌕  Поиск по имени')
        left.addWidget(filter_box)

        self._selection_npc_spins = {}
        self._selection_player_checks = {}
        searchable = []
        groups = []
        templates = self._all_templates()
        for kind, group_title in (('player', 'Персонажи'), ('npc', 'NPC')):
            group = QFrame()
            group.setObjectName('selectionGroup')
            column = QVBoxLayout(group)
            column.setContentsMargins(0, 0, 0, 0)
            column.setSpacing(7)
            group_header = label(group_title, 'sectionTitle')
            group_header.setObjectName('selectionGroupTitle')
            column.addWidget(group_header)
            members = [item for entry_kind, item in templates if entry_kind == kind]
            for item in members:
                row = QFrame()
                row.setObjectName('selectionItem')
                row.setProperty('name', item['name'])
                r = QHBoxLayout(row)
                r.setContentsMargins(12, 8, 12, 8)
                r.setSpacing(10)
                key = self._key(kind, item)
                if kind == 'player':
                    check = QCheckBox()
                    check.setChecked(key in self.selected)
                    check.toggled.connect(partial(self._selection_changed, key))
                    check.setToolTip('Добавить игрока в бой')
                    self._selection_player_checks[key] = check
                    r.addWidget(check)
                col = QVBoxLayout()
                col.setSpacing(2)
                name = label(item['name'])
                name.setObjectName('selectionItemName')
                col.addWidget(name)
                sub = label(
                    f"{'Игрок' if kind == 'player' else 'NPC'} · "
                    f"Мод. {int(item.get('initiative_modifier', 0)):+d} · {item.get('max_hp')} HP",
                    'muted')
                col.addWidget(sub)
                r.addLayout(col, 1)
                if kind == 'npc':
                    quantity_field, quantity = number_stepper(
                        0, 99, self.npc_counts.get(key, 1) if key in self.selected else 0,
                        object_name='npcQuantity', suffix=' шт.', spin_width=79)
                    quantity.setToolTip('Количество одинаковых NPC в этом бою. 0 — не выбран.')
                    quantity.valueChanged.connect(partial(self._npc_quantity_changed, key))
                    self._selection_npc_spins[key] = quantity
                    r.addWidget(quantity_field)
                column.addWidget(row)
                searchable.append((group, row, item['name'].casefold()))
            if not members:
                column.addWidget(label(
                    'В этой категории пока никого нет.' if kind == 'player'
                    else 'Добавьте NPC в Библиотеке.', 'muted'))
            left.addWidget(group)
            groups.append((group, members))
        if not templates:
            left.addWidget(label('Сначала добавьте участников в Библиотеке.', 'muted'))

        def search_rows(text):
            needle = text.casefold().strip()
            for _group, row, name in searchable:
                row.setVisible(needle in name)
            for group, members in groups:
                group.setVisible(not needle or any(
                    needle in item['name'].casefold() for item in members))
        filter_box.textChanged.connect(search_rows)

        summary_panel = QFrame()
        summary_panel.setObjectName('selectionSummaryPanel')
        right = QVBoxLayout(summary_panel)
        right.setContentsMargins(16, 16, 16, 16)
        right.setSpacing(10)
        self._selection_summary_label = label('', 'sectionTitle')
        self._selection_summary_label.setObjectName('selectedParticipantCount')
        right.addWidget(self._selection_summary_label)
        right.addWidget(label('Выбранные участники', 'muted'))
        rows_container = QWidget()
        self._selection_rows = QVBoxLayout(rows_container)
        self._selection_rows.setContentsMargins(0, 0, 0, 0)
        self._selection_rows.setSpacing(6)
        right.addWidget(rows_container)
        right.addStretch()
        body.addWidget(available_panel, 3, Qt.AlignmentFlag.AlignTop)
        body.addWidget(summary_panel, 2, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(body)
        layout.addStretch(1)
        footer = QHBoxLayout()
        footer.addStretch()
        self._selection_next_button = button(
            'Далее: броски d20' if late else 'Далее', 'gold',
            self._to_late_initiative if late else self._to_initiative)
        self._selection_next_button.setMinimumWidth(200)
        footer.addWidget(self._selection_next_button)
        layout.addLayout(footer)
        self.show_page(page)
        self._update_selection_summary()

    def _to_battle_home(self):
        self.battle_stage = 'home'
        self.render()

    def open_late_selection(self):
        """Start selecting reinforcements without discarding the ongoing encounter."""
        if not self.current or self.current.get('status') != 'in_progress':
            return
        self.selected.clear()
        self.npc_counts.clear()
        self.rolls.clear()
        self.battle_stage = 'late_select'
        self.render()

    def _cancel_late_add(self):
        # The active combatant and round live in self.current and stay unchanged.
        self.battle_stage = 'combat'
        self.render()

    def _to_late_initiative(self):
        if self._selected_templates():
            self.battle_stage = 'late_initiative'
            self.render()

    def _to_initiative(self):
        if not self.selected:
            return
        self.battle_stage = 'initiative'
        self.render()

    def render_initiative(self):
        late = self.battle_stage == 'late_initiative'
        page, layout = page_column(margins=(65, 62, 65, 42), spacing=30)
        layout.addLayout(header('Инициатива подкрепления' if late else 'Ввод инициативы',
                                self._to_late_selection if late else self._to_selection))
        table = QFrame()
        table.setObjectName('panel')
        table.setMaximumWidth(950)
        grid = QGridLayout(table)
        grid.setContentsMargins(18, 10, 18, 14)
        grid.setHorizontalSpacing(24)
        grid.setVerticalSpacing(9)
        grid.addWidget(label('Участник', 'sectionTitle'), 0, 0)
        grid.addWidget(label('Инициатива (d20)', 'sectionTitle'), 0, 1)
        grid.addWidget(horizontal_line(), 1, 0, 1, 3)
        index = 2
        for kind, item, quantity in self._selected_templates():
            key = self._key(kind, item)
            display_name = item['name'] + (f' × {quantity}' if kind == 'npc' and quantity > 1 else '')
            grid.addWidget(label(display_name), index, 0)
            if kind == 'player':
                spin_field, spin = number_stepper(
                    1, 20, self.rolls.get(key, 10), object_name='initiativeD20', spin_width=67)
                spin.valueChanged.connect(partial(self._player_roll_changed, key))
                dice = button('', 'plain', partial(self._random_roll, spin), 'dice.png', 31)
                grid.addWidget(spin_field, index, 1)
                grid.addWidget(dice, index, 2)
            else:
                grid.addWidget(label('Авто (d20)'), index, 1)
                die = QLabel()
                die.setPixmap(QPixmap(str(ASSETS / 'icons/dice.png')).scaled(30, 30,
                    Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation))
                grid.addWidget(die, index, 2)
            index += 1
            grid.addWidget(horizontal_line(), index, 0, 1, 3)
            index += 1
        layout.addWidget(table, alignment=Qt.AlignmentFlag.AlignHCenter)
        text = label('Для игроков введите результат броска d20. Для NPC backend выполнит бросок автоматически.',
                     'muted', True)
        layout.addWidget(text)
        if late:
            layout.addWidget(label(
                'Инициатива рассчитывается сейчас, но право хода появится со следующего раунда.',
                'muted', True))
        layout.addStretch(1)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(button('Добавить в бой' if late else 'Сгенерировать порядок',
                             'gold', self.add_late_combatants if late else self.generate_encounter))
        layout.addLayout(row)
        self.show_page(page)

    def _player_roll_changed(self, key, value):
        self.rolls[key] = value

    def _random_roll(self, spin):
        spin.setValue(random.randint(1, 20))

    def _to_selection(self):
        self.battle_stage = 'select'
        self.render()

    def _to_late_selection(self):
        self.battle_stage = 'late_select'
        self.render()

    @staticmethod
    def _late_npc_names(template, quantity, combatants):
        """Unique display names for new copies of one NPC template."""
        existing_names = {str(c.get('name', '')).casefold() for c in combatants}
        matching = [c for c in combatants
                    if str(c.get('monster_template_id')) == str(template['id'])]
        if not matching and quantity == 1 and template['name'].casefold() not in existing_names:
            return [None]  # One fresh NPC keeps the original API payload.
        names = []
        # Continue numbering from the existing combatants of this template.
        suffixes = [
            int(c['name'][len(template['name']) + 1:])
            for c in matching
            if str(c.get('name', '')).startswith(template['name'] + ' ')
            and str(c['name'][len(template['name']) + 1:]).isdigit()
        ]
        number = max(len(matching) + 1, max(suffixes, default=0) + 1)
        while len(names) < quantity:
            candidate = f"{template['name']} {number}"
            if candidate.casefold() not in existing_names:
                names.append(candidate)
                existing_names.add(candidate.casefold())
            number += 1
        return names

    def add_late_combatants(self):
        """Add selected templates to IN_PROGRESS battle, without rerolling old initiative."""
        if not self.current or self.current.get('status') != 'in_progress':
            self._error('Добавление участников доступно только во время активного боя.')
            return
        members = self._selected_templates()
        if not members:
            return
        encounter_id = self.current['id']
        raw_rolls = self.rolls.copy()
        occupied = list(self.current.get('combatants', []))

        def work():
            most_recent = None
            successfully_added = 0
            try:
                for kind, item, quantity in members:
                    if kind == 'player':
                        most_recent = self.api.add_character(
                            encounter_id, item['id'], raw_rolls.get(self._key(kind, item), 10))
                        successfully_added += 1
                    else:
                        for custom_name in self._late_npc_names(item, quantity, occupied):
                            # Keep the existing signature for an unused single template.
                            if custom_name is None:
                                most_recent = self.api.add_monster(encounter_id, item['id'])
                            else:
                                most_recent = self.api.add_monster(
                                    encounter_id, item['id'], custom_name=custom_name)
                            successfully_added += 1
                            occupied.append({
                                'name': custom_name or item['name'],
                                'monster_template_id': item['id'],
                            })
            except Exception as exc:
                if not successfully_added:
                    raise
                # Several POSTs can be partially successful. Don't repeat them
                # blindly; return to the fight and show the partial error.
                try:
                    most_recent = self.api.encounter(encounter_id)
                except Exception:
                    pass
                return {'encounter': most_recent, 'added': successfully_added,
                        'error': str(exc)}
            # A GET gives the current complete encounter even with multiple POSTs.
            try:
                most_recent = self.api.encounter(encounter_id)
            except Exception:
                pass  # The last successful POST already has the full updated state.
            return {'encounter': most_recent, 'added': successfully_added, 'error': None}

        def accepted(result):
            # Keep the cached list in sync for the "continue battle" button.
            self.encounters = [
                result['encounter'] if entry.get('id') == encounter_id else entry
                for entry in self.encounters
            ]
            self._accept_encounter(result['encounter'])
            if result['error']:
                QMessageBox.warning(
                    self, 'Частичное добавление',
                    f"Добавлено участников: {result['added']}. Остальные не добавлены.\n"
                    f"Ошибка: {result['error']}\n"
                    'Проверьте состав боя перед повторной попыткой.')
        self.perform(work, accepted)

    def generate_encounter(self):
        members = self._selected_templates()
        if not members:
            return
        name = 'Битва ' + datetime.now().strftime('%d.%m.%Y %H:%M')
        rolls = self.rolls.copy()

        def work():
            e = self.api.create_encounter(name)
            eid = e['id']
            for kind, item, quantity in members:
                if kind == 'player':
                    self.api.add_character(eid, item['id'], rolls.get(self._key(kind, item), 10))
                elif quantity == 1:
                    # Preserve the old API payload for a single monster.
                    self.api.add_monster(eid, item['id'])
                else:
                    # Backend creates a fresh combatant for each call: unique
                    # HP, initiative and identifier, but one library template.
                    for number in range(1, quantity + 1):
                        self.api.add_monster(eid, item['id'],
                                             custom_name=f"{item['name']} {number}")
            return self.api.roll_initiative(eid)

        self.perform(work, self._accept_encounter)

    def _accept_encounter(self, encounter):
        self.tie_result_groups = []
        self.encounters = [encounter] + [
            e for e in self.encounters if e.get('id') != encounter.get('id')
        ]
        self.current = encounter
        self.focus_id = encounter.get('active_combatant_id')
        status = encounter.get('status')
        if status == 'completed':
            self.battle_stage = 'finished'
        elif encounter.get('initiative_ties'):
            self.battle_stage = 'ties'
            self.tie_rolls = {}
        else:
            self.battle_stage = 'combat'
        self.render()

    def render_ties(self):
        """Resolve each tied initiative in a separate legible card."""
        ties = self.current.get('initiative_ties', []) if self.current else []
        if not ties:
            self.battle_stage = 'combat'
            self.render_combat()
            return
        page, layout = page_column(margins=(35, 25, 35, 30), spacing=17)
        layout.addLayout(header('Разрешение ничьей', self._show_combat_from_ties))
        layout.addWidget(label(
            'Игроки вводят чистый результат d20 (без модификатора). '
            'NPC бросят автоматически после нажатия «Выполнить переброс». '
            'После броска вы увидите числа и новый порядок ходов. '
            'Повторная ничья потребует ещё одного броска.',
            'muted', True))
        for group in ties:
            num = (group[0].get('total_initiative')
                   if group[0].get('total_initiative') is not None else '—')
            card = QFrame()
            card.setObjectName('tieGroupCard')
            content = QVBoxLayout(card)
            content.setContentsMargins(19, 16, 19, 18)
            content.setSpacing(9)
            title_row = QHBoxLayout()
            title_row.addWidget(label(f'Ничья по инициативе: {num}', 'sectionTitle'))
            title_row.addStretch()
            count = label(f'Участников: {len(group)}', 'muted')
            count.setObjectName('tieGroupCount')
            title_row.addWidget(count)
            content.addLayout(title_row)
            for member in group:
                member_row = QFrame()
                member_row.setObjectName('tieMemberRow')
                line = QHBoxLayout(member_row)
                line.setContentsMargins(12, 7, 12, 7)
                line.setSpacing(11)
                name = label(member['name'])
                name.setObjectName('tieMemberName')
                line.addWidget(name, 1)
                if member.get('is_npc'):
                    badge = label('Авто d20 · ожидает')
                    badge.setObjectName('tieAutoBadge')
                    badge.setToolTip('NPC бросает d20 автоматически')
                    line.addWidget(badge)
                else:
                    spin_field, spin = number_stepper(
                        1, 20, self.tie_rolls.get(member['id'], 10),
                        object_name='tieD20', spin_width=67)
                    spin.valueChanged.connect(partial(self._store_tie_roll, member['id']))
                    line.addWidget(spin_field)
                    die = button('', 'plain', partial(self._random_roll, spin),
                                 'dice.png', 30)
                    die.setToolTip('Случайный бросок d20')
                    line.addWidget(die)
                content.addWidget(member_row)
            layout.addWidget(card)
        layout.addStretch(1)
        actions = QHBoxLayout()
        actions.addStretch()
        submit = button('Выполнить переброс', 'gold', self.resolve_ties)
        submit.setObjectName('resolveTiesButton')
        actions.addWidget(submit)
        layout.addLayout(actions)
        self.show_page(page)

    def _store_tie_roll(self, member_id, roll):
        self.tie_rolls[member_id] = roll

    def _show_combat_from_ties(self):
        # A tie must be resolved before normal combat continues.
        QMessageBox.information(self, 'Ничья', 'Сначала завершите переброс, чтобы определить порядок ходов.')

    def resolve_ties(self):
        if not self.current:
            return
        ties = self.current.get('initiative_ties', [])
        tie_players = {c['id'] for group in ties for c in group if not c.get('is_npc')}
        player_rolls = {pid: self.tie_rolls.get(pid, 10) for pid in tie_players}
        # The response may already contain newly resolved groups and omit them
        # from initiative_ties, so retain which participants were rerolled.
        previous_groups = [
            {'initiative': group[0].get('total_initiative'),
             'members': [{'id': c['id'], 'name': c['name']} for c in group]}
            for group in ties if group
        ]
        eid = self.current['id']
        self.perform(lambda: self.api.resolve_ties(eid, player_rolls),
                     lambda encounter: self._accept_tie_results(encounter, previous_groups))

    def _accept_tie_results(self, encounter, previous_groups):
        """Display real Backend dice rolls before continuing the turn order."""
        self.current = encounter
        self.focus_id = encounter.get('active_combatant_id')
        self.tie_rolls = {}
        combatants = {str(c['id']): c for c in encounter.get('combatants', [])}
        unresolved_ids = {
            str(c['id']) for group in encounter.get('initiative_ties', []) for c in group
        }
        results = []
        for group in previous_groups:
            members = []
            for member in group['members']:
                c = combatants.get(str(member['id']), {})
                members.append({
                    'id': member['id'],
                    'name': c.get('name', member['name']),
                    'roll': c.get('tie_break_roll'),
                    'turn_order': c.get('turn_order'),
                    'repeat': str(member['id']) in unresolved_ids,
                })
            members.sort(key=lambda c: (c['turn_order'] is None,
                                        c['turn_order'] if c['turn_order'] is not None else 99999))
            results.append({'initiative': group['initiative'], 'members': members})
        self.tie_result_groups = results
        self.battle_stage = 'tie_results'
        self.render()

    def render_tie_results(self):
        """Show actual d20 values and resulting order, including repeat ties."""
        if not self.current or not self.tie_result_groups:
            self._continue_after_tie_results()
            return
        page, layout = page_column(margins=(35, 25, 35, 30), spacing=17)
        layout.addLayout(header('Результаты переброса'))
        layout.addWidget(label(
            'Каждый результат — чистый d20 без модификатора. '
            'Исходная инициатива участников остаётся прежней.', 'muted', True))
        unavailable = False
        for group in self.tie_result_groups:
            card = QFrame()
            card.setObjectName('tieGroupCard')
            content = QVBoxLayout(card)
            content.setContentsMargins(19, 16, 19, 18)
            content.setSpacing(9)
            title_row = QHBoxLayout()
            title_row.addWidget(label(f"Инициатива: {group['initiative'] if group['initiative'] is not None else '—'}",
                                      'sectionTitle'))
            title_row.addStretch()
            title_row.addWidget(label('Результаты d20', 'muted'))
            content.addLayout(title_row)
            for member in group['members']:
                line_frame = QFrame()
                line_frame.setObjectName('tieMemberRow')
                row = QHBoxLayout(line_frame)
                row.setContentsMargins(12, 8, 12, 8)
                row.setSpacing(10)
                name = label(member['name'])
                name.setObjectName('tieResultName')
                row.addWidget(name, 1)
                roll = member['roll']
                if roll is None:
                    unavailable = True
                value = label(f'd20: {roll}' if roll is not None else 'd20: нет данных')
                value.setObjectName('tieResultRoll')
                row.addWidget(value)
                position = member['turn_order']
                rank = label(f'Ход №{position}' if position is not None else 'Ожидает')
                rank.setObjectName('tieResultOrder')
                row.addWidget(rank)
                if member['repeat']:
                    badge = label('Ничья — повторить')
                    badge.setObjectName('tieRepeatBadge')
                    row.addWidget(badge)
                content.addWidget(line_frame)
            layout.addWidget(card)
        if unavailable:
            notice = label(
                'Backend не передал результаты d20. Обновите Backend, чтобы видеть '
                'точные числа NPC. Порядок ходов показан по данным сервера.',
                'warning', True)
            notice.setObjectName('tieRollsMissingNotice')
            layout.addWidget(notice)
        still_tied = bool(self.current.get('initiative_ties'))
        if still_tied:
            notice = label('Некоторые участники снова выбросили одинаковое число. '
                           'Для них нужен ещё один переброс.', 'muted', True)
            notice.setObjectName('tieStillTiedNotice')
            layout.addWidget(notice)
        else:
            notice = label('Порядок ходов определён. Можно продолжать бой.', 'muted')
            notice.setObjectName('tieResolvedNotice')
            layout.addWidget(notice)
        layout.addStretch(1)
        actions = QHBoxLayout()
        actions.addStretch()
        button_text = ('Повторить бросок для оставшихся ничьих'
                       if still_tied else 'Перейти к бою')
        next_button = button(button_text, 'gold', self._continue_after_tie_results)
        next_button.setObjectName('tieResultsContinue')
        actions.addWidget(next_button)
        layout.addLayout(actions)
        self.show_page(page)

    def _continue_after_tie_results(self):
        self.tie_result_groups = []
        self.battle_stage = ('ties' if self.current and self.current.get('initiative_ties')
                             else 'combat')
        self.render()

    def render_combat(self):
        """Compact combat view; no decorative separators between every row.

        The footer is outside the scroll area and the viewport position survives
        selecting a combatant, changing HP, and moving to the next turn.
        """
        if not self.current:
            self.battle_stage = 'home'
            self.render_battle_home()
            return
        e = self.current
        parts = sort_combatants(e)
        previous_page = self.scroll.widget()
        keep_scroll = bool(previous_page and previous_page.property('combatPage'))

        page, layout = page_column(margins=(32, 24, 32, 22), spacing=16)
        page.setProperty('combatPage', True)
        round_number = label(f"Раунд {e.get('current_round', 1)}", 'combatRoundBadge')
        round_number.setObjectName('combatRoundBadge')
        layout.addLayout(header('Бой', self._warn_active_battle, round_number))

        top_line = QHBoxLayout()
        top_line.setSpacing(12)
        encounter_title = label(e.get('title') or 'Текущее сражение', 'muted', True)
        encounter_title.setObjectName('combatEncounterTitle')
        top_line.addWidget(encounter_title, 1)
        if e.get('status') == 'in_progress':
            add_button = button('+ Добавить участников', 'outline', self.open_late_selection)
            add_button.setObjectName('addDuringCombat')
            add_button.setToolTip('Добавить игрока или нескольких NPC со следующего раунда')
            top_line.addWidget(add_button)
        layout.addLayout(top_line)

        focused_person = None
        if not parts:
            layout.addWidget(label('В бою пока нет участников.', 'muted'))
        else:
            ids = {str(c['id']) for c in parts}
            if str(self.focus_id) not in ids:
                self.focus_id = e.get('active_combatant_id') or parts[0]['id']

            columns = QVBoxLayout() if self.width() < 1130 else QHBoxLayout()
            columns.setSpacing(18)

            roster = QFrame()
            roster.setObjectName('combatRoster')
            roster_layout = QVBoxLayout(roster)
            roster_layout.setContentsMargins(16, 16, 16, 16)
            roster_layout.setSpacing(8)
            roster_title = QHBoxLayout()
            roster_title.addWidget(label('Порядок ходов', 'sectionTitle'))
            roster_title.addStretch()
            roster_count = label(f'Участников: {len(parts)}', 'muted')
            roster_count.setObjectName('combatantCount')
            roster_title.addWidget(roster_count)
            roster_layout.addLayout(roster_title)

            for part in parts:
                is_active = part['id'] == e.get('active_combatant_id')
                waiting = part.get('turn_order') is None
                defeated = bool(part.get('is_defeated'))
                selected = part['id'] == self.focus_id
                row = QFrame()
                row.setObjectName('combatantRow')
                row.setProperty('active', is_active)
                row.setProperty('waiting', waiting)
                row.setProperty('selected', selected)
                row.setProperty('defeated', defeated)
                if is_active:
                    background, border = '#E5F4F1', '#69B9B0'
                elif selected:
                    background, border = '#F9F1DF', '#D6B777'
                else:
                    background, border = '#F6F8FA', '#E0E5EA'
                row.setStyleSheet(
                    'QFrame#combatantRow {'
                    f'background: {background}; border: 1px solid {border}; '
                    'border-radius: 8px;}'
                )
                line = QHBoxLayout(row)
                line.setContentsMargins(10, 7, 12, 7)
                line.setSpacing(12)

                ini = label(str(part.get('total_initiative')
                                if part.get('total_initiative') is not None else '—'))
                ini.setObjectName('combatInitiative')
                ini.setAlignment(Qt.AlignmentFlag.AlignCenter)
                ini.setFixedWidth(40)
                ini.setStyleSheet('background: #E8DFCF; border-radius: 7px; '
                                  'padding: 5px 3px; border: none;')
                line.addWidget(ini)

                displayed_name = part['name']
                if waiting:
                    displayed_name += '  · со следующего раунда'
                elif is_active:
                    displayed_name += '  ✦'
                name = button(displayed_name, 'plain', partial(self._focus, part['id']))
                name.setObjectName('combatantSelect')
                name.setStyleSheet(
                    'QPushButton#combatantSelect {text-align: left; '
                    f'font-size: 16px; color: {MUTED if defeated else NAVY}; '
                    'padding: 5px 0; border: none; background: transparent;}'
                    f'QPushButton#combatantSelect:hover {{color: {TEAL};}}'
                )
                name.setToolTip('Ожидает следующего раунда' if waiting
                                else ('Повержен' if defeated else 'Выбрать участника'))
                line.addWidget(name, 1)

                hp = label(f"{part['current_hp']}/{part['max_hp']}")
                hp.setObjectName('combatRowHP')
                hp.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                hp.setFixedWidth(65)
                if defeated:
                    hp.setStyleSheet(f'color: {RED};')
                line.addWidget(hp)
                if e.get('status') == 'in_progress':
                    remove = button('×', 'plain',
                                    partial(self.remove_battle_participant, part['id']))
                    remove.setObjectName('removeBattleParticipant')
                    remove.setFixedWidth(35)
                    remove.setToolTip('Убрать из боя (из библиотеки не удаляется)')
                    remove.setAccessibleName(f"Убрать из боя: {part['name']}")
                    line.addWidget(remove)
                roster_layout.addWidget(row)
            roster_layout.addStretch()
            columns.addWidget(roster, 3)

            person = next((p for p in parts if p['id'] == self.focus_id), parts[0])
            focused_person = person
            detail = QFrame()
            detail.setObjectName('combatDetail')
            detail.setMinimumWidth(240)
            detail_layout = QVBoxLayout(detail)
            detail_layout.setContentsMargins(20, 20, 20, 20)
            detail_layout.setSpacing(13)
            detail_layout.addWidget(label('Выбранный участник', 'muted'))
            who = label(person['name'], 'sectionTitle', True)
            who.setObjectName('combatSelectedName')
            detail_layout.addWidget(who)
            initiative = label(
                f"Инициатива: {person.get('total_initiative') if person.get('total_initiative') is not None else '—'}",
                'muted')
            detail_layout.addWidget(initiative)
            detail_layout.addSpacing(13)
            health_caption = label('Здоровье', 'muted')
            detail_layout.addWidget(health_caption)
            health = label(f"{person['current_hp']}/{person['max_hp']}", 'pageTitle')
            health.setObjectName('combatDetailHP')
            detail_layout.addWidget(health)
            bar = QProgressBar()
            bar.setObjectName('combatHpBar')
            bar.setRange(0, max(1, int(person['max_hp'])))
            bar.setValue(max(0, int(person['current_hp'])))
            bar.setTextVisible(False)
            detail_layout.addWidget(bar)
            detail_layout.addSpacing(13)
            detail_layout.addWidget(label('Изменение HP доступно в нижней панели.', 'muted', True))
            if person.get('is_defeated'):
                detail_layout.addWidget(label('Участник повержен', 'warning'))
            if person.get('turn_order') is None:
                detail_layout.addWidget(label('Ходит со следующего раунда', 'muted', True))
            detail_layout.addStretch(1)
            columns.addWidget(detail, 2)
            layout.addLayout(columns)
        layout.addStretch(1)

        self.show_page(page, preserve_scroll=keep_scroll)
        if e.get('status') == 'in_progress':
            self.combat_quick.setVisible(focused_person is not None)
            if focused_person is not None:
                name = focused_person['name']
                self.combat_quick_name.setText(name)
                self.combat_quick_name.setToolTip(name)
                self.combat_quick_hp.setText(
                    f"HP: {focused_person['current_hp']}/{focused_person['max_hp']}")
                self.combat_quick_hp.setToolTip('Здоровье выбранного участника')
            self.combat_footer_status.setText(
                f"Раунд {e.get('current_round', 1)} · {len(parts)} участн."
            )
            self.combat_next_button.setEnabled(
                any(p.get('turn_order') is not None and not p.get('is_defeated')
                    for p in parts)
            )
            self.combat_finish_button.setEnabled(True)
            self.combat_footer.show()

    def remove_battle_participant(self, combatant_id):
        """Remove exactly one combatant instance; preserve library templates."""
        encounter = self.current
        if not encounter or encounter.get('status') != 'in_progress':
            return
        member = next((c for c in encounter.get('combatants', [])
                       if str(c.get('id')) == str(combatant_id)), None)
        if member is None:
            return
        if not destructive_confirm(
            self, 'Убрать участника из боя?',
            f"«{member['name']}» будет исключён из текущего боя без урона. "
            'Персонаж или шаблон NPC останется в библиотеке.', 'Убрать из боя'
        ):
            return
        eid = encounter['id']

        def work():
            self.api.remove_combatant(eid, combatant_id)
            return self.api.encounter(eid)

        self.perform(work, self._accept_encounter)

    def _warn_active_battle(self):
        QMessageBox.information(self, 'Бой продолжается',
                                'Для возврата к стартовому экрану завершите бой или переключитесь на другую вкладку.')

    def _focus(self, id):
        self.focus_id = id
        self.render_combat()

    def change_hp(self, combatant_id, sign):
        if not self.current:
            return
        dialog = HpChangeDialog(self, sign)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            value = dialog.amount.value()
            encounter_id = self.current['id']
            self.perform(lambda: self.api.update_hp(encounter_id, combatant_id, value * sign),
                         self._accept_encounter)

    def next_turn(self):
        if not self.current:
            return
        eid = self.current['id']
        self.perform(lambda: self.api.next_turn(eid), self._accept_encounter)

    def finish_battle(self):
        if not self.current:
            return
        if confirm_action(self, 'Завершить бой',
                          'Завершить сражение и сохранить его в историю?', 'Завершить бой'):
            eid = self.current['id']
            self.perform(lambda: self.api.finish_encounter(eid), self._accept_encounter)

    def render_finished(self):
        page, layout = page_column(margins=(45, 65, 45, 40), spacing=14)
        layout.addStretch()
        mark = label('✓')
        mark.setAlignment(Qt.AlignmentFlag.AlignCenter)
        mark.setStyleSheet(f'font-size: 63px; font-weight: bold; color: {TEAL};')
        centered(layout, mark)
        title = label('Бой завершён!', 'pageTitle')
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centered(layout, title)
        hint = label('Сражение сохранено в историю.')
        hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        centered(layout, hint)
        layout.addSpacing(38)

        # Use the same tab-navigation path as the sidebar: it also dismisses
        # the one-time completion screen before opening the history list.
        go_button = button('Перейти в историю', 'gold',
                           partial(self.show_tab, 'history'))
        go_button.setObjectName('finishedToHistory')
        go_button.setMinimumWidth(220)
        centered(layout, go_button)
        new_button = button('Начать новый бой', 'outline', self.start_selection)
        new_button.setObjectName('finishedNewBattle')
        new_button.setMinimumWidth(220)
        centered(layout, new_button)
        layout.addStretch(2)
        self.show_page(page)


def main():
    parser = argparse.ArgumentParser(description='D&D Combat Assistant desktop frontend')
    parser.add_argument('--api-url', default='http://127.0.0.1:8000', help='Backend base URL')
    arguments = parser.parse_args()
    app = QApplication(sys.argv[:1])
    app.setApplicationName('D&D Combat Assistant')
    app.setStyleSheet(STYLE)
    window = MainWindow(arguments.api_url)
    window.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
