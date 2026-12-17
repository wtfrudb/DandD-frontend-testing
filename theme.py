"""Figma palette and Qt widget styling."""
from pathlib import Path

NAVY = '#1F2A44'
TEAL = '#2FA7A0'
GOLD = '#D9A441'
RED = '#D95C5C'
BACKGROUND = '#E9EEF2'
DARK_GOLD = '#986F26'
LIGHT_GOLD = '#E7DAC0'
PANEL = '#EFF2F5'
MUTED = '#737B84'
BASE = Path(__file__).parent
ASSETS = BASE / 'assets'

STYLE = f'''
QMainWindow, QWidget#root {{ background: {BACKGROUND}; color: {NAVY}; }}
QWidget {{ font-family: "Kurale", "Georgia", serif; font-size: 16px; color: {NAVY}; }}
QScrollArea {{ border: none; background: transparent; }}
QScrollArea > QWidget > QWidget {{ background: {BACKGROUND}; }}
QFrame#sidebar {{ background: {GOLD}; border: none; }}
QPushButton#navButton {{
   border: none; border-radius: 0; background: transparent;
   color: #161616; text-align: left; padding: 12px 20px;
   font-size: 20px;
}}
QPushButton#navButton[active="true"] {{ background: {DARK_GOLD}; color: white; }}
QPushButton#gold {{ background: #E1BC72; color: {NAVY}; border: 1px solid {GOLD};
   border-radius: 7px; padding: 8px 16px; font-size: 19px; }}
QPushButton#gold:hover {{ background: #E9C985; }}
QPushButton#outline {{ background: transparent; color: {NAVY}; border: 1.5px solid {GOLD};
   border-radius: 6px; padding: 7px 15px; font-size: 17px; }}
QPushButton#outline:hover {{ background: #F6E9CE; }}
QPushButton#teal {{ background: #91CFCA; color: {TEAL}; border: none;
   border-radius: 6px; padding: 8px 15px; font-size: 17px; }}
QPushButton#danger {{ background: #E5A5A9; color: #AD4851; border: none;
   border-radius: 6px; padding: 8px 15px; font-size: 17px; }}
QPushButton#dangerOutline {{ background: transparent; color: {NAVY}; border: 2px solid {RED};
   border-radius: 7px; padding: 8px 13px; font-size: 18px; }}
QPushButton#plain {{ border: none; background: transparent; color: {NAVY};
   padding: 4px 5px; font-size: 19px; }}
QPushButton#plain:hover {{ color: {TEAL}; }}
QPushButton:disabled {{ opacity: .5; color: #9098A0; }}
QLabel#pageTitle {{ color: {NAVY}; font-size: 31px; }}
QLabel#heroTitle {{ color: {NAVY}; font-size: 54px; }}
QLabel#sectionTitle {{ color: {NAVY}; font-size: 22px; }}
QLabel#muted {{ color: {MUTED}; font-size: 14px; }}
QLabel#warning {{ color: {RED}; font-size: 22px; }}
QFrame#card {{ background: {BACKGROUND}; border: 2px solid {GOLD}; border-radius: 9px; }}
QFrame#panel {{ background: transparent; border: 1.5px solid {GOLD}; border-radius: 9px; }}
QFrame#rowLine {{ background: {GOLD}; max-height: 1px; }}
QLineEdit, QSpinBox {{ background: {BACKGROUND}; border: 1.5px solid #D6B777;
   border-radius: 6px; min-height: 32px; padding: 2px 10px; font-size: 17px; }}
QLineEdit:focus, QSpinBox:focus {{ border: 2px solid {TEAL}; }}
QPlainTextEdit {{ background: {BACKGROUND}; border: 1.5px solid #D6B777;
   border-radius: 6px; padding: 8px 10px; font-size: 16px; }}
QPlainTextEdit:focus {{ border: 2px solid {TEAL}; }}
QCheckBox {{ spacing: 10px; font-size: 18px; }}
QCheckBox::indicator {{ width: 19px; height: 19px; }}
QCheckBox::indicator:checked {{ background: {TEAL}; border: 1px solid {TEAL}; border-radius: 3px; }}
QCheckBox::indicator:unchecked {{ border: 1.5px solid {TEAL}; border-radius: 3px; }}
QProgressBar {{ border: none; background: #D7DEE3; border-radius: 7px; height: 13px; text-align: center; }}
QProgressBar::chunk {{ background: {TEAL}; border-radius: 7px; }}
QDialog, QInputDialog, QMessageBox {{ background: {BACKGROUND}; color: {NAVY}; }}
QDialog QLabel, QMessageBox QLabel {{ color: {NAVY}; background: transparent; font-size: 16px; }}
QDialog QPushButton#outline, QDialog QPushButton#danger,
QDialog QPushButton#teal, QMessageBox QPushButton {{ min-height: 31px; min-width: 80px; }}
QPushButton#stepperMinus, QPushButton#stepperPlus {{
   background: #FAF4E8; color: {NAVY}; border: 1.5px solid #D6B777;
   border-radius: 6px; padding: 0; font-family: Arial, sans-serif;
   font-size: 22px; font-weight: bold;
}}
QPushButton#stepperMinus:hover, QPushButton#stepperPlus:hover {{
   background: #E8D7B6; border-color: {DARK_GOLD};
}}
QPushButton#stepperMinus:disabled, QPushButton#stepperPlus:disabled {{
   background: #E1E3E6; color: #899199; border-color: #D4D8DC;
}}
QSpinBox#npcQuantity, QSpinBox#initiativeD20, QSpinBox#tieD20,
QSpinBox#modifierInput, QSpinBox#maxHpInput, QSpinBox#hpAmount {{
   padding: 2px 3px;
}}


/* Combat: subtle cards instead of horizontal rules, and a fixed action bar. */
QWidget#contentHost {{ background: {BACKGROUND}; }}
QFrame#combatFooter {{
    background: #F7F9FA;
    border-top: 1px solid #D7DDE2;
}}
QFrame#combatFooter QPushButton {{ min-height: 34px; }}
QLabel#combatFooterStatus {{ font-size: 15px; color: {MUTED}; }}
QFrame#combatQuickActions {{
    background: #FFFFFF; border: 1px solid #D7DDE2; border-radius: 9px;
}}
QLabel#quickCombatantName {{ font-size: 18px; font-weight: bold; color: {NAVY}; }}
QLabel#quickCombatantHP {{ font-size: 17px; color: {NAVY}; }}
QFrame#combatQuickActions QPushButton {{ min-width: 70px; min-height: 34px; }}
QLabel#combatRoundBadge {{
    background: #FCF4E3; border: 1px solid {GOLD};
    border-radius: 7px; padding: 6px 14px; font-size: 16px;
}}
QFrame#combatRoster, QFrame#combatDetail {{
    background: #FCFDFE; border: 1px solid #D9DFE5;
    border-radius: 11px;
}}
QFrame#combatantRow {{ border-radius: 8px; }}
QLabel#combatInitiative {{ font-weight: bold; }}
QLabel#combatRowHP {{ font-size: 16px; }}
QLabel#combatDetailHP {{ font-size: 29px; }}
QDialog#finishBattleDialog {{ background: #FCFDFE; }}
QDialog#finishBattleDialog QLabel {{ color: {NAVY}; }}
QDialog#finishBattleDialog QPushButton {{ min-height: 36px; }}
'''

