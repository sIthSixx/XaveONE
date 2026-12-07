# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Recognise and convert memory card and save files.

Files are recognised by their content, never by their extension: a
``.MCR``, ``.mcd`` or ``.srm`` with the same bytes is the same card.

Everything goes through the in-memory model (:class:`MemoryCard` for
whole cards, :class:`Save` for single saves), so any supported format can
be turned into any other.
"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from enum import Enum
from pathlib import Path

from .card import CARD_SIZE, FRAME_SIZE, NO_NEXT, BlockState, MemoryCard, xor_checksum
from .errors import NotSupportedYetError, SaveFormatError, UnknownFormatError
from .save import BLOCK_SIZE, FILENAME_MAX, Save, is_valid_filename


class Kind(Enum):
    CARD = "card"
    SAVE = "save"


class CardFormat(Enum):
    RAW = "raw"  # .mcr .mcd .bin .mc .srm .vm1 .vmc .ddf .mci .ps .psm
    GME = "gme"  # DexDrive
    VGS = "vgs"  # VGS / Bleem (.mem .vgs)
    VMP = "vmp"  # PSP / PS Vita (signed)


class SaveFormat(Enum):
    MCS = "mcs"  # .mcs .ps1
    PSX = "psx"  # Action Replay / GameShark / Xploder / Caetla (.psx .mcb .mcx .pda)
    RAW = "raw"  # bare save named after its card filename
    PSV = "psv"  # PS3 (signed)


@dataclass(frozen=True)
class FormatInfo:
    kind: Kind
    format: CardFormat | SaveFormat
    extensions: tuple[str, ...]
    readable: bool
    writable: bool


FORMATS: dict[CardFormat | SaveFormat, FormatInfo] = {
    CardFormat.RAW: FormatInfo(Kind.CARD, CardFormat.RAW,
                               (".mcr", ".mcd", ".bin", ".mc", ".srm", ".vm1", ".vmc", ".ddf", ".mci", ".ps", ".psm"),
                               True, True),
    CardFormat.GME: FormatInfo(Kind.CARD, CardFormat.GME, (".gme",), True, True),
    CardFormat.VGS: FormatInfo(Kind.CARD, CardFormat.VGS, (".vgs", ".mem"), True, True),
    CardFormat.VMP: FormatInfo(Kind.CARD, CardFormat.VMP, (".vmp",), True, False),
    SaveFormat.MCS: FormatInfo(Kind.SAVE, SaveFormat.MCS, (".mcs", ".ps1"), True, True),
    SaveFormat.PSX: FormatInfo(Kind.SAVE, SaveFormat.PSX, (".psx", ".mcb", ".mcx", ".pda"), True, True),
    SaveFormat.RAW: FormatInfo(Kind.SAVE, SaveFormat.RAW, ("",), True, True),
    SaveFormat.PSV: FormatInfo(Kind.SAVE, SaveFormat.PSV, (".psv",), True, False),
}

# -- container layouts -------------------------------------------------------
_GME_MAGIC = b"123-456-STD"
_GME_HEADER = 0xF40
_GME_COMMENTS = 0x40
_GME_COMMENT_SIZE = 0x100
_VGS_MAGIC = b"VgsM"
_VGS_HEADER = 0x40
_VMP_MAGIC = b"PMV"  # at offset 1
_VMP_HEADER = 0x80
_PSV_MAGIC = b"VSP"  # at offset 1
_PSV_HEADER = 0x84
_PSV_TYPE = 0x3C
_PSV_FILENAME = 0x64
_PSX_HEADER = 0x36
_PSX_TITLE = 0x15
_MCS_HEADER = FRAME_SIZE


@dataclass(frozen=True)
class Detection:
    kind: Kind
    format: CardFormat | SaveFormat


