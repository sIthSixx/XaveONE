# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""A PlayStation 1 save, independent of the card or file that holds it.

A save is a name (the 20-character "filename" stored in the card
directory, e.g. ``BASLUS-00594FF7``) plus one or more 8 KB blocks of data.
The first block starts with a "title frame" that holds the title shown by
the console and the icon (16x16 pixels, 16 colours, up to 3 frames).
"""

from __future__ import annotations

import struct
import unicodedata
from dataclasses import dataclass

from .errors import SaveFormatError

BLOCK_SIZE = 8 * 1024
MAX_BLOCKS = 15
FILENAME_MAX = 20
ICON_SIZE = 16

# Offsets inside the first block of a save (the title frame and icons).
_MAGIC = 0x00  # "SC"
_ICON_FLAG = 0x02
_BLOCK_COUNT = 0x03
_TITLE = 0x04
_TITLE_SIZE = 64
_PALETTE = 0x60
_ICON_FRAMES = 0x80
_ICON_FRAME_SIZE = 0x80

_FRAMES_BY_FLAG = {0x11: 1, 0x12: 2, 0x13: 3}

# Region prefix of the filename -> short region code.
REGIONS = {"BA": "US", "BE": "EU", "BI": "JP"}

RGBA = tuple[int, int, int, int]


def is_valid_filename(name: str) -> bool:
    """A card filename is up to 20 printable ASCII characters."""
    return 0 < len(name) <= FILENAME_MAX and all(32 < ord(ch) < 127 for ch in name)


def _decode_title(raw: bytes) -> str:
    """Decode a Shift-JIS title and turn full-width letters into normal ones."""
    raw = raw.split(b"\x00", 1)[0]
    text = raw.decode("cp932", errors="replace")
    return unicodedata.normalize("NFKC", text).strip()


def _rgba(colour: int) -> RGBA:
    """Convert a 15-bit PS1 colour (R in the low bits) to RGBA.

    Colour 0x0000 is transparent on the PS1.
    """
    if colour == 0:
        return (0, 0, 0, 0)
    r = colour & 0x1F
    g = (colour >> 5) & 0x1F
    b = (colour >> 10) & 0x1F
    return ((r << 3) | (r >> 2), (g << 3) | (g >> 2), (b << 3) | (b >> 2), 255)


@dataclass
class Save:
    """One save: its card filename and its data blocks."""

    filename: str
    data: bytes
    comment: str = ""

    def __post_init__(self) -> None:
        if not is_valid_filename(self.filename):
            raise SaveFormatError(
                f"Invalid save filename: {self.filename!r}", filename=self.filename
            )
        if len(self.data) == 0 or len(self.data) % BLOCK_SIZE:
            raise SaveFormatError(
                "Save data must be a whole number of 8 KB blocks",
                size=len(self.data),
            )
        if len(self.data) // BLOCK_SIZE > MAX_BLOCKS:
            raise SaveFormatError("A save cannot be larger than 15 blocks")
        self.data = bytes(self.data)

    # -- size --------------------------------------------------------------
    @property
    def block_count(self) -> int:
        return len(self.data) // BLOCK_SIZE

    def block(self, index: int) -> bytes:
        return self.data[index * BLOCK_SIZE : (index + 1) * BLOCK_SIZE]

    # -- identity ----------------------------------------------------------
    @property
    def region(self) -> str | None:
        """``US``, ``EU`` or ``JP`` from the filename prefix, if known."""
        return REGIONS.get(self.filename[:2])

    @property
    def product_code(self) -> str:
        """The game's product code, e.g. ``SLUS-00594``."""
        return self.filename[2:12]

    @property
    def identifier(self) -> str:
        """The part of the filename the game chose for this save."""
        return self.filename[12:]

    # -- title frame -------------------------------------------------------
    @property
    def has_title_frame(self) -> bool:
        return self.data[:2] in (b"SC", b"sc")

    @property
    def title(self) -> str:
        if not self.has_title_frame:
            return ""
        return _decode_title(self.data[_TITLE : _TITLE + _TITLE_SIZE])

    @property
    def icon_frame_count(self) -> int:
        return _FRAMES_BY_FLAG.get(self.data[_ICON_FLAG], 1)

    def icon_palette(self) -> list[RGBA]:
        return [
            _rgba(struct.unpack_from("<H", self.data, _PALETTE + 2 * i)[0])
            for i in range(16)
        ]

    def icon_frames(self) -> list[list[RGBA]]:
        """Return each icon frame as 256 RGBA pixels, row by row."""
        if not self.has_title_frame:
            return []
        palette = self.icon_palette()
        frames: list[list[RGBA]] = []
        for f in range(self.icon_frame_count):
            start = _ICON_FRAMES + f * _ICON_FRAME_SIZE
            pixels: list[RGBA] = []
            for byte in self.data[start : start + _ICON_FRAME_SIZE]:
                pixels.append(palette[byte & 0x0F])  # left pixel: low nibble
                pixels.append(palette[byte >> 4])
            frames.append(pixels)
        return frames

    def same_content(self, other: "Save") -> bool:
        return self.filename == other.filename and self.data == other.data
