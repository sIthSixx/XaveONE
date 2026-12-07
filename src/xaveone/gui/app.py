# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Start the XaveONE window."""

from __future__ import annotations

import os
import sys
import traceback
from datetime import datetime

from PySide6.QtCore import QLibraryInfo, QLocale, QTimer, QTranslator
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QMessageBox

from .. import __version__
from ..i18n import current_language, set_language, system_language, tr
from ..services.config import load_settings
from . import icons, theme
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


def _taskbar_identity() -> None:
    """Group XaveONE under its own icon in the Windows taskbar (not Python's)."""
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("sIthSixx.XaveONE")
        except Exception:
            pass


def main() -> int:
    _taskbar_identity()
    app = QApplication(sys.argv)
    app.setApplicationName("XaveONE")
    app.setApplicationDisplayName("XaveONE")
    app.setApplicationVersion(__version__)
    app.setWindowIcon(icons.app_icon())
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
            screen = app.primaryScreen().availableGeometry()
            if screen.width() < 1500 or screen.height() < 940:
                window.showMaximized()  # small or scaled screens: use all of it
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
        if os.environ.get("XAVEONE_SELFTEST"):
            return 1
        QMessageBox.critical(None, "XaveONE", tr("app.crash", path=str(log_path())))
        return 1
    if os.environ.get("XAVEONE_SELFTEST"):
        # Used by the build: the window opened with everything loaded; close it.
        # Also check the pieces a trimmed build could lose: SVG icons and HTTPS.
        from PySide6.QtNetwork import QSslSocket
        problems = []
        if _blank(icons.pixmap("plus", "#ffffff")):
            problems.append("svg")
        if not QSslSocket.supportsSsl():
            problems.append("tls")
        from .card3d import MODEL_PATH
        from .model3d import load_glb
        try:
            load_glb(MODEL_PATH)
        except Exception:
            problems.append("3d model")
        if problems:
            _log("selftest: " + ", ".join(sorted(set(problems))))
            return 2
        QTimer.singleShot(2500, app.quit)
    return app.exec()


def _blank(pix) -> bool:
    image = pix.toImage()
    return all(image.pixelColor(x, y).alpha() == 0
               for x in range(0, image.width(), 2) for y in range(0, image.height(), 2))


if __name__ == "__main__":
    raise SystemExit(main())
