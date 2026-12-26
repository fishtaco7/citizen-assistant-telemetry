"""The hologram: a 3D ship inside a bubble of touchable shields."""
from __future__ import annotations

import math
import time
from functools import lru_cache

import numpy as np
from PySide6.QtCore import Property, QPointF, QRectF, Qt, QTimer, Signal, Slot
from PySide6.QtGui import (QBrush, QColor, QImage, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPolygonF, QRadialGradient)
from PySide6.QtQuick import QQuickPaintedItem

from .hulls import ACCENT, ENGINE, GLASS, HULL, hull_for

FRAME_MS = 80                       # the sway is slow; this looks smooth
RADIUS = 1.30                       # of the shields; a ship reaches 1.05
FLAT = .62                          # how high the bubble is for its width
TILT = math.radians(48)             # looking down from behind
DISTANCE = 5.2
LIGHT = np.array([-0.45, 0.35, 0.82])
# Directions on the ring, in degrees from straight ahead, clockwise.
ZONES = {0: (), 1: (("all", 0, 176),), 2: (("front", 0, 84),
                                           ("back", 180, 84))}
QUADRANTS = (("front", 0, 40), ("back", 180, 40), ("left", 270, 40),
             ("right", 90, 40))


def zones(count: int):
    """(name, middle, half size) per reported face. The game sends
    them in this order: front, back, left, right."""
    return ZONES.get(count, QUADRANTS)


def shield_color(level: float) -> QColor:
    if level <= 0.02:
        return QColor("#7a3540")
    return QColor("#e86a6a" if level < 0.25 else
                  "#ffb020" if level < 0.6 else "#4fd1e0")


def shares(faces: list[float]) -> list[float]:
    """How big to draw each side: 1 is its even part of a full shield.

    Moving shields to one side makes that side bigger and the others smaller.
    The game reports a side as full at most, so what tells a stronger side
    is how it compares with the others.
    """
    mean = sum(faces) / len(faces) if faces else 0
    if mean <= 0:
        return [0.0] * len(faces)
    return [min(1.9, face / mean) * (.55 + .45 * mean) for face in faces]


SHADES = 24


@lru_cache(maxsize=16)
def _looks(health: float) -> dict:
    """Outline and fill for each material, from dark to bright."""
    base = (np.array([64, 190, 214]) * health
            + np.array([236, 96, 88]) * (1 - health))
    looks = {}
    for material in (HULL, GLASS, ACCENT):
        looks[material] = []
        for shine in np.linspace(0, 1, SHADES):
            tone = base * (0.16 + 0.62 * shine ** 1.5)
            if material == GLASS:
                tone = np.array([255, 190, 92]) * (0.35 + 0.6 * shine)
            elif material == ACCENT:
                tone = tone * 0.72 + np.array([10, 20, 34])
            fill = QColor(*(int(min(255, part)) for part in tone), 236)
            edge = QColor(*(int(min(255, part * 1.15 + 20)) for part in base),
                          int(60 + 110 * shine))
            looks[material].append((QPen(edge, 1), QBrush(fill)))
    return looks


def _shape(points: np.ndarray) -> QPolygonF:
    return QPolygonF([QPointF(x, y) for x, y in points.tolist()])


