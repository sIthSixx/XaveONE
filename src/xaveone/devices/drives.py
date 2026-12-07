# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Find memory cards plugged in over USB and eject them safely."""

from __future__ import annotations

import os
import string
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from .multicard import MultiCardDevice


@dataclass(frozen=True)
class Drive:
    root: Path
    label: str
    key: str  # stable id: volume serial when available, else the path


def _windows_drives() -> list[Drive]:
    import ctypes

    kernel = ctypes.windll.kernel32
    kernel.SetErrorMode(0x0001)  # no "insert a disk" pop-ups for empty readers
    mask = kernel.GetLogicalDrives()
    drives: list[Drive] = []
    for index, letter in enumerate(string.ascii_uppercase):
        if not mask & (1 << index):
            continue
        root = f"{letter}:\\"
        if kernel.GetDriveTypeW(root) != 2:  # DRIVE_REMOVABLE
            continue
        name = ctypes.create_unicode_buffer(261)
        serial = ctypes.c_uint32()
        ok = kernel.GetVolumeInformationW(
            root, name, 261, ctypes.byref(serial), None, None, None, 0
        )
        if not ok:
            continue
        drives.append(Drive(Path(root), name.value, f"vol-{serial.value:08X}"))
    return drives


def _posix_drives() -> list[Drive]:
    drives: list[Drive] = []
    user = os.environ.get("USER", "")
    for base in (Path("/Volumes"), Path("/media") / user, Path("/run/media") / user):
        if not base.is_dir():
            continue
        for item in base.iterdir():
            if item.is_dir():
                drives.append(Drive(item, item.name, f"path-{item}"))
    return drives


def removable_drives() -> list[Drive]:
    try:
        return _windows_drives() if sys.platform == "win32" else _posix_drives()
    except Exception:
        return []


def find_memory_cards() -> list[Drive]:
    """Removable drives that hold N.MCR cards (BitFunx, PicoMemcard+…)."""
    found = []
    for drive in removable_drives():
        try:
            if MultiCardDevice.looks_like(drive.root):
                found.append(drive)
        except OSError:
            continue
    return found


def folder_key(path: Path) -> str:
    for drive in removable_drives():
        if Path(path).resolve() == drive.root.resolve():
            return drive.key
    return f"path-{Path(path).resolve()}"


def eject(drive_root: Path) -> bool:
    """Ask the system to eject the drive. True if it seems to have worked."""
    if sys.platform == "win32":
        letter = str(drive_root)[:2]
        script = (
            "$s=New-Object -ComObject Shell.Application;"
            f"$s.Namespace(17).ParseName('{letter}').InvokeVerb('Eject')"
        )
        try:
            subprocess.run(
                ["powershell", "-NoProfile", "-Command", script],
                capture_output=True, timeout=20,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            return False
        return not Path(drive_root).exists()
    command = ["diskutil", "eject", str(drive_root)] if sys.platform == "darwin" \
        else ["udisksctl", "unmount", "-b", str(drive_root)]
    try:
        return subprocess.run(command, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False
