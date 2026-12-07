# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find emulator memory cards on this PC.

Each emulator keeps its cards in a known folder. We look in the usual
places, plus any folder the user added, and keep only files whose content
is really a memory card (the extension is never trusted).
"""

from __future__ import annotations

import os
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from ..core.card import CARD_SIZE
from ..core.formats import Kind, detect
from ..core.save import BLOCK_SIZE

_MAX_CARD_FILE = CARD_SIZE + 0x1000  # largest container we accept (GME)
# GME files downloaded from the internet are often cut short, so smaller
# files are read too; the content decides what they are.
_MIN_CARD_FILE = 2 * BLOCK_SIZE
_MAX_FILES_PER_FOLDER = 400


@dataclass(frozen=True)
class EmulatorCard:
    emulator: str
    path: Path

    @property
    def label(self) -> str:
        return self.path.name


@dataclass(frozen=True)
class EmulatorInfo:
    name: str
    processes: tuple[str, ...]  # lowercase executable names


EMULATORS = {
    "duckstation": EmulatorInfo("DuckStation", ("duckstation-qt-x64-releaseltcg.exe",
                                                "duckstation-qt.exe", "duckstation.exe")),
    "epsxe": EmulatorInfo("ePSXe", ("epsxe.exe",)),
    "retroarch": EmulatorInfo("RetroArch", ("retroarch.exe",)),
    "pcsx-redux": EmulatorInfo("PCSX-Redux", ("pcsx-redux.exe",)),
    "custom": EmulatorInfo("", ()),
}


def _env_path(name: str) -> Path | None:
    value = os.environ.get(name)
    return Path(value) if value else None


def default_folders() -> list[tuple[str, Path]]:
    """Usual card folders for each emulator on this system."""
    home = Path.home()
    found: list[tuple[str, Path]] = []
    docs = home / "Documents"
    appdata = _env_path("APPDATA")
    local = _env_path("LOCALAPPDATA")
    found.append(("duckstation", docs / "DuckStation" / "memcards"))
    if local:
        found.append(("duckstation", local / "DuckStation" / "memcards"))
    if appdata:
        found.append(("duckstation", appdata / "DuckStation" / "memcards"))
        found.append(("retroarch", appdata / "RetroArch" / "saves"))
        found.append(("pcsx-redux", appdata / "pcsx-redux" / "memcards"))
    found.append(("duckstation", home / ".local" / "share" / "duckstation" / "memcards"))
    found.append(("retroarch", home / ".config" / "retroarch" / "saves"))
    for drive in ("C:\\",):
        base = Path(drive)
        for name in ("ePSXe", "ePSXe205", "Program Files (x86)/ePSXe", "Games/ePSXe"):
            found.append(("epsxe", base / name / "memcards"))
        for name in ("RetroArch-Win64", "RetroArch", "Program Files/RetroArch"):
            found.append(("retroarch", base / name / "saves"))
    return found


def guess_emulator(folder: Path) -> str:
    """Guess which emulator a user-added folder belongs to."""
    text = str(folder).lower()
    for key in ("duckstation", "epsxe", "retroarch", "pcsx-redux"):
        if key.replace("-", "") in text.replace("-", ""):
            return key
    for exe in folder.parent.glob("*.exe") if folder.parent.exists() else []:
        name = exe.name.lower()
        for key, info in EMULATORS.items():
            if name in info.processes:
                return key
    return "custom"


def candidate_folders(folder: Path) -> list[Path]:
    """A user may pick the emulator folder or its card folder: try both."""
    options = [folder]
    for sub in ("memcards", "memcard", "saves", "cards"):
        if (folder / sub).is_dir():
            options.append(folder / sub)
    return options


def scan_folder(emulator: str, folder: Path) -> list[EmulatorCard]:
    cards: list[EmulatorCard] = []
    if not folder.is_dir():
        return cards
    try:
        entries = sorted(folder.iterdir())[:_MAX_FILES_PER_FOLDER]
    except OSError:
        return cards
    for item in entries:
        try:
            if not item.is_file() or not _MIN_CARD_FILE <= item.stat().st_size <= _MAX_CARD_FILE:
                continue
            with open(item, "rb") as handle:
                data = handle.read(_MAX_CARD_FILE + 1)
        except OSError:
            continue
        found = detect(data)
        if found is not None and found.kind is Kind.CARD:
            cards.append(EmulatorCard(emulator, item))
    return cards


def find_emulator_cards(extra_folders: list[str] | None = None) -> list[EmulatorCard]:
    seen: set[Path] = set()
    cards: list[EmulatorCard] = []
    folders = list(default_folders())
    for extra in extra_folders or []:
        path = Path(extra)
        for option in candidate_folders(path):
            folders.append((guess_emulator(path), option))
    for emulator, folder in folders:
        for card in scan_folder(emulator, folder):
            key = card.path.resolve()
            if key not in seen:
                seen.add(key)
                cards.append(card)
    return cards


def emulator_name(key: str) -> str:
    """Display name of an emulator; "" for a folder the user added by hand."""
    info = EMULATORS.get(key)
    if info is None:
        return key
    return info.name


def running_emulators() -> list[str]:
    """Names of emulators that are open right now (Windows only)."""
    if sys.platform != "win32":
        return []
    try:
        output = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"], capture_output=True, text=True,
            timeout=5, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        ).stdout.lower()
    except (OSError, subprocess.SubprocessError):
        return []
    running = []
    for key, info in EMULATORS.items():
        if any(f'"{exe}"' in output for exe in info.processes):
            running.append(key)
    return running
