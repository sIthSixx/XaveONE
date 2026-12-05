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

from ..core.card import MemoryCard
from ..core.save import Save
from ..devices.multicard import MultiCardDevice
from .storage import BackupStore, WriteResult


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

    @property
    def cards_touched(self) -> list[int]:
        return sorted({p.card_number for p in self.placements})


def plan_transfer(device: MultiCardDevice, saves: list[Save],
                  preferred: int | None = None,
                  duplicate: Duplicate = Duplicate.SKIP) -> TransferPlan:
    """Decide where each save goes without writing anything."""
    plan = TransferPlan()
    cards: dict[int, MemoryCard] = {c.number: device.load(c.number)
                                    for c in device.cards() if c.size_ok}
    order = sorted(cards)
    if preferred is not None and preferred in cards:
        order.remove(preferred)
        order.insert(0, preferred)
    next_number = device.next_number()

    for save in saves:
        target: int | None = None
        replaces = False
        for number in order:
            existing = cards[number].find(save.filename)
            if existing is not None:
                if existing.save.same_content(save) or duplicate is Duplicate.SKIP:
                    plan.skipped.append((save, number))
                    target = -1
                    break
                cards[number].replace_save(save)
                target, replaces = number, True
                break
        if target == -1:
            continue
        if target is None:
            for number in order:
                if cards[number].can_fit(save):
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
        plan.placements.append(Placement(save, target, replaces))
    return plan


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
