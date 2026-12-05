# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from helpers import make_save
from xaveone.cli import main
from xaveone.core import CardFormat, MemoryCard, write_card
from xaveone.devices.multicard import MultiCardDevice
from xaveone.services.storage import BackupStore, safe_write
from xaveone.services.transfer import Duplicate, apply_transfer, plan_transfer


@pytest.fixture
def device(tmp_path):
    root = tmp_path / "sd"
    root.mkdir()
    card = MemoryCard.blank()
    card.add_save(make_save("BASCUS-94163FF7A", blocks=1))
    (root / "0.MCR").write_bytes(card.to_bytes())
    (root / "1.MCR").write_bytes(MemoryCard.blank().to_bytes())
    (root / "index.txt").write_text("keep me", encoding="utf-8")
    (root / "firmware.uf2").write_bytes(b"firmware")
    return MultiCardDevice(root)


@pytest.fixture
def backups(tmp_path):
    return BackupStore(tmp_path / "backups")


def test_shelf(device):
    assert MultiCardDevice.looks_like(device.root)
    assert [c.number for c in device.cards()] == [0, 1]
    assert device.next_number() == 2


def test_lowercase_and_gaps(tmp_path):
    root = tmp_path / "sd"
    root.mkdir()
    (root / "3.mcr").write_bytes(MemoryCard.blank().to_bytes())
    (root / "10.MCR").write_bytes(MemoryCard.blank().to_bytes())
    (root / "notes.mcr").write_bytes(b"x")
    dev = MultiCardDevice(root)
    assert [c.number for c in dev.cards()] == [3, 10]
    assert dev.next_number() == 11
    assert dev.card_path(3).name == "3.mcr"


def test_create_card(device, backups):
    shelf = device.create_card(backups)
    assert shelf.path.name == "2.MCR"
    assert device.load(2).free_blocks == 15


def test_fill_before_creating_new_cards(device, backups):
    saves = [make_save(f"BASLUS-0000{i}SAVE{i}", blocks=5, fill=i) for i in range(6)]
    plan = plan_transfer(device, saves)
    # card 0 has 14 free -> 2 saves; card 1 has 15 -> 3 saves; one more card
    assert [p.card_number for p in plan.placements] == [0, 0, 1, 1, 1, 2]
    assert plan.new_cards == [2]
    apply_transfer(device, plan, backups)
    assert len(device.load(0).saves()) == 3
    assert len(device.load(1).saves()) == 3
    assert len(device.load(2).saves()) == 1
    assert (device.root / "index.txt").read_text(encoding="utf-8") == "keep me"
    assert (device.root / "firmware.uf2").read_bytes() == b"firmware"


def test_preferred_card(device, backups):
    plan = plan_transfer(device, [make_save("BASLUS-00001AAAA")], preferred=1)
    assert plan.placements[0].card_number == 1


def test_duplicates(device, backups):
    same = make_save("BASCUS-94163FF7A", blocks=1)
    plan = plan_transfer(device, [same])
    assert plan.placements == [] and plan.skipped[0][1] == 0
    newer = make_save("BASCUS-94163FF7A", blocks=1, fill=5)
    plan = plan_transfer(device, [newer], duplicate=Duplicate.REPLACE)
    assert plan.placements[0].replaces
    apply_transfer(device, plan, backups)
    assert device.load(0).find("BASCUS-94163FF7A").save.same_content(newer)


def test_backup_before_write(device, backups):
    original = (device.root / "0.MCR").read_bytes()
    plan = plan_transfer(device, [make_save("BASLUS-00001AAAA")])
    [result] = apply_transfer(device, plan, backups)
    assert result.backup is not None
    assert result.backup.copy.read_bytes() == original
    assert not list(device.root.glob("*.xaveone-tmp"))


def test_safe_write_new_file(tmp_path, backups):
    result = safe_write(tmp_path / "new.mcr", b"abc", backups)
    assert result.backup is None and (tmp_path / "new.mcr").read_bytes() == b"abc"


def test_cli_send_from_emulator_card(device, tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("XAVEONE_DATA_DIR", str(tmp_path / "appdata"))
    emu = MemoryCard.blank()
    emu.add_save(make_save("BESLES-11111EMU1", blocks=2))
    emu_file = tmp_path / "shared_card_1.mcd"
    emu_file.write_bytes(write_card(emu, CardFormat.RAW))
    assert main(["send", str(emu_file), str(device.root)]) == 0
    assert device.load(0).find("BESLES-11111EMU1") is not None
    assert main(["shelf", str(device.root)]) == 0
    assert main(["info", str(emu_file)]) == 0
    out = tmp_path / "card.gme"
    assert main(["convert", str(device.root / "0.MCR"), str(out)]) == 0
    assert main(["info", str(out)]) == 0
    assert "gme" in capsys.readouterr().out
