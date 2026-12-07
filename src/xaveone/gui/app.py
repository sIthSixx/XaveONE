# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start the XaveONE window."""

from __future__ import annotations

import sys
import traceback
from datetime import datetime

from PySide6.QtCore import QLibraryInfo, QLocale, QTranslator
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import __version__
from ..i18n import current_language, set_language, system_language, tr
from ..services.config import load_settings
from . import theme
from .main_window import MainWindow, log_path


def _log(text: str) -> None:
    try:
        path = log_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as handle:
            handle.write(f"\n[{datetime.now():%Y-%m-%d %H:%M:%S}] XaveONE {__version__}\n{text}\n")
    except OSError:
        pass


def _install_crash_handler() -> None:
    def handler(kind, value, tb) -> None:
        text = "".join(traceback.format_exception(kind, value, tb))
        _log(text)
        try:
            QMessageBox.critical(None, "XaveONE", tr("app.crash", path=str(log_path())))
        except Exception:
            pass

    sys.excepthook = handler


def _dark_palette() -> QPalette:
    palette = QPalette()
    roles = {
        QPalette.Window: theme.BG, QPalette.WindowText: theme.TEXT, QPalette.Base: theme.BG,
        QPalette.AlternateBase: theme.PANEL, QPalette.ToolTipBase: theme.PANEL_2,
        QPalette.ToolTipText: theme.TEXT, QPalette.Text: theme.TEXT, QPalette.Button: theme.PANEL_2,
        QPalette.ButtonText: theme.TEXT, QPalette.Highlight: theme.CYAN,
        QPalette.HighlightedText: theme.BG, QPalette.PlaceholderText: theme.MUTED,
    }
    for role, colour in roles.items():
        palette.setColor(role, QColor(colour))
    return palette


class _Translators:
    """Qt's own texts (Yes/No, Cancel…) in the chosen language."""

    def __init__(self, app: QApplication) -> None:
        self.app = app
        self.current: QTranslator | None = None

    def apply(self, lang: str) -> None:
        if self.current is not None:
            self.app.removeTranslator(self.current)
            self.current = None
        if lang == "en":
            return
        translator = QTranslator(self.app)
        folder = QLibraryInfo.path(QLibraryInfo.TranslationsPath)
        if translator.load(QLocale(lang), "qtbase", "_", folder):
            self.app.installTranslator(translator)
            self.current = translator


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("XaveONE")
    app.setApplicationDisplayName("XaveONE")
    app.setStyle("Fusion")
    app.setPalette(_dark_palette())
    app.setStyleSheet(theme.STYLE)
    _install_crash_handler()

    settings = load_settings()
    set_language(settings.language or system_language())
    translators = _Translators(app)
    translators.apply(current_language())

    state: dict[str, MainWindow] = {}

    def open_window() -> None:
        old = state.get("window")
        window = MainWindow(settings)
        window.language_changed.connect(relaunch)
        if old is not None:
            window.setGeometry(old.geometry())
            if old.isMaximized():
                window.showMaximized()
            else:
                window.show()
            old.close()
            old.deleteLater()
        else:
            window.show()
        state["window"] = window

    def relaunch() -> None:
        set_language(settings.language)
        translators.apply(current_language())
        open_window()

    try:
        open_window()
    except Exception:
        text = traceback.format_exc()
        _log(text)
        QMessageBox.critical(None, "XaveONE", tr("app.crash", path=str(log_path())))
        return 1
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
