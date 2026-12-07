# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""The main window: source on the left, the memory card on the right."""

from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QAction, QActionGroup, QDesktopServices, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QTabWidget,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..core import (
    CardFormat,
    Kind,
    MemoryCard,
    Save,
    SaveFormat,
    XaveError,
    open_file,
    read_card,
    suggested_filename,
    write_save,
)
from ..core.card import SLOT_COUNT, CardSave
from ..devices.drives import EjectResult, drive_brand, find_memory_cards, folder_key
from ..devices.drives import eject as eject_drive
from ..devices.multicard import MultiCardDevice
from ..i18n import LANGUAGES, current_language, error_text, tr
from ..services.collection import Collection
from ..services.config import Settings, save_settings
from ..services.emulators import emulator_name, find_emulator_cards, running_emulators
from ..services.storage import BackupStore, app_data_dir, safe_write
from ..services.transfer import (
    Duplicate,
    TransferPlan,
    apply_transfer,
    new_card_file,
    plan_transfer,
    send_to_card_file,
)
from . import icons, theme
from .card3d import Card3DView
from .updater import RELEASES_PAGE, UpdateChecker, UpdateDownloader, install_dir, launch_installer
from .widgets import (
    SHELF_ROLE,
    BlockGrid,
    CardRef,
    ElidedLabel,
    DropZone,
    IconClock,
    ShelfDelegate,
    ShelfEntry,
    SourceTree,
)

TAB_EMULATORS, TAB_FILE, TAB_COLLECTION = 0, 1, 2


def _unique(saves: list[Save]) -> list[Save]:
    seen: set[tuple[str, bytes]] = set()
    result = []
    for save in saves:
        key = (save.filename, save.data)
        if key not in seen:
            seen.add(key)
            result.append(save)
    return result


def _panel(title_key: str, caption_key: str) -> tuple[QFrame, QVBoxLayout, QHBoxLayout]:
    """A rounded panel with a title row; returns the frame, its layout and the title row."""
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 14)
    layout.setSpacing(10)
    head = QHBoxLayout()
    head.setSpacing(10)
    title = QLabel(tr(title_key))
    title.setObjectName("panelTitle")
    title.setToolTip(tr(caption_key))
    head.addWidget(title)
    head.addStretch(1)
    layout.addLayout(head)
    return frame, layout, head


def _icon_button(name: str, tip: str, colour: str = theme.TEXT_2) -> QToolButton:
    button = QToolButton()
    button.setObjectName("iconButton")
    button.setIcon(icons.icon(name, colour, theme.FAINT))
    button.setIconSize(QSize(18, 18))
    button.setToolTip(tip)
    button.setCursor(Qt.PointingHandCursor)
    return button


def _button(text: str, icon_name: str | None = None, object_name: str = "",
            colour: str = theme.TEXT_2) -> QPushButton:
    button = QPushButton(text)
    if object_name:
        button.setObjectName(object_name)
    if icon_name:
        button.setIcon(icons.icon(icon_name, colour, theme.FAINT))
        button.setIconSize(QSize(16, 16))
    button.setCursor(Qt.PointingHandCursor)
    return button


class PlanDialog(QDialog):
    """Shows what is about to be written, with every warning, before writing.

    With ``targets`` it also lets the user pick the card to send to (and
    whether to replace different versions); ``build(target, replace)`` gives
    the text for each choice and the dialog redraws itself.
    """

    def __init__(self, parent: QWidget, summary: str, lines: list[str],
                 warnings: list[str], targets: list[tuple[int, str]] | None = None,
                 current: int | None = None, build=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("plan.title"))
        self.setMinimumWidth(560)
        self._build = build
        self.target = current
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(12)
        title = QLabel(tr("plan.title"))
        title.setObjectName("detailTitle")
        layout.addWidget(title)
        self.replace_box = QCheckBox(tr("plan.replace_box"))
        self.replace_box.hide()
        if targets:
            row = QHBoxLayout()
            label = QLabel(tr("plan.target"))
            label.setObjectName("fieldName")
            row.addWidget(label)
            self.target_combo = QComboBox()
            for number, text in targets:
                self.target_combo.addItem(text, number)
            index = self.target_combo.findData(current)
            self.target_combo.setCurrentIndex(max(0, index))
            self.target_combo.currentIndexChanged.connect(self._rebuild)
            row.addWidget(self.target_combo, 1)
            layout.addLayout(row)
            self.replace_box.toggled.connect(self._rebuild)
        self.summary = QLabel(summary)
        self.summary.setWordWrap(True)
        self.summary.setObjectName("muted")
        layout.addWidget(self.summary)
        self.listing = QListWidget()
        layout.addWidget(self.listing)
        layout.addWidget(self.replace_box)
        self.warnings = QVBoxLayout()
        self.warnings.setSpacing(8)
        layout.addLayout(self.warnings)
        backup = QLabel(tr("plan.backup_note"))
        backup.setObjectName("hint")
        backup.setWordWrap(True)
        layout.addWidget(backup)
        buttons = QDialogButtonBox()
        self.ok = buttons.addButton(tr("action.confirm"), QDialogButtonBox.AcceptRole)
        self.ok.setObjectName("primary")
        buttons.addButton(tr("action.cancel"), QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        if build is not None:
            self._rebuild()
        else:
            self._show(summary, lines, warnings, True, False)

    @property
    def replace(self) -> bool:
        return self.replace_box.isChecked()

    def _rebuild(self, *_args) -> None:
        if hasattr(self, "target_combo"):
            self.target = self.target_combo.currentData()
        summary, lines, warnings, can_apply, has_different = self._build(self.target, self.replace)
        self._show(summary, lines, warnings, can_apply, has_different)

    def _show(self, summary: str, lines: list[str], warnings: list[str],
              can_apply: bool, has_different: bool) -> None:
        self.summary.setText(summary)
        self.listing.clear()
        for line in lines:
            self.listing.addItem(line)
        self.listing.setMinimumHeight(min(320, 40 + 30 * len(lines)))
        while self.warnings.count():
            widget = self.warnings.takeAt(0).widget()
            if widget is not None:
                widget.deleteLater()
        for warning in warnings:
            label = QLabel(warning)
            label.setObjectName("warning")
            label.setWordWrap(True)
            self.warnings.addWidget(label)
        self.replace_box.setVisible(has_different or self.replace)
        self.ok.setEnabled(can_apply)


class EjectWorker(QThread):
    """Ejects the card outside the interface thread (it can take seconds)."""

    done = Signal(object)  # EjectResult

    def __init__(self, root: Path) -> None:
        super().__init__()
        self.root = root

    def run(self) -> None:
        try:
            result = eject_drive(self.root)
        except Exception as error:  # never let the thread die silently
            result = EjectResult(False, "", str(error))
        self.done.emit(result)


class UpdateBanner(QFrame):
    """Appears under the top bar only when a new version exists."""

    update_clicked = Signal()
    notes_clicked = Signal()
    later_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("updateBanner")
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 9, 14, 9)
        row.setSpacing(10)
        glyph = QLabel()
        glyph.setPixmap(icons.pixmap("download", theme.AMBER, 18))
        row.addWidget(glyph)
        self.text = QLabel("")
        self.text.setObjectName("updateText")
        row.addWidget(self.text, 1)
        self.progress = QProgressBar()
        self.progress.setFixedWidth(180)
        self.progress.hide()
        row.addWidget(self.progress)
        self.notes_btn = _button(tr("update.notes"), object_name="ghost")
        self.notes_btn.clicked.connect(self.notes_clicked)
        row.addWidget(self.notes_btn)
        self.update_btn = _button(tr("update.install"), "download", "primary", theme.AMBER_DARK)
        self.update_btn.clicked.connect(self.update_clicked)
        row.addWidget(self.update_btn)
        self.later_btn = _icon_button("close", tr("update.later"))
        self.later_btn.clicked.connect(self.later_clicked)
        row.addWidget(self.later_btn)
        self.hide()

    def offer(self, version: str, can_install: bool) -> None:
        self.text.setText(tr("update.available", version=version))
        self.update_btn.setText(tr("update.install") if can_install else tr("update.download"))
        self.update_btn.setEnabled(True)
        self.update_btn.show()
        self.progress.hide()
        self.show()

    def downloading(self) -> None:
        self.text.setText(tr("update.downloading"))
        self.update_btn.setEnabled(False)
        self.progress.setRange(0, 0)
        self.progress.show()

    def show_progress(self, received: int, total: int) -> None:
        if total > 0:
            self.progress.setRange(0, total)
            self.progress.setValue(received)

    def failed(self, message: str) -> None:
        self.text.setText(tr("update.failed", error=message))
        self.progress.hide()
        self.update_btn.setText(tr("update.retry"))
        self.update_btn.setEnabled(True)


