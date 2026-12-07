# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Fixes and new pieces of 0.7.0."""
import pytest

from helpers import make_save
from xaveone.core import MemoryCard, UnknownFormatError
from xaveone.core.formats import MAX_FILE_SIZE, open_file
from xaveone.devices.drives import brand_from_device_id
from xaveone.devices.multicard import MultiCardDevice
from xaveone.services import storage
from xaveone.services.emulators import emulator_name
from xaveone.services.transfer import Duplicate, plan_transfer


def test_plan_leaves_unreadable_cards_alone(tmp_path):
    root = tmp_path / "sd"
    root.mkdir()
    (root / "0.MCR").write_bytes(MemoryCard.blank().to_bytes())
    (root / "1.MCR").write_bytes(b"\xff" * len(MemoryCard.blank().to_bytes()))  # never formatted
    plan = plan_transfer(MultiCardDevice(root), [make_save()])
    assert plan.unreadable == [1]
    assert [p.card_number for p in plan.placements] == [0]


def test_replace_that_does_not_fit_goes_elsewhere(tmp_path):
    root = tmp_path / "sd"
    root.mkdir()
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001OLD", blocks=1))
    card.add_save(make_save("BASLUS-00002FILL", blocks=14, fill=3))
    (root / "0.MCR").write_bytes(card.to_bytes())
    bigger = make_save("BASLUS-00001OLD", blocks=3, fill=9)
    plan = plan_transfer(MultiCardDevice(root), [bigger], duplicate=Duplicate.REPLACE)
    assert len(plan.placements) == 1
    assert plan.placements[0].card_number == 1
    assert plan.placements[0].replaces is False
    assert plan.new_cards == [1]


def test_open_file_refuses_huge_files(tmp_path):
    big = tmp_path / "movie.mcr"
    big.write_bytes(b"\0" * (MAX_FILE_SIZE + 1))
    with pytest.raises(UnknownFormatError):
        open_file(big)


def test_custom_emulator_has_no_label():
    assert emulator_name("custom") == ""


@pytest.mark.parametrize("device_id, brand", [
    (r"USBSTOR\DISK&VEN_PICOMC&PROD_MASS_STORAGE&REV_1.0\7&2F7A4A29&0&123456789012&0", "PicoMemcard+"),
    (r"USBSTOR\DISK&VEN_ACME&PROD_CARD_READER&REV_1.00\X", "Acme Card Reader"),
    (r"USBSTOR\DISK&PROD_NOTHING\X", ""),
    ("", ""),
])
def test_brand_from_device_id(device_id, brand):
    assert brand_from_device_id(device_id) == brand


def test_portable_data_dir(tmp_path, monkeypatch):
    exe = tmp_path / "XaveONE.exe"
    exe.write_bytes(b"")
    monkeypatch.setattr(storage.sys, "frozen", True, raising=False)
    monkeypatch.setattr(storage.sys, "executable", str(exe))
    assert storage.portable_data_dir() is None
    (tmp_path / "portable.txt").write_text("", encoding="utf-8")
    assert storage.portable_data_dir() == tmp_path / "XaveONE-data"


def test_portable_data_dir_not_frozen():
    assert storage.portable_data_dir() is None