# Compact participant selection and initiative tie cards.
STYLE += f'''
QFrame#selectionAvailablePanel, QFrame#selectionSummaryPanel, QFrame#tieGroupCard {{
    background: #FCFDFE; border: 1px solid #D9DFE5; border-radius: 11px;
}}
QFrame#selectionItem, QFrame#selectionSummaryItem, QFrame#tieMemberRow {{
    background: #F7F9FA; border: 1px solid #E1E5EA; border-radius: 8px;
}}
QLabel#selectionGroupTitle {{ color: {NAVY}; font-size: 19px; font-weight: bold; }}
QLabel#selectionItemName, QLabel#tieMemberName {{ color: {NAVY}; font-size: 17px; }}
QLabel#tieGroupCount {{ font-size: 15px; color: {MUTED}; }}
QLabel#tieAutoBadge {{
    color: #207A75; background: #E5F4F1; border-radius: 7px;
    padding: 6px 12px; font-size: 14px;
}}
QFrame#selectionSummaryItem QPushButton#plain {{ font-size: 20px; }}
'''


# Named buttons must keep their intended visual style even after their objectName
# is set for UI tests. Qt selectors match the current objectName, not the name
# that button(..., 'gold'/'outline'/'danger') had at creation time.
STYLE += f'''
QDialog#finishBattleDialog {{ background: {BACKGROUND}; }}
QFrame#finishDialogPanel {{
    background: #FCFDFE; border: 1.5px solid {GOLD}; border-radius: 12px;
}}
QLabel#finishDialogTitle {{ color: {NAVY}; font-size: 23px; font-weight: bold; }}
QLabel#finishDialogHint {{ color: {MUTED}; font-size: 16px; }}
QLabel#finishDialogMark {{
    color: #A54B53; background: #F7E5E5; border-radius: 19px;
    font-size: 23px; font-weight: bold;
}}
QPushButton#finishConfirm {{
    background: #E5A5A9; color: #853E48; border: 1.5px solid {RED};
    border-radius: 7px; padding: 8px 17px; font-size: 18px; min-height: 34px;
}}
QPushButton#finishConfirm:hover {{ background: #F3BDC1; }}
QPushButton#finishCancel {{
    background: #FFFFFF; color: {NAVY}; border: 1.5px solid {GOLD};
    border-radius: 7px; padding: 8px 17px; font-size: 18px; min-height: 34px;
}}
QPushButton#finishCancel:hover {{ background: #F6E9CE; }}
QPushButton#finishedToHistory, QPushButton#resolveTiesButton,
QPushButton#tieResultsContinue {{
    background: #E1BC72; color: {NAVY}; border: 1px solid {GOLD};
    border-radius: 7px; padding: 8px 16px; font-size: 19px; min-height: 35px;
}}
QPushButton#finishedToHistory:hover, QPushButton#resolveTiesButton:hover,
QPushButton#tieResultsContinue:hover {{ background: #E9C985; }}
QPushButton#finishedNewBattle {{
    background: transparent; color: {NAVY}; border: 1.5px solid {GOLD};
    border-radius: 7px; padding: 8px 16px; font-size: 19px; min-height: 35px;
}}
QPushButton#finishedNewBattle:hover {{ background: #F6E9CE; }}
QLabel#tieResultRoll {{ color: {NAVY}; font-size: 17px; font-weight: bold; }}
QLabel#tieResultOrder {{ color: #207A75; font-size: 16px; }}
QLabel#tieRepeatBadge {{
    background: #FFF2DE; color: #A36A25; border-radius: 6px;
    font-size: 14px; padding: 4px 7px;
}}
QLabel#tieRollsMissingNotice {{ color: #AD4851; font-size: 16px; }}
'''

