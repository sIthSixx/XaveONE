# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""User settings kept on the PC (never on the memory card)."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .storage import app_data_dir


@dataclass
class Settings:
    language: str = ""  # "" = follow the system
    emulator_folders: list[str] = field(default_factory=list)
    # device key -> friendly name of the device
    device_names: dict[str, str] = field(default_factory=dict)
    # device key -> {card number (as text) -> friendly name}
    card_names: dict[str, dict[str, str]] = field(default_factory=dict)
    last_folder: str = ""
    check_updates: bool = True
    card_3d: bool = True  # the memory card turning in the detail panel

    # -- names ---------------------------------------------------------------
    def card_name(self, device: str, number: int) -> str:
        return self.card_names.get(device, {}).get(str(number), "")

    def set_card_name(self, device: str, number: int, name: str) -> None:
        names = self.card_names.setdefault(device, {})
        if name.strip():
            names[str(number)] = name.strip()
        else:
            names.pop(str(number), None)


def settings_path() -> Path:
    return app_data_dir() / "settings.json"


def load_settings(path: Path | None = None) -> Settings:
    path = path or settings_path()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return Settings()
    known = {k: v for k, v in data.items() if k in Settings.__dataclass_fields__}
    try:
        return Settings(**known)
    except TypeError:
        return Settings()


def save_settings(settings: Settings, path: Path | None = None) -> None:
    path = path or settings_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(asdict(settings), indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
