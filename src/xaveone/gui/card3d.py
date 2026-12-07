# XaveONE — PS1 Save Bridge Tool
# Copyright (C) 2026 César Neftalí Ureña
# SPDX-License-Identifier: GPL-3.0-or-later
"""The memory card in 3D, turning slowly, with the save's icon on its label.

Drawn the way the PlayStation itself drew: affine texture mapping, faces
sorted by depth (no z-buffer), flat light per face, rendered at a low
resolution and enlarged without smoothing. No OpenGL: it works on any PC and
costs very little (under a hundred visible triangles, 24 frames per second at
most, and it stops while the window is hidden or minimised).
"""

from __future__ import annotations

import math
import time
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPixmap, QPolygonF, QTransform
from PySide6.QtWidgets import QSizePolicy, QWidget

from ..core.save import Save
from .model3d import Mesh, ModelError, load_glb, normalised, rotate
from .widgets import IconClock, icon_pixmaps

MODEL_PATH = Path(__file__).resolve().parent / "resources" / "xaveone_card.glb"

# The sunken label on the front of the card, in texture coordinates (0..1),
# measured on César's texture (1254 x 1254): x 310..945, y 668..960.
LABEL = QRectF(310 / 1254, 668 / 1254, 635 / 1254, 292 / 1254)
TEXTURE_SIZE = 512  # the texture is reduced once: enough for a small view
SECONDS_PER_TURN = 16.0
FPS = 24
STEPS = 240  # positions per turn; each one is drawn once and then reused
TILT = math.radians(-9)  # looking slightly from above
LIGHT = (-0.35, 0.45, 0.82)  # towards the viewer, from the upper left