# Additional, consistently branded lifecycle controls.
STYLE += f'''
QDialog#activeBattleChoiceDialog, QDialog#destructiveActionDialog {{
    background: {BACKGROUND}; color: {NAVY};
}}
QDialog#activeBattleChoiceDialog QLabel, QDialog#destructiveActionDialog QLabel {{
    color: {NAVY}; font-size: 16px;
}}
QPushButton#activeContinueBattle {{
    background: #E1BC72; color: {NAVY}; border: 1.5px solid {GOLD};
    border-radius: 7px; padding: 8px 14px; min-height: 36px; font-size: 18px;
}}
QPushButton#activeDiscardBattle, QPushButton#destructiveConfirm {{
    background: #E5A5A9; color: #853E48; border: 1.5px solid {RED};
    border-radius: 7px; padding: 8px 14px; min-height: 36px; font-size: 17px;
}}
QPushButton#activeCancelNew, QPushButton#destructiveCancel {{
    background: #FFFFFF; color: {NAVY}; border: 1.5px solid {GOLD};
    border-radius: 7px; padding: 8px 14px; min-height: 36px; font-size: 17px;
}}
QPushButton#deleteHistoryBattle, QPushButton#deleteHistoryBattleDetails,
QPushButton#clearHistoryButton {{
    background: transparent; color: #8C4650; border: 1.5px solid {RED};
    border-radius: 6px; padding: 6px 12px; font-size: 15px;
}}
QPushButton#removeBattleParticipant {{
    background: transparent; color: #9E555A; border: 1px solid transparent;
    border-radius: 6px; font-size: 24px; padding: 0;
}}
QPushButton#removeBattleParticipant:hover {{
    background: #F7E5E5; border-color: {RED}; color: #873941;
}}
'''


# Home buttons keep custom IDs for navigation tests, so style by those IDs.
# The first action is gold; the optional resume action is outlined, matching
# the two clearly visible buttons on the original completed-battle screen.
STYLE += f'''
QPushButton#battleHomeStart {{
    background: #E1BC72; color: {NAVY}; border: 1px solid {GOLD};
    border-radius: 7px; padding: 8px 16px; font-size: 19px; min-height: 35px;
}}
QPushButton#battleHomeStart:hover {{ background: #E9C985; }}
QPushButton#battleHomeResume {{
    background: transparent; color: {NAVY}; border: 1.5px solid {GOLD};
    border-radius: 7px; padding: 8px 16px; font-size: 19px; min-height: 35px;
}}
QPushButton#battleHomeResume:hover {{ background: #F6E9CE; }}
QPushButton#battleHomeStart:focus, QPushButton#battleHomeResume:focus {{
    border: 2px solid {TEAL};
}}
'''
