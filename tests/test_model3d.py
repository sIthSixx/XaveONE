# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""The 3D memory card: the model loads and the label is where the icon goes."""
import json
import struct

import pytest

from xaveone.gui.model3d import ModelError, load_glb, normalised, rotate

MODEL = __import__("pathlib").Path(__file__).resolve().parents[1] / "src/xaveone/gui/resources/xaveone_card.glb"


def test_card_model_loads():
    mesh = load_glb(MODEL)
    assert len(mesh.triangles) >= 12
    assert mesh.texture[:8] == b"\x89PNG\r\n\x1a\n" or mesh.texture[:2] == b"\xff\xd8"
    points = normalised(mesh)
    assert max(max(abs(c) for c in p) for p in points) == pytest.approx(1.0)
    # thin card facing +Z: the front is the largest side
    zs = [p[2] for p in points]
    assert max(zs) - min(zs) < 0.3
    assert all(0.0 <= u <= 1.0 and 0.0 <= v <= 1.0 for u, v in mesh.uvs)


def test_rotate_keeps_distances():
    pts = [(1.0, 0.0, 0.0), (0.0, 1.0, 0.0)]
    for x, y, z in rotate(pts, 1.1, -0.3):
        assert x * x + y * y + z * z == pytest.approx(1.0)


def _glb(doc: dict, binary: bytes) -> bytes:
    text = json.dumps(doc).encode()
    text += b" " * (-len(text) % 4)
    binary += b"\0" * (-len(binary) % 4)
    body = struct.pack("<II", len(text), 0x4E4F534A) + text + struct.pack("<II", len(binary), 0x004E4942) + binary
    return b"glTF" + struct.pack("<II", 2, 12 + len(body)) + body


def test_minimal_triangle_with_node_scale(tmp_path):
    positions = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
    uvs = struct.pack("<6f", 0, 0, 1, 0, 0, 1)
    doc = {
        "asset": {"version": "2.0"},
        "nodes": [{"mesh": 0, "scale": [2, 3, 1]}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}}]}],
        "buffers": [{"byteLength": len(positions) + len(uvs)}],
        "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(positions)},
                        {"buffer": 0, "byteOffset": len(positions), "byteLength": len(uvs)}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                      {"bufferView": 1, "componentType": 5126, "count": 3, "type": "VEC2"}],
    }
    path = tmp_path / "t.glb"
    path.write_bytes(_glb(doc, positions + uvs))
    mesh = load_glb(path)
    assert mesh.triangles == [(0, 1, 2)]
    assert mesh.positions[1] == (2.0, 0.0, 0.0) and mesh.positions[2] == (0.0, 3.0, 0.0)


def test_not_a_glb(tmp_path):
    path = tmp_path / "x.glb"
    path.write_bytes(b"nope" * 10)
    with pytest.raises(ModelError):
        load_glb(path)