class Card3DView(QWidget):
    """Drop-in for the detail icon: ``set_save(save)`` shows its icon."""

    def __init__(self, clock: IconClock, width: int = 96, height: int = 116,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(width, height)
        self.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)
        self._mesh: Mesh | None = None
        self._points: list[tuple[float, float, float]] = []
        self._base: QImage | None = None
        self._textures: list[QImage] = []  # base texture + icon frame, one per frame
        self._front: set[int] = set()  # triangles of the front face
        self._icons: list[QPixmap] = []  # fallback when there is no model
        self._frame = 0
        self._cache: dict[tuple[int, int, int, int], QImage] = {}
        self._shown: tuple[int, int] | None = None
        self._animated = True
        self._start = time.monotonic()
        self._still_angle = math.radians(-24)
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.CoarseTimer)
        self._timer.timeout.connect(self._tick)
        clock.tick.connect(self._icon_tick)
        self._load()
        self.set_save(None)

    # ------------------------------------------------------------------ public
    @property
    def has_model(self) -> bool:
        return self._mesh is not None

    def set_animated(self, on: bool) -> None:
        self._animated = on
        self._sync_timer()
        self.update()

    def set_save(self, save: Save | None) -> None:
        self._frame = 0
        self._cache.clear()
        if save is None:
            self._icons = []
        else:
            self._icons = icon_pixmaps(save, 64)
        if self._base is not None:
            self._textures = [self._with_icon(icon) for icon in self._icons] or [self._base]
        self.update()

    # ------------------------------------------------------------------ setup
    def _load(self) -> None:
        try:
            mesh = load_glb(MODEL_PATH)
        except (OSError, ValueError, KeyError, IndexError, ModelError):
            return
        image = QImage.fromData(mesh.texture)
        if image.isNull():
            return
        self._mesh = mesh
        self._points = normalised(mesh)
        # Only the faces of the front take the save's icon: the back and the
        # edges reuse parts of the label area of the texture.
        self._front = set()
        for index, (a, b, c) in enumerate(mesh.triangles):
            pa, pb, pc = self._points[a], self._points[b], self._points[c]
            nx = (pb[1] - pa[1]) * (pc[2] - pa[2]) - (pb[2] - pa[2]) * (pc[1] - pa[1])
            ny = (pb[2] - pa[2]) * (pc[0] - pa[0]) - (pb[0] - pa[0]) * (pc[2] - pa[2])
            nz = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            if nz / length > 0.8 and min(pa[2], pb[2], pc[2]) > 0:
                self._front.add(index)
        self._base = image.convertToFormat(QImage.Format_RGB32).scaled(
            TEXTURE_SIZE, TEXTURE_SIZE, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    def _with_icon(self, icon: QPixmap) -> QImage:
        """The card texture with the save's icon printed on the label."""
        texture = self._base.copy()
        size = TEXTURE_SIZE
        label = QRectF(LABEL.x() * size, LABEL.y() * size, LABEL.width() * size, LABEL.height() * size)
        side = label.height() * 0.84
        target = QRectF(label.center().x() - side / 2, label.center().y() - side / 2, side, side)
        painter = QPainter(texture)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawPixmap(target, icon, QRectF(icon.rect()))
        painter.end()
        return texture

    # ------------------------------------------------------------------ timing
    def _sync_timer(self) -> None:
        running = self._animated and self.isVisible() and self._mesh is not None
        if running and not self._timer.isActive():
            self._timer.start(int(1000 / FPS))
        elif not running and self._timer.isActive():
            self._timer.stop()

    def showEvent(self, event) -> None:  # noqa: N802
        super().showEvent(event)
        self._sync_timer()

    def hideEvent(self, event) -> None:  # noqa: N802
        super().hideEvent(event)
        self._sync_timer()

    def _tick(self) -> None:
        window = self.window()
        if window.isMinimized() or not window.isVisible():
            self._timer.setInterval(500)  # nothing to draw: just look now and then
            return
        if self._timer.interval() != int(1000 / FPS):
            self._timer.setInterval(int(1000 / FPS))
        if self._key() != self._shown:
            self.update()

    def _icon_tick(self, frame: int) -> None:
        if len(self._textures) > 1 or (self._mesh is None and len(self._icons) > 1):
            self._frame = frame
            if not self._animated:
                self.update()

    def _step(self) -> int:
        if not self._animated:
            angle = self._still_angle
        else:
            phase = (time.monotonic() - self._start) / SECONDS_PER_TURN * 2 * math.pi
            # Slower while the front faces you, faster round the back.
            angle = phase - 0.45 * math.sin(phase)
        return round(angle / (2 * math.pi) * STEPS) % STEPS

    def _key(self) -> tuple[int, int]:
        return self._step(), self._frame % max(1, len(self._textures))

    # ------------------------------------------------------------------ drawing
    def paintEvent(self, event) -> None:  # noqa: N802
        painter = QPainter(self)
        if self._mesh is None or self._base is None:
            self._paint_flat(painter)
            return
        ratio = self.devicePixelRatioF()
        # Low resolution, like the console: one pixel here becomes ~2 on screen.
        scale = max(1.0, ratio * 0.75)
        w, h = max(1, round(self.width() * ratio / scale)), max(1, round(self.height() * ratio / scale))
        key = self._key()
        self._shown = key
        frame = self._cache.get((*key, w, h))
        if frame is None:
            frame = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
            frame.fill(Qt.transparent)
            self._render(frame, self._textures[key[1]], self._base, key[0] / STEPS * 2 * math.pi)
            self._cache[(*key, w, h)] = frame
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        painter.drawImage(QRectF(0, 0, self.width(), self.height()), frame)

    def _paint_flat(self, painter: QPainter) -> None:
        if not self._icons:
            return
        icon = self._icons[self._frame % len(self._icons)]
        side = min(self.width(), self.height(), 64)
        painter.drawPixmap(QRectF((self.width() - side) / 2, (self.height() - side) / 2, side, side),
                           icon, QRectF(icon.rect()))

    def _render(self, frame: QImage, texture: QImage, plain: QImage, angle: float) -> None:
        w, h = frame.width(), frame.height()
        points = rotate(self._points, angle, TILT)
        fit = min(w / 1.62, h / 2.12)  # the card is 1.52 x 2 after normalising; small margin
        camera = 6.0  # distance: a gentle perspective
        screen = []
        for x, y, z in points:
            k = camera / (camera - z)
            screen.append((w / 2 + x * fit * k, h / 2 - y * fit * k, z))
        tw, th = texture.width(), texture.height()
        uvs = [(u * tw, v * th) for u, v in self._mesh.uvs]

        faces = []
        for index, (a, b, c) in enumerate(self._mesh.triangles):
            (x0, y0, _), (x1, y1, _), (x2, y2, _) = screen[a], screen[b], screen[c]
            # Counter-clockwise in glTF; the screen's y points down.
            if (x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0) >= 0:
                continue
            pa, pb, pc = points[a], points[b], points[c]
            nx = (pb[1] - pa[1]) * (pc[2] - pa[2]) - (pb[2] - pa[2]) * (pc[1] - pa[1])
            ny = (pb[2] - pa[2]) * (pc[0] - pa[0]) - (pb[0] - pa[0]) * (pc[2] - pa[2])
            nz = (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0])
            length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
            light = max(0.0, (nx * LIGHT[0] + ny * LIGHT[1] + nz * LIGHT[2]) / length)
            depth = pa[2] + pb[2] + pc[2]
            faces.append((depth, a, b, c, light, index in self._front))
        faces.sort()  # far first: the console's ordering table

        painter = QPainter(frame)
        painter.setRenderHint(QPainter.Antialiasing, False)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, False)
        for _depth, a, b, c, light, front in faces:
            tri = [screen[a], screen[b], screen[c]]
            transform = _affine(uvs[a], uvs[b], uvs[c], tri)
            if transform is None:
                continue
            cx = (tri[0][0] + tri[1][0] + tri[2][0]) / 3
            cy = (tri[0][1] + tri[1][1] + tri[2][1]) / 3
            # Grow each triangle a little so no gaps show between neighbours.
            polygon = QPolygonF([QPointF(x + (x - cx) * 0.06 + (0.5 if x > cx else -0.5),
                                         y + (y - cy) * 0.06 + (0.5 if y > cy else -0.5))
                                 for x, y, _ in tri])
            path = QPainterPath()
            path.addPolygon(polygon)
            painter.save()
            painter.setClipPath(path)
            painter.setTransform(transform)
            painter.drawImage(0, 0, texture if front else plain)
            painter.restore()
            shade = 0.42 + 0.58 * light
            if shade < 0.99:
                painter.fillPath(path, QColor(6, 8, 14, int((1 - shade) * 235)))
        painter.end()


def _affine(t0, t1, t2, screen) -> QTransform | None:
    """Map three texture points onto three screen points (affine, like the PS1)."""
    (u0, v0), (u1, v1), (u2, v2) = t0, t1, t2
    det = (u1 - u0) * (v2 - v0) - (u2 - u0) * (v1 - v0)
    if abs(det) < 1e-9:
        return None
    (x0, y0, _), (x1, y1, _), (x2, y2, _) = screen
    # Solve x = a*u + c*v + e and y = b*u + d*v + f.
    a = ((x1 - x0) * (v2 - v0) - (x2 - x0) * (v1 - v0)) / det
    c = ((x2 - x0) * (u1 - u0) - (x1 - x0) * (u2 - u0)) / det
    b = ((y1 - y0) * (v2 - v0) - (y2 - y0) * (v1 - v0)) / det
    d = ((y2 - y0) * (u1 - u0) - (y1 - y0) * (u2 - u0)) / det
    e = x0 - a * u0 - c * v0
    f = y0 - b * u0 - d * v0
    return QTransform(a, b, c, d, e, f)
