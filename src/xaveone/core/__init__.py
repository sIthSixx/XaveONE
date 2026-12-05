# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Core: the memory card model and file formats. No interface code here."""

from .card import CARD_SIZE, SLOT_COUNT, BlockState, CardSave, DirectoryEntry, MemoryCard
from .errors import (
    CardFormatError,
    CardFullError,
    NotSupportedYetError,
    SaveFormatError,
    SlotError,
    UnknownFormatError,
    WriteVerifyError,
    XaveError,
)
from .formats import (
    FORMATS,
    CardFormat,
    Kind,
    Opened,
    SaveFormat,
    detect,
    open_file,
    read_card,
    read_save,
    suggested_filename,
    write_card,
    write_save,
)
from .save import BLOCK_SIZE, Save

__all__ = [
    "BLOCK_SIZE", "CARD_SIZE", "SLOT_COUNT", "FORMATS",
    "BlockState", "CardFormat", "CardSave", "DirectoryEntry", "Kind", "MemoryCard",
    "Opened", "Save", "SaveFormat",
    "CardFormatError", "CardFullError", "NotSupportedYetError", "SaveFormatError",
    "SlotError", "UnknownFormatError", "WriteVerifyError", "XaveError",
    "detect", "open_file", "read_card", "read_save", "suggested_filename",
    "write_card", "write_save",
]
