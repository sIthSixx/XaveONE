# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Reusable widgets: save icons, the 15-block grid, source trees, drop zone."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QObject, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QGridLayout,
    QHeaderView,
    QLabel,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from ..core.card import SLOT_COUNT, CardSave, MemoryCard
from ..core.save import Save
from ..i18n import tr
from . import icons, theme

SAVE_ROLE = Qt.UserRole
CARD_ROLE = Qt.UserRole + 1


# -- icons -------------------------------------------------------------------------
def icon_pixmaps(save: Save, size: int) -> list[QPixmap]:
    """The save's icon frames as crisp (not smoothed) pixmaps."""
    frames = save.icon_frames()
    if not frames:
        blank = QPixmap(size, size)
        blank.fill(QColor(theme.PANEL_2))
        return [blank]
    pixmaps = []
    for pixels in frames:
        raw = bytes(channel for pixel in pixels for channel in pixel)
        image = QImage(raw, 16, 16, 16 * 4, QImage.Format_RGBA8888).copy()
        pixmaps.append(QPixmap.fromImage(image).scaled(
            size, size, Qt.KeepAspectRatio, Qt.FastTransformation))
    return pixmaps


class ElidedLabel(QLabel):
    """One line of text that shrinks with "…" instead of pushing the layout; full text on hover."""

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._full = ""
        self.setMinimumWidth(0)
        self.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.setText(text)

    def setText(self, text: str) -> None:  # noqa: N802 (Qt naming)
        self._full = text
        self.setToolTip(text if text else "")
        self._elide()

    def text(self) -> str:  # noqa: D102
        return self._full

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._elide()

    def _elide(self) -> None:
        shown = self.fontMetrics().elidedText(self._full, Qt.ElideRight, max(0, self.width() - 2))
        QLabel.setText(self, shown)


class IconClock(QObject):
    """One timer for every animated icon, like the console's slow blink."""

    tick = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self._frame = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(320)

    def _advance(self) -> None:
        self._frame += 1
        self.tick.emit(self._frame)


class AnimatedIcon(QLabel):
    def __init__(self, clock: IconClock, size: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._size = size
        self._frames: list[QPixmap] = []
        self.setFixedSize(size, size)
        self.setAlignment(Qt.AlignCenter)
        clock.tick.connect(self._on_tick)

    def set_save(self, save: Save | None) -> None:
        self._frames = icon_pixmaps(save, self._size) if save else []
        self.setPixmap(self._frames[0] if self._frames else QPixmap())

    def _on_tick(self, frame: int) -> None:
        if len(self._frames) > 1:
            self.setPixmap(self._frames[frame % len(self._frames)])


def region_text(save: Save) -> str:
    return save.region or "??"


# -- block grid -------------------------------------------------------------------
class BlockCell(QFrame):
    clicked = Signal(int, bool)  # slot, ctrl held

    def __init__(self, slot: int, clock: IconClock) -> None:
        super().__init__()
        self.slot = slot
        self.setObjectName("blockCell")
        self.setMinimumSize(80, 86)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setCursor(Qt.PointingHandCursor)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(5, 4, 5, 5)
        layout.setSpacing(2)
        self.number = QLabel(f"{slot + 1:02d}")
        self.number.setObjectName("blockNumber")
        self.icon = AnimatedIcon(clock, 48)
        self.caption = QLabel("")
        self.caption.setObjectName("blockCaption")
        self.caption.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.number, 0, Qt.AlignLeft)
        layout.addWidget(self.icon, 0, Qt.AlignCenter)
        layout.addWidget(self.caption, 0, Qt.AlignCenter)
        self.set_state("empty")

    def set_state(self, state: str, save: Save | None = None, caption: str = "",
                  tooltip: str = "") -> None:
        self.setProperty("state", state)
        self.icon.set_save(save if state in ("used", "deleted") else None)
        self.caption.setText(caption)
        self.setToolTip(tooltip)
        self._repolish()

    def set_flag(self, name: str, value: bool) -> None:
        self.setProperty(name, "true" if value else "false")
        self._repolish()

    def _repolish(self) -> None:
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802 (Qt name)
        ctrl = bool(event.modifiers() & (Qt.ControlModifier | Qt.ShiftModifier))
        self.clicked.emit(self.slot, ctrl)


