# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
import pytest

from helpers import make_save
from xaveone.core import (
    CardFormat,
    Kind,
    MemoryCard,
    NotSupportedYetError,
    SaveFormat,
    UnknownFormatError,
    detect,
    open_file,
    read_card,
    read_save,
    suggested_filename,
    write_card,
    write_save,
)


def _card_with_saves() -> MemoryCard:
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00594FF7", blocks=1, title="ＦＦ７"))
    card.add_save(make_save("BESLES-12345XYZ", blocks=3, fill=9))
    return card


@pytest.mark.parametrize("fmt", [CardFormat.RAW, CardFormat.GME, CardFormat.VGS])
def test_card_round_trip(fmt):
    card = _card_with_saves()
    card.comments[0] = "Before the boss"
    data = write_card(card, fmt)
    assert detect(data).format is fmt
    again, found = read_card(data)
    assert found is fmt
    assert again.to_bytes() == card.to_bytes()
    if fmt is CardFormat.GME:
        assert again.comments[0] == "Before the boss"


def test_gme_header_mirrors_directory():
    card = _card_with_saves()
    data = write_card(card, CardFormat.GME)
    assert data[21] == ord("M")
    assert data[22] == 0x51 and data[23] == 0x51 and data[24] == 0x52 and data[25] == 0x53
    assert data[38] == 0xFF and data[39] == 2 and data[40] == 3


def test_vmp_read_only():
    card = _card_with_saves()
    vmp = bytearray(0x80) + card.to_bytes()
    vmp[1:4] = b"PMV"
    again, fmt = read_card(bytes(vmp))
    assert fmt is CardFormat.VMP and again.to_bytes() == card.to_bytes()
    with pytest.raises(NotSupportedYetError):
        write_card(card, CardFormat.VMP)


@pytest.mark.parametrize("fmt", [SaveFormat.MCS, SaveFormat.PSX, SaveFormat.RAW])
def test_save_round_trip(fmt):
    save = make_save("BASLUS-00594FF7", blocks=2, title="FINAL FANTASY")
    data = write_save(save, fmt)
    assert detect(data).kind is Kind.SAVE and detect(data).format is fmt
    again, found = read_save(data, suggested_filename(save, fmt))
    assert found is fmt
    assert again.same_content(save)


def test_psv_read():
    save = make_save("BASLUS-00594FF7", blocks=1)
    psv = bytearray(0x84)
    psv[1:4] = b"VSP"
    psv[0x3C] = 1
    psv[0x64:0x64 + len(save.filename)] = save.filename.encode()
    again, fmt = read_save(bytes(psv) + save.data)
    assert fmt is SaveFormat.PSV and again.same_content(save)


def test_extension_does_not_matter(tmp_path):
    card = _card_with_saves()
    for name in ("0.MCR", "card.mcd", "game.srm", "weird.txt"):
        path = tmp_path / name
        path.write_bytes(write_card(card, CardFormat.RAW))
        opened = open_file(path)
        assert opened.kind is Kind.CARD and opened.format is CardFormat.RAW
        assert len(opened.card.saves()) == 2


def test_unknown_file(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_bytes(b"hello")
    with pytest.raises(UnknownFormatError):
        open_file(path)


def test_raw_card_and_raw_save_do_not_collide():
    card = _card_with_saves()
    assert detect(card.to_bytes()).kind is Kind.CARD
    save16 = make_save(blocks=15)
    assert detect(save16.data).kind is Kind.SAVE


def test_suggested_filenames_are_windows_safe():
    save = make_save("BASLUS-00594:FF7?")
    assert suggested_filename(save, SaveFormat.MCS) == "BASLUS-00594_FF7_.mcs"
    assert suggested_filename(save, SaveFormat.RAW) == "BASLUS-00594_FF7_"


def test_truncated_gme_is_accepted_and_flagged():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00594FF7"))
    data = write_card(card, CardFormat.GME)[:-8192]  # last block missing
    again, fmt = read_card(data)
    assert fmt is CardFormat.GME and again.missing_blocks == 1
    assert again.saves()[0].problem is None
    assert any("cut short" in p for p in again.problems())


def test_truncated_gme_flags_saves_in_missing_blocks():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=15))
    data = write_card(card, CardFormat.GME)[:-8192]
    again, _ = read_card(data)
    assert again.saves()[0].problem is not None
