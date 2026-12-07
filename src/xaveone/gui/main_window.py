# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""The main window: source on the left, the memory card on the right."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QTabWidget,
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
from ..core.card import CardSave
from ..devices.drives import find_memory_cards, folder_key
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
from .widgets import AnimatedIcon, BlockGrid, CardRef, DropZone, IconClock, SourceTree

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


def _panel(title_key: str) -> tuple[QFrame, QVBoxLayout]:
    frame = QFrame()
    frame.setObjectName("panel")
    layout = QVBoxLayout(frame)
    layout.setContentsMargins(14, 12, 14, 14)
    layout.setSpacing(10)
    title = QLabel(tr(title_key))
    title.setObjectName("panelTitle")
    layout.addWidget(title)
    return frame, layout


class PlanDialog(QDialog):
    """Shows what is about to be written, with every warning, before writing."""

    def __init__(self, parent: QWidget, summary: str, lines: list[str],
                 warnings: list[str]) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("plan.title"))
        self.setMinimumWidth(520)
        layout = QVBoxLayout(self)
        text = QLabel(summary)
        text.setWordWrap(True)
        layout.addWidget(text)
        listing = QListWidget()
        for line in lines:
            listing.addItem(line)
        listing.setMinimumHeight(min(320, 34 + 26 * len(lines)))
        layout.addWidget(listing)
        for warning in warnings:
            label = QLabel(warning)
            label.setObjectName("warning")
            label.setWordWrap(True)
            layout.addWidget(label)
        buttons = QDialogButtonBox()
        ok = buttons.addButton(tr("action.confirm"), QDialogButtonBox.AcceptRole)
        ok.setObjectName("primary")
        buttons.addButton(tr("action.cancel"), QDialogButtonBox.RejectRole)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)


