# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
from helpers import make_save
from xaveone import i18n
from xaveone.core import CardFormat, CardFullError, MemoryCard, read_card, write_card
from xaveone.devices.multicard import MultiCardDevice
from xaveone.services.collection import Collection
from xaveone.services.config import Settings, load_settings, save_settings
from xaveone.services.emulators import find_emulator_cards, guess_emulator, scan_folder
from xaveone.services.storage import BackupStore
from xaveone.services.transfer import (
    Duplicate, new_card_file, plan_transfer, send_to_card_file,
)


def test_translations_have_the_same_keys():
    assert set(i18n.STRINGS["es"]) == set(i18n.STRINGS["en"])
    i18n.set_language("en")
    assert i18n.tr("card.free", free=3) == "3 of 15 blocks free"
    i18n.set_language("es")
    assert i18n.tr("card.free", free=3) == "3 de 15 bloques libres"
    assert "no cabe" in i18n.error_text(CardFullError("x")).lower()


def test_settings_round_trip(tmp_path):
    path = tmp_path / "settings.json"
    settings = Settings(language="en", emulator_folders=["C:/dks"])
    settings.set_card_name("vol-1", 0, "Mis RPG")
    save_settings(settings, path)
    again = load_settings(path)
    assert again.card_name("vol-1", 0) == "Mis RPG"
    assert again.emulator_folders == ["C:/dks"]
    (tmp_path / "bad.json").write_text("{broken", encoding="utf-8")
    assert load_settings(tmp_path / "bad.json") == Settings()


def test_emulator_scan_uses_content(tmp_path):
    folder = tmp_path / "dks" / "memcards"
    folder.mkdir(parents=True)
    (folder / "shared_card_1.mcd").write_bytes(MemoryCard.blank().to_bytes())
    (folder / "notes.mcd").write_bytes(b"x" * 131072)
    (folder / "game.gme").write_bytes(write_card(MemoryCard.blank(), CardFormat.GME))
    names = sorted(c.path.name for c in scan_folder("duckstation", folder))
    assert names == ["game.gme", "shared_card_1.mcd"]
    cards = find_emulator_cards([str(tmp_path / "dks")])
    assert {c.path.name for c in cards} >= {"shared_card_1.mcd"}
    assert guess_emulator(tmp_path / "dks") in ("custom", "duckstation")
    assert guess_emulator(tmp_path / "DuckStation") == "duckstation"


def test_send_to_emulator_card_keeps_format(tmp_path):
    path = tmp_path / "card.gme"
    path.write_bytes(write_card(MemoryCard.blank(), CardFormat.GME))
    save = make_save("BASLUS-00594FF7")
    result = send_to_card_file(path, [save, save], BackupStore(tmp_path / "b"))
    assert len(result.written) == 1 and len(result.skipped) == 1
    card, fmt = read_card(path.read_bytes())
    assert fmt is CardFormat.GME and card.find("BASLUS-00594FF7")
    newer = make_save("BASLUS-00594FF7", fill=3)
    result = send_to_card_file(path, [newer], None, Duplicate.REPLACE)
    assert result.written == [newer]


def test_new_card_file(tmp_path):
    path = tmp_path / "export.mcd"
    new_card_file(path, [make_save("BASLUS-00001AAAA", blocks=2)], CardFormat.RAW, None)
    card, _ = read_card(path.read_bytes())
    assert card.used_blocks == 2


def test_plan_warns_before_overwriting_deleted(tmp_path):
    root = tmp_path / "sd"
    root.mkdir()
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=14))
    card.add_save(make_save("BASLUS-00002BBBB", blocks=1))
    card.delete_save(14)
    (root / "0.MCR").write_bytes(card.to_bytes())
    plan = plan_transfer(MultiCardDevice(root), [make_save("BASLUS-00003CCCC")])
    assert plan.reuses_deleted == {0}


def test_collection(tmp_path):
    collection = Collection(tmp_path / "col")
    save = make_save("BASLUS-00594FF7")
    collection.add(save)
    collection.add(save)
    collection.add(make_save("BASLUS-00594FF7", fill=2))
    items = collection.items()
    assert len(items) == 2
    assert all(item.save.filename == "BASLUS-00594FF7" for item in items)