class AboutDialog(QDialog):
    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("about.title"))
        self.setMinimumWidth(500)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 24, 26, 20)
        layout.setSpacing(10)
        head = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(icons.app_icon().pixmap(64, 64))
        head.addWidget(logo)
        names = QVBoxLayout()
        row = QHBoxLayout()
        row.setSpacing(0)
        xave = QLabel("Xave")
        xave.setObjectName("logo")
        one = QLabel("ONE")
        one.setObjectName("logoOne")
        row.addWidget(xave)
        row.addWidget(one)
        row.addStretch(1)
        names.addLayout(row)
        sub = QLabel(f"{tr('app.subtitle')}  ·  {tr('about.version', version=__version__)}")
        sub.setObjectName("muted")
        names.addWidget(sub)
        head.addLayout(names, 1)
        layout.addLayout(head)
        for key in ("about.author", "about.license", "about.credits", "about.trademarks"):
            label = QLabel(tr(key))
            label.setWordWrap(True)
            label.setObjectName("hint" if key != "about.author" else "")
            label.setOpenExternalLinks(True)
            layout.addWidget(label)
        data = QLabel(tr("about.data", path=str(app_data_dir())))
        data.setObjectName("hint")
        data.setWordWrap(True)
        data.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(data)
        buttons = QHBoxLayout()
        github = _button(tr("about.github"), "info")
        github.clicked.connect(lambda: QDesktopServices.openUrl(QUrl("https://github.com/sIthSixx/XaveONE")))
        buttons.addWidget(github)
        buttons.addStretch(1)
        close = _button("OK", object_name="primary", colour=theme.AMBER_DARK)
        close.clicked.connect(self.accept)
        buttons.addWidget(close)
        layout.addLayout(buttons)


