# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Look of XaveONE: the PS1 memory-card screen as the base, cyberpunk accents.

Calm, dark blue-grey surfaces; amber only for the main actions, cyan only for
selection and status. Monospace only for titles and block numbers.
"""

BG = "#0d1017"  # window
PANEL = "#141924"  # panels
PANEL_2 = "#1a2030"  # raised surfaces: cells, inputs, buttons
PANEL_3 = "#222a3d"  # hover
BORDER = "#252d40"
BORDER_STRONG = "#323c55"
TEXT = "#e8ecf5"
TEXT_2 = "#b9c1d4"
MUTED = "#7f88a0"
FAINT = "#545d75"
AMBER = "#ffb21e"
AMBER_DARK = "#1b1306"
CYAN = "#36d6e7"
DANGER = "#ff5c78"
OK = "#41dc9c"

REGION_COLOURS = {"US": "#5b95ff", "EU": "#f2c34a", "JP": "#ff6f6f"}

UI_FONT = '"Segoe UI Variable Text", "Segoe UI", "Noto Sans", sans-serif'
MONO_FONT = '"Cascadia Mono", "Consolas", "DejaVu Sans Mono", monospace'
MONO_FAMILY = "Cascadia Mono"  # first choice for painted text; Qt falls back

STYLE = f"""
* {{
    font-family: {UI_FONT};
    font-size: 10pt;
    color: {TEXT};
}}
QMainWindow, QDialog {{ background: {BG}; }}
QWidget#central {{ background: {BG}; }}

/* ---- top bar ---------------------------------------------------------- */
QFrame#topbar {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
QLabel#logo {{ font-family: {MONO_FONT}; font-size: 15pt; font-weight: 700; letter-spacing: 1px; }}
QLabel#logoOne {{ font-family: {MONO_FONT}; font-size: 15pt; font-weight: 700; color: {AMBER}; }}
QLabel#subtitle {{ color: {MUTED}; font-size: 8.5pt; letter-spacing: 2px; }}
QLabel#version {{
    color: {MUTED}; font-family: {MONO_FONT}; font-size: 8pt;
    border: 1px solid {BORDER_STRONG}; border-radius: 9px; padding: 1px 8px;
}}

/* ---- update banner ---------------------------------------------------- */
QFrame#updateBanner {{
    background: rgba(255, 178, 30, 0.08);
    border-bottom: 1px solid rgba(255, 178, 30, 0.35);
}}
QLabel#updateText {{ color: {TEXT}; }}
QProgressBar {{
    background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 5px;
    height: 10px; text-align: center; font-size: 8pt;
}}
QProgressBar::chunk {{ background: {AMBER}; border-radius: 4px; }}

/* ---- panels ----------------------------------------------------------- */
QFrame#panel {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
QFrame#subpanel {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 12px; }}
QLabel#panelTitle {{
    font-family: {MONO_FONT}; font-size: 10pt; font-weight: 700;
    color: {TEXT_2}; letter-spacing: 3px;
}}
QLabel#panelCaption {{ color: {MUTED}; font-size: 9pt; }}
QLabel#sectionLabel {{ color: {MUTED}; font-size: 8.5pt; letter-spacing: 1px; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#hint {{ color: {MUTED}; font-size: 9pt; }}
QLabel#warning {{
    color: {AMBER};
    background: rgba(255, 178, 30, 0.08);
    border: 1px solid rgba(255, 178, 30, 0.30);
    border-radius: 8px;
    padding: 7px 10px;
}}
QLabel#detailTitle {{ font-size: 13pt; font-weight: 600; }}
QLabel#detailTitle[empty="true"] {{ font-size: 10.5pt; color: {TEXT_2}; }}
QLabel#cardTitle {{ font-size: 12pt; font-weight: 600; }}
QLabel#fieldName {{ color: {MUTED}; font-size: 9pt; }}
QLabel#fieldValue {{ color: {TEXT}; font-family: {MONO_FONT}; font-size: 9pt; }}
QLabel#chip {{
    background: {PANEL_2}; border: 1px solid {BORDER_STRONG}; border-radius: 10px;
    padding: 2px 9px; font-size: 8.5pt; color: {TEXT_2};
}}
QLabel#selectionSummary {{ color: {MUTED}; font-size: 9pt; }}

