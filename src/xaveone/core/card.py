# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""The PlayStation 1 memory card in its raw form (128 KB).

Layout used here (see docs/FORMATS.md for the full description):

* 16 blocks of 8 KB. Block 0 is the directory; blocks 1-15 hold saves.
* Block 0 is made of 64 frames of 128 bytes:
  frame 0 is the card header ("MC"), frames 1-15 are the directory entries
  (one per data block, "slot" 0-14 here), frames 16-35 list broken sectors,
  frame 63 is a write-test copy of frame 0.
* Every header/directory frame ends with an XOR checksum of its first
  127 bytes.

A save that uses several blocks is a chain: the first entry is marked
"first", the rest "middle"/"last", and each entry points to the next slot.
Deleting a save only changes these marks, so a deleted save can often be
brought back.

This class never rewrites parts of the card it was not asked to change, so
unusual cards (for example FreePSXBoot images) are left exactly as they are.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import IntEnum

from .errors import CardFormatError, CardFullError, SlotError
from .save import BLOCK_SIZE, FILENAME_MAX, Save

CARD_SIZE = 128 * 1024
FRAME_SIZE = 128
SLOT_COUNT = 15
NO_NEXT = 0xFFFF

_FILENAME_OFFSET = 0x0A
_FILENAME_FIELD = 21  # 20 characters + terminator
_BROKEN_LIST_FIRST = 16
_BROKEN_LIST_LAST = 35
_UNUSED_FIRST = 36
_UNUSED_LAST = 62
_WRITE_TEST_FRAME = 63


class BlockState(IntEnum):
    """Allocation state stored at the start of each directory entry."""

    FIRST = 0x51
    MIDDLE = 0x52
    LAST = 0x53
    FREE = 0xA0
    DELETED_FIRST = 0xA1
    DELETED_MIDDLE = 0xA2
    DELETED_LAST = 0xA3


_IN_USE = {BlockState.FIRST, BlockState.MIDDLE, BlockState.LAST}
_DELETED = {BlockState.DELETED_FIRST, BlockState.DELETED_MIDDLE, BlockState.DELETED_LAST}
_TO_DELETED = {
    BlockState.FIRST: BlockState.DELETED_FIRST,
    BlockState.MIDDLE: BlockState.DELETED_MIDDLE,
    BlockState.LAST: BlockState.DELETED_LAST,
}
_TO_IN_USE = {v: k for k, v in _TO_DELETED.items()}


def xor_checksum(frame: bytes) -> int:
    value = 0
    for byte in frame[: FRAME_SIZE - 1]:
        value ^= byte
    return value


def _frame_with_checksum(frame: bytearray) -> bytearray:
    frame[FRAME_SIZE - 1] = xor_checksum(frame)
    return frame


def _header_frame() -> bytearray:
    frame = bytearray(FRAME_SIZE)
    frame[0:2] = b"MC"
    return _frame_with_checksum(frame)


def _free_entry() -> bytearray:
    frame = bytearray(FRAME_SIZE)
    struct.pack_into("<IIH", frame, 0, BlockState.FREE, 0, NO_NEXT)
    return _frame_with_checksum(frame)


def _broken_list_entry() -> bytearray:
    frame = bytearray(FRAME_SIZE)
    struct.pack_into("<I", frame, 0, 0xFFFFFFFF)
    return _frame_with_checksum(frame)


def formatted_card_bytes() -> bytes:
    """A freshly formatted, empty card."""
    raw = bytearray(CARD_SIZE)
    raw[0:FRAME_SIZE] = _header_frame()
    for slot in range(SLOT_COUNT):
        start = (slot + 1) * FRAME_SIZE
        raw[start : start + FRAME_SIZE] = _free_entry()
    for frame in range(_BROKEN_LIST_FIRST, _BROKEN_LIST_LAST + 1):
        start = frame * FRAME_SIZE
        raw[start : start + FRAME_SIZE] = _broken_list_entry()
    for frame in range(_UNUSED_FIRST, _UNUSED_LAST + 1):
        start = frame * FRAME_SIZE
        raw[start : start + FRAME_SIZE] = b"\xff" * FRAME_SIZE
    start = _WRITE_TEST_FRAME * FRAME_SIZE
    raw[start : start + FRAME_SIZE] = raw[0:FRAME_SIZE]
    return bytes(raw)


