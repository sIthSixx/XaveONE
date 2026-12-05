# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Look of XaveONE: PS1 memory-card screen as the base, cyberpunk accents.

The neon (amber for actions, cyan for selection) is used only where it
matters, so the window stays calm.
"""

BG = "#11141d"
PANEL = "#181c28"
PANEL_2 = "#1f2433"
BORDER = "#2c3346"
TEXT = "#e7eaf3"
MUTED = "#8b93a9"
AMBER = "#ffb21e"
CYAN = "#33d7ea"
DANGER = "#ff5a74"
OK = "#3fdc9a"

REGION_COLOURS = {"US": "#4f8cff", "EU": "#f0c043", "JP": "#ff6b6b"}

TITLE_FONT = "Consolas"  # monospace, retro feel for titles and block numbers

STYLE = f"""
* {{
    font-family: "Segoe UI", "Noto Sans", sans-serif;
    font-size: 10pt;
    color: {TEXT};
}}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#central {{ background: {BG}; }}
QFrame#topbar {{
    background: {PANEL};
    border-bottom: 1px solid {BORDER};
}}
QLabel#logo {{
    font-family: "{TITLE_FONT}";
    font-size: 20pt;
    font-weight: 700;
    color: {TEXT};
    letter-spacing: 2px;
}}
QLabel#logoOne {{
    font-family: "{TITLE_FONT}";
    font-size: 20pt;
    font-weight: 700;
    color: {AMBER};
}}
QLabel#subtitle {{ color: {MUTED}; font-size: 9pt; letter-spacing: 1px; }}
QLabel#deviceStatus {{ color: {MUTED}; }}
QLabel#deviceStatus[connected="true"] {{ color: {CYAN}; font-weight: 600; }}
QFrame#panel {{
    background: {PANEL};
    border: 1px solid {BORDER};
    border-radius: 10px;
}}
QLabel#panelTitle {{
    font-family: "{TITLE_FONT}";
    font-size: 11pt;
    font-weight: 700;
    color: {MUTED};
    letter-spacing: 3px;
}}
QLabel#muted {{ color: {MUTED}; }}
QLabel#warning {{
    color: {AMBER};
    background: rgba(255, 178, 30, 0.10);
    border: 1px solid rgba(255, 178, 30, 0.35);
    border-radius: 6px;
    padding: 6px 8px;
}}
QPushButton {{
    background: {PANEL_2};
    border: 1px solid {BORDER};
    border-radius: 7px;
    padding: 6px 12px;
}}
QPushButton:hover {{ border-color: {CYAN}; }}
QPushButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled {{ color: {MUTED}; border-color: {PANEL_2}; }}
QPushButton:checked {{ border-color: {CYAN}; color: {CYAN}; }}
QPushButton#primary {{
    background: rgba(255, 178, 30, 0.14);
    border: 2px solid {AMBER};
    color: {TEXT};
    font-weight: 700;
    padding: 10px 14px;
}}
QPushButton#primary:hover {{ background: rgba(255, 178, 30, 0.26); }}
QPushButton#secondary {{
    border: 2px solid {CYAN};
    font-weight: 700;
    padding: 10px 14px;
}}
QPushButton#secondary:hover {{ background: rgba(51, 215, 234, 0.14); }}
QPushButton#danger:hover {{ border-color: {DANGER}; color: {DANGER}; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{
    background: transparent;
    color: {MUTED};
    padding: 7px 14px;
    border-bottom: 2px solid transparent;
}}
QTabBar::tab:selected {{ color: {TEXT}; border-bottom: 2px solid {CYAN}; }}
QTreeWidget, QListWidget {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
    outline: none;
}}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; border-radius: 5px; }}
QTreeWidget::item:selected, QListWidget::item:selected {{
    background: rgba(51, 215, 234, 0.16);
    color: {TEXT};
}}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {PANEL_2}; }}
QHeaderView::section {{
    background: {PANEL};
    color: {MUTED};
    border: none;
    padding: 4px;
}}
QFrame#dropZone {{
    border: 2px dashed {BORDER};
    border-radius: 10px;
    background: {BG};
}}
QFrame#dropZone[hover="true"] {{ border-color: {CYAN}; }}
QFrame#blockCell {{
    background: {BG};
    border: 1px solid {BORDER};
    border-radius: 8px;
}}
QFrame#blockCell[state="used"] {{ background: {PANEL_2}; }}
QFrame#blockCell[state="linked"] {{ background: {PANEL_2}; border-style: dashed; }}
QFrame#blockCell[state="deleted"] {{ background: {BG}; border: 1px dashed {DANGER}; }}
QFrame#blockCell[state="odd"] {{ border: 1px solid {DANGER}; }}
QFrame#blockCell[selected="true"] {{ border: 2px solid {CYAN}; }}
QFrame#blockCell[droptarget="true"] {{ border: 2px solid {AMBER}; }}
QLabel#blockNumber {{ font-family: "{TITLE_FONT}"; color: {MUTED}; font-size: 8pt; }}
QLabel#detailTitle {{ font-size: 13pt; font-weight: 700; }}
QComboBox, QLineEdit {{
    background: {PANEL_2};
    border: 1px solid {BORDER};
    border-radius: 6px;
    padding: 4px 8px;
}}
QComboBox QAbstractItemView {{ background: {PANEL_2}; selection-background-color: {BORDER}; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QToolTip {{
    background: {PANEL_2};
    color: {TEXT};
    border: 1px solid {CYAN};
    padding: 6px;
}}
QMessageBox QLabel {{ min-width: 320px; }}
QSplitter::handle {{ background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 5px; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
"""
