# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""Minimal reader for the memory-card model (glTF 2.0 binary, ``.glb``).

Only what the card needs: triangle meshes with positions and texture
coordinates, node translation/rotation/scale and one base-colour texture.
Pure Python (no numpy): the model has fewer than a hundred faces.
"""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass, field
from pathlib import Path

Vec3 = tuple[float, float, float]
Vec2 = tuple[float, float]

_COMPONENTS = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4}
_FORMATS = {5120: "b", 5121: "B", 5122: "h", 5123: "H", 5125: "I", 5126: "f"}


class ModelError(Exception):
    pass


@dataclass
class Mesh:
    positions: list[Vec3] = field(default_factory=list)
    uvs: list[Vec2] = field(default_factory=list)
    triangles: list[tuple[int, int, int]] = field(default_factory=list)
    texture: bytes = b""  # PNG or JPEG bytes of the base colour
    texture_mime: str = ""


def _quat_rotate(q: list[float], v: Vec3) -> Vec3:
    x, y, z, w = q
    vx, vy, vz = v
    # t = 2 * cross(q.xyz, v); v' = v + w * t + cross(q.xyz, t)
    tx, ty, tz = 2 * (y * vz - z * vy), 2 * (z * vx - x * vz), 2 * (x * vy - y * vx)
    return (vx + w * tx + (y * tz - z * ty),
            vy + w * ty + (z * tx - x * tz),
            vz + w * tz + (x * ty - y * tx))


def _read_accessor(doc: dict, binary: bytes, index: int) -> list[tuple]:
    acc = doc["accessors"][index]
    view = doc["bufferViews"][acc["bufferView"]]
    fmt = _FORMATS[acc["componentType"]]
    count, comps = acc["count"], _COMPONENTS[acc["type"]]
    size = struct.calcsize(fmt)
    stride = view.get("byteStride") or size * comps
    start = view.get("byteOffset", 0) + acc.get("byteOffset", 0)
    item = struct.Struct("<" + fmt * comps)
    return [item.unpack_from(binary, start + i * stride) for i in range(count)]


def load_glb(path: str | Path) -> Mesh:
    """Read a .glb into one mesh in model space (nodes' transforms applied)."""
    data = Path(path).read_bytes()
    if len(data) < 20 or data[:4] != b"glTF":
        raise ModelError("not a glb file")
    json_len, json_type = struct.unpack_from("<II", data, 12)
    if json_type != 0x4E4F534A:
        raise ModelError("glb without JSON chunk")
    doc = json.loads(data[20:20 + json_len])
    rest = 20 + json_len
    binary = b""
    if rest + 8 <= len(data):
        bin_len, _bin_type = struct.unpack_from("<II", data, rest)
        binary = data[rest + 8:rest + 8 + bin_len]

    mesh = Mesh()
    for node in doc.get("nodes", []):
        if "mesh" not in node:
            continue
        scale = node.get("scale", [1.0, 1.0, 1.0])
        rotation = node.get("rotation", [0.0, 0.0, 0.0, 1.0])
        move = node.get("translation", [0.0, 0.0, 0.0])
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                continue  # triangles only
            attrs = prim["attributes"]
            if "POSITION" not in attrs or "TEXCOORD_0" not in attrs:
                continue
            base = len(mesh.positions)
            for p in _read_accessor(doc, binary, attrs["POSITION"]):
                scaled = (p[0] * scale[0], p[1] * scale[1], p[2] * scale[2])
                r = _quat_rotate(rotation, scaled)
                mesh.positions.append((r[0] + move[0], r[1] + move[1], r[2] + move[2]))
            mesh.uvs.extend((u, v) for u, v in _read_accessor(doc, binary, attrs["TEXCOORD_0"]))
            if "indices" in prim:
                flat = [i[0] for i in _read_accessor(doc, binary, prim["indices"])]
            else:
                flat = list(range(len(mesh.positions) - base))
            mesh.triangles.extend((base + flat[i], base + flat[i + 1], base + flat[i + 2])
                                  for i in range(0, len(flat) - 2, 3))
            if not mesh.texture and "material" in prim:
                mesh.texture, mesh.texture_mime = _base_texture(doc, binary, prim["material"])
    if not mesh.triangles:
        raise ModelError("no triangles in the model")
    return mesh


def _base_texture(doc: dict, binary: bytes, material: int) -> tuple[bytes, str]:
    pbr = doc["materials"][material].get("pbrMetallicRoughness", {})
    ref = pbr.get("baseColorTexture")
    if ref is None:
        return b"", ""
    image = doc["images"][doc["textures"][ref["index"]]["source"]]
    if "bufferView" not in image:
        return b"", ""
    view = doc["bufferViews"][image["bufferView"]]
    start = view.get("byteOffset", 0)
    return binary[start:start + view["byteLength"]], image.get("mimeType", "")


def normalised(mesh: Mesh) -> list[Vec3]:
    """Positions centred on the origin, the largest side measuring 2."""
    xs, ys, zs = zip(*mesh.positions)
    centre = ((max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2, (max(zs) + min(zs)) / 2)
    span = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)) or 1.0
    k = 2.0 / span
    return [((x - centre[0]) * k, (y - centre[1]) * k, (z - centre[2]) * k) for x, y, z in mesh.positions]


def rotate(points: list[Vec3], yaw: float, pitch: float) -> list[Vec3]:
    """Turn around Y (yaw), then tilt around X (pitch); radians."""
    cy, sy, cp, sp = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch)
    out = []
    for x, y, z in points:
        x1, z1 = x * cy + z * sy, -x * sy + z * cy
        y2, z2 = y * cp - z1 * sp, y * sp + z1 * cp
        out.append((x1, y2, z2))
    return out
