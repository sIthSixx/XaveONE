# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Build synthetic saves for the tests (no third-party game data)."""

from __future__ import annotations

import struct

from xaveone.core.save import BLOCK_SIZE, Save


def make_save(filename: str = "BASLUS-00000TEST0", blocks: int = 1,
              title: str = "TEST SAVE", frames: int = 1, fill: int = 0) -> Save:
    data = bytearray(BLOCK_SIZE * blocks)
    data[0:2] = b"SC"
    data[2] = 0x10 + frames
    data[3] = blocks
    encoded = title.encode("cp932")
    data[4:4 + len(encoded)] = encoded
    # palette: colour 0 transparent, colour 1 pure red, colour 2 pure blue
    struct.pack_into("<H", data, 0x60 + 2, 0x001F)
    struct.pack_into("<H", data, 0x60 + 4, 0x7C00)
    # icon frame 0: first byte = left pixel colour 1, right pixel colour 2
    data[0x80] = 0x21
    for i in range(0x200, len(data)):
        data[i] = (i + fill) & 0xFF
    return Save(filename=filename, data=bytes(data))
