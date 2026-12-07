# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Safe writing and backups.

Rule: XaveONE never loses a save. Before a file is replaced, the old
version is copied to the backup folder on the PC; the new version is
written to a temporary file, checked, and only then put in place; finally
it is read back and compared again.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..core.errors import WriteVerifyError

APP_NAME = "XaveONE"
_TMP_SUFFIX = ".xaveone-tmp"


def app_data_dir() -> Path:
    """Where XaveONE keeps its own files on this PC (never on the card)."""
    override = os.environ.get("XAVEONE_DATA_DIR")
    if override:
        return Path(override)
    portable = portable_data_dir()
    if portable is not None:
        return portable
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / APP_NAME


def portable_data_dir() -> Path | None:
    """Data folder of the portable copy (``portable.txt`` next to the .exe)."""
    if not getattr(sys, "frozen", False):
        return None
    folder = Path(sys.executable).parent
    if (folder / "portable.txt").exists():
        return folder / f"{APP_NAME}-data"
    return None


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Backup:
    original: Path
    copy: Path
    created: datetime


class BackupStore:
    """Timestamped copies of every file XaveONE is about to change."""

    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else app_data_dir() / "backups"

    def backup(self, path: Path, label: str = "") -> Backup | None:
        path = Path(path)
        if not path.exists():
            return None
        now = datetime.now()
        folder = self.root / now.strftime("%Y-%m-%d_%H-%M-%S_%f")
        if label:
            folder = folder.with_name(f"{folder.name}_{_clean(label)}")
        folder.mkdir(parents=True, exist_ok=True)
        copy = folder / path.name
        shutil.copy2(path, copy)
        (folder / "origin.txt").write_text(str(path.resolve()), encoding="utf-8")
        return Backup(path, copy, now)

    def list(self) -> list[Backup]:
        items: list[Backup] = []
        if not self.root.exists():
            return items
        for folder in sorted(self.root.iterdir(), reverse=True):
            origin = folder / "origin.txt"
            if not origin.exists():
                continue
            original = Path(origin.read_text(encoding="utf-8").strip())
            for file in folder.iterdir():
                if file.name != "origin.txt":
                    created = datetime.fromtimestamp(file.stat().st_mtime)
                    items.append(Backup(original, file, created))
        return items


def _clean(label: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)[:40]


@dataclass(frozen=True)
class WriteResult:
    path: Path
    backup: Backup | None
    digest: str


def safe_write(path: Path, data: bytes, backups: BackupStore | None,
               label: str = "") -> WriteResult:
    """Replace ``path`` with ``data`` without ever leaving a half-written file."""
    path = Path(path)
    backup = backups.backup(path, label) if backups is not None else None
    tmp = path.with_name(path.name + _TMP_SUFFIX)
    expected = sha256(data)
    try:
        with open(tmp, "wb") as handle:
            handle.write(data)
            handle.flush()
            os.fsync(handle.fileno())
        if sha256(tmp.read_bytes()) != expected:
            raise WriteVerifyError("The temporary copy did not match", path=str(path))
        os.replace(tmp, path)
    finally:
        if tmp.exists():
            tmp.unlink()
    if sha256(path.read_bytes()) != expected:
        raise WriteVerifyError(
            "The file was written but does not read back the same",
            path=str(path),
            backup=str(backup.copy) if backup else None,
        )
    return WriteResult(path, backup, expected)