class BlockGrid(QWidget):
    """The 15 blocks of one card, 5 x 3 like the console's card screen."""

    selection_changed = Signal()
    drop_requested = Signal(object)  # list of local file paths, or None for in-app drag

    def __init__(self, clock: IconClock) -> None:
        super().__init__()
        self.setAcceptDrops(True)
        grid = QGridLayout(self)
        grid.setSpacing(8)
        grid.setContentsMargins(0, 0, 0, 0)
        self.cells = [BlockCell(slot, clock) for slot in range(SLOT_COUNT)]
        self.setMinimumHeight(3 * 86 + 2 * 8)
        for slot, cell in enumerate(self.cells):
            grid.addWidget(cell, slot // 5, slot % 5)
            cell.clicked.connect(self._on_click)
        self._owner: dict[int, CardSave] = {}
        self._selected: set[int] = set()  # first slots of selected saves

    def show_card(self, card: MemoryCard | None, show_deleted: bool) -> None:
        self._owner.clear()
        self._selected.clear()
        if card is None:
            for cell in self.cells:
                cell.set_state("empty")
            self._refresh_selection()
            return
        items = card.saves(include_deleted=show_deleted)
        for item in items:
            for slot in item.slots:
                self._owner.setdefault(slot, item)
        for cell in self.cells:
            item = self._owner.get(cell.slot)
            entry = card.entry(cell.slot)
            if item is None:
                state = "odd" if entry.known_state is None else "empty"
                cell.set_state(state, tooltip="" if state == "empty" else f"0x{entry.state:08X}")
                continue
            title = item.save.title or item.save.filename
            tip = f"{title}\n{item.save.filename}"
            if item.deleted:
                cell.set_state("deleted", item.save, tr("card.deleted_caption"), tip)
            elif cell.slot == item.first_slot:
                short = title if len(title) <= 13 else title[:12] + "…"
                cell.set_state("used", item.save, short, tip)
            else:
                part = item.slots.index(cell.slot) + 1
                cell.set_state("linked", None, tr("card.linked_caption", n=part, total=len(item.slots)), tip)
        self._refresh_selection()

    def _on_click(self, slot: int, ctrl: bool) -> None:
        item = self._owner.get(slot)
        if item is None:
            if not ctrl:
                self._selected.clear()
        elif ctrl:
            self._selected ^= {item.first_slot}
        else:
            self._selected = {item.first_slot}
        self._refresh_selection()
        self.selection_changed.emit()

    def _refresh_selection(self) -> None:
        for cell in self.cells:
            item = self._owner.get(cell.slot)
            cell.set_flag("selected", item is not None and item.first_slot in self._selected)

    def selected(self) -> list[CardSave]:
        seen = {}
        for slot in sorted(self._selected):
            item = self._owner.get(slot)
            if item is not None:
                seen[item.first_slot] = item
        return list(seen.values())

    def select_all_saves(self) -> None:
        self._selected = {item.first_slot for item in self._owner.values() if not item.deleted}
        self._refresh_selection()
        self.selection_changed.emit()

    # drag and drop: from the source trees or from the Explorer
    def _highlight(self, on: bool) -> None:
        for cell in self.cells:
            cell.set_flag("droptarget", on and cell.property("state") == "empty")

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls() or isinstance(event.source(), SourceTree):
            event.acceptProposedAction()
            self._highlight(True)

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._highlight(False)

    def dropEvent(self, event) -> None:  # noqa: N802
        self._highlight(False)
        if isinstance(event.source(), SourceTree):
            event.acceptProposedAction()
            self.drop_requested.emit(None)
        elif event.mimeData().hasUrls():
            event.acceptProposedAction()
            paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
            self.drop_requested.emit(paths)


# -- source trees -------------------------------------------------------------------
@dataclass
class CardRef:
    """A card file shown in a source tree (an emulator card, a dropped file)."""

    path: Path
    emulator: str = ""


class SourceTree(QTreeWidget):
    """Saves grouped by the card or file they come from."""

    def __init__(self) -> None:
        super().__init__()
        self.setColumnCount(3)
        self.setHeaderLabels(["", "", ""])
        self.setHeaderHidden(True)
        self.setRootIsDecorated(True)
        self.setIconSize(QSize(32, 32))
        self.setIndentation(14)
        self.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.setDragEnabled(True)
        self.setDragDropMode(QAbstractItemView.DragOnly)
        self.setUniformRowHeights(False)
        self.header().setStretchLastSection(False)
        self.setColumnWidth(1, 34)
        self.setColumnWidth(2, 48)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def add_group(self, label: str, ref: CardRef | None, saves: list[Save],
                  tooltip: str = "") -> QTreeWidgetItem:
        group = QTreeWidgetItem([label, "", f"{len(saves)}"])
        group.setToolTip(0, tooltip or label)
        group.setData(0, CARD_ROLE, ref)
        font = group.font(0)
        font.setBold(True)
        group.setFont(0, font)
        self.addTopLevelItem(group)
        for save in saves:
            group.addChild(self.save_item(save))
        group.setExpanded(True)
        return group

    def add_flat(self, saves: list[Save]) -> None:
        for save in saves:
            self.addTopLevelItem(self.save_item(save))

    @staticmethod
    def save_item(save: Save) -> QTreeWidgetItem:
        title = save.title or save.filename
        item = QTreeWidgetItem([title, region_text(save), tr("blocks.short", n=save.block_count)])
        item.setIcon(0, QIcon(icon_pixmaps(save, 32)[0]))
        item.setToolTip(0, f"{title}\n{save.filename}")
        item.setData(0, SAVE_ROLE, save)
        colour = theme.REGION_COLOURS.get(save.region or "", theme.MUTED)
        item.setForeground(1, QColor(colour))
        item.setTextAlignment(1, Qt.AlignCenter)
        item.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
        return item

    def selected_saves(self) -> list[Save]:
        """Selected saves; a selected group counts as all of its saves."""
        found: list[Save] = []
        seen: set[int] = set()
        for item in self.selectedItems():
            children = [item.child(i) for i in range(item.childCount())] or [item]
            for child in children:
                save = child.data(0, SAVE_ROLE)
                if isinstance(save, Save) and id(save) not in seen:
                    seen.add(id(save))
                    found.append(save)
        return found

    def selected_card(self) -> CardRef | None:
        for item in self.selectedItems():
            node = item
            while node is not None:
                ref = node.data(0, CARD_ROLE)
                if isinstance(ref, CardRef):
                    return ref
                node = node.parent()
        return None


class DropZone(QFrame):
    files_dropped = Signal(list)
    clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("dropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumHeight(112)
        layout = QVBoxLayout(self)
        layout.setSpacing(4)
        layout.addStretch(1)
        glyph = QLabel()
        glyph.setPixmap(icons.pixmap("download", theme.CYAN, 26))
        glyph.setAlignment(Qt.AlignCenter)
        layout.addWidget(glyph)
        title = QLabel(tr("source.drop_title"))
        title.setObjectName("dropTitle")
        title.setAlignment(Qt.AlignCenter)
        layout.addWidget(title)
        self.label = QLabel(tr("source.drop_here"))
        self.label.setAlignment(Qt.AlignCenter)
        self.label.setObjectName("hint")
        layout.addWidget(self.label)
        layout.addStretch(1)

    def _hover(self, on: bool) -> None:
        self.setProperty("hover", "true" if on else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.clicked.emit()

    def dragEnterEvent(self, event) -> None:  # noqa: N802
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            self._hover(True)

    def dragLeaveEvent(self, event) -> None:  # noqa: N802
        self._hover(False)

    def dropEvent(self, event) -> None:  # noqa: N802
        self._hover(False)
        paths = [Path(u.toLocalFile()) for u in event.mimeData().urls() if u.isLocalFile()]
        if paths:
            event.acceptProposedAction()
            self.files_dropped.emit(paths)


# -- shelf ------------------------------------------------------------------------
SHELF_ROLE = Qt.UserRole + 10


@dataclass
class ShelfEntry:
    """What the shelf shows for one N.MCR card."""

    number: int
    title: str
    file: str
    used: list[bool]  # 15 flags, one per block
    readable: bool = True

    @property
    def free(self) -> int:
        return self.used.count(False)


class ShelfDelegate(QStyledItemDelegate):
    """Paints each card of the shelf: name, file, and its 15 blocks as a bar."""

    HEIGHT = 68

    def sizeHint(self, option, index) -> QSize:  # noqa: N802
        return QSize(option.rect.width(), self.HEIGHT)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index) -> None:
        entry = index.data(SHELF_ROLE)
        if not isinstance(entry, ShelfEntry):
            super().paint(painter, option, index)
            return
        painter.save()
        painter.setRenderHint(QPainter.Antialiasing)
        rect = QRectF(option.rect).adjusted(1, 1, -1, -7)
        selected = bool(option.state & QStyle.State_Selected)
        hover = bool(option.state & QStyle.State_MouseOver)
        path = QPainterPath()
        path.addRoundedRect(rect, 10, 10)
        painter.fillPath(path, QColor(theme.PANEL_3 if selected or hover else theme.PANEL_2))
        painter.setPen(QPen(QColor(theme.CYAN if selected else theme.BORDER_STRONG), 1.6 if selected else 1))
        painter.drawPath(path)

        left = rect.left() + 12
        width = rect.width() - 24
        font = QFont(option.font)
        font.setPointSizeF(9.5)
        font.setWeight(QFont.DemiBold)
        painter.setFont(font)
        painter.setPen(QColor(theme.TEXT))
        title_rect = QRectF(left, rect.top() + 8, width, 18)
        painter.drawText(title_rect, Qt.AlignLeft | Qt.AlignVCenter,
                         painter.fontMetrics().elidedText(entry.title, Qt.ElideRight, int(width)))
        small = QFont(option.font)
        small.setPointSizeF(8)
        painter.setFont(small)
        painter.setPen(QColor(theme.MUTED))
        info = tr("card.free_short", free=entry.free) if entry.readable else tr("card.unreadable_short")
        painter.drawText(QRectF(left, rect.top() + 27, width, 16), Qt.AlignLeft | Qt.AlignVCenter,
                         f"{entry.file}  ·  {info}")

        # 15 little blocks
        gap = 2.0
        seg_w = (width - gap * 14) / 15
        top = rect.bottom() - 16
        for i, used in enumerate(entry.used):
            seg = QRectF(left + i * (seg_w + gap), top, seg_w, 7)
            if not entry.readable:
                colour = theme.DANGER
            elif used:
                colour = theme.CYAN if selected else theme.TEXT_2
            else:
                colour = theme.BORDER_STRONG
            painter.fillRect(seg, QColor(colour))
        painter.restore()