class ShipView(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAntialiasing(True)
        self._name, self._health = "", 1.0
        self._faces: list[float] = []
        self._thrust, self._pressed = 0.0, ""
        self._motion, self._solid = True, False
        self._flash: dict[str, float] = {}
        self._key, self._still = None, []
        self._sizes: list[float] = []       # as drawn; they grow smoothly
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self.update)
        self.visibleChanged.connect(self._run)
        self.changed.connect(self._run_pace)
        self._run()

    def _run(self) -> None:
        self._timer.setInterval(FRAME_MS if self._motion else 250)
        self._timer.start() if self.isVisible() else self._timer.stop()

    def _run_pace(self) -> None:
        pace = FRAME_MS if self._motion else 250
        if self._timer.interval() != pace:
            self._run()

    def _property(kind, field):     # noqa: N805
        def read(self):
            return getattr(self, field)

        def write(self, value):
            if value != getattr(self, field):
                setattr(self, field, value)
                self.changed.emit()
        return read, write

    name = Property(str, *_property(str, "_name"), notify=changed)
    health = Property(float, *_property(float, "_health"), notify=changed)
    faces = Property("QVariantList", *_property(list, "_faces"),
                     notify=changed)
    thrust = Property(float, *_property(float, "_thrust"), notify=changed)
    motion = Property(bool, *_property(bool, "_motion"), notify=changed)
    # The ship itself is a solid model on top of this: draw only the ring.
    solid = Property(bool, *_property(bool, "_solid"), notify=changed)
    pressed = Property(str, *_property(str, "_pressed"), notify=changed)

    # -- camera --------------------------------------------------------
    def _project(self, points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        """Points in space -> pixels, and how far away each one is."""
        x, y, z = points[:, 0], points[:, 1], points[:, 2]
        up = y * math.sin(TILT) + z * math.cos(TILT)
        depth = y * math.cos(TILT) - z * math.sin(TILT)
        zoom = DISTANCE / (DISTANCE + depth)
        size = min(self.width() / 3.05, self.height() / 2.55)
        return np.column_stack((self.width() / 2 + x * zoom * size,
                                self.height() * 0.51 - up * zoom * size)), depth

    def _arc(self, middle: float, half: float, z: float, radius=RADIUS):
        steps = np.radians(np.linspace(middle - half, middle + half,
                                       max(3, int(half / 4))))
        ring = np.column_stack((radius * np.sin(steps), radius * np.cos(steps),
                                np.full(len(steps), z)))
        return self._project(ring)[0]

    @Slot(float, float, result=str)
    def zoneAt(self, x: float, y: float) -> str:
        """The shield face under a finger; '' on the ship itself."""
        middle = self._project(np.zeros((1, 3)))[0][0]
        edge = self._arc(90, 1, 0)[0][0] - middle[0]
        dx = (x - middle[0]) / edge
        dy = (middle[1] - y) / (edge * math.sin(TILT))
        if not 0.62 < math.hypot(dx, dy) < 1.75:
            return ""
        angle = math.degrees(math.atan2(dx, dy)) % 360
        for name, at, half in zones(len(self._faces)):
            if abs((angle - at + 180) % 360 - 180) <= half + 6:
                return name
        return ""

    @Slot(str, result=QPointF)
    def labelAt(self, name: str) -> QPointF:
        """Where the text of a shield face belongs."""
        for zone, at, _half in zones(len(self._faces)):
            if zone == name:
                # Front and back: on the wall. The sides are too narrow there.
                on_wall = name in ("front", "back")
                x, y = self._arc(at, 1, 0.09 if on_wall else 0.0,
                                 RADIUS if on_wall else 1.02)[1]
                return QPointF(x, y)
        return QPointF(-999, -999)

    @Slot(str)
    def flash(self, name: str) -> None:
        self._flash[name] = time.monotonic()

    # -- drawing -------------------------------------------------------
    def paint(self, painter: QPainter) -> None:
        if self.width() < 40 or self.height() < 40:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = time.monotonic()
        under, over = self._still_parts(painter, now)
        painter.drawImage(0, 0, under)
        # A slow sweep, like a radar.
        painter.setPen(QPen(QColor(79, 209, 224, 90), 2))
        painter.drawPolyline(_shape(self._arc(now * 40 % 360, 16, -.45, 1.15)))
        if self._name and not self._solid:
            self._ship(painter, now)
        painter.drawImage(0, 0, over)

    def _still_parts(self, painter: QPainter, now: float):
        """Floor and walls behind the ship, and the wall in front of it.

        Drawn again only when a shield, a touch or the size changes.
        """
        glow = tuple(round(max(0.0, 1 - (now - at) / 0.7), 1)
                     for at in self._flash.values())
        scale = painter.device().devicePixelRatioF()
        wanted = shares(self._faces)
        if len(self._sizes) != len(wanted):
            self._sizes = wanted
        self._sizes = [size + (goal - size) * .3 if abs(goal - size) > .012
                       else goal for size, goal in zip(self._sizes, wanted)]
        key = (tuple(round(face, 2) for face in self._faces), self._pressed,
               tuple(round(size, 2) for size in self._sizes),
               glow, self.width(), self.height(), scale)
        if key != self._key:
            self._key = key
            walls = list(zip(zones(len(self._faces)), self._faces,
                             self._sizes))
            self._still = []
            for front in (False, True):
                image = QImage(round(self.width() * scale),
                               round(self.height() * scale),
                               QImage.Format.Format_ARGB32_Premultiplied)
                image.setDevicePixelRatio(scale)
                image.fill(Qt.GlobalColor.transparent)
                brush = QPainter(image)
                brush.setRenderHint(QPainter.RenderHint.Antialiasing)
                if not front:
                    self._floor(brush)
                for (name, at, half), level, size in walls:
                    if (name == "back") is front:
                        self._shell(brush, name, at, half, level, size, now)
                brush.end()
                self._still.append(image)
        return self._still

    def _floor(self, painter: QPainter) -> None:
        middle = self._project(np.array([[0, 0, -.45]]))[0][0]
        painter.setPen(Qt.PenStyle.NoPen)
        glow = QRadialGradient(QPointF(*middle), self.width() * 0.42)
        glow.setColorAt(0, QColor(79, 209, 224, 46))
        glow.setColorAt(1, QColor(79, 209, 224, 0))
        painter.setBrush(glow)
        painter.drawEllipse(QPointF(*middle), self.width() * .44,
                            self.width() * .32)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for radius, alpha in ((.5, 34), (.85, 26), (1.15, 20)):
            painter.setPen(QPen(QColor(79, 209, 224, alpha), 1))
            painter.drawPolyline(QPolygonF(
                [QPointF(*p) for p in self._arc(0, 180, -.45, radius)]))

    def _on_shell(self, around, up) -> np.ndarray:
        """Pixels of points on the bubble: degrees around, degrees up."""
        around, up = np.radians(around), np.radians(up)
        flat = RADIUS * np.cos(up)
        return self._project(np.column_stack((
            flat * np.sin(around), flat * np.cos(around),
            RADIUS * FLAT * np.sin(up))))[0]

    def _shell(self, painter, name, at, half, level, size, now) -> None:
        """One side of the shield: a curved piece of a bubble round the ship.
        A stronger side is wider, taller and brighter."""
        color = shield_color(level)
        since = now - self._flash.get(name, -9.0)
        boost = max(0.0, 1 - since / 0.7) + (0.6 if self._pressed == name
                                             else 0)
        if half < 60:               # four sides share the way round
            half = min(43.0, 8 + 24 * size)
        low, high = -9.0 - 3 * size, 4 + 26 * size
        wide = np.linspace(-half, half, max(9, int(half / 3)))
        # The upper edge drops towards the ends, like a cut from a bubble.
        crown = low + (high - low) * np.sqrt(np.clip(
            1 - np.abs(wide / half) ** 4, .12, 1))
        bottom = self._on_shell(at + wide, np.full(len(wide), low))
        top = self._on_shell(at + wide, crown)
        outline = _shape(np.vstack((bottom, top[::-1])))
        strong = max(0.0, min(1.0, .35 + .35 * size)) * (.25 + .75 * level)

        def tint(alpha):
            shade = QColor(color)
            shade.setAlpha(int(max(0, min(255, alpha))))
            return shade

        fill = QLinearGradient(0, float(top[:, 1].min()), 0,
                               max(float(bottom[:, 1].max()),
                                   float(top[:, 1].min()) + 1))
        fill.setColorAt(0, tint(30 + 60 * strong + 90 * boost))
        fill.setColorAt(1, tint(50 + 130 * strong + 90 * boost))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(fill)
        painter.drawPolygon(outline)
        # Hexagons, cut off at the edge of the shell.
        path = QPainterPath()
        path.addPolygon(outline)
        painter.save()
        painter.setClipPath(path)
        painter.setPen(QPen(tint(45 + 120 * strong + 60 * boost), 1))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        corner = np.radians(np.arange(0, 361, 60))
        cell = 5.4
        for row in range(int((high - low) / (cell * 1.5)) + 2):
            up = low + row * cell * 1.5
            shift = cell * .87 * (row % 2)
            for x in np.arange(-half - cell * 2, half + cell * 2, cell * 1.74):
                painter.drawPolyline(_shape(self._on_shell(
                    at + x + shift + cell * np.sin(corner),
                    up + cell * np.cos(corner))))
        painter.restore()
        for line, width, alpha in ((bottom, 6, 55), (bottom, 2.5, 255),
                                   (top, 1.5, 90 + 130 * strong)):
            painter.setPen(QPen(tint(alpha), width, Qt.PenStyle.SolidLine,
                                Qt.PenCapStyle.RoundCap))
            painter.drawPolyline(_shape(line))

    def _ship(self, painter: QPainter, now: float) -> None:
        model = hull_for(self._name)
        if not self._motion:
            now = 0.9                   # one still pose
        yaw = math.radians(16) * math.sin(now * .45)
        roll = math.radians(9) * math.sin(now * .45 + .9)
        cy, sy, cr, sr = (math.cos(yaw), math.sin(yaw), math.cos(roll),
                          math.sin(roll))
        turn = np.array([[cy * cr, sy, cy * sr], [-sy * cr, cy, -sy * sr],
                         [-sr, 0, cr]])
        lift = np.array([0, 0, 0.05 + 0.025 * math.sin(now * 1.3)])
        pixels, _depth = self._project(model.points @ turn.T + lift)
        depth = self._project(model.middles @ turn.T + lift)[1]
        a, b, c = (pixels[model.first + i] for i in range(3))
        # Every part is closed, so faces turned away are never seen.
        facing = ((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1])
                  - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0])) < 0
        shine = np.abs(model.normals @ turn.T @ (LIGHT / np.linalg.norm(LIGHT)))
        steps = (shine * (SHADES - 1)).astype(int)
        looks = _looks(round(max(0.0, min(1.0, self._health)), 1))
        pulse = 0.75 + 0.25 * math.sin(now * 9)
        points = [QPointF(x, y) for x, y in pixels.tolist()]
        for i in np.argsort(-depth).tolist():
            material = model.materials[i]
            if material == ENGINE:
                self._flame(painter, pixels[model.faces[i]], pulse)
            elif facing[i]:
                pen, brush = looks[material][steps[i]]
                painter.setPen(pen)
                painter.setBrush(brush)
                painter.drawPolygon(points[model.faces[i]])

    def _flame(self, painter, corners, pulse) -> None:
        if self._thrust <= 0:
            return
        middle = QPointF(*corners.mean(axis=0))
        size = float(np.ptp(corners[:, 0])) * (0.9 + 0.9 * self._thrust * pulse)
        glow = QRadialGradient(middle, size)
        glow.setColorAt(0, QColor(235, 252, 255, 240))
        glow.setColorAt(.25, QColor(120, 220, 255, 190))
        glow.setColorAt(1, QColor(60, 140, 255, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(QRectF(middle.x() - size, middle.y() - size,
                                   2 * size, 2 * size))
