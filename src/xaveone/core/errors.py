# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Errors raised by the XaveONE core.

Every error carries a stable ``code`` so the interface can show a
translated, friendly message instead of the technical text.
"""

from __future__ import annotations


class XaveError(Exception):
    """Base class for every error raised by XaveONE."""

    code = "error"

    def __init__(self, message: str, **details: object) -> None:
        super().__init__(message)
        self.details = details


class UnknownFormatError(XaveError):
    """The file is not a memory card or save format XaveONE recognises."""

    code = "unknown_format"


class CardFormatError(XaveError):
    """The data looks like a memory card but is not a valid one."""

    code = "bad_card"


class SaveFormatError(XaveError):
    """The data looks like a save but is not a valid one."""

    code = "bad_save"


class CardFullError(XaveError):
    """There are not enough free blocks on the card for the save."""

    code = "card_full"


class SlotError(XaveError):
    """A slot number is out of range or does not hold what was expected."""

    code = "bad_slot"


class NotSupportedYetError(XaveError):
    """The operation is planned but not available in this version."""

    code = "not_supported_yet"


class WriteVerifyError(XaveError):
    """A file was written but reading it back did not match."""

    code = "write_verify_failed"