def detect(data: bytes) -> Detection | None:
    """Work out what a file is from its bytes alone."""
    size = len(data)
    if data.startswith(_GME_MAGIC) and size >= _GME_HEADER + CARD_SIZE:
        return Detection(Kind.CARD, CardFormat.GME)
    if (data.startswith(_GME_MAGIC) and size > _GME_HEADER + BLOCK_SIZE
            and (size - _GME_HEADER) % BLOCK_SIZE == 0
            and data[_GME_HEADER:_GME_HEADER + 2] == b"MC"):
        return Detection(Kind.CARD, CardFormat.GME)  # GME cut short (seen in downloads)
    if size == _GME_HEADER + CARD_SIZE and data[_GME_HEADER:_GME_HEADER + 2] == b"MC":
        return Detection(Kind.CARD, CardFormat.GME)  # GME with a damaged header
    if data.startswith(_VGS_MAGIC) and size >= _VGS_HEADER + CARD_SIZE:
        return Detection(Kind.CARD, CardFormat.VGS)
    if data[1:4] == _VMP_MAGIC and size >= _VMP_HEADER + CARD_SIZE:
        return Detection(Kind.CARD, CardFormat.VMP)
    if size == CARD_SIZE and data[:2] == b"MC":
        return Detection(Kind.CARD, CardFormat.RAW)
    if data[1:4] == _PSV_MAGIC and size > _PSV_HEADER and data[_PSV_TYPE] == 1:
        return Detection(Kind.SAVE, SaveFormat.PSV)
    if (size > _MCS_HEADER and data[0] == BlockState.FIRST
            and (size - _MCS_HEADER) % BLOCK_SIZE == 0):
        return Detection(Kind.SAVE, SaveFormat.MCS)
    if (size >= _PSX_HEADER + BLOCK_SIZE and data[_PSX_HEADER:_PSX_HEADER + 2] in (b"SC", b"sc")
            and (size - _PSX_HEADER) % BLOCK_SIZE == 0):
        return Detection(Kind.SAVE, SaveFormat.PSX)
    if size and size % BLOCK_SIZE == 0 and data[:2] in (b"SC", b"sc"):
        return Detection(Kind.SAVE, SaveFormat.RAW)
    return None


# -- cards -------------------------------------------------------------------
def read_card(data: bytes) -> tuple[MemoryCard, CardFormat]:
    found = detect(data)
    if found is None or found.kind is not Kind.CARD:
        raise UnknownFormatError("This file is not a memory card XaveONE knows")
    fmt = found.format
    assert isinstance(fmt, CardFormat)
    if fmt is CardFormat.RAW:
        return MemoryCard(data[:CARD_SIZE]), fmt
    if fmt is CardFormat.GME:
        body = data[_GME_HEADER:_GME_HEADER + CARD_SIZE]
        missing = (CARD_SIZE - len(body)) // BLOCK_SIZE
        card = MemoryCard(body + bytes(CARD_SIZE - len(body)))
        card.missing_blocks = missing
        if data.startswith(_GME_MAGIC):
            for slot in range(15):
                start = _GME_COMMENTS + slot * _GME_COMMENT_SIZE
                text = data[start:start + _GME_COMMENT_SIZE].split(b"\x00", 1)[0]
                if text:
                    card.comments[slot] = text.decode("cp1252", errors="replace")
        return card, fmt
    if fmt is CardFormat.VGS:
        return MemoryCard(data[_VGS_HEADER:_VGS_HEADER + CARD_SIZE]), fmt
    return MemoryCard(data[_VMP_HEADER:_VMP_HEADER + CARD_SIZE]), fmt


def _gme_header(card: MemoryCard) -> bytes:
    raw = card.to_bytes()
    header = bytearray(_GME_HEADER)
    header[0:len(_GME_MAGIC)] = _GME_MAGIC
    header[18] = 1
    header[20] = 1
    # First byte and "next" low byte of each of the 16 directory frames
    # (the card header frame followed by the 15 entries).
    for frame in range(16):
        header[21 + frame] = raw[frame * FRAME_SIZE]
        header[37 + frame] = raw[frame * FRAME_SIZE + 8]
    for slot, text in card.comments.items():
        encoded = text.encode("cp1252", errors="replace")[: _GME_COMMENT_SIZE - 1]
        start = _GME_COMMENTS + slot * _GME_COMMENT_SIZE
        header[start:start + len(encoded)] = encoded
    return bytes(header)


def _vgs_header() -> bytes:
    header = bytearray(_VGS_HEADER)
    header[0:4] = _VGS_MAGIC
    header[4] = 1
    header[8] = 1
    header[12] = 1
    header[17] = 2
    return bytes(header)


def write_card(card: MemoryCard, fmt: CardFormat) -> bytes:
    if fmt is CardFormat.RAW:
        return card.to_bytes()
    if fmt is CardFormat.GME:
        return _gme_header(card) + card.to_bytes()
    if fmt is CardFormat.VGS:
        return _vgs_header() + card.to_bytes()
    raise NotSupportedYetError(
        "Writing PSP/Vita cards needs a signature; it arrives later in 1.0",
        format=fmt.value,
    )