class MainWindow(QMainWindow):
    language_changed = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.backups = BackupStore()
        self.collection = Collection()
        self.clock = IconClock(self)
        self.device: MultiCardDevice | None = None
        self.device_key = ""
        self.device_drive: Path | None = None  # set when the card came from a USB drive
        self.device_brand = ""
        self.card_number: int | None = None
        self.card: MemoryCard | None = None
        self.loaded_files: list[Path] = []
        self.detail_from_card = False
        self._shelf_numbers: list[int] = []
        self._ejecting: Path | None = None  # drive being ejected: never re-open it
        self._eject_worker: EjectWorker | None = None
        self._update_info: dict | None = None

        self.setWindowTitle(f"XaveONE — {tr('app.subtitle')}")
        self.setWindowIcon(icons.app_icon())
        self.resize(1440, 900)
        self.setMinimumSize(1040, 620)
        self._build()
        self._shortcuts()

        self.refresh_emulators()
        self.refresh_collection()
        self.refresh_shelf()  # empty state: disables eject, shows the status line
        self._open_saved_folder()
        self.poll_devices()
        self._poll = QTimer(self)
        self._poll.timeout.connect(self.poll_devices)
        self._poll.start(2500)

        self.updates = UpdateChecker(__version__, self)
        self.updates.available.connect(self._update_available)
        self.updates.up_to_date.connect(self._update_none)
        self.updates.failed.connect(self._update_check_failed)
        self.downloader = UpdateDownloader(__version__, self)
        self.downloader.progress.connect(self.update_banner.show_progress)
        self.downloader.finished.connect(self._update_downloaded)
        self.downloader.failed.connect(self.update_banner.failed)
        self._manual_check = False
        if settings.check_updates:
            QTimer.singleShot(2500, self.updates.check)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())
        self.update_banner = UpdateBanner()
        self.update_banner.update_clicked.connect(self._update_clicked)
        self.update_banner.notes_clicked.connect(self._update_notes)
        self.update_banner.later_clicked.connect(self._update_later)
        root.addWidget(self.update_banner)

        body = QHBoxLayout()
        body.setContentsMargins(12, 12, 12, 10)
        body.setSpacing(10)
        body.addWidget(self._build_source_panel(), 6)
        body.addWidget(self._build_actions(), 0)
        body.addWidget(self._build_card_panel(), 9)
        root.addLayout(body, 1)
        root.addWidget(self._build_bottombar())
        self.setCentralWidget(central)

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topbar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 7, 12, 7)
        row.setSpacing(10)
        mark = QLabel()
        mark.setPixmap(icons.app_icon().pixmap(30, 30))
        row.addWidget(mark)
        name = QHBoxLayout()
        name.setSpacing(0)
        logo = QLabel("Xave")
        logo.setObjectName("logo")
        one = QLabel("ONE")
        one.setObjectName("logoOne")
        name.addWidget(logo)
        name.addWidget(one)
        row.addLayout(name)
        row.addSpacing(6)
        subtitle = QLabel(tr("app.subtitle").upper())
        subtitle.setObjectName("subtitle")
        row.addWidget(subtitle)
        version = QLabel(f"v{__version__}")
        version.setObjectName("version")
        row.addWidget(version)
        row.addStretch(1)

        backups = _button(tr("backups"), "backup")
        backups.setToolTip(tr("backups.tip"))
        backups.clicked.connect(self.show_backups)
        row.addWidget(backups)

        self.menu_btn = _icon_button("more", tr("menu.tip"))
        self.menu_btn.setPopupMode(QToolButton.InstantPopup)
        self.menu_btn.setMenu(self._build_menu())
        row.addWidget(self.menu_btn)
        return bar

    def _build_menu(self) -> QMenu:
        menu = QMenu(self)
        open_folder = menu.addAction(icons.icon("folder", theme.TEXT_2), tr("device.open_folder"))
        open_folder.setToolTip(tr("device.open_folder.tip"))
        open_folder.triggered.connect(self.choose_folder)
        open_files = menu.addAction(tr("source.open_files"))
        open_files.setShortcut(QKeySequence.Open)
        open_files.triggered.connect(self.choose_files)
        menu.addSeparator()
        languages = menu.addMenu(icons.icon("globe", theme.TEXT_2), tr("language"))
        group = QActionGroup(languages)
        for code, label in LANGUAGES.items():
            action = languages.addAction(label)
            action.setCheckable(True)
            action.setChecked(code == current_language())
            action.triggered.connect(lambda _checked=False, c=code: self._language_picked(c))
            group.addAction(action)
        card_3d = QAction(tr("menu.card_3d"), menu)
        card_3d.setCheckable(True)
        card_3d.setChecked(self.settings.card_3d)
        card_3d.toggled.connect(self._toggle_card_3d)
        menu.addAction(card_3d)
        menu.addSeparator()
        check = menu.addAction(icons.icon("refresh", theme.TEXT_2), tr("update.check_now"))
        check.triggered.connect(self._check_updates_now)
        auto = QAction(tr("update.check_auto"), menu)
        auto.setCheckable(True)
        auto.setChecked(self.settings.check_updates)
        auto.toggled.connect(self._toggle_auto_updates)
        menu.addAction(auto)
        menu.addSeparator()
        log = menu.addAction(tr("menu.open_log"))
        log.triggered.connect(self._open_data_folder)
        about = menu.addAction(icons.icon("info", theme.TEXT_2), tr("about.title"))
        about.triggered.connect(lambda: AboutDialog(self).exec())
        return menu

    def _build_source_panel(self) -> QFrame:
        frame, layout, _head = _panel("source.title", "source.caption")
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)

        # emulators
        emu = QWidget()
        emu_layout = QVBoxLayout(emu)
        emu_layout.setContentsMargins(0, 10, 0, 0)
        emu_layout.setSpacing(10)
        self.running_label = QLabel("")
        self.running_label.setObjectName("warning")
        self.running_label.setWordWrap(True)
        self.running_label.hide()
        emu_layout.addWidget(self.running_label)
        self.emu_empty = QLabel(tr("source.no_emulators"))
        self.emu_empty.setObjectName("hint")
        self.emu_empty.setWordWrap(True)
        emu_layout.addWidget(self.emu_empty)
        self.emu_tree = SourceTree()
        emu_layout.addWidget(self.emu_tree, 1)
        buttons = QHBoxLayout()
        add = _button(tr("source.add_folder"), "plus")
        add.clicked.connect(self.add_emulator_folder)
        refresh = _icon_button("refresh", tr("source.refresh"))
        refresh.clicked.connect(self.refresh_emulators)
        buttons.addWidget(add)
        buttons.addStretch(1)
        buttons.addWidget(refresh)
        emu_layout.addLayout(buttons)
        self.tabs.addTab(emu, tr("source.emulators"))
        self.tabs.setTabToolTip(TAB_EMULATORS, tr("source.emulators.tip"))

        # file
        file_tab = QWidget()
        file_layout = QVBoxLayout(file_tab)
        file_layout.setContentsMargins(0, 12, 0, 0)
        file_layout.setSpacing(10)
        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self.load_files)
        self.drop_zone.clicked.connect(self.choose_files)
        file_layout.addWidget(self.drop_zone)
        self.file_tree = SourceTree()
        file_layout.addWidget(self.file_tree, 1)
        clear = _button(tr("source.clear_files"), object_name="ghost")
        clear.clicked.connect(self.clear_files)
        clear_row = QHBoxLayout()
        clear_row.addStretch(1)
        clear_row.addWidget(clear)
        file_layout.addLayout(clear_row)
        self.tabs.addTab(file_tab, icons.icon("file", theme.TEXT_2), tr("source.file"))
        self.tabs.setTabToolTip(TAB_FILE, tr("source.file.tip"))

        # collection
        col = QWidget()
        col_layout = QVBoxLayout(col)
        col_layout.setContentsMargins(0, 12, 0, 0)
        col_layout.setSpacing(10)
        self.col_empty = QLabel(tr("source.collection_empty"))
        self.col_empty.setObjectName("hint")
        self.col_empty.setWordWrap(True)
        col_layout.addWidget(self.col_empty)
        self.col_tree = SourceTree()
        col_layout.addWidget(self.col_tree, 1)
        self.tabs.addTab(col, tr("source.collection"))
        self.tabs.setTabToolTip(TAB_COLLECTION, tr("source.collection.tip"))
        self.tabs.currentChanged.connect(lambda _index: self._source_selection_changed())

        for tree in (self.emu_tree, self.file_tree, self.col_tree):
            tree.itemSelectionChanged.connect(self._source_selection_changed)
        layout.addWidget(self.tabs, 1)
        return frame

    def _build_actions(self) -> QWidget:
        rail = QWidget()
        rail.setFixedWidth(164)
        column = QVBoxLayout(rail)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(10)
        column.addStretch(1)
        self.to_console_btn = _button(tr("action.to_console"), "arrow_right", "primary", theme.AMBER_DARK)
        self.to_console_btn.setLayoutDirection(Qt.RightToLeft)  # arrow after the text
        self.to_console_btn.setToolTip(tr("action.to_console.tip"))
        self.to_console_btn.setMinimumHeight(46)
        self.to_console_btn.clicked.connect(lambda: self.send_to_console())
        self.console_summary = QLabel("")
        self.console_summary.setObjectName("selectionSummary")
        self.console_summary.setAlignment(Qt.AlignCenter)
        self.console_summary.setWordWrap(True)
        self.to_emulator_btn = _button(tr("action.to_emulator"), "arrow_left", "secondary", theme.CYAN)
        self.to_emulator_btn.setToolTip(tr("action.to_emulator.tip"))
        self.to_emulator_btn.setMinimumHeight(46)
        self.to_emulator_btn.clicked.connect(self.send_to_emulator)
        self.emulator_summary = QLabel("")
        self.emulator_summary.setObjectName("selectionSummary")
        self.emulator_summary.setAlignment(Qt.AlignCenter)
        self.emulator_summary.setWordWrap(True)
        column.addWidget(self.to_console_btn)
        column.addWidget(self.console_summary)
        column.addSpacing(18)
        column.addWidget(self.to_emulator_btn)
        column.addWidget(self.emulator_summary)
        column.addStretch(1)
        return rail

    def _build_card_panel(self) -> QFrame:
        frame, layout, head = _panel("card.title", "card.caption")
        self.device_chip = QLabel(tr("device.none_short"))
        self.device_chip.setObjectName("deviceChip")
        self.device_chip.setToolTip(tr("device.warning_both"))
        head.addWidget(self.device_chip)

        row = QHBoxLayout()
        row.setSpacing(12)

        shelf_col = QVBoxLayout()
        shelf_col.setSpacing(8)
        self.shelf = QListWidget()
        self.shelf.setObjectName("shelf")
        self.shelf.setItemDelegate(ShelfDelegate(self.shelf))
        self.shelf.setMouseTracking(True)
        self.shelf.setFixedWidth(184)
        self.shelf.setToolTip(tr("card.shelf.tip"))
        self.shelf.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.shelf.currentRowChanged.connect(self._shelf_changed)
        shelf_col.addWidget(self.shelf, 1)
        shelf_buttons = QHBoxLayout()
        shelf_buttons.setSpacing(6)
        self.new_card_btn = _button(tr("card.new"), "plus")
        self.new_card_btn.setToolTip(tr("card.new.tip"))
        self.new_card_btn.clicked.connect(self.new_card)
        self.rename_btn = _icon_button("edit", tr("card.rename"))
        self.rename_btn.clicked.connect(self.rename_card)
        shelf_buttons.addWidget(self.new_card_btn, 1)
        shelf_buttons.addWidget(self.rename_btn)
        shelf_col.addLayout(shelf_buttons)
        row.addLayout(shelf_col)

        card_col = QVBoxLayout()
        card_col.setSpacing(8)
        card_head = QHBoxLayout()
        self.card_title = QLabel("")
        self.card_title.setObjectName("cardTitle")
        card_head.addWidget(self.card_title)
        self.free_label = QLabel("")
        self.free_label.setObjectName("chip")
        card_head.addWidget(self.free_label)
        self.card_hint = ElidedLabel("")
        self.card_hint.setObjectName("hint")
        card_head.addWidget(self.card_hint, 1)
        self.trash_btn = _button(tr("card.show_deleted"), "trash")
        self.trash_btn.setCheckable(True)
        self.trash_btn.setToolTip(tr("card.show_deleted.tip"))
        self.trash_btn.toggled.connect(lambda _checked: self.show_card(self.card_number))
        card_head.addWidget(self.trash_btn)
        card_col.addLayout(card_head)
        self.grid = BlockGrid(self.clock)
        self.grid.setToolTip(tr("card.hint"))
        self.grid.selection_changed.connect(self._card_selection_changed)
        self.grid.drop_requested.connect(self._dropped_on_card)
        card_col.addWidget(self.grid, 1)
        card_col.addWidget(self._build_detail())
        row.addLayout(card_col, 1)
        layout.addLayout(row, 1)
        return frame

    def _build_detail(self) -> QFrame:
        box = QFrame()
        box.setObjectName("subpanel")
        box.setMinimumHeight(140)
        layout = QHBoxLayout(box)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(14)
        self.detail_icon = Card3DView(self.clock, 96, 116)
        self.detail_icon.set_animated(self.settings.card_3d)
        self.detail_icon.setToolTip(tr("detail.card_3d.tip"))
        layout.addWidget(self.detail_icon, 0, Qt.AlignVCenter)
        info = QVBoxLayout()
        info.setSpacing(6)
        self.detail_title = QLabel(tr("detail.empty"))
        self.detail_title.setObjectName("detailTitle")
        self.detail_title.setWordWrap(True)
        info.addWidget(self.detail_title)
        self.detail_subtitle = QLabel(tr("detail.empty_hint"))
        self.detail_subtitle.setObjectName("hint")
        self.detail_subtitle.setWordWrap(True)
        info.addWidget(self.detail_subtitle)
        fields = QGridLayout()
        fields.setHorizontalSpacing(16)
        fields.setVerticalSpacing(2)
        self.detail_region = QLabel("")
        self.detail_code = QLabel("")
        self.detail_blocks = QLabel("")
        self.detail_file = QLabel("")
        self.detail_file.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self._detail_names: list[QLabel] = []
        for index, (key, label) in enumerate((("detail.region", self.detail_region),
                                              ("detail.code", self.detail_code),
                                              ("detail.blocks", self.detail_blocks),
                                              ("detail.file", self.detail_file))):
            name = QLabel(tr(key))
            name.setObjectName("fieldName")
            label.setObjectName("fieldValue")
            self._detail_names.append(name)
            fields.addWidget(name, index, 0)
            fields.addWidget(label, index, 1)
        fields.setColumnStretch(1, 1)
        info.addLayout(fields)
        self.detail_warning = QLabel("")
        self.detail_warning.setObjectName("warning")
        self.detail_warning.setWordWrap(True)
        self.detail_warning.hide()
        info.addWidget(self.detail_warning)
        info.addStretch(1)
        layout.addLayout(info, 1)

        actions = QVBoxLayout()
        actions.setSpacing(6)
        self.export_btn = _button(tr("action.export"), "export")
        self.export_btn.setToolTip(tr("action.export.tip"))
        menu = QMenu(self.export_btn)
        menu.addAction(tr("export.duckstation"), lambda: self.export_selected("card_raw"))
        menu.addAction(tr("export.mcs"), lambda: self.export_selected("mcs"))
        menu.addAction(tr("export.psx"), lambda: self.export_selected("psx"))
        menu.addAction(tr("export.raw"), lambda: self.export_selected("raw"))
        menu.addAction(tr("export.gme"), lambda: self.export_selected("card_gme"))
        self.export_btn.setMenu(menu)
        self.export_btn.setObjectName("withMenu")
        self.delete_btn = _button(tr("action.delete"), "trash", "danger")
        self.delete_btn.setToolTip(tr("action.delete.tip"))
        self.delete_btn.clicked.connect(self.delete_selected)
        self.restore_btn = _button(tr("action.restore"), "restore")
        self.restore_btn.setToolTip(tr("action.restore.tip"))
        self.restore_btn.clicked.connect(self.restore_selected)
        for button in (self.export_btn, self.delete_btn, self.restore_btn):
            button.setMinimumWidth(132)
            actions.addWidget(button)
        actions.addStretch(1)
        layout.addLayout(actions)
        self._show_detail_fields(False)
        self._update_detail_buttons()
        return box

    def _build_bottombar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("bottombar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(16, 6, 12, 6)
        row.setSpacing(10)
        self.status_icon = QLabel()
        row.addWidget(self.status_icon)
        self.status_text = QLabel("")
        self.status_text.setObjectName("statusText")
        row.addWidget(self.status_text, 1)
        self.backup_text = QLabel("")
        self.backup_text.setObjectName("statusText")
        row.addWidget(self.backup_text)
        self.eject_btn = _button(tr("device.eject"), "eject", "eject", theme.AMBER)
        self.eject_btn.setToolTip(tr("device.eject.tip"))
        self.eject_btn.clicked.connect(self.eject)
        row.addWidget(self.eject_btn)
        self._status_timer = QTimer(self)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._show_device_status)
        return bar

    def _shortcuts(self) -> None:
        QShortcut(QKeySequence.SelectAll, self.grid, activated=self.grid.select_all_saves,
                  context=Qt.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence.Delete, self.grid, activated=self.delete_selected,
                  context=Qt.WidgetWithChildrenShortcut)
        QShortcut(QKeySequence.Refresh, self, activated=self._refresh_all)
        QShortcut(QKeySequence.Open, self, activated=self.choose_files)
        self.grid.setFocusPolicy(Qt.ClickFocus)

    # ------------------------------------------------------------------ helpers
    def info(self, text: str) -> None:
        QMessageBox.information(self, "XaveONE", text)

    def ask(self, text: str) -> bool:
        answer = QMessageBox.question(self, "XaveONE", text,
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return answer == QMessageBox.Yes

    def fail(self, error: Exception) -> None:
        QMessageBox.warning(self, tr("error.title"), error_text(error))

    def status(self, text: str, seconds: int = 8) -> None:
        """A short message in the bottom bar; the device status comes back after."""
        self.status_icon.setPixmap(icons.pixmap("info", theme.CYAN, 15))
        self.status_text.setText(text)
        self._status_timer.start(seconds * 1000)

    def _show_device_status(self) -> None:
        if self._ejecting is not None:
            self.status_icon.setPixmap(icons.pixmap("eject", theme.AMBER, 15))
            self.status_text.setText(tr("device.ejecting"))
        elif self.device is not None:
            self.status_icon.setPixmap(icons.pixmap("usb", theme.CYAN, 15))
            where = str(self.device_drive or self.device.root)
            self.status_text.setText(tr("device.status", name=self._device_name(), path=where))
        else:
            self.status_icon.setPixmap(icons.pixmap("usb", theme.FAINT, 15))
            self.status_text.setText(tr("device.none"))
        last = self._last_backup_time()
        self.backup_text.setText(tr("backups.last", time=last) if last else "")

    def _last_backup_time(self) -> str:
        try:
            folders = sorted((p.name for p in self.backups.root.iterdir() if p.is_dir()), reverse=True)
        except OSError:
            return ""
        if not folders:
            return ""
        stamp = folders[0][:19]  # YYYY-MM-DD_HH-MM-SS
        return f"{stamp[:10]} {stamp[11:].replace('-', ':')}"

    def active_tree(self) -> SourceTree:
        return (self.emu_tree, self.file_tree, self.col_tree)[self.tabs.currentIndex()]

    def _busy(self) -> bool:
        return QApplication.activeModalWidget() is not None

    def _refresh_all(self) -> None:
        self.refresh_emulators()
        self.refresh_files()
        self.refresh_collection()
        self.refresh_shelf()

    # ------------------------------------------------------------------ source
    def refresh_emulators(self) -> None:
        self.emu_tree.clear()
        cards = find_emulator_cards(self.settings.emulator_folders)
        for ref in cards:
            try:
                card, _fmt = read_card(ref.path.read_bytes())
            except (OSError, XaveError):
                continue
            saves = [item.save for item in card.saves()]
            owner = emulator_name(ref.emulator) or ref.path.parent.name
            label = f"{owner} · {ref.path.name}"
            self.emu_tree.add_group(label, CardRef(ref.path, ref.emulator), saves, str(ref.path))
        self.emu_empty.setVisible(self.emu_tree.topLevelItemCount() == 0)
        running = [emulator_name(key) for key in running_emulators()]
        self.running_label.setText(tr("emulator.running", name=", ".join(running)))
        self.running_label.setVisible(bool(running))

    def add_emulator_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("source.add_folder"))
        if not folder:
            return
        if folder not in self.settings.emulator_folders:
            self.settings.emulator_folders.append(folder)
            save_settings(self.settings)
        self.refresh_emulators()

    def choose_files(self) -> None:
        names, _ = QFileDialog.getOpenFileNames(
            self, tr("source.open_files"), self.settings.last_folder,
            f"{tr('files.cards')} (*.mcr *.mcd *.mc *.srm *.bin *.gme *.vgs *.mem *.vmp *.vm1 *.vmc "
            f"*.ddf *.mci *.ps *.psm *.mcs *.ps1 *.psx *.mcb *.mcx *.pda *.psv);;{tr('files.all')} (*)")
        if names:
            self.load_files([Path(name) for name in names])

    def load_files(self, paths: list[Path]) -> None:
        for path in paths:
            if path.is_file() and path not in self.loaded_files:
                self.loaded_files.append(path)
        self.refresh_files()
        self.tabs.setCurrentIndex(TAB_FILE)

    def clear_files(self) -> None:
        self.loaded_files = []
        self.refresh_files()

    def refresh_files(self) -> None:
        self.file_tree.clear()
        unknown = []
        kept = []
        for path in self.loaded_files:
            try:
                opened = open_file(path)
            except (OSError, XaveError):
                unknown.append(path.name)
                continue
            kept.append(path)
            if opened.kind is Kind.CARD:
                saves = [item.save for item in opened.card.saves()]
                label = tr("file.card_label", name=path.name, count=len(saves))
                self.file_tree.add_group(label, CardRef(path), saves, str(path))
            else:
                self.file_tree.add_group(path.name, None, [opened.save], str(path))
        self.loaded_files = kept
        if unknown:
            self.status(tr("file.unknown", names=", ".join(unknown)), 12)

    def refresh_collection(self) -> None:
        self.col_tree.clear()
        items = self.collection.items()
        self.col_tree.add_flat([item.save for item in items])
        self.col_empty.setVisible(not items)

    def _source_selection_changed(self) -> None:
        saves = self.active_tree().selected_saves()
        if saves:
            self.show_detail(saves[0], None, from_card=False, count=len(saves))
        elif not self.detail_from_card:
            self.clear_detail()
        self._update_summaries()

    def _update_summaries(self) -> None:
        saves = _unique(self.active_tree().selected_saves())
        if saves:
            blocks = sum(s.block_count for s in saves)
            text = tr("summary.selected", count=len(saves), blocks=blocks)
            if self.device is not None and self.card_number is not None:
                text += "\n" + tr("summary.to_card", card=self._card_label(self.card_number))
            self.console_summary.setText(text)
        else:
            self.console_summary.setText(tr("summary.pick_source"))
        on_card = [item for item in self.grid.selected() if not item.deleted]
        if on_card:
            blocks = sum(len(item.slots) for item in on_card)
            self.emulator_summary.setText(tr("summary.selected", count=len(on_card), blocks=blocks))
        else:
            self.emulator_summary.setText(tr("summary.pick_card"))

    # ------------------------------------------------------------------ device
    def _device_name(self) -> str:
        return self.settings.device_names.get(self.device_key, self.device_brand or tr("device.default_name"))

    def set_device(self, root: Path | None, key: str = "", drive: Path | None = None) -> None:
        if root is None:
            self.device = None
            self.device_key = ""
            self.device_drive = None
            self.device_brand = ""
        else:
            self.device = MultiCardDevice(root)
            self.device_key = key or folder_key(root)
            self.device_drive = drive
            self.device_brand = drive_brand(drive) if drive is not None else ""
            if self.device_key not in self.settings.device_names and not os.environ.get("XAVEONE_SELFTEST"):
                default = self.device_brand or tr("device.default_name")
                name, ok = QInputDialog.getText(
                    self, "XaveONE", tr("device.first_time", path=str(root)),
                    QLineEdit.EchoMode.Normal, default)
                self.settings.device_names[self.device_key] = (name.strip() if ok and name.strip()
                                                               else default)
            self.settings.last_folder = str(root)
            save_settings(self.settings)
        self.refresh_shelf()

    def _open_saved_folder(self) -> None:
        folder = self.settings.last_folder
        if folder and Path(folder).is_dir() and MultiCardDevice.looks_like(folder):
            drives = {d.root: d for d in find_memory_cards()}
            drive = drives.get(Path(folder))
            self.set_device(Path(folder), drive.key if drive else "", drive.root if drive else None)

    def poll_devices(self) -> None:
        if self._busy():
            return
        drives = find_memory_cards()
        roots = {d.root for d in drives}
        if self._ejecting is not None and self._ejecting not in roots:
            self._ejecting = None if self._eject_worker is None else self._ejecting
        if self.device is not None and not self.device.root.is_dir():
            self.set_device(None)  # folder or card went away
        elif self.device_drive is not None and self.device_drive not in roots:
            self.set_device(None)
        elif self.device is None and drives:
            candidates = [d for d in drives if d.root != self._ejecting]
            if candidates:
                drive = candidates[0]
                self.set_device(drive.root, drive.key, drive.root)
                self.status(tr("device.warning_both"), 12)

    def choose_folder(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, tr("device.choose"), self.settings.last_folder)
        if not folder:
            return
        root = Path(folder)
        if not MultiCardDevice.looks_like(root):
            if not self.ask(tr("device.no_cards")):
                return
            try:
                MultiCardDevice(root).create_card(self.backups)
            except (OSError, XaveError) as error:
                self.fail(error)
                return
        drives = {d.root: d for d in find_memory_cards()}
        drive = drives.get(root)
        self.set_device(root, drive.key if drive else "", drive.root if drive else None)

    def eject(self) -> None:
        if self.device is None or self._eject_worker is not None:
            return
        drive = self.device_drive
        self.set_device(None)
        if drive is None:
            self.info(tr("device.closed_folder"))
            return
        self._ejecting = drive
        self.eject_btn.setEnabled(False)
        self._show_device_status()
        QApplication.setOverrideCursor(Qt.WaitCursor)
        worker = EjectWorker(drive)
        worker.done.connect(self._eject_done)
        worker.finished.connect(worker.deleteLater)
        self._eject_worker = worker
        worker.start()

    def _eject_done(self, result: EjectResult) -> None:
        QApplication.restoreOverrideCursor()
        drive = self._ejecting
        self._eject_worker = None
        if result.ok:
            self._ejecting = drive  # stays ignored until it is unplugged and plugged again
            self.refresh_shelf()
            self.info(tr("device.ejected"))
            return
        self._ejecting = None
        if result.reason == "open_files":
            text = tr("device.eject_open_files", blocker=result.blocker or "?")
        else:
            text = tr("device.eject_failed")
        self.info(text)
        self.poll_devices()

    # ------------------------------------------------------------------ shelf
    def _card_label(self, number: int) -> str:
        name = self.settings.card_name(self.device_key, number)
        base = tr("card.label", n=number)
        return f"{base} · {name}" if name else base

    def refresh_shelf(self, select: int | None = None) -> None:
        keep = select if select is not None else self.card_number
        self.shelf.blockSignals(True)
        self.shelf.clear()
        numbers: list[int] = []
        if self.device is not None:
            try:
                shelf_cards = self.device.cards()
            except OSError:
                shelf_cards = []
            for shelf_card in shelf_cards:
                used = [False] * SLOT_COUNT
                readable = shelf_card.size_ok
                if readable:
                    try:
                        loaded = self.device.load(shelf_card.number)
                        used = [entry.is_in_use for entry in loaded.entries()]
                    except (OSError, XaveError):
                        readable = False
                entry = ShelfEntry(shelf_card.number, self._card_label(shelf_card.number),
                                   shelf_card.path.name, used, readable)
                item = QListWidgetItem()
                item.setData(SHELF_ROLE, entry)
                item.setToolTip(str(shelf_card.path))
                self.shelf.addItem(item)
                numbers.append(shelf_card.number)
        self.shelf.blockSignals(False)
        self._shelf_numbers = numbers
        has_device = self.device is not None
        for widget in (self.new_card_btn, self.rename_btn):
            widget.setEnabled(has_device)
        self.eject_btn.setEnabled(has_device and self._eject_worker is None)
        if has_device:
            brand = f" · {self.device_brand}" if self.device_brand and self.device_brand != self._device_name() else ""
            self.device_chip.setText(f"●  {self._device_name()}{brand}")
            self.device_chip.setProperty("connected", "true")
        else:
            self.device_chip.setText(tr("device.none_short"))
            self.device_chip.setProperty("connected", "false")
        self.device_chip.style().unpolish(self.device_chip)
        self.device_chip.style().polish(self.device_chip)
        self._show_device_status()
        if numbers:
            row = numbers.index(keep) if keep in numbers else 0
            self.shelf.setCurrentRow(row)
            self.show_card(numbers[row])
        else:
            self.show_card(None)

    def _shelf_changed(self, row: int) -> None:
        if 0 <= row < len(self._shelf_numbers):
            self.show_card(self._shelf_numbers[row])

    def show_card(self, number: int | None) -> None:
        self.card_number = number
        self.card = None
        error = None
        if self.device is not None and number is not None:
            try:
                self.card = self.device.load(number)
            except (OSError, XaveError) as problem:
                error = error_text(problem)
        self.grid.show_card(self.card, self.trash_btn.isChecked())
        self.trash_btn.setEnabled(self.card is not None)
        self._update_summaries()
        if self.device is None:
            self.card_title.setText(tr("card.no_device_title"))
            self._hint(tr("card.no_device"))
            self.free_label.hide()
        elif self.card is None:
            self.card_title.setText(self._card_label(number) if number is not None else "")
            self._hint(error or tr("card.none_on_device"))
            self.free_label.hide()
        else:
            self.card_title.setText(self._card_label(number))
            problems = self.card.problems()
            if not self.card.saves():
                self._hint(tr("card.empty"))
            elif problems:
                self._hint("⚠ " + "; ".join(problems[:3]))
            else:
                self._hint("")
            self.free_label.setText(tr("card.free", free=self.card.free_blocks))
            self.free_label.show()
        self.clear_detail()

    def _hint(self, text: str) -> None:
        self.card_hint.setText(text)

    def new_card(self) -> None:
        if self.device is None:
            return
        try:
            created = self.device.create_card(self.backups)
        except (OSError, XaveError) as error:
            self.fail(error)
            return
        self.refresh_shelf(select=created.number)
        self.status(tr("done.new_card", n=created.number))

    def rename_card(self) -> None:
        if self.device is None or self.card_number is None:
            return
        number = self.card_number
        current = self.settings.card_name(self.device_key, number)
        name, ok = QInputDialog.getText(
            self, tr("card.rename"),
            tr("card.rename.prompt", n=number, file=self.device.card_path(number).name),
            QLineEdit.EchoMode.Normal, current)
        if ok:
            self.settings.set_card_name(self.device_key, number, name)
            save_settings(self.settings)
            self.refresh_shelf(select=number)

    # ------------------------------------------------------------------ detail
    def _show_detail_fields(self, visible: bool) -> None:
        for widget in [self.detail_region, self.detail_code, self.detail_blocks, self.detail_file,
                       *self._detail_names]:
            widget.setVisible(visible)
        self.detail_subtitle.setVisible(not visible)

    def _set_detail_empty(self, empty: bool) -> None:
        self.detail_title.setProperty("empty", "true" if empty else "false")
        self.detail_title.style().unpolish(self.detail_title)
        self.detail_title.style().polish(self.detail_title)

    def clear_detail(self) -> None:
        self.detail_icon.set_save(None)
        self.detail_title.setText(tr("detail.empty"))
        self._set_detail_empty(True)
        for label in (self.detail_region, self.detail_code, self.detail_blocks, self.detail_file):
            label.setText("")
        self._show_detail_fields(False)
        self.detail_warning.hide()
        self.detail_from_card = False
        self._update_detail_buttons()
        self._update_summaries()

    def show_detail(self, save: Save, item: CardSave | None, from_card: bool, count: int = 1) -> None:
        self.detail_from_card = from_card
        self.detail_icon.set_save(save)
        title = save.title or save.filename
        if count > 1:
            title = f"{title}   +{count - 1}"
        self.detail_title.setText(title)
        self._set_detail_empty(False)
        self._show_detail_fields(True)
        region = save.region
        self.detail_region.setText(tr(f"region.{region}") if region else tr("region.unknown"))
        colour = theme.REGION_COLOURS.get(region or "", theme.MUTED)
        self.detail_region.setStyleSheet(f"color: {colour};")
        self.detail_code.setText(save.product_code)
        self.detail_blocks.setText(str(save.block_count))
        self.detail_file.setText(save.filename)
        notes = []
        if count > 1:
            notes.append(tr("detail.multi", count=count))
        if item is not None and item.deleted:
            notes.append(tr("detail.deleted"))
        if item is not None and item.problem:
            notes.append(f"{tr('detail.problem')}: {item.problem}")
        self.detail_warning.setText("\n".join(notes))
        self.detail_warning.setVisible(bool(notes))
        self._update_detail_buttons()

    def _card_selection_changed(self) -> None:
        selected = self.grid.selected()
        if not selected:
            self.clear_detail()
            return
        self.show_detail(selected[0].save, selected[0], from_card=True, count=len(selected))
        self._update_summaries()

    def _update_detail_buttons(self) -> None:
        selected = self.grid.selected() if self.detail_from_card else []
        self.delete_btn.setVisible(self.detail_from_card)
        self.restore_btn.setVisible(self.detail_from_card and any(s.deleted for s in selected))
        self.delete_btn.setEnabled(any(not s.deleted for s in selected))
        self.restore_btn.setEnabled(any(s.deleted for s in selected))
        has_any = bool(selected) or bool(self.active_tree().selected_saves())
        self.export_btn.setEnabled(has_any)

    def _detail_saves(self) -> list[Save]:
        if self.detail_from_card:
            return [item.save for item in self.grid.selected()]
        return self.active_tree().selected_saves()

    # ------------------------------------------------------------------ to console
    def _dropped_on_card(self, paths: list[Path] | None) -> None:
        if paths is None:
            self.send_to_console()
            return
        saves: list[Save] = []
        unknown = []
        for path in paths:
            try:
                opened = open_file(path)
            except (OSError, XaveError):
                unknown.append(path.name)
                continue
            if opened.kind is Kind.CARD:
                saves.extend(item.save for item in opened.card.saves())
            else:
                saves.append(opened.save)
        if unknown:
            self.status(tr("file.unknown", names=", ".join(unknown)), 12)
        if saves:
            self.send_to_console(saves)

    def _plan_lines(self, plan: TransferPlan) -> list[str]:
        lines = []
        for placement in plan.placements:
            name = placement.save.title or placement.save.filename
            key = "plan.replaces" if placement.replaces else "plan.to_card"
            lines.append(tr(key, save=name, n=placement.card_number))
        for save, number in plan.skipped:
            lines.append(tr("plan.skipped", save=save.title or save.filename, n=number))
        return lines

    def _differs_from_card(self, save: Save, number: int) -> bool:
        """True if the card holds a different save with the same name."""
        try:
            found = self.device.load(number).find(save.filename) if self.device else None
        except (OSError, XaveError):
            return False
        return found is not None and not found.save.same_content(save)

    def _target_choices(self) -> list[tuple[int, str]]:
        choices = []
        for shelf_card in self.device.cards() if self.device else []:
            try:
                free = self.device.load(shelf_card.number).free_blocks
            except (OSError, XaveError):
                continue
            choices.append((shelf_card.number,
                            tr("plan.target_item", card=self._card_label(shelf_card.number), free=free)))
        return choices

    def send_to_console(self, saves: list[Save] | None = None) -> None:
        if self.device is None:
            self.info(tr("card.no_device"))
            return
        saves = _unique(saves if saves is not None else self.active_tree().selected_saves())
        if not saves:
            self.info(tr("select.first"))
            return
        choices = self._target_choices()
        target = self.card_number if any(n == self.card_number for n, _ in choices) else \
            (choices[0][0] if choices else None)
        plans: dict[tuple[int | None, bool], TransferPlan] = {}

        def plan_for(number: int | None, replace: bool) -> TransferPlan:
            key = (number, replace)
            if key not in plans:
                plans[key] = plan_transfer(self.device, saves, preferred=number,
                                           duplicate=Duplicate.REPLACE if replace else Duplicate.SKIP)
            return plans[key]

        def build(number: int | None, replace: bool):
            plan = plan_for(number, replace)
            different = any(self._differs_from_card(save, n) for save, n in plan_for(number, False).skipped)
            name = self._card_label(number) if number is not None else self._device_name()
            if plan.placements:
                summary = tr("plan.summary", count=len(plan.placements), target=name)
            else:
                summary = tr("plan.nothing_on", card=name)
            warnings = [tr("plan.moved", save=save.title or save.filename, card=self._card_label(chosen),
                           n=used) for save, chosen, used in plan.moved]
            warnings += [tr("plan.new_card", n=n) for n in plan.new_cards]
            warnings += [tr("plan.reuses_deleted", n=n) for n in sorted(plan.reuses_deleted)]
            warnings += [tr("plan.unreadable", n=n) for n in plan.unreadable]
            regions = sorted({p.save.region for p in plan.placements if p.save.region})
            if regions:
                names = ", ".join(tr(f"region.{r}") for r in regions)
                warnings.append(tr("plan.regions", regions=names))
            return summary, self._plan_lines(plan), warnings, bool(plan.placements), different

        try:
            dialog = PlanDialog(self, "", [], [], targets=choices, current=target, build=build)
            if dialog.exec() != QDialog.Accepted:
                return
            plan = plan_for(dialog.target, dialog.replace)
            if not plan.placements:
                return
            apply_transfer(self.device, plan, self.backups)
            self.collection.add_many([p.save for p in plan.placements])
        except (OSError, XaveError) as error:
            self.fail(error)
            self.refresh_shelf()
            return
        self.refresh_collection()
        self.refresh_shelf(select=plan.placements[0].card_number)
        self._done_dialog(tr("done.console", count=len(plan.placements)))

    def _done_dialog(self, text: str) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("XaveONE")
        box.setIconPixmap(icons.pixmap("check", theme.OK, 40))
        box.setText(text)
        eject = None
        if self.device_drive is not None:
            eject = box.addButton(tr("device.eject_now"), QMessageBox.AcceptRole)
            eject.setObjectName("primary")
        box.addButton(tr("action.keep_working"), QMessageBox.RejectRole)
        box.exec()
        if eject is not None and box.clickedButton() is eject:
            self.eject()

    # ------------------------------------------------------------------ to emulator
    def send_to_emulator(self) -> None:
        saves = _unique([item.save for item in self.grid.selected() if not item.deleted])
        if not saves:
            self.info(tr("select.first_card"))
            return
        ref = self.emu_tree.selected_card() if self.tabs.currentIndex() == TAB_EMULATORS \
            else self.file_tree.selected_card() if self.tabs.currentIndex() == TAB_FILE else None
        if ref is None:
            self.info(tr("select.emulator_card"))
            return
        running = running_emulators()
        if running:
            names = ", ".join(emulator_name(key) for key in running)
            if not self.ask(tr("emulator.running_ask", name=names)):
                return
        try:
            card, _fmt = read_card(ref.path.read_bytes())
            duplicate = Duplicate.SKIP
            differing = [s for s in saves
                         if (found := card.find(s.filename)) is not None and not found.save.same_content(s)]
            if differing and self.ask(tr("plan.replace_question")):
                duplicate = Duplicate.REPLACE
            if not self.ask(tr("plan.summary", count=len(saves), target=ref.path.name)):
                return
            result = send_to_card_file(ref.path, saves, self.backups, duplicate)
            self.collection.add_many(result.written)
        except (OSError, XaveError) as error:
            self.fail(error)
            return
        self.refresh_emulators()
        self.refresh_files()
        self.refresh_collection()
        if result.written:
            self.info(tr("done.emulator", count=len(result.written), file=ref.path.name))
        else:
            self.info(tr("plan.nothing"))

    # ------------------------------------------------------------------ export
    def export_selected(self, kind: str) -> None:
        saves = _unique(self._detail_saves())
        if not saves:
            self.info(tr("select.first"))
            return
        start = self.settings.last_folder or str(Path.home())
        if self.device is not None and Path(start) == self.device.root:
            start = str(Path.home() / "Documents")  # never suggest the card itself
        try:
            if kind in ("card_raw", "card_gme"):
                fmt = CardFormat.RAW if kind == "card_raw" else CardFormat.GME
                suffix = ".mcd" if fmt is CardFormat.RAW else ".gme"
                if sum(s.block_count for s in saves) > SLOT_COUNT:
                    self.info(tr("export.too_big"))
                    return
                name, _ = QFileDialog.getSaveFileName(
                    self, tr("export.save_as"), str(Path(start) / f"XaveONE{suffix}"),
                    f"*{suffix}")
                if not name:
                    return
                new_card_file(Path(name), saves, fmt, self.backups)
                self.status(tr("done.export", path=name), 12)
                return
            fmt = SaveFormat(kind)
            if len(saves) == 1:
                default = str(Path(start) / suggested_filename(saves[0], fmt))
                pattern = f"*.{fmt.value}" if fmt is not SaveFormat.RAW else "*"
                name, _ = QFileDialog.getSaveFileName(self, tr("export.save_as"), default, pattern)
                if not name:
                    return
                safe_write(Path(name), write_save(saves[0], fmt), self.backups)
                self.status(tr("done.export", path=name), 12)
                return
            folder = QFileDialog.getExistingDirectory(self, tr("export.pick_folder"), start)
            if not folder:
                return
            for save in saves:
                safe_write(Path(folder) / suggested_filename(save, fmt), write_save(save, fmt), self.backups)
            self.status(tr("done.export", path=folder), 12)
        except (OSError, XaveError) as error:
            self.fail(error)

    # ------------------------------------------------------------------ trash
    def delete_selected(self) -> None:
        if self.device is None or self.card is None or self.card_number is None:
            return
        targets = [item for item in self.grid.selected() if not item.deleted]
        if not targets:
            return
        title = targets[0].save.title or targets[0].save.filename
        if len(targets) > 1:
            title = tr("detail.multi", count=len(targets))
        if not self.ask(tr("confirm.delete", title=title)):
            return
        try:
            for item in targets:
                self.card.delete_save(item.first_slot)
            self.device.store(self.card_number, self.card, self.backups)
        except (OSError, XaveError) as error:
            self.fail(error)
            self.refresh_shelf(select=self.card_number)
            return
        self.refresh_shelf(select=self.card_number)
        self.status(tr("done.deleted", count=len(targets)))

    def restore_selected(self) -> None:
        if self.device is None or self.card is None or self.card_number is None:
            return
        targets = [item for item in self.grid.selected() if item.deleted]
        restored = 0
        problem: Exception | None = None
        for item in targets:
            try:
                self.card.restore_save(item.first_slot)
                restored += 1
            except XaveError as error:
                problem = problem or error  # keep going with the others
        if restored:
            try:
                self.device.store(self.card_number, self.card, self.backups)
            except (OSError, XaveError) as error:
                problem = error
                restored = 0
        if problem is not None:
            self.fail(problem)
        self.refresh_shelf(select=self.card_number)
        if restored:
            self.status(tr("done.restored", count=restored))

    # ------------------------------------------------------------------ backups
    def show_backups(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("backups"))
        dialog.setMinimumSize(700, 460)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(10)
        title = QLabel(tr("backups"))
        title.setObjectName("detailTitle")
        layout.addWidget(title)
        tip = QLabel(tr("backups.tip_long"))
        tip.setWordWrap(True)
        tip.setObjectName("hint")
        layout.addWidget(tip)
        listing = QListWidget()
        backups = self.backups.list()
        for backup in backups[:500]:
            listing.addItem(f"{backup.created:%Y-%m-%d %H:%M:%S}    {backup.original.name}    ←  {backup.original}")
        if not backups:
            listing.addItem(tr("backups.empty"))
        layout.addWidget(listing, 1)
        row = QHBoxLayout()
        open_btn = _button(tr("backups.open"), "folder")
        open_btn.clicked.connect(self._open_backup_folder)
        row.addWidget(open_btn)
        row.addStretch(1)
        close = _button("OK", object_name="primary", colour=theme.AMBER_DARK)
        close.clicked.connect(dialog.accept)
        row.addWidget(close)
        layout.addLayout(row)
        dialog.exec()

    def _open_backup_folder(self) -> None:
        self.backups.root.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.backups.root)))

    def _open_data_folder(self) -> None:
        folder = app_data_dir()
        folder.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    # ------------------------------------------------------------------ updates
    def _check_updates_now(self) -> None:
        self._manual_check = True
        self.status(tr("update.checking"))
        self.updates.check()

    def _toggle_card_3d(self, on: bool) -> None:
        self.settings.card_3d = on
        save_settings(self.settings)
        self.detail_icon.set_animated(on)

    def _toggle_auto_updates(self, on: bool) -> None:
        self.settings.check_updates = on
        save_settings(self.settings)

    def _update_available(self, info: dict) -> None:
        self._manual_check = False
        self._update_info = info
        can_install = install_dir() is not None and info.get("installer") is not None
        self.update_banner.offer(info["version"], can_install)

    def _update_none(self) -> None:
        if self._manual_check:
            self._manual_check = False
            self.status(tr("update.none", version=__version__))

    def _update_check_failed(self, message: str) -> None:
        if self._manual_check:
            self._manual_check = False
            self.status(tr("update.check_failed", error=message), 12)

    def _update_clicked(self) -> None:
        info = self._update_info
        if info is None:
            return
        if install_dir() is None or info.get("installer") is None:
            QDesktopServices.openUrl(QUrl(info.get("page") or RELEASES_PAGE))
            return
        self.update_banner.downloading()
        self.downloader.start(info["installer"], app_data_dir() / "updates")

    def _update_downloaded(self, path: str) -> None:
        try:
            launch_installer(path, install_dir())
        except OSError as error:
            self.update_banner.failed(str(error))
            return
        QApplication.quit()

    def _update_notes(self) -> None:
        info = self._update_info or {}
        QDesktopServices.openUrl(QUrl(info.get("page") or RELEASES_PAGE))

    def _update_later(self) -> None:
        self.update_banner.hide()  # it comes back the next time XaveONE opens

    # ------------------------------------------------------------------ language
    def _language_picked(self, code: str) -> None:
        if code and code != current_language():
            self.settings.language = code
            save_settings(self.settings)
            self.language_changed.emit()

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._eject_worker is not None:
            self._eject_worker.wait(15000)
        super().closeEvent(event)


def log_path() -> Path:
    return app_data_dir() / "xaveone.log"
