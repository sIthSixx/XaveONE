# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""My collection: a copy of every save that passed through XaveONE.

Saves are kept as ``.mcs`` files on the PC, one per distinct content, so
older versions of the same game save are kept too.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from ..core.formats import SaveFormat, read_save, safe_file_stem, write_save
from ..core.save import Save
from .storage import app_data_dir


@dataclass(frozen=True)
class CollectionItem:
    path: Path
    save: Save
    added: datetime


class Collection:
    def __init__(self, root: Path | None = None) -> None:
        self.root = Path(root) if root else app_data_dir() / "collection"

    def _path_for(self, save: Save) -> Path:
        digest = hashlib.sha256(save.data).hexdigest()[:10]
        return self.root / f"{safe_file_stem(save.filename)}__{digest}.mcs"

    def add(self, save: Save) -> Path:
        path = self._path_for(save)
        if not path.exists():
            self.root.mkdir(parents=True, exist_ok=True)
            path.write_bytes(write_save(save, SaveFormat.MCS))
        return path

    def add_many(self, saves: list[Save]) -> None:
        for save in saves:
            self.add(save)

    def items(self) -> list[CollectionItem]:
        found: list[CollectionItem] = []
        if not self.root.is_dir():
            return found
        for path in self.root.glob("*.mcs"):
            try:
                save, _ = read_save(path.read_bytes(), str(path))
            except Exception:
                continue
            found.append(CollectionItem(path, save, datetime.fromtimestamp(path.stat().st_mtime)))
        found.sort(key=lambda item: item.added, reverse=True)
        return found