# -- single saves ------------------------------------------------------------
def _name_from_bytes(raw: bytes) -> str:
    return raw.split(b"\x00", 1)[0].decode("ascii", errors="replace").strip()


def _name_from_path(path: str | None) -> str:
    if not path:
        return ""
    return Path(path).stem if Path(path).suffix.lower() in (".bin", ".sav") else Path(path).name


def read_save(data: bytes, path: str | None = None) -> tuple[Save, SaveFormat]:
    found = detect(data)
    if found is None or found.kind is not Kind.SAVE:
        raise UnknownFormatError("This file is not a save XaveONE knows")
    fmt = found.format
    assert isinstance(fmt, SaveFormat)
    if fmt is SaveFormat.MCS:
        name = _name_from_bytes(data[0x0A:0x0A + 21])
        body = data[_MCS_HEADER:]
    elif fmt is SaveFormat.PSX:
        name = _name_from_bytes(data[0:_PSX_TITLE])
        body = data[_PSX_HEADER:]
    elif fmt is SaveFormat.PSV:
        name = _name_from_bytes(data[_PSV_FILENAME:_PSV_FILENAME + 20])
        body = data[_PSV_HEADER:]
        body = body[: len(body) - len(body) % BLOCK_SIZE]
    else:
        name = _name_from_path(path)
        body = data
    name = name[:FILENAME_MAX]
    if not is_valid_filename(name):
        raise SaveFormatError(
            "The save has no valid card filename", filename=name, format=fmt.value
        )
    return Save(filename=name, data=body), fmt


def _directory_frame(save: Save) -> bytes:
    frame = bytearray(FRAME_SIZE)
    struct.pack_into("<IIH", frame, 0, BlockState.FIRST, len(save.data), NO_NEXT)
    name = save.filename.encode("ascii")
    frame[0x0A:0x0A + len(name)] = name
    frame[FRAME_SIZE - 1] = xor_checksum(frame)
    return bytes(frame)


def write_save(save: Save, fmt: SaveFormat) -> bytes:
    if fmt is SaveFormat.MCS:
        return _directory_frame(save) + save.data
    if fmt is SaveFormat.RAW:
        return save.data
    if fmt is SaveFormat.PSX:
        header = bytearray(_PSX_HEADER)
        name = save.filename.encode("ascii")
        header[0:len(name)] = name
        title = save.title.encode("ascii", errors="replace")[: _PSX_HEADER - _PSX_TITLE - 1]
        header[_PSX_TITLE:_PSX_TITLE + len(title)] = title
        return bytes(header) + save.data
    raise NotSupportedYetError(
        "Writing PS3 saves needs a signature; it arrives later in 1.0",
        format=fmt.value,
    )


_UNSAFE = set('<>:"/\\|?*')


def safe_file_stem(name: str) -> str:
    return "".join("_" if ch in _UNSAFE or ord(ch) < 32 else ch for ch in name).strip() or "save"


def suggested_filename(save: Save, fmt: SaveFormat) -> str:
    stem = safe_file_stem(save.filename)
    if fmt is SaveFormat.RAW:
        return stem
    return f"{stem}.{fmt.value}"


# -- convenience ----------------------------------------------------------------
@dataclass
class Opened:
    """What :func:`open_file` found: a whole card or a single save."""

    path: Path
    kind: Kind
    format: CardFormat | SaveFormat
    card: MemoryCard | None = None
    save: Save | None = None


# Biggest file that can be a card or a save: a 15-block save in a PS3 .psv
# or a card with a header. Anything larger is not read into memory.
MAX_FILE_SIZE = 256 * 1024


def open_file(path: str | Path) -> Opened:
    path = Path(path)
    if path.stat().st_size > MAX_FILE_SIZE:
        raise UnknownFormatError(f"{path.name} is not a format XaveONE knows", path=str(path))
    data = path.read_bytes()
    found = detect(data)
    if found is None:
        raise UnknownFormatError(f"{path.name} is not a format XaveONE knows", path=str(path))
    if found.kind is Kind.CARD:
        card, fmt = read_card(data)
        return Opened(path, Kind.CARD, fmt, card=card)
    save, sfmt = read_save(data, str(path))
    return Opened(path, Kind.SAVE, sfmt, save=save)
