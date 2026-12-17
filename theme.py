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

'''
