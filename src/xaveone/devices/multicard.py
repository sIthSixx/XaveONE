# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Memory cards that keep many virtual cards on a microSD.

Devices such as the BitFunx PSxMemCard (based on PicoMemcard+) store each
virtual card as ``0.MCR``, ``1.MCR``, ``2.MCR``... in the root of the
microSD. Each file is a complete raw 128 KB card. On power-up the device
loads the lowest number.

XaveONE only ever touches those ``N.MCR`` files. Firmware files,
``index.txt`` and anything else on the device are left alone.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..core.card import CARD_SIZE, MemoryCard
from ..core.formats import CardFormat, read_card, write_card
from ..services.storage import BackupStore, WriteResult, safe_write

_MCR_NAME = re.compile(r"^(\d+)\.mcr$", re.IGNORECASE)


@dataclass(frozen=True)
class ShelfCard:
    """One virtual card file on the device."""

    number: int
    path: Path
    size: int

    @property
    def size_ok(self) -> bool:
        return self.size == CARD_SIZE


class MultiCardDevice:
    """A folder (usually a microSD root) holding ``N.MCR`` cards."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)

    @staticmethod
    def looks_like(root: str | Path) -> bool:
        """True if the folder has at least one ``N.MCR`` card of the right size."""
        root = Path(root)
        if not root.is_dir():
            return False
        for item in root.iterdir():
            if item.is_file() and _MCR_NAME.match(item.name) and item.stat().st_size == CARD_SIZE:
                return True
        return False

    def cards(self) -> list[ShelfCard]:
        found: list[ShelfCard] = []
        for item in self.root.iterdir():
            match = _MCR_NAME.match(item.name)
            if match and item.is_file():
                found.append(ShelfCard(int(match.group(1)), item, item.stat().st_size))
        found.sort(key=lambda c: c.number)
        return found

    def card_path(self, number: int) -> Path:
        for card in self.cards():
            if card.number == number:
                return card.path
        return self.root / f"{number}.MCR"

    def load(self, number: int) -> MemoryCard:
        card, _fmt = read_card(self.card_path(number).read_bytes())
        return card

    def store(self, number: int, card: MemoryCard, backups: BackupStore | None) -> WriteResult:
        """Write ``card`` back as raw data, with backup and verification."""
        return safe_write(
            self.card_path(number),
            write_card(card, CardFormat.RAW),
            backups,
            label=f"card{number}",
        )

    def next_number(self) -> int:
        numbers = [c.number for c in self.cards()]
        return max(numbers) + 1 if numbers else 0

    def create_card(self, backups: BackupStore | None = None) -> ShelfCard:
        """Add an empty, formatted card with the next free number."""
        number = self.next_number()
        path = self.root / f"{number}.MCR"
        safe_write(path, MemoryCard.blank().to_bytes(), backups)
        return ShelfCard(number, path, CARD_SIZE)
