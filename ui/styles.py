"""PIMSLO UI styles - retro-futuristic QSS stylesheet and color constants."""

# Color palette
BG_DARK = "#0a0a0a"
BG_PANEL = "#111122"
BG_BUTTON = "#1a1a2e"
BG_BUTTON_HOVER = "#16213e"
BG_BUTTON_PRESSED = "#00b4aa"
BG_INPUT = "#0f0f1e"

ACCENT = "#cc2233"
ACCENT_BRIGHT = "#ff4455"
ACCENT_DIM = "#991122"

TEXT_PRIMARY = "#e0e0e0"
TEXT_SECONDARY = "#888899"
TEXT_DARK = "#0a0a0a"
TEXT_DANGER = "#ff4455"
TEXT_SUCCESS = "#44ff88"

BORDER = "#2a2a4a"
BORDER_ACCENT = "#cc2233"

FONT_FAMILY = "'Courier New', 'Courier', monospace"
FONT_SIZE = "13px"
FONT_SIZE_LG = "16px"
FONT_SIZE_XL = "22px"
FONT_SIZE_SM = "11px"

# Shutter button colors
SHUTTER_READY = "#cc2233"
SHUTTER_ACTIVE = "#ff1133"

# Status indicators
STATUS_ON = "#44ff88"
STATUS_OFF = "#ff4455"
STATUS_WARN = "#ffaa22"


STYLESHEET = f"""
QMainWindow {{
    background-color: {BG_DARK};
}}

QWidget#centralWidget {{
    background-color: {BG_DARK};
}}

QWidget#statusBar {{
    background-color: {BG_PANEL};
    border-bottom: 1px solid {BORDER};
}}

QWidget#sidePanel {{
    background-color: {BG_DARK};
    border-left: 1px solid {BORDER};
    min-width: 140px;
    max-width: 160px;
}}

QWidget#previewContainer {{
    background-color: {BG_DARK};
}}

QPushButton {{
    background-color: {BG_BUTTON};
    color: {ACCENT_BRIGHT};
    border: 1px solid {BORDER};
    border-radius: 5px;
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE};
    padding: 8px 12px;
    min-height: 32px;
}}

QPushButton:hover {{
    background-color: {BG_BUTTON_HOVER};
    border-color: {ACCENT};
}}

QPushButton:pressed {{
    background-color: {ACCENT};
    color: {TEXT_DARK};
}}

QPushButton:disabled {{
    background-color: {BG_DARK};
    color: {TEXT_SECONDARY};
    border-color: {BG_PANEL};
}}

QPushButton#statusButton {{
    background-color: transparent;
    border: none;
    border-radius: 0;
    color: {TEXT_PRIMARY};
    font-size: {FONT_SIZE};
    padding: 8px 8px;
    min-height: 48px;
}}

QPushButton#statusButton:hover {{
    background-color: {BG_BUTTON};
}}

QPushButton#activeMode {{
    background-color: {ACCENT};
    color: {TEXT_DARK};
    font-weight: bold;
    min-height: 48px;
    font-size: {FONT_SIZE};
}}

QPushButton#shutterButton {{
    background-color: {SHUTTER_READY};
    border: 2px solid #ff3344;
    border-radius: 25px;
    min-width: 50px;
    min-height: 50px;
    max-width: 50px;
    max-height: 50px;
    font-size: 10px;
    color: white;
}}

QPushButton#shutterButton:hover {{
    background-color: {SHUTTER_ACTIVE};
    border-color: #ff6677;
}}

QPushButton#shutterButton:pressed {{
    background-color: #ff0022;
}}

QPushButton#panelButton {{
    min-height: 44px;
    font-size: {FONT_SIZE};
    border-radius: 4px;
    margin: 2px 4px;
}}

QPushButton#closeButton {{
    background-color: transparent;
    color: {TEXT_SECONDARY};
    border: 1px solid {BORDER};
    font-size: {FONT_SIZE_LG};
    min-height: 36px;
}}

QPushButton#closeButton:hover {{
    color: {TEXT_DANGER};
    border-color: {TEXT_DANGER};
}}

QPushButton#dangerButton {{
    background-color: #331111;
    color: {TEXT_DANGER};
    border: 1px solid #552222;
}}

QPushButton#dangerButton:hover {{
    background-color: #441111;
    border-color: {TEXT_DANGER};
}}

QPushButton#accentButton {{
    background-color: {ACCENT};
    color: {TEXT_DARK};
    border: 1px solid {ACCENT_BRIGHT};
    font-weight: bold;
}}

QPushButton#accentButton:hover {{
    background-color: {ACCENT_BRIGHT};
}}

QLabel {{
    color: {TEXT_PRIMARY};
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE};
}}

QLabel#panelTitle {{
    color: {ACCENT_BRIGHT};
    font-size: {FONT_SIZE_XL};
    font-weight: bold;
    padding: 8px 0;
}}

QLabel#sectionLabel {{
    color: {TEXT_SECONDARY};
    font-size: {FONT_SIZE_SM};
    padding: 4px 0;
}}

QLabel#valueLabel {{
    color: {ACCENT_BRIGHT};
    font-size: {FONT_SIZE_LG};
    font-weight: bold;
}}

QListWidget {{
    background-color: {BG_INPUT};
    color: {TEXT_PRIMARY};
    border: 1px solid {BORDER};
    border-radius: 4px;
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE};
    padding: 4px;
    outline: none;
}}

QListWidget::item {{
    padding: 6px 8px;
    border-bottom: 1px solid {BG_PANEL};
}}

QListWidget::item:selected {{
    background-color: {ACCENT};
    color: {TEXT_DARK};
}}

QListWidget::item:hover {{
    background-color: {BG_BUTTON_HOVER};
}}

QSlider::groove:horizontal {{
    background: {BG_INPUT};
    height: 8px;
    border-radius: 4px;
    border: 1px solid {BORDER};
}}

QSlider::handle:horizontal {{
    background: {ACCENT_BRIGHT};
    width: 18px;
    height: 18px;
    margin: -6px 0;
    border-radius: 9px;
    border: 1px solid {ACCENT};
}}

QSlider::handle:horizontal:hover {{
    background: white;
}}

QSlider::sub-page:horizontal {{
    background: {ACCENT_DIM};
    border-radius: 4px;
}}

QCheckBox {{
    color: {TEXT_PRIMARY};
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE};
    spacing: 8px;
}}

QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border: 1px solid {BORDER};
    border-radius: 3px;
    background-color: {BG_INPUT};
}}

QCheckBox::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT_BRIGHT};
}}

QRadioButton {{
    color: {TEXT_PRIMARY};
    font-family: {FONT_FAMILY};
    font-size: {FONT_SIZE};
    spacing: 6px;
}}

QRadioButton::indicator {{
    width: 16px;
    height: 16px;
    border: 1px solid {BORDER};
    border-radius: 8px;
    background-color: {BG_INPUT};
}}

QRadioButton::indicator:checked {{
    background-color: {ACCENT};
    border-color: {ACCENT_BRIGHT};
}}

QMessageBox {{
    background-color: {BG_PANEL};
}}

QMessageBox QLabel {{
    color: {TEXT_PRIMARY};
}}

QScrollBar:vertical {{
    background: {BG_DARK};
    width: 8px;
    border-radius: 4px;
}}

QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 4px;
    min-height: 20px;
}}

QScrollBar::handle:vertical:hover {{
    background: {ACCENT_DIM};
}}

QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0;
}}
"""
