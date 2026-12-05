# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
import struct

import pytest

from helpers import make_save
from xaveone.core import BlockState, CardFullError, MemoryCard, SlotError
from xaveone.core.card import CARD_SIZE, FRAME_SIZE, xor_checksum


def test_blank_card_is_formatted():
    card = MemoryCard.blank()
    raw = card.to_bytes()
    assert len(raw) == CARD_SIZE
    assert raw[:2] == b"MC"
    assert raw[127] == 0x4D ^ 0x43
    assert raw[63 * FRAME_SIZE: 64 * FRAME_SIZE] == raw[:FRAME_SIZE]
    assert card.free_blocks == 15 and card.used_blocks == 0
    assert card.problems() == []
    for entry in card.entries():
        assert entry.is_free and entry.checksum_ok and entry.next_slot is None


def test_single_block_round_trip():
    card = MemoryCard.blank()
    save = make_save(title="ＦＩＮＡＬ　ＦＡＮＴＡＳＹ")
    placed = card.add_save(save)
    assert placed.slots == (0,)
    again = MemoryCard(card.to_bytes())
    [item] = again.saves()
    assert item.save.same_content(save)
    assert item.save.title == "FINAL FANTASY"
    assert item.save.region == "US"
    assert item.save.product_code == "SLUS-00000"
    assert again.problems() == []


def test_directory_entry_layout():
    card = MemoryCard.blank()
    card.add_save(make_save(blocks=3))
    raw = card.to_bytes()
    states, sizes, nexts = [], [], []
    for slot in range(3):
        frame = raw[(slot + 1) * FRAME_SIZE:(slot + 2) * FRAME_SIZE]
        state, size, nxt = struct.unpack_from("<IIH", frame, 0)
        states.append(state); sizes.append(size); nexts.append(nxt)
        assert frame[127] == xor_checksum(frame)
    assert states == [0x51, 0x52, 0x53]
    assert sizes == [3 * 8192, 0, 0]
    assert nexts == [1, 2, 0xFFFF]


def test_multi_block_uses_free_blocks_in_gaps():
    card = MemoryCard.blank()
    a = card.add_save(make_save("BASLUS-00001AAAA"))
    card.add_save(make_save("BASLUS-00002BBBB"))
    card.erase_save(a.first_slot)
    big = card.add_save(make_save("BASLUS-00003CCCC", blocks=3, fill=7))
    assert big.slots == (0, 2, 3)
    again = MemoryCard(card.to_bytes())
    assert again.find("BASLUS-00003CCCC").save.same_content(make_save("BASLUS-00003CCCC", blocks=3, fill=7))
    assert again.problems() == []


def test_card_full():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=14))
    with pytest.raises(CardFullError):
        card.add_save(make_save("BASLUS-00002BBBB", blocks=2))
    card.add_save(make_save("BASLUS-00002BBBB", blocks=1))
    assert card.free_blocks == 0


def test_delete_and_restore():
    card = MemoryCard.blank()
    save = make_save(blocks=2)
    placed = card.add_save(save)
    card.delete_save(placed.first_slot)
    assert card.saves() == []
    [deleted] = card.deleted_saves()
    assert deleted.recoverable
    assert card.entry(0).state == BlockState.DELETED_FIRST
    assert card.entry(1).state == BlockState.DELETED_LAST
    assert card.free_blocks == 15
    card.restore_save(0)
    assert card.saves()[0].save.same_content(save)


def test_free_blocks_are_used_before_deleted_ones():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=2))
    card.delete_save(0)
    placed = card.add_save(make_save("BASLUS-00002BBBB", blocks=1))
    assert placed.slots == (2,)
    assert card.deleted_saves()[0].recoverable


def test_head_reused_hides_deleted_save():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=15))
    card.delete_save(0)
    placed = card.add_save(make_save("BASLUS-00002BBBB", blocks=1))
    assert placed.slots == (0,)
    assert card.deleted_saves() == []
    assert card.problems() == []


def test_restore_refuses_broken_chain():
    card = MemoryCard.blank()
    card.add_save(make_save("BASLUS-00001AAAA", blocks=3))
    card.delete_save(0)
    # Simulate the console freeing slot 1 and another game taking it.
    raw = bytearray(card.to_bytes())
    frame = 2 * FRAME_SIZE
    struct.pack_into("<IIH", raw, frame, 0xA0, 0, 0xFFFF)
    raw[frame + 127] = xor_checksum(raw[frame:frame + FRAME_SIZE])
    card = MemoryCard(raw)
    placed = card.add_save(make_save("BASLUS-00002BBBB", blocks=1))
    assert placed.slots == (1,)
    item = card.save_at(0)
    assert item.deleted and not item.recoverable
    with pytest.raises(SlotError):
        card.restore_save(0)


def test_unknown_states_are_never_overwritten():
    raw = bytearray(MemoryCard.blank().to_bytes())
    struct.pack_into("<I", raw, FRAME_SIZE, 0x12345678)  # slot 0 odd state
    card = MemoryCard(raw)
    assert 0 not in card.available_slots()
    assert any("unknown block state" in p for p in card.problems())
    card.add_save(make_save())
    assert card.to_bytes()[FRAME_SIZE:FRAME_SIZE + 4] == struct.pack("<I", 0x12345678)


def test_broken_checksum_is_reported_not_fixed():
    raw = bytearray(MemoryCard.blank().to_bytes())
    raw[FRAME_SIZE + 127] ^= 0xFF
    card = MemoryCard(raw)
    assert any("checksum" in p for p in card.problems())
    assert card.to_bytes() == bytes(raw)
    assert card.fix_checksums() == 1
    assert card.problems() == []


def test_loop_in_chain_is_detected():
    card = MemoryCard.blank()
    card.add_save(make_save(blocks=2))
    raw = bytearray(card.to_bytes())
    frame = 2 * FRAME_SIZE  # slot 1
    struct.pack_into("<H", raw, frame + 8, 0)  # last block points back to first
    raw[frame + 127] = xor_checksum(raw[frame:frame + FRAME_SIZE])
    card = MemoryCard(raw)
    [item] = card.saves()
    assert item.problem is not None


def test_replace_save():
    card = MemoryCard.blank()
    card.add_save(make_save(fill=1))
    card.replace_save(make_save(fill=2, blocks=2))
    [item] = card.saves()
    assert item.save.block_count == 2
    assert item.save.same_content(make_save(fill=2, blocks=2))


def test_icon_decoding():
    save = make_save(frames=2)
    frames = save.icon_frames()
    assert len(frames) == 2 and len(frames[0]) == 256
    assert frames[0][0] == (255, 0, 0, 255)
    assert frames[0][1] == (0, 0, 255, 255)
    assert frames[0][2] == (0, 0, 0, 0)


def test_wrong_size_rejected():
    with pytest.raises(Exception):
        MemoryCard(b"MC" + bytes(100))