/* ---- device chip and bottom bar --------------------------------------- */
QLabel#deviceChip {{
    background: {PANEL_2}; border: 1px solid {BORDER_STRONG}; border-radius: 13px;
    padding: 4px 12px; color: {MUTED};
}}
QLabel#deviceChip[connected="true"] {{
    color: {TEXT}; border-color: rgba(54, 214, 231, 0.55); background: rgba(54, 214, 231, 0.07);
}}
QFrame#bottombar {{ background: {PANEL}; border-top: 1px solid {BORDER}; }}
QLabel#statusText {{ color: {MUTED}; font-size: 9pt; }}

/* ---- buttons ---------------------------------------------------------- */
QPushButton, QToolButton {{
    background: {PANEL_2};
    border: 1px solid {BORDER};
    border-radius: 8px;
    padding: 6px 12px;
    min-height: 20px;
}}
QPushButton:hover, QToolButton:hover {{ background: {PANEL_3}; border-color: {BORDER_STRONG}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {BORDER}; }}
QPushButton:disabled, QToolButton:disabled {{ color: {FAINT}; background: {PANEL}; border-color: {BORDER}; }}
QPushButton:checked {{ border-color: {CYAN}; color: {CYAN}; background: rgba(54, 214, 231, 0.08); }}
QPushButton::menu-indicator {{ subcontrol-position: right center; right: 10px; }}
QPushButton#withMenu {{ padding-right: 26px; }}
QToolButton#iconButton {{ padding: 6px; border-radius: 8px; }}
QToolButton::menu-indicator {{ image: none; width: 0; }}
QPushButton#primary {{
    background: {AMBER}; color: {AMBER_DARK}; border: 1px solid {AMBER};
    font-weight: 700; padding: 9px 12px;
}}
QPushButton#primary:hover {{ background: #ffc24d; }}
QPushButton#primary:pressed {{ background: #e9a012; }}
QPushButton#primary:disabled {{ background: rgba(255, 178, 30, 0.18); color: rgba(27, 19, 6, 0.65); border-color: transparent; }}
QPushButton#secondary {{
    background: rgba(54, 214, 231, 0.06); border: 1px solid rgba(54, 214, 231, 0.65);
    color: {TEXT}; font-weight: 700; padding: 9px 12px;
}}
QPushButton#secondary:hover {{ background: rgba(54, 214, 231, 0.14); }}
QPushButton#secondary:disabled {{ border-color: {BORDER}; color: {FAINT}; background: {PANEL}; }}
QPushButton#eject {{ border-color: rgba(255, 178, 30, 0.55); font-weight: 600; }}
QPushButton#eject:hover {{ background: rgba(255, 178, 30, 0.12); }}
QPushButton#eject:disabled {{ border-color: {BORDER}; color: {FAINT}; background: {PANEL}; }}
QPushButton#danger:hover {{ border-color: {DANGER}; color: {DANGER}; }}
QPushButton#ghost {{ background: transparent; border-color: transparent; color: {TEXT_2}; }}
QPushButton#ghost:hover {{ background: {PANEL_2}; border-color: {BORDER}; }}

/* ---- tabs as a segmented control -------------------------------------- */
QTabWidget::pane {{ border: none; }}
QTabWidget::tab-bar {{ left: 0; }}
QTabBar {{ background: transparent; }}
QTabBar::tab {{
    background: {BG}; color: {MUTED};
    border: 1px solid {BORDER}; padding: 5px 12px; margin-right: -1px;
}}
QTabBar::tab:first {{ border-top-left-radius: 8px; border-bottom-left-radius: 8px; }}
QTabBar::tab:last {{ border-top-right-radius: 8px; border-bottom-right-radius: 8px; }}
QTabBar::tab:selected {{ background: {PANEL_3}; color: {TEXT}; border-color: {BORDER_STRONG}; }}
QTabBar::tab:hover:!selected {{ color: {TEXT_2}; }}

