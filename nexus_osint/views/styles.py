# NexusOSINT Design System
# A comprehensive dark theme with glassmorphism influences

# Design Tokens (for reference)
COLORS = {
    # Background
    "bg_base": "#020617",      # Deepest background
    "bg_surface": "#0f172a",   # Primary surface
    "bg_elevated": "#1e293b",  # Elevated cards
    "bg_overlay": "#334155",   # Overlays, dropdowns
    
    # Text
    "text_primary": "#f8fafc",
    "text_secondary": "#94a3b8",
    "text_muted": "#64748b",
    
    # Accent
    "accent_primary": "#3b82f6",    # Blue
    "accent_secondary": "#8b5cf6",  # Purple
    "accent_tertiary": "#06b6d4",   # Cyan
    
    # Semantic
    "success": "#22c55e",
    "warning": "#f59e0b",
    "error": "#ef4444",
    "info": "#3b82f6",
    
    # Border
    "border_default": "#1e293b",
    "border_hover": "#334155",
    "border_active": "#3b82f6",
}

DARK_STYLESHEET = """
/* ======================================
   NEXUS OSINT - WORLD CLASS DARK THEME
   ====================================== */

/* Base Application */
QMainWindow {
    background-color: #020617;
}

QWidget {
    background-color: #0f172a;
    color: #e2e8f0;
    font-family: "Inter", "SF Pro Display", "Segoe UI", system-ui, sans-serif;
    font-size: 13px;
    selection-background-color: #3b82f6;
    selection-color: #ffffff;
}

/* ================== SCROLLBARS ================== */
QScrollBar:vertical {
    border: none;
    background: transparent;
    width: 10px;
    margin: 4px 2px 4px 2px;
}
QScrollBar::handle:vertical {
    background: #334155;
    min-height: 40px;
    border-radius: 4px;
}
QScrollBar::handle:vertical:hover {
    background: #475569;
}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {
    border: none;
    background: none;
    height: 0px;
}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {
    background: none;
}

QScrollBar:horizontal {
    border: none;
    background: transparent;
    height: 10px;
    margin: 2px 4px 2px 4px;
}
QScrollBar::handle:horizontal {
    background: #334155;
    min-width: 40px;
    border-radius: 4px;
}

/* ================== TOOLTIPS ================== */
QToolTip {
    background-color: #1e293b;
    color: #f1f5f9;
    border: 1px solid #334155;
    padding: 8px 12px;
    border-radius: 6px;
    font-size: 12px;
}

/* ================== INPUTS ================== */
QLineEdit, QTextEdit, QPlainTextEdit {
    background-color: #0f172a;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px 14px;
    color: #f1f5f9;
    font-size: 13px;
}
QLineEdit:hover, QTextEdit:hover, QPlainTextEdit:hover {
    border-color: #475569;
}
QLineEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {
    border: 1px solid #3b82f6;
    background-color: #0f172a;
}
QLineEdit:disabled {
    background-color: #1e293b;
    color: #64748b;
}

/* Placeholder text */
QLineEdit[placeholderText] {
    color: #64748b;
}

/* ================== COMBOBOX ================== */
QComboBox {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px 12px;
    padding-right: 30px;
    color: #f1f5f9;
    min-height: 20px;
}
QComboBox:hover {
    border-color: #475569;
}
QComboBox:focus {
    border-color: #3b82f6;
}
QComboBox::drop-down {
    border: none;
    width: 24px;
}
QComboBox::down-arrow {
    image: none;
    border-left: 4px solid transparent;
    border-right: 4px solid transparent;
    border-top: 6px solid #94a3b8;
    margin-right: 8px;
}
QComboBox QAbstractItemView {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    selection-background-color: #3b82f6;
    padding: 4px;
}

/* ================== BUTTONS ================== */
QPushButton {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 10px 20px;
    color: #e2e8f0;
    font-weight: 600;
    font-size: 13px;
}
QPushButton:hover {
    background-color: #334155;
    border-color: #475569;
    color: #ffffff;
}
QPushButton:pressed {
    background-color: #0f172a;
}
QPushButton:disabled {
    background-color: #1e293b;
    color: #475569;
    border-color: #1e293b;
}

/* Primary Button */
QPushButton#PrimaryButton, QPushButton[primary="true"] {
    background-color: #3b82f6;
    color: #ffffff;
    border: none;
}
QPushButton#PrimaryButton:hover, QPushButton[primary="true"]:hover {
    background-color: #2563eb;
}
QPushButton#PrimaryButton:pressed, QPushButton[primary="true"]:pressed {
    background-color: #1d4ed8;
}

/* Success Button */
QPushButton[variant="success"] {
    background-color: #16a34a;
    color: #ffffff;
    border: none;
}
QPushButton[variant="success"]:hover {
    background-color: #15803d;
}

/* Danger Button */
QPushButton[variant="danger"] {
    background-color: #dc2626;
    color: #ffffff;
    border: none;
}
QPushButton[variant="danger"]:hover {
    background-color: #b91c1c;
}

/* ================== TABLES ================== */
QTableWidget, QTableView {
    background-color: #0f172a;
    alternate-background-color: #0f172a;
    gridline-color: #1e293b;
    border: 1px solid #1e293b;
    border-radius: 12px;
    selection-background-color: rgba(59, 130, 246, 0.3);
    selection-color: #ffffff;
}
QTableWidget::item, QTableView::item {
    padding: 12px 16px;
    border-bottom: 1px solid #1e293b;
}
QTableWidget::item:selected, QTableView::item:selected {
    background-color: rgba(59, 130, 246, 0.3);
    color: #ffffff;
}
QTableWidget::item:hover, QTableView::item:hover {
    background-color: rgba(255, 255, 255, 0.03);
}

QHeaderView::section {
    background-color: #0f172a;
    color: #64748b;
    padding: 14px 16px;
    border: none;
    border-bottom: 2px solid #1e293b;
    font-weight: 600;
    font-size: 11px;
    text-transform: uppercase;
    letter-spacing: 0.5px;
}
QHeaderView::section:hover {
    color: #94a3b8;
}

/* ================== TABS ================== */
QTabWidget::pane {
    border: 1px solid #1e293b;
    background-color: #0f172a;
    border-radius: 8px;
    top: -1px;
}
QTabBar::tab {
    background: transparent;
    border: none;
    padding: 12px 24px;
    margin-right: 4px;
    color: #64748b;
    font-weight: 500;
    border-bottom: 2px solid transparent;
}
QTabBar::tab:selected {
    color: #3b82f6;
    border-bottom: 2px solid #3b82f6;
}
QTabBar::tab:hover:!selected {
    color: #94a3b8;
    background-color: rgba(255, 255, 255, 0.03);
}

/* ================== SPLITTERS ================== */
QSplitter::handle {
    background-color: #1e293b;
}
QSplitter::handle:horizontal {
    width: 2px;
}
QSplitter::handle:vertical {
    height: 2px;
}
QSplitter::handle:hover {
    background-color: #3b82f6;
}

/* ================== GROUPBOX ================== */
QGroupBox {
    border: 1px solid #1e293b;
    border-radius: 12px;
    margin-top: 24px;
    padding: 20px;
    padding-top: 12px;
    font-weight: 600;
}
QGroupBox::title {
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 12px;
    color: #64748b;
    font-size: 12px;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.5px;
    left: 16px;
    top: 4px;
}

/* ================== SCROLL AREA ================== */
QScrollArea {
    border: none;
    background-color: transparent;
}
QScrollArea > QWidget > QWidget {
    background-color: transparent;
}

/* ================== MENU ================== */
QMenuBar {
    background-color: #020617;
    border-bottom: 1px solid #1e293b;
    padding: 4px;
}
QMenuBar::item {
    background: transparent;
    padding: 8px 12px;
    border-radius: 4px;
}
QMenuBar::item:selected {
    background-color: #1e293b;
}

QMenu {
    background-color: #1e293b;
    border: 1px solid #334155;
    border-radius: 8px;
    padding: 8px;
}
QMenu::item {
    padding: 8px 24px;
    border-radius: 4px;
}
QMenu::item:selected {
    background-color: #3b82f6;
    color: white;
}
QMenu::separator {
    height: 1px;
    background-color: #334155;
    margin: 8px 0;
}

/* ================== PROGRESS BAR ================== */
QProgressBar {
    background-color: #1e293b;
    border: none;
    border-radius: 4px;
    text-align: center;
    color: #94a3b8;
    font-size: 11px;
}
QProgressBar::chunk {
    background-color: #3b82f6;
    border-radius: 4px;
}

/* ================== SLIDER ================== */
QSlider::groove:horizontal {
    border: none;
    height: 6px;
    background: #1e293b;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #3b82f6;
    border: none;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #60a5fa;
}

/* ================== CHECKBOX ================== */
QCheckBox {
    spacing: 8px;
}
QCheckBox::indicator {
    width: 18px;
    height: 18px;
    border-radius: 4px;
    border: 2px solid #475569;
    background-color: transparent;
}
QCheckBox::indicator:checked {
    background-color: #3b82f6;
    border-color: #3b82f6;
}
QCheckBox::indicator:hover {
    border-color: #3b82f6;
}

/* ================== FRAME ================== */
QFrame[frameShape="4"], QFrame[frameShape="5"] {
    color: #1e293b;
}

/* ================== LABEL ================== */
QLabel {
    background-color: transparent;
}
"""