@dataclass(frozen=True)
class DirectoryEntry:
    """A read-only view of one directory entry."""

    slot: int
    state: int
    size: int
    next_slot: int | None
    filename: str
    checksum_ok: bool

    @property
    def known_state(self) -> BlockState | None:
        try:
            return BlockState(self.state)
        except ValueError:
            return None

    @property
    def is_free(self) -> bool:
        return self.state == BlockState.FREE

    @property
    def is_deleted(self) -> bool:
        return self.known_state in _DELETED

    @property
    def is_in_use(self) -> bool:
        return self.known_state in _IN_USE

    @property
    def is_available(self) -> bool:
        """Free or deleted: the block can receive a new save."""
        return self.is_free or self.is_deleted


@dataclass(frozen=True)
class CardSave:
    """A save as found on a card: where it is and what it contains."""

    first_slot: int
    slots: tuple[int, ...]
    deleted: bool
    save: Save
    problem: str | None = None

    @property
    def recoverable(self) -> bool:
        return self.deleted and self.problem is None


class MemoryCard:
    """A raw 128 KB PlayStation 1 memory card held in memory."""

    def __init__(self, raw: bytes | bytearray | None = None) -> None:
        if raw is None:
            raw = formatted_card_bytes()
        if len(raw) != CARD_SIZE:
            raise CardFormatError(
                "A memory card must be exactly 131072 bytes", size=len(raw)
            )
        self._raw = bytearray(raw)
        # DexDrive (.gme) comments, keyed by slot. Kept so they survive a
        # round trip through formats that support them.
        self.comments: dict[int, str] = {}
        # Blocks missing at the end of a file that was cut short (filled
        # with zeros in memory). Saves that reach them are flagged.
        self.missing_blocks = 0

    @classmethod
    def blank(cls) -> "MemoryCard":
        return cls()

    def to_bytes(self) -> bytes:
        return bytes(self._raw)

    # -- low level ---------------------------------------------------------
    @property
    def has_header(self) -> bool:
        return self._raw[0:2] == b"MC"

    @staticmethod
    def _check_slot(slot: int) -> None:
        if not 0 <= slot < SLOT_COUNT:
            raise SlotError(f"Slot {slot} is out of range (0-14)", slot=slot)

    def _entry_offset(self, slot: int) -> int:
        return (slot + 1) * FRAME_SIZE

    def _entry_bytes(self, slot: int) -> bytes:
        start = self._entry_offset(slot)
        return bytes(self._raw[start : start + FRAME_SIZE])

    def _write_entry(self, slot: int, frame: bytearray) -> None:
        start = self._entry_offset(slot)
        self._raw[start : start + FRAME_SIZE] = _frame_with_checksum(frame)

    def _set_state(self, slot: int, state: BlockState) -> None:
        frame = bytearray(self._entry_bytes(slot))
        struct.pack_into("<I", frame, 0, state)
        self._write_entry(slot, frame)

    def block_data(self, slot: int) -> bytes:
        self._check_slot(slot)
        start = (slot + 1) * BLOCK_SIZE
        return bytes(self._raw[start : start + BLOCK_SIZE])

    def entry(self, slot: int) -> DirectoryEntry:
        self._check_slot(slot)
        frame = self._entry_bytes(slot)
        state, size, next_raw = struct.unpack_from("<IIH", frame, 0)
        name_raw = frame[_FILENAME_OFFSET : _FILENAME_OFFSET + _FILENAME_FIELD]
        name = name_raw.split(b"\x00", 1)[0].decode("ascii", errors="replace")
        next_slot = None if next_raw == NO_NEXT else next_raw
        return DirectoryEntry(
            slot=slot,
            state=state,
            size=size,
            next_slot=next_slot,
            filename=name,
            checksum_ok=frame[FRAME_SIZE - 1] == xor_checksum(frame),
        )

    def entries(self) -> list[DirectoryEntry]:
        return [self.entry(slot) for slot in range(SLOT_COUNT)]

    # -- reading saves -----------------------------------------------------
    def _walk(self, first: int, deleted: bool) -> tuple[list[int], str | None]:
        """Follow a chain of slots starting at ``first``.

        Returns the slots found and a description of the first problem, if
        the chain is broken.
        """
        expected_first = BlockState.DELETED_FIRST if deleted else BlockState.FIRST
        middle = BlockState.DELETED_MIDDLE if deleted else BlockState.MIDDLE
        last = BlockState.DELETED_LAST if deleted else BlockState.LAST

        slots = [first]
        entry = self.entry(first)
        if entry.state != expected_first:
            return slots, "chain does not start with a first block"
        seen = {first}
        while entry.next_slot is not None:
            nxt = entry.next_slot
            if not 0 <= nxt < SLOT_COUNT:
                return slots, f"slot {entry.slot} points outside the card"
            if nxt in seen:
                return slots, f"slot {entry.slot} points back into the chain"
            entry = self.entry(nxt)
            if entry.state not in (middle, last):
                return slots, f"slot {nxt} is not part of this save anymore"
            slots.append(nxt)
            seen.add(nxt)
        if len(slots) > 1 and entry.state != last:
            return slots, "chain does not end with a last block"
        return slots, None

    def _card_save(self, first: int, deleted: bool) -> CardSave | None:
        slots, problem = self._walk(first, deleted)
        head = self.entry(first)
        expected_blocks = head.size // BLOCK_SIZE if head.size else len(slots)
        if problem is None and head.size % BLOCK_SIZE == 0 and expected_blocks != len(slots):
            problem = (
                f"directory says {expected_blocks} blocks but the chain has {len(slots)}"
            )
        if problem is None and self.missing_blocks:
            first_missing = SLOT_COUNT - self.missing_blocks
            if any(s >= first_missing for s in slots):
                problem = "part of this save was missing from the file"
        filename = head.filename if head.filename else f"UNNAMED{first:02d}"
        data = b"".join(self.block_data(s) for s in slots)
        try:
            save = Save(filename=filename[:FILENAME_MAX], data=data,
                        comment=self.comments.get(first, ""))
        except Exception:  # unreadable name: keep the data under a safe name
            save = Save(filename=f"UNNAMED{first:02d}", data=data)
            problem = problem or "save filename is not valid"
        return CardSave(first, tuple(slots), deleted, save, problem)

    def saves(self, include_deleted: bool = False) -> list[CardSave]:
        """Saves on the card, in slot order."""
        found: list[CardSave] = []
        for entry in self.entries():
            if entry.state == BlockState.FIRST:
                item = self._card_save(entry.slot, deleted=False)
            elif include_deleted and entry.state == BlockState.DELETED_FIRST:
                item = self._card_save(entry.slot, deleted=True)
            else:
                continue
            if item is not None:
                found.append(item)
        return found

    def deleted_saves(self) -> list[CardSave]:
        return [s for s in self.saves(include_deleted=True) if s.deleted]

    def find(self, filename: str) -> CardSave | None:
        for item in self.saves():
            if item.save.filename == filename:
                return item
        return None

    def save_at(self, first_slot: int) -> CardSave:
        self._check_slot(first_slot)
        entry = self.entry(first_slot)
        if entry.state == BlockState.FIRST:
            item = self._card_save(first_slot, deleted=False)
        elif entry.state == BlockState.DELETED_FIRST:
            item = self._card_save(first_slot, deleted=True)
        else:
            item = None
        if item is None:
            raise SlotError(f"Slot {first_slot} does not start a save", slot=first_slot)
        return item

    # -- space -------------------------------------------------------------
    def available_slots(self) -> list[int]:
        """Slots that can receive data: free ones first, then deleted ones.

        Slots with an unknown state are never offered, so odd or damaged
        cards are not overwritten by accident.
        """
        entries = self.entries()
        free = [e.slot for e in entries if e.is_free]
        deleted = [e.slot for e in entries if e.is_deleted]
        return free + deleted

    @property
    def free_blocks(self) -> int:
        return len(self.available_slots())

    @property
    def used_blocks(self) -> int:
        return sum(1 for e in self.entries() if e.is_in_use)

    def can_fit(self, save: Save) -> bool:
        return save.block_count <= self.free_blocks

    # -- changing the card -------------------------------------------------
    def add_save(self, save: Save) -> CardSave:
        """Write ``save`` into available slots and return where it went."""
        available = self.available_slots()
        needed = save.block_count
        if needed > len(available):
            raise CardFullError(
                f"The save needs {needed} blocks but only {len(available)} are free",
                needed=needed,
                free=len(available),
            )
        slots = sorted(available[:needed])
        name = save.filename.encode("ascii")
        for index, slot in enumerate(slots):
            frame = bytearray(FRAME_SIZE)
            if index == 0:
                state = BlockState.FIRST
                size = len(save.data)
                frame[_FILENAME_OFFSET : _FILENAME_OFFSET + len(name)] = name
            else:
                state = BlockState.LAST if index == needed - 1 else BlockState.MIDDLE
                size = 0
            next_slot = slots[index + 1] if index + 1 < needed else NO_NEXT
            struct.pack_into("<IIH", frame, 0, state, size, next_slot)
            self._write_entry(slot, frame)
            start = (slot + 1) * BLOCK_SIZE
            self._raw[start : start + BLOCK_SIZE] = save.block(index)
        if save.comment:
            self.comments[slots[0]] = save.comment
        return self.save_at(slots[0])

    def delete_save(self, first_slot: int) -> None:
        """Mark a save as deleted, like the console does. Data stays."""
        item = self.save_at(first_slot)
        if item.deleted:
            return
        for slot in item.slots:
            state = self.entry(slot).known_state
            if state in _TO_DELETED:
                self._set_state(slot, _TO_DELETED[state])
        self.comments.pop(first_slot, None)

    def restore_save(self, first_slot: int) -> CardSave:
        """Bring back a deleted save if all its blocks are still intact."""
        item = self.save_at(first_slot)
        if not item.deleted:
            return item
        if item.problem is not None:
            raise SlotError(
                f"The deleted save in slot {first_slot} cannot be recovered: {item.problem}",
                slot=first_slot,
            )
        if self.find(item.save.filename) is not None:
            raise SlotError(
                "A save with the same name is already on the card",
                slot=first_slot,
            )
        for slot in item.slots:
            state = self.entry(slot).known_state
            if state in _TO_IN_USE:
                self._set_state(slot, _TO_IN_USE[state])
        return self.save_at(first_slot)

    def erase_save(self, first_slot: int, wipe_data: bool = False) -> None:
        """Remove a save for good: its slots become free."""
        item = self.save_at(first_slot)
        for slot in item.slots:
            self._write_entry(slot, _free_entry())
            if wipe_data:
                start = (slot + 1) * BLOCK_SIZE
                self._raw[start : start + BLOCK_SIZE] = bytes(BLOCK_SIZE)
        self.comments.pop(first_slot, None)

    def replace_save(self, save: Save) -> CardSave:
        """Delete any save with the same filename, then add ``save``."""
        existing = self.find(save.filename)
        if existing is None:
            return self.add_save(save)
        if save.block_count > self.free_blocks + len(existing.slots):
            raise CardFullError("Not enough space to replace the save")
        self.erase_save(existing.first_slot)
        return self.add_save(save)

    def format(self) -> None:
        self._raw = bytearray(formatted_card_bytes())
        self.comments.clear()

    # -- health ------------------------------------------------------------
    def problems(self) -> list[str]:
        """Describe anything unusual. Nothing is changed or "repaired"."""
        found: list[str] = []
        if not self.has_header:
            found.append("card header is missing (no 'MC')")
        if self.missing_blocks:
            found.append(
                f"the file was cut short: the last {self.missing_blocks} block(s) were missing"
            )
        claimed: dict[int, int] = {}
        for entry in self.entries():
            if not entry.checksum_ok:
                found.append(f"slot {entry.slot}: directory checksum does not match")
            if entry.known_state is None:
                found.append(f"slot {entry.slot}: unknown block state 0x{entry.state:08X}")
        for item in self.saves():
            if item.problem:
                found.append(f"slot {item.first_slot}: {item.problem}")
            for slot in item.slots:
                if slot in claimed:
                    found.append(
                        f"slot {slot} is used by two saves (slots {claimed[slot]} and {item.first_slot})"
                    )
                claimed[slot] = item.first_slot
        for entry in self.entries():
            if entry.state in (BlockState.MIDDLE, BlockState.LAST) and entry.slot not in claimed:
                found.append(f"slot {entry.slot}: block belongs to no save")
        return found

    def fix_checksums(self) -> int:
        """Recompute directory checksums. Only call when the user asks."""
        fixed = 0
        for slot in range(SLOT_COUNT):
            frame = bytearray(self._entry_bytes(slot))
            if frame[FRAME_SIZE - 1] != xor_checksum(frame):
                self._write_entry(slot, frame)
                fixed += 1
        return fixed
