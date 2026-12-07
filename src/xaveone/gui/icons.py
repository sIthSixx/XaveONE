# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Small line icons drawn for XaveONE (24x24 SVG, stroke only).

They are tinted at runtime, so one drawing serves every colour of the theme.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QByteArray, QRectF, Qt
from PySide6.QtGui import QIcon, QImage, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer

_PATHS = {
    "arrow_right": '<path d="M4 12h15M13 6l6 6-6 6"/>',
    "arrow_left": '<path d="M20 12H5M11 6l-6 6 6 6"/>',
    "eject": '<path d="M12 5l7 8H5z"/><path d="M5 18h14"/>',
    "backup": '<path d="M4 12a8 8 0 1 0 2.4-5.7"/><path d="M4 4v4h4"/><path d="M12 8v4l3 2"/>',
    "folder": '<path d="M3 7a2 2 0 0 1 2-2h4l2 2h8a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "plus": '<path d="M12 5v14M5 12h14"/>',
    "edit": '<path d="M4 20h4L19 9l-4-4L4 16z"/><path d="M13 7l4 4"/>',
    "trash": '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/>',
    "restore": '<path d="M9 14L4 9l5-5"/><path d="M4 9h10a6 6 0 0 1 0 12h-3"/>',
    "export": '<path d="M12 15V3M7 8l5-5 5 5"/><path d="M5 13v6a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2v-6"/>',
    "refresh": '<path d="M20 11a8 8 0 0 0-14.3-4.6L4 8"/><path d="M4 4v4h4"/>'
               '<path d="M4 13a8 8 0 0 0 14.3 4.6L20 16"/><path d="M20 20v-4h-4"/>',
    "more": '<circle cx="5" cy="12" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="19" cy="12" r="1.2"/>',
    "download": '<path d="M12 3v12M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    "info": '<circle cx="12" cy="12" r="9"/><path d="M12 11v6M12 7.5v.5"/>',
    "card": '<path d="M7 3h7l4 4v13a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/>'
            '<path d="M9 17v2M12 17v2M15 17v2"/>',
    "usb": '<path d="M12 3v14"/><circle cx="12" cy="19" r="2"/><path d="M12 13l-4-3V7M12 10l4-3V5"/>',
    "file": '<path d="M7 3h7l5 5v12a1 1 0 0 1-1 1H7a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1z"/><path d="M14 3v5h5"/>',
    "game": '<path d="M7 9h10a4 4 0 0 1 4 4v1a3 3 0 0 1-5.4 1.8L14.5 14h-5l-1.1 1.8A3 3 0 0 1 3 14v-1'
            'a4 4 0 0 1 4-4z"/><path d="M8 11v3M6.5 12.5h3"/>',
    "library": '<path d="M5 4v16M10 4v16"/><path d="M14 5l4 15"/>',
    "check": '<path d="M5 12l5 5 9-10"/>',
    "close": '<path d="M6 6l12 12M18 6L6 18"/>',
    "warning": '<path d="M12 4l9 16H3z"/><path d="M12 10v4M12 17v.5"/>',
    "globe": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
}


def _svg(name: str, colour: str, width: float) -> bytes:
    body = _PATHS[name]
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" '
            f'stroke="{colour}" stroke-width="{width}" stroke-linecap="round" '
            f'stroke-linejoin="round">{body}</svg>').encode()


@lru_cache(maxsize=256)
def pixmap(name: str, colour: str, size: int = 18, width: float = 1.8) -> QPixmap:
    renderer = QSvgRenderer(QByteArray(_svg(name, colour, width)))
    image = QImage(size * 2, size * 2, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    painter.setRenderHint(QPainter.Antialiasing)
    renderer.render(painter, QRectF(0, 0, size * 2, size * 2))
    painter.end()
    result = QPixmap.fromImage(image)
    result.setDevicePixelRatio(2.0)
    return result


def icon(name: str, colour: str, disabled: str | None = None, size: int = 18) -> QIcon:
    result = QIcon()
    result.addPixmap(pixmap(name, colour, size), QIcon.Normal)
    result.addPixmap(pixmap(name, colour, size), QIcon.Active)
    if disabled:
        result.addPixmap(pixmap(name, disabled, size), QIcon.Disabled)
    return result


def app_icon() -> QIcon:
    """The XaveONE icon (window, taskbar, dialogs)."""
    path = Path(__file__).resolve().parent / "resources" / "xaveone.png"
    if not path.exists():
        return QIcon()
    source = QPixmap(str(path))
    result = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        result.addPixmap(source.scaled(size, size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
    return result
