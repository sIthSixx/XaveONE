# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Put saves onto a multi-card device, filling cards before creating new ones.

The plan is worked out first (which save goes to which card, which cards
must be created) so the interface can show it before anything is written.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from ..core.card import MemoryCard
from ..core.errors import CardFullError, XaveError
from ..core.formats import CardFormat, read_card, write_card
from ..core.save import Save
from ..devices.multicard import MultiCardDevice
from .storage import BackupStore, WriteResult, safe_write


class Duplicate(Enum):
    SKIP = "skip"  # leave the save already on the card
    REPLACE = "replace"  # overwrite it with the new one


@dataclass
class Placement:
    save: Save
    card_number: int
    replaces: bool = False


@dataclass
class TransferPlan:
    placements: list[Placement] = field(default_factory=list)
    skipped: list[tuple[Save, int]] = field(default_factory=list)  # (save, card where it already is)
    new_cards: list[int] = field(default_factory=list)
    # cards where deleted (recoverable) saves will be overwritten
    reuses_deleted: set[int] = field(default_factory=set)
    # cards on the device that could not be read and were left alone
    unreadable: list[int] = field(default_factory=list)
    # saves that did not fit on the chosen card: (save, chosen card, card used)
    moved: list[tuple[Save, int, int]] = field(default_factory=list)

    @property
    def cards_touched(self) -> list[int]:
        return sorted({p.card_number for p in self.placements})


def _overwrites_deleted(card: MemoryCard, save: Save) -> bool:
    free = sum(1 for e in card.entries() if e.is_free)
    return save.block_count > free and any(s.recoverable for s in card.deleted_saves())


def plan_transfer(device: MultiCardDevice, saves: list[Save],
                  preferred: int | None = None,
                  duplicate: Duplicate = Duplicate.SKIP) -> TransferPlan:
    """Decide where each save goes without writing anything.

    With ``preferred`` (the card the user picked) every save goes to that card;
    a save counts as a duplicate only if that same card already has it, so the
    same game can live on several cards. A save that does not fit there goes to
    the next card with room (never one that already has it) or to a new card.

    Without ``preferred`` (automatic filling) a save already on any card is a
    duplicate, and cards are filled in order before a new one is created.
    """
    plan = TransferPlan()
    cards: dict[int, MemoryCard] = {}
    for shelf_card in device.cards():
        if not shelf_card.size_ok:
            continue
        try:
            cards[shelf_card.number] = device.load(shelf_card.number)
        except (OSError, XaveError):
            # Unreadable or unformatted card: never write into it.
            plan.unreadable.append(shelf_card.number)
    order = sorted(cards)
    chosen = preferred if preferred is not None and preferred in cards else None
    if chosen is not None:
        order.remove(chosen)
        order.insert(0, chosen)
    next_number = device.next_number()

    for save in saves:
        target: int | None = None
        replaces = False
        # Where a copy with the same name counts: the chosen card, or all of them.
        for number in ([chosen] if chosen is not None else order):
            existing = cards[number].find(save.filename)
            if existing is None:
                continue
            if existing.save.same_content(save) or duplicate is Duplicate.SKIP:
                plan.skipped.append((save, number))
                target = -1
                break
            try:
                cards[number].replace_save(save)
            except CardFullError:
                # The new version does not fit where the old one is: keep the
                # old one and place the new one like any other save.
                break
            target, replaces = number, True
            break
        if target == -1:
            continue
        if target is None:
            for number in order:
                if number != chosen and cards[number].find(save.filename) is not None:
                    continue  # never a second copy on a card that already has it
                if cards[number].can_fit(save):
                    if _overwrites_deleted(cards[number], save):
                        plan.reuses_deleted.add(number)
                    cards[number].add_save(save)
                    target = number
                    break
        if target is None:
            number = next_number
            next_number += 1
            cards[number] = MemoryCard.blank()
            cards[number].add_save(save)
            order.append(number)
            plan.new_cards.append(number)
            target = number
        if chosen is not None and target != chosen:
            plan.moved.append((save, chosen, target))
        plan.placements.append(Placement(save, target, replaces))
    return plan


@dataclass
class FileTransferResult:
    written: list[Save]
    skipped: list[Save]
    write: WriteResult | None


def send_to_card_file(path: Path, saves: list[Save], backups: BackupStore | None,
                      duplicate: Duplicate = Duplicate.SKIP) -> FileTransferResult:
    """Put saves into an emulator's card file, keeping that file's format."""
    card, fmt = read_card(Path(path).read_bytes())
    written: list[Save] = []
    skipped: list[Save] = []
    for save in saves:
        existing = card.find(save.filename)
        if existing is not None and (existing.save.same_content(save) or duplicate is Duplicate.SKIP):
            skipped.append(save)
            continue
        if existing is not None:
            card.replace_save(save)
        else:
            card.add_save(save)
        written.append(save)
    result = None
    if written:
        result = safe_write(Path(path), write_card(card, fmt), backups, label=Path(path).stem)
    return FileTransferResult(written, skipped, result)


def new_card_file(path: Path, saves: list[Save], fmt: CardFormat,
                  backups: BackupStore | None) -> WriteResult:
    """Create a card file holding ``saves`` (used by "Export for…")."""
    card = MemoryCard.blank()
    for save in saves:
        card.add_save(save)
    return safe_write(Path(path), write_card(card, fmt), backups)


def apply_transfer(device: MultiCardDevice, plan: TransferPlan,
                   backups: BackupStore | None) -> list[WriteResult]:
    """Carry out a plan made by :func:`plan_transfer`."""
    results: list[WriteResult] = []
    by_card: dict[int, list[Placement]] = {}
    for placement in plan.placements:
        by_card.setdefault(placement.card_number, []).append(placement)
    for number, placements in sorted(by_card.items()):
        card = MemoryCard.blank() if number in plan.new_cards else device.load(number)
        for placement in placements:
            if placement.replaces:
                card.replace_save(placement.save)
            else:
                card.add_save(placement.save)
        results.append(device.store(number, card, backups))
    return results