class MainWindow(QMainWindow):
    language_changed = Signal()

    def __init__(self, settings: Settings) -> None:
        super().__init__()
        self.settings = settings
        self.backups = BackupStore()
        self.collection = Collection()
        self.clock = IconClock()
        self.device: MultiCardDevice | None = None
        self.device_key = ""
        self.device_drive: Path | None = None  # set when the card came from a USB drive
        self.card_number: int | None = None
        self.card: MemoryCard | None = None
        self.loaded_files: list[Path] = []
        self.detail_from_card = False

        self.setWindowTitle(f"XaveONE — {tr('app.subtitle')}  ·  {__version__}")
        self.resize(1320, 820)
        self.setMinimumSize(1100, 700)
        self._build()

        self.refresh_emulators()
        self.refresh_collection()
        self.show_card(None)
        self._open_saved_folder()
        self.poll_devices()
        self._poll = QTimer(self)
        self._poll.timeout.connect(self.poll_devices)
        self._poll.start(2500)

    # ------------------------------------------------------------------ layout
    def _build(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(14, 14, 14, 10)
        body.setSpacing(12)
        body.addWidget(self._build_source_panel(), 5)
        body.addLayout(self._build_actions(), 0)
        body.addWidget(self._build_card_panel(), 7)
        root.addLayout(body, 1)
        self.setCentralWidget(central)
        self.statusBar().showMessage(tr("device.warning_both"))

    def _build_topbar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("topbar")
        row = QHBoxLayout(bar)
        row.setContentsMargins(18, 10, 18, 10)
        row.setSpacing(10)
        logo = QLabel("Xave")
        logo.setObjectName("logo")
        one = QLabel("ONE")
        one.setObjectName("logoOne")
        subtitle = QLabel(f"{tr('app.subtitle').upper()}   ·   {tr('app.test_build')} {__version__}")
        subtitle.setObjectName("subtitle")
        row.addWidget(logo)
        row.addWidget(one)
        row.addSpacing(8)
        row.addWidget(subtitle)
        row.addStretch(1)

        self.device_label = QLabel(tr("device.none"))
        self.device_label.setObjectName("deviceStatus")
        row.addWidget(self.device_label)

        self.open_folder_btn = QPushButton(tr("device.open_folder"))
        self.open_folder_btn.setToolTip(tr("device.open_folder.tip"))
        self.open_folder_btn.clicked.connect(self.choose_folder)
        row.addWidget(self.open_folder_btn)

        self.eject_btn = QPushButton(tr("device.eject"))
        self.eject_btn.setToolTip(tr("device.eject.tip"))
        self.eject_btn.clicked.connect(self.eject)
        row.addWidget(self.eject_btn)

        backups = QPushButton(tr("backups"))
        backups.setToolTip(tr("backups.tip"))
        backups.clicked.connect(self.show_backups)
        row.addWidget(backups)

        self.language_box = QComboBox()
        for code, name in LANGUAGES.items():
            self.language_box.addItem(name, code)
        self.language_box.setCurrentIndex(list(LANGUAGES).index(current_language()))
        self.language_box.setToolTip(tr("language"))
        self.language_box.currentIndexChanged.connect(self._language_picked)
        row.addWidget(self.language_box)
        return bar

    def _build_source_panel(self) -> QFrame:
        frame, layout = _panel("source.title")
        self.tabs = QTabWidget()

        # emulators
        emu = QWidget()
        emu_layout = QVBoxLayout(emu)
        emu_layout.setContentsMargins(0, 8, 0, 0)
        self.running_label = QLabel("")
        self.running_label.setObjectName("warning")
        self.running_label.setWordWrap(True)
        self.running_label.hide()
        emu_layout.addWidget(self.running_label)
        self.emu_empty = QLabel(tr("source.no_emulators"))
        self.emu_empty.setObjectName("muted")
        self.emu_empty.setWordWrap(True)
        emu_layout.addWidget(self.emu_empty)
        self.emu_tree = SourceTree()
        emu_layout.addWidget(self.emu_tree, 1)
        buttons = QHBoxLayout()
        add = QPushButton(tr("source.add_folder"))
        add.clicked.connect(self.add_emulator_folder)
        refresh = QPushButton(tr("source.refresh"))
        refresh.clicked.connect(self.refresh_emulators)
        buttons.addWidget(add)
        buttons.addWidget(refresh)
        buttons.addStretch(1)
        emu_layout.addLayout(buttons)
        self.tabs.addTab(emu, tr("source.emulators"))
        self.tabs.setTabToolTip(TAB_EMULATORS, tr("source.emulators.tip"))

        # file
        file_tab = QWidget()
        file_layout = QVBoxLayout(file_tab)
        file_layout.setContentsMargins(0, 8, 0, 0)
        self.drop_zone = DropZone()
        self.drop_zone.files_dropped.connect(self.load_files)
        self.drop_zone.clicked.connect(self.choose_files)
        file_layout.addWidget(self.drop_zone)
        self.file_tree = SourceTree()
        file_layout.addWidget(self.file_tree, 1)
        self.tabs.addTab(file_tab, tr("source.file"))
        self.tabs.setTabToolTip(TAB_FILE, tr("source.file.tip"))

        # collection
        col = QWidget()
        col_layout = QVBoxLayout(col)
        col_layout.setContentsMargins(0, 8, 0, 0)
        self.col_empty = QLabel(tr("source.collection_empty"))
        self.col_empty.setObjectName("muted")
        self.col_empty.setWordWrap(True)
        col_layout.addWidget(self.col_empty)
        self.col_tree = SourceTree()
        col_layout.addWidget(self.col_tree, 1)
        self.tabs.addTab(col, tr("source.collection"))
        self.tabs.setTabToolTip(TAB_COLLECTION, tr("source.collection.tip"))

        for tree in (self.emu_tree, self.file_tree, self.col_tree):
            tree.itemSelectionChanged.connect(self._source_selection_changed)
        layout.addWidget(self.tabs, 1)
        return frame

    def _build_actions(self) -> QVBoxLayout:
        column = QVBoxLayout()
        column.addStretch(1)
        self.to_console_btn = QPushButton(tr("action.to_console"))
        self.to_console_btn.setObjectName("primary")
        self.to_console_btn.setToolTip(tr("action.to_console.tip"))
        self.to_console_btn.setMinimumWidth(190)
        self.to_console_btn.clicked.connect(lambda: self.send_to_console())
        self.to_emulator_btn = QPushButton(tr("action.to_emulator"))
        self.to_emulator_btn.setObjectName("secondary")
        self.to_emulator_btn.setToolTip(tr("action.to_emulator.tip"))
        self.to_emulator_btn.setMinimumWidth(190)
        self.to_emulator_btn.clicked.connect(self.send_to_emulator)
        column.addWidget(self.to_console_btn)
        column.addSpacing(14)
        column.addWidget(self.to_emulator_btn)
        column.addStretch(1)
        return column

    def _build_card_panel(self) -> QFrame:
        frame, layout = _panel("card.title")
        row = QHBoxLayout()
        row.setSpacing(12)

        shelf_col = QVBoxLayout()
        shelf_title = QLabel(tr("card.shelf"))
        shelf_title.setObjectName("muted")
        shelf_col.addWidget(shelf_title)
        self.shelf = QListWidget()
        self.shelf.setFixedWidth(170)
        self.shelf.currentRowChanged.connect(self._shelf_changed)
        shelf_col.addWidget(self.shelf, 1)
        self.new_card_btn = QPushButton(tr("card.new"))
        self.new_card_btn.setToolTip(tr("card.new.tip"))
        self.new_card_btn.clicked.connect(self.new_card)
        self.rename_btn = QPushButton(tr("card.rename"))
        self.rename_btn.clicked.connect(self.rename_card)
        shelf_col.addWidget(self.new_card_btn)
        shelf_col.addWidget(self.rename_btn)
        row.addLayout(shelf_col)

        card_col = QVBoxLayout()
        head = QHBoxLayout()
        self.card_title = QLabel("")
        self.card_title.setObjectName("detailTitle")
        head.addWidget(self.card_title)
        head.addStretch(1)
        self.trash_btn = QPushButton(tr("card.show_deleted"))
        self.trash_btn.setCheckable(True)
        self.trash_btn.setToolTip(tr("card.show_deleted.tip"))
        self.trash_btn.toggled.connect(lambda _checked: self.show_card(self.card_number))
        head.addWidget(self.trash_btn)
        card_col.addLayout(head)
        self.card_hint = QLabel("")
        self.card_hint.setObjectName("muted")
        self.card_hint.setWordWrap(True)
        card_col.addWidget(self.card_hint)
        self.grid = BlockGrid(self.clock)
        self.grid.selection_changed.connect(self._card_selection_changed)
        self.grid.drop_requested.connect(self._dropped_on_card)
        card_col.addWidget(self.grid)
        self.free_label = QLabel("")
        self.free_label.setObjectName("muted")
        card_col.addWidget(self.free_label)
        card_col.addWidget(self._build_detail(), 1)
        row.addLayout(card_col, 1)
        layout.addLayout(row, 1)
        return frame

    def _build_detail(self) -> QFrame:
        box = QFrame()
        box.setObjectName("panel")
        layout = QHBoxLayout(box)
        layout.setContentsMargins(12, 10, 12, 10)
        self.detail_icon = AnimatedIcon(self.clock, 64)
        layout.addWidget(self.detail_icon)
        info = QVBoxLayout()
        self.detail_title = QLabel(tr("detail.empty"))
        self.detail_title.setObjectName("detailTitle")
        self.detail_title.setWordWrap(True)
        info.addWidget(self.detail_title)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(2)
        self.detail_region = QLabel("")
        self.detail_code = QLabel("")
        self.detail_blocks = QLabel("")
        self.detail_file = QLabel("")
        for key, label in (("detail.region", self.detail_region), ("detail.code", self.detail_code),
                           ("detail.blocks", self.detail_blocks), ("detail.file", self.detail_file)):
            name = QLabel(tr(key))
            name.setObjectName("muted")
            form.addRow(name, label)
        info.addLayout(form)
        self.detail_warning = QLabel("")
        self.detail_warning.setObjectName("warning")
        self.detail_warning.setWordWrap(True)
        self.detail_warning.hide()
        info.addWidget(self.detail_warning)
        layout.addLayout(info, 1)

        actions = QVBoxLayout()
        self.export_btn = QPushButton(tr("action.export"))
        menu = QMenu(self.export_btn)
        menu.addAction(tr("export.duckstation"), lambda: self.export_selected("card_raw"))
        menu.addAction(tr("export.mcs"), lambda: self.export_selected("mcs"))
        menu.addAction(tr("export.psx"), lambda: self.export_selected("psx"))
        menu.addAction(tr("export.gme"), lambda: self.export_selected("card_gme"))
        self.export_btn.setMenu(menu)
        self.delete_btn = QPushButton(tr("action.delete"))
        self.delete_btn.setObjectName("danger")
        self.delete_btn.clicked.connect(self.delete_selected)
        self.restore_btn = QPushButton(tr("action.restore"))
        self.restore_btn.clicked.connect(self.restore_selected)
        actions.addWidget(self.export_btn)
        actions.addWidget(self.delete_btn)
        actions.addWidget(self.restore_btn)
        actions.addStretch(1)
        layout.addLayout(actions)
        self._update_detail_buttons()
        return box

    # ------------------------------------------------------------------ helpers
    def info(self, text: str) -> None:
        QMessageBox.information(self, "XaveONE", text)

    def ask(self, text: str) -> bool:
        answer = QMessageBox.question(self, "XaveONE", text,
                                      QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        return answer == QMessageBox.Yes

    def fail(self, error: Exception) -> None:
        QMessageBox.warning(self, tr("error.title"), error_text(error))

    def active_tree(self) -> SourceTree:
        return (self.emu_tree, self.file_tree, self.col_tree)[self.tabs.currentIndex()]

    def _busy(self) -> bool:
        return QApplication.activeModalWidget() is not None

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
            label = f"{emulator_name(ref.emulator)} · {ref.path.name}"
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
                self.file_tree.add_group(path.name, CardRef(path), saves, str(path))
            else:
                self.file_tree.add_group(path.name, None, [opened.save], str(path))
        self.loaded_files = kept
        if unknown:
            self.statusBar().showMessage(tr("file.unknown", names=", ".join(unknown)), 12000)

    def refresh_collection(self) -> None:
        self.col_tree.clear()
        items = self.collection.items()
        self.col_tree.add_flat([item.save for item in items])
        self.col_empty.setVisible(not items)

    def _source_selection_changed(self) -> None:
        saves = self.active_tree().selected_saves()
        if saves:
            self.show_detail(saves[0], None, from_card=False, count=len(saves))

    # ------------------------------------------------------------------ device
    def _device_name(self) -> str:
        return self.settings.device_names.get(self.device_key, tr("device.default_name"))

    def set_device(self, root: Path | None, key: str = "", drive: Path | None = None) -> None:
        if root is None:
            self.device = None
            self.device_key = ""
            self.device_drive = None
        else:
            self.device = MultiCardDevice(root)
            self.device_key = key or folder_key(root)
            self.device_drive = drive
            if self.device_key not in self.settings.device_names:
                name, ok = QInputDialog.getText(
                    self, "XaveONE", tr("device.first_time", path=str(root)),
                    QLineEdit.EchoMode.Normal, tr("device.default_name"))
                self.settings.device_names[self.device_key] = (name.strip() if ok and name.strip()
                                                               else tr("device.default_name"))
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
        if self.device is not None and not self.device.root.is_dir():
            self.set_device(None)  # folder or card went away
            self.statusBar().showMessage(tr("device.none"), 8000)
        elif self.device_drive is not None and self.device_drive not in roots:
            self.set_device(None)
            self.statusBar().showMessage(tr("device.none"), 8000)
        elif self.device is None and drives:
            drive = drives[0]
            self.set_device(drive.root, drive.key, drive.root)
            self.statusBar().showMessage(tr("device.warning_both"), 12000)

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
        if self.device is None:
            return
        drive = self.device_drive
        self.set_device(None)
        if drive is None:
            self.info(tr("device.ejected"))
            return
        if eject_drive(drive):
            self.info(tr("device.ejected"))
        else:
            self.info(tr("device.eject_failed"))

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
            for shelf_card in self.device.cards():
                text = self._card_label(shelf_card.number)
                if shelf_card.size_ok:
                    try:
                        free = self.device.load(shelf_card.number).free_blocks
                        text += f"\n{tr('card.free', free=free)}"
                    except (OSError, XaveError):
                        text += "\n!"
                else:
                    text += "\n!"
                item = QListWidgetItem(text)
                item.setToolTip(str(shelf_card.path))
                self.shelf.addItem(item)
                numbers.append(shelf_card.number)
        self.shelf.blockSignals(False)
        self._shelf_numbers = numbers
        has_device = self.device is not None
        for widget in (self.new_card_btn, self.rename_btn, self.eject_btn):
            widget.setEnabled(has_device)
        if has_device:
            self.device_label.setText(tr("device.found", name=self._device_name(), cards=len(numbers)))
            self.device_label.setProperty("connected", "true")
        else:
            self.device_label.setText(tr("device.none"))
            self.device_label.setProperty("connected", "false")
        self.device_label.style().unpolish(self.device_label)
        self.device_label.style().polish(self.device_label)
        if numbers:
            row = numbers.index(keep) if keep in numbers else 0
            self.shelf.setCurrentRow(row)
            self.show_card(numbers[row])
        else:
            self.show_card(None)

    def _shelf_changed(self, row: int) -> None:
        numbers = getattr(self, "_shelf_numbers", [])
        if 0 <= row < len(numbers):
            self.show_card(numbers[row])

    def show_card(self, number: int | None) -> None:
        self.card_number = number
        self.card = None
        if self.device is not None and number is not None:
            try:
                self.card = self.device.load(number)
            except (OSError, XaveError) as error:
                self.card_hint.setText(error_text(error))
        self.grid.show_card(self.card, self.trash_btn.isChecked())
        if self.device is None:
            self.card_title.setText("")
            self.card_hint.setText(tr("card.no_device"))
            self.free_label.setText("")
        elif self.card is not None and number is not None:
            self.card_title.setText(self._card_label(number))
            problems = self.card.problems()
            if not self.card.saves():
                self.card_hint.setText(tr("card.empty"))
            elif problems:
                self.card_hint.setText("⚠ " + "; ".join(problems[:3]))
            else:
                self.card_hint.setText("")
            self.free_label.setText(tr("card.free", free=self.card.free_blocks))
        self.clear_detail()

    def new_card(self) -> None:
        if self.device is None:
            return
        try:
            created = self.device.create_card(self.backups)
        except (OSError, XaveError) as error:
            self.fail(error)
            return
        self.refresh_shelf(select=created.number)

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
    def clear_detail(self) -> None:
        self.detail_icon.set_save(None)
        self.detail_title.setText(tr("detail.empty"))
        for label in (self.detail_region, self.detail_code, self.detail_blocks, self.detail_file):
            label.setText("")
        self.detail_warning.hide()
        self.detail_from_card = False
        self._update_detail_buttons()

    def show_detail(self, save: Save, item: CardSave | None, from_card: bool, count: int = 1) -> None:
        self.detail_from_card = from_card
        self.detail_icon.set_save(save)
        title = save.title or save.filename
        if count > 1:
            title = f"{title}\n{tr('detail.multi', count=count)}"
        self.detail_title.setText(title)
        region = save.region
        self.detail_region.setText(tr(f"region.{region}") if region else tr("region.unknown"))
        self.detail_code.setText(save.product_code)
        self.detail_blocks.setText(str(save.block_count))
        self.detail_file.setText(save.filename)
        notes = []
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

    def _update_detail_buttons(self) -> None:
        selected = self.grid.selected() if self.detail_from_card else []
        self.delete_btn.setVisible(self.detail_from_card)
        self.restore_btn.setVisible(self.detail_from_card)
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
            self.statusBar().showMessage(tr("file.unknown", names=", ".join(unknown)), 12000)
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

    def send_to_console(self, saves: list[Save] | None = None) -> None:
        if self.device is None:
            self.info(tr("card.no_device"))
            return
        saves = _unique(saves if saves is not None else self.active_tree().selected_saves())
        if not saves:
            self.info(tr("select.first"))
            return
        try:
            plan = plan_transfer(self.device, saves, preferred=self.card_number)
            differing = [save for save, number in plan.skipped
                         if not self.device.load(number).find(save.filename).save.same_content(save)]
            if differing and self.ask(tr("plan.replace_question")):
                plan = plan_transfer(self.device, saves, preferred=self.card_number,
                                     duplicate=Duplicate.REPLACE)
            if not plan.placements:
                self.info(tr("plan.nothing"))
                return
            warnings = [tr("plan.new_card", n=n) for n in plan.new_cards]
            warnings += [tr("plan.reuses_deleted", n=n) for n in sorted(plan.reuses_deleted)]
            regions = sorted({p.save.region for p in plan.placements if p.save.region})
            if regions:
                names = ", ".join(tr(f"region.{r}") for r in regions)
                warnings.append(tr("plan.regions", regions=names))
            dialog = PlanDialog(self, tr("plan.summary", count=len(plan.placements),
                                         target=self._device_name()),
                                self._plan_lines(plan), warnings)
            if dialog.exec() != QDialog.Accepted:
                return
            apply_transfer(self.device, plan, self.backups)
            self.collection.add_many([p.save for p in plan.placements])
        except (OSError, XaveError) as error:
            self.fail(error)
            self.refresh_shelf()
            return
        self.refresh_collection()
        self.refresh_shelf(select=plan.placements[0].card_number)
        self.info(tr("done.console", count=len(plan.placements)))

    # ------------------------------------------------------------------ to emulator
    def send_to_emulator(self) -> None:
        saves = _unique([item.save for item in self.grid.selected() if not item.deleted])
        if not saves:
            self.info(tr("select.first"))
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
        try:
            if kind in ("card_raw", "card_gme"):
                fmt = CardFormat.RAW if kind == "card_raw" else CardFormat.GME
                suffix = ".mcd" if fmt is CardFormat.RAW else ".gme"
                name, _ = QFileDialog.getSaveFileName(
                    self, tr("export.save_as"), str(Path(start) / f"XaveONE{suffix}"),
                    f"*{suffix}")
                if not name:
                    return
                new_card_file(Path(name), saves, fmt, self.backups)
                self.info(tr("done.export", path=name))
                return
            fmt = SaveFormat(kind)
            if len(saves) == 1:
                default = str(Path(start) / suggested_filename(saves[0], fmt))
                name, _ = QFileDialog.getSaveFileName(self, tr("export.save_as"), default, f"*.{fmt.value}")
                if not name:
                    return
                safe_write(Path(name), write_save(saves[0], fmt), self.backups)
                self.info(tr("done.export", path=name))
                return
            folder = QFileDialog.getExistingDirectory(self, tr("export.pick_folder"), start)
            if not folder:
                return
            for save in saves:
                safe_write(Path(folder) / suggested_filename(save, fmt), write_save(save, fmt), self.backups)
            self.info(tr("done.export", path=folder))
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
        self.statusBar().showMessage(tr("done.deleted", count=len(targets)), 8000)

    def restore_selected(self) -> None:
        if self.device is None or self.card is None or self.card_number is None:
            return
        targets = [item for item in self.grid.selected() if item.deleted]
        restored = 0
        try:
            for item in targets:
                self.card.restore_save(item.first_slot)
                restored += 1
            if restored:
                self.device.store(self.card_number, self.card, self.backups)
        except (OSError, XaveError) as error:
            self.fail(error)
            if restored:
                self.device.store(self.card_number, self.card, self.backups)
        self.refresh_shelf(select=self.card_number)
        if restored:
            self.statusBar().showMessage(tr("done.restored", count=restored), 8000)

    # ------------------------------------------------------------------ backups
    def show_backups(self) -> None:
        dialog = QDialog(self)
        dialog.setWindowTitle(tr("backups"))
        dialog.setMinimumSize(620, 420)
        layout = QVBoxLayout(dialog)
        tip = QLabel(tr("backups.tip"))
        tip.setWordWrap(True)
        tip.setObjectName("muted")
        layout.addWidget(tip)
        listing = QListWidget()
        backups = self.backups.list()
        for backup in backups[:500]:
            listing.addItem(f"{backup.created:%Y-%m-%d %H:%M:%S}   {backup.original.name}   ←   {backup.original}")
        if not backups:
            listing.addItem(tr("backups.empty"))
        layout.addWidget(listing, 1)
        row = QHBoxLayout()
        open_btn = QPushButton(tr("backups.open"))
        open_btn.clicked.connect(self._open_backup_folder)
        row.addWidget(open_btn)
        row.addStretch(1)
        close = QPushButton("OK")
        close.clicked.connect(dialog.accept)
        row.addWidget(close)
        layout.addLayout(row)
        dialog.exec()

    def _open_backup_folder(self) -> None:
        self.backups.root.mkdir(parents=True, exist_ok=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.backups.root)))

    # ------------------------------------------------------------------ language
    def _language_picked(self, index: int) -> None:
        code = self.language_box.itemData(index)
        if code and code != current_language():
            self.settings.language = code
            save_settings(self.settings)
            self.language_changed.emit()


def log_path() -> Path:
    return app_data_dir() / "xaveone.log"
