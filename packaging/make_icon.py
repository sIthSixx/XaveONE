# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Turn the app icon (a square PNG) into a Windows .ico with every size.

    python packaging/make_icon.py

Reads ``src/xaveone/gui/resources/xaveone.png`` and writes
``packaging/xaveone.ico`` (16 to 256 px), used for the .exe, the installer
and the taskbar. Needs Pillow (``pip install pillow``).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "src" / "xaveone" / "gui" / "resources" / "xaveone.png"
TARGET = ROOT / "packaging" / "xaveone.ico"
SIZES = [(16, 16), (20, 20), (24, 24), (32, 32), (40, 40), (48, 48), (64, 64), (128, 128), (256, 256)]


def main() -> None:
    image = Image.open(SOURCE).convert("RGBA")
    if image.width != image.height:
        side = max(image.size)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(image, ((side - image.width) // 2, (side - image.height) // 2))
        image = square
    image.save(TARGET, sizes=SIZES)
    print(f"{TARGET.name}: {len(SIZES)} sizes from {SOURCE.name} ({image.width}px)")


if __name__ == "__main__":
    main()