/* ---- lists ------------------------------------------------------------ */
QTreeWidget, QListWidget {{
    background: {BG}; border: 1px solid {BORDER}; border-radius: 12px; outline: none; padding: 4px;
}}
QTreeWidget::item, QListWidget::item {{ padding: 5px 4px; border-radius: 7px; }}
QTreeWidget::item:selected, QListWidget::item:selected {{
    background: rgba(54, 214, 231, 0.13); color: {TEXT};
}}
QTreeWidget::item:hover:!selected, QListWidget::item:hover:!selected {{ background: {PANEL_2}; }}
QTreeWidget::branch {{ background: transparent; }}
QListWidget#shelf {{ padding: 6px; }}
QListWidget#shelf::item {{ padding: 0; margin: 0 0 6px 0; border-radius: 10px; }}
QListWidget#shelf::item:selected {{ background: transparent; }}
QListWidget#shelf::item:hover:!selected {{ background: transparent; }}
QHeaderView::section {{ background: {PANEL}; color: {MUTED}; border: none; padding: 4px; }}

QFrame#dropZone {{ border: 1.5px dashed {BORDER_STRONG}; border-radius: 12px; background: {BG}; }}
QFrame#dropZone[hover="true"] {{ border-color: {CYAN}; background: rgba(54, 214, 231, 0.05); }}
QLabel#dropTitle {{ font-size: 10.5pt; font-weight: 600; }}

/* ---- the 15 blocks ---------------------------------------------------- */
QFrame#blockCell {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 11px; }}
QFrame#blockCell:hover {{ border-color: {BORDER_STRONG}; }}
QFrame#blockCell[state="used"] {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {PANEL_3}, stop:1 {PANEL_2});
    border-color: {BORDER_STRONG};
}}
QFrame#blockCell[state="linked"] {{ background: {PANEL_2}; border: 1px dashed {BORDER_STRONG}; }}
QFrame#blockCell[state="deleted"] {{ background: {BG}; border: 1px dashed rgba(255, 92, 120, 0.7); }}
QFrame#blockCell[state="odd"] {{ border: 1px solid {DANGER}; }}
QFrame#blockCell[selected="true"] {{ border: 2px solid {CYAN}; background: rgba(54, 214, 231, 0.10); }}
QFrame#blockCell[droptarget="true"] {{ border: 2px dashed {AMBER}; }}
QLabel#blockNumber {{ font-family: {MONO_FONT}; color: {FAINT}; font-size: 7.5pt; background: transparent; }}
QLabel#blockCaption {{ color: {TEXT_2}; font-size: 7.5pt; background: transparent; }}

/* ---- inputs, menus, misc ---------------------------------------------- */
QComboBox, QLineEdit {{
    background: {PANEL_2}; border: 1px solid {BORDER}; border-radius: 8px; padding: 5px 9px;
}}
QLineEdit:focus {{ border-color: {CYAN}; }}
QComboBox QAbstractItemView {{ background: {PANEL_2}; selection-background-color: {PANEL_3}; }}
QMenu {{ background: {PANEL_2}; border: 1px solid {BORDER_STRONG}; border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 26px 7px 12px; border-radius: 6px; }}
QMenu::item:selected {{ background: {PANEL_3}; }}
QMenu::item:disabled {{ color: {FAINT}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 6px; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 6px; }}
QStatusBar {{ background: {PANEL}; color: {MUTED}; border-top: 1px solid {BORDER}; }}
QToolTip {{
    background: {PANEL_2}; color: {TEXT}; border: 1px solid {BORDER_STRONG};
    border-radius: 6px; padding: 6px 8px;
}}
QMessageBox QLabel {{ min-width: 340px; }}
QCheckBox::indicator {{ width: 16px; height: 16px; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER_STRONG}; border-radius: 4px; min-height: 28px; }}
QScrollBar::handle:vertical:hover {{ background: {FAINT}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {BORDER_STRONG}; border-radius: 4px; min-width: 28px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
