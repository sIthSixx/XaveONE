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


# Vendor ids some memory cards report over USB -> name shown to the user.
_KNOWN_VENDORS = {
    "PICOMC": "PicoMemcard+",  # BitFunx PSxMemCard and other PicoMemcard+ based cards
}


def drive_brand(drive_root: Path) -> str:
    """Brand the USB device reports for this drive ("" if it says nothing).

    The BitFunx PSxMemCard reports vendor "PICOMC" (PicoMemcard+ firmware).
    Its USB serial number is the same on every unit, so XaveONE recognises a
    card by its volume serial number instead.
    """
    if sys.platform != "win32":
        return ""
    try:
        from . import _win_eject
        device_id = _win_eject.disk_id(str(drive_root)[:2])
    except Exception:
        return ""
    return brand_from_device_id(device_id)


def brand_from_device_id(device_id: str) -> str:
    """Brand from a Windows disk id; "" when it says nothing useful."""
    # USBSTOR\DISK&VEN_PICOMC&PROD_MASS_STORAGE&REV_1.0\<instance>
    parts = device_id.split("\\")
    fields: dict[str, str] = {}
    if len(parts) >= 2:
        for part in parts[1].split("&"):
            key, _, value = part.partition("_")
            fields[key] = value
    vendor = fields.get("VEN", "").strip()
    if not vendor:
        return ""
    if vendor.upper() in _KNOWN_VENDORS:
        return _KNOWN_VENDORS[vendor.upper()]
    product = fields.get("PROD", "").replace("_", " ").strip()
    return f"{vendor} {product}".strip().title()


def folder_key(path: Path) -> str:
    for drive in removable_drives():
        if Path(path).resolve() == drive.root.resolve():
            return drive.key
    return f"path-{Path(path).resolve()}"


@dataclass(frozen=True)
class EjectResult:
    ok: bool
    # Why Windows refused, when it says: "open_files" (a program still has a
    # file open on the card), "busy", or "" when unknown.
    reason: str = ""
    # Name Windows gave for what blocked it (a program or device), if any.
    blocker: str = ""


def eject(drive_root: Path) -> EjectResult:
    """Safely remove the drive, like "Safely Remove Hardware" in the tray.

    Everything waiting to be written is flushed first. The call blocks for a
    few seconds at most, so the interface runs it outside the main thread.
    """
    if sys.platform == "win32":
        try:
            from . import _win_eject
            return _win_eject.eject(str(drive_root)[:2])
        except Exception as error:  # pragma: no cover - depends on the PC
            return EjectResult(False, "", str(error))
    command = ["diskutil", "eject", str(drive_root)] if sys.platform == "darwin" \
        else ["udisksctl", "unmount", "-b", str(drive_root)]
    try:
        ok = subprocess.run(command, capture_output=True, timeout=20).returncode == 0
    except (OSError, subprocess.SubprocessError):
        ok = False
    return EjectResult(ok)
