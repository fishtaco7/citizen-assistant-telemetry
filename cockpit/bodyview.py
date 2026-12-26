"""The hologram of you: a suited figure with your weapons and injuries.

An original shape built from simple parts, like the ships.
"""
from __future__ import annotations

import math
import time
from functools import lru_cache

import numpy as np
from PySide6.QtCore import Property, QPointF, Qt, QTimer, Signal
from PySide6.QtGui import (QBrush, QColor, QPainter, QPen, QPolygonF,
                           QRadialGradient)
from PySide6.QtQuick import QQuickPaintedItem

from .hulls import ACCENT, GLASS, Hull, _loft

FRAME_MS = 120                      # it turns slowly
TILT = math.radians(14)
DISTANCE = 6.0
LIGHT = np.array([-0.45, -0.62, 0.64])
SHADES = 20
GUN = 5
PARTS = ("head", "torso", "left arm", "right arm", "left leg", "right leg")
SUIT = 10                           # material of the first part above
TIERS = {1: "#f0404a", 2: "#ff8a2a", 3: "#ffc83a"}      # 1 is the worst


def _upright(sections, material):
    """A body part through (x, forward, height, half width, half depth)."""
    faces = _loft([(up, 0.0, w, d) for _x, _y, up, w, d in sections], material)
    order = sorted(sections, key=lambda s: s[2])
    ups = [s[2] for s in order]
    side = [s[0] for s in order]
    ahead = [s[1] for s in order]
    return [([(x + float(np.interp(up, ups, side)),
               -z + float(np.interp(up, ups, ahead)), up)
              for x, up, z in face], what) for face, what in faces]


def _along(sections, material):
    """A part that points forward, through (x, y, z, radius)."""
    faces = _loft([(y, z, r, r) for _x, y, z, r in sections], material)
    ys = [s[1] for s in sections]
    xs = [s[0] for s in sections]
    return [([(x + float(np.interp(y, ys, xs)), y, z) for x, y, z in face],
             what) for face, what in faces]


def _long_gun(x, y, z, upright=False):
    out = _loft([(-.26, -.02, .022, .05), (-.08, .0, .024, .04),
                 (.16, .0, .024, .035), (.18, .0, .012, .012),
                 (.42, .0, .012, .012)], GUN)
    out += _loft([(-.02, -.10, .016, .05), (.04, -.09, .016, .05)], GUN)
    if upright:                     # slung on the back, muzzle up
        out = [([(a, -c, b) for a, b, c in face], what) for face, what in out]
    return [([(a + x, b + y, c + z) for a, b, c in face], what)
            for face, what in out]


@lru_cache(maxsize=16)
def figure(holding: str, back: int, sidearm: bool) -> Hull:
    head, torso, left_arm, right_arm, left_leg, right_leg = (
        SUIT + i for i in range(6))
    out = _upright([(0, 0, .70, .06, .06), (0, .01, .76, .10, .11),
                    (0, .01, .88, .125, .14), (0, .0, .97, .095, .11),
                    (0, .0, 1.01, .04, .05)], head)
    out += _upright([(0, .105, .78, .07, .03), (0, .12, .87, .095, .045),
                     (0, .09, .94, .06, .03)], GLASS)
    out += _upright([(0, 0, -.03, .15, .11), (0, 0, .10, .165, .12),
                     (0, 0, .22, .145, .11), (0, .01, .44, .20, .14),
                     (0, 0, .62, .225, .14), (0, 0, .71, .09, .08)], torso)
    out += _upright([(0, .10, .36, .11, .05), (0, .12, .50, .15, .06),
                     (0, .10, .62, .12, .045)], torso)
    out += _upright([(0, -.19, .26, .12, .06), (0, -.20, .44, .14, .08),
                     (0, -.18, .64, .11, .06)], ACCENT)
    for side, arm, leg in ((-1, left_arm, left_leg), (1, right_arm,
                                                      right_leg)):
        out += _upright([(side * .29, 0, .54, .085, .095),
                         (side * .28, 0, .64, .095, .105),
                         (side * .25, 0, .70, .05, .07)], arm)
        out += _upright([(side * .345, -.02, .30, .055, .06),
                         (side * .30, 0, .58, .07, .075)], arm)
        if holding == "long":
            reach, hand = (.42, .06) if side < 0 else (.24, .10)
            out += _along([(side * .345, -.05, .30, .058),
                           (side * .24, .12, .31, .055),
                           (hand, reach, .34, .045)], arm)
        elif holding and side > 0:
            out += _along([(.345, -.05, .30, .058), (.32, .14, .31, .055),
                           (.27, .34, .34, .045)], arm)
        else:
            out += _upright([(side * .345, .05, -.02, .045, .05),
                             (side * .355, .03, .06, .05, .055),
                             (side * .345, -.02, .32, .058, .062)], arm)
        out += _upright([(side * .125, .01, -.46, .075, .08),
                         (side * .11, 0, -.20, .10, .105),
                         (side * .10, 0, .02, .095, .10)], leg)
        out += _upright([(side * .125, .05, -.50, .07, .05),
                         (side * .125, .06, -.44, .075, .06),
                         (side * .125, .05, -.38, .065, .05)], leg)
        out += _upright([(side * .135, -.01, -.88, .058, .062),
                         (side * .13, -.02, -.66, .078, .085),
                         (side * .125, .0, -.46, .068, .072)], leg)
        out += _along([(side * .135, -.09, -.94, .062),
                       (side * .137, .08, -.94, .065),
                       (side * .14, .18, -.965, .04)], leg)
    if holding == "long":
        out += _long_gun(.09, .26, .36)
    elif holding:
        out += [([(a + .26, b + .42, c + .37) for a, b, c in face], what)
                for face, what in _loft([(-.06, 0, .018, .035),
                                         (.14, 0, .016, .028)], GUN)
                + _loft([(-.05, -.07, .016, .045), (.0, -.06, .016, .045)],
                        GUN)]
    for i in range(back):
        out += _long_gun((-.10, .10)[i], -.31, .42, True)
    if sidearm:
        out += _upright([(.225, .02, -.24, .022, .045),
                         (.23, .02, -.06, .026, .055)], GUN)
    return Hull(out)


@lru_cache(maxsize=16)
def _look(color: str) -> list:
    base = np.array(QColor(color).getRgb()[:3], float)
    out = []
    for shine in np.linspace(0, 1, SHADES):
        fill = base * (0.14 + 0.58 * shine ** 1.4)
        out.append((QPen(QColor(*(int(min(255, part * 1.1 + 15))
                                  for part in base), int(70 + 100 * shine)),
                         1.1),
                    QBrush(QColor(*(int(part) for part in fill), 240))))
    return out


class BodyView(QQuickPaintedItem):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAntialiasing(True)
        self._injuries: list = []
        self._holding, self._back = "", 0
        self._sidearm, self._motion = False, True
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self.update)
        self.visibleChanged.connect(self._run)
        self.changed.connect(self._run)
        self._run()

    def _run(self) -> None:
        if self.isVisible() and self._motion:
            if not self._timer.isActive():
                self._timer.start()
        else:
            self._timer.stop()
        self.update()

    def _property(kind, field):     # noqa: N805
        def read(self):
            return getattr(self, field)

        def write(self, value):
            if value != getattr(self, field):
                setattr(self, field, value)
                self.changed.emit()
        return read, write

    injuries = Property("QVariantList", *_property(list, "_injuries"),
                        notify=changed)
    holding = Property(str, *_property(str, "_holding"), notify=changed)
    back = Property(int, *_property(int, "_back"), notify=changed)
    sidearm = Property(bool, *_property(bool, "_sidearm"), notify=changed)
    motion = Property(bool, *_property(bool, "_motion"), notify=changed)

    def _project(self, points: np.ndarray):
        x, y, z = points[:, 0], points[:, 1], points[:, 2]
        up = y * math.sin(TILT) + z * math.cos(TILT)
        depth = y * math.cos(TILT) - z * math.sin(TILT)
        zoom = DISTANCE / (DISTANCE + depth)
        size = min(self.width() / 1.35, self.height() / 2.35)
        return np.column_stack((self.width() / 2 + x * zoom * size,
                                self.height() * .505 - up * zoom * size)), depth

    def paint(self, painter: QPainter) -> None:
        if self.width() < 40 or self.height() < 40:
            return
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        now = time.monotonic()
        self._floor(painter)
        tiers = {hurt["part"].casefold(): hurt["tier"]
                 for hurt in self._injuries}
        pulse = 0.5 + 0.5 * math.sin(now * 4) if self._motion else 1.0
        looks = {ACCENT: _look("#2f93b0"), GLASS: _look("#ffbe5c"),
                 GUN: _look("#c9d6e2")}
        for i, part in enumerate(PARTS):
            looks[SUIT + i] = _look(TIERS.get(tiers.get(part), "#40bed6"))
        model = figure(self._holding, min(2, self._back), self._sidearm)
        # The figure faces you and turns slowly all the way round.
        angle = math.pi - .45 + (now * .38 if self._motion else 0)
        c, s = math.cos(angle), math.sin(angle)
        turn = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
        pixels, _ = self._project(model.points @ turn.T)
        depth = self._project(model.middles @ turn.T)[1]
        a, b, d = (pixels[model.first + i] for i in range(3))
        facing = ((b[:, 0] - a[:, 0]) * (d[:, 1] - a[:, 1])
                  - (b[:, 1] - a[:, 1]) * (d[:, 0] - a[:, 0])) < 0
        shine = np.abs(model.normals @ turn.T
                       @ (LIGHT / np.linalg.norm(LIGHT)))
        points = [QPointF(x, y) for x, y in pixels.tolist()]
        for i in np.argsort(-depth).tolist():
            if not facing[i]:
                continue
            material, light = model.materials[i], float(shine[i])
            if material >= SUIT and PARTS[material - SUIT] in tiers:
                light = min(1.0, .35 + .4 * light + .35 * pulse)
            pen, brush = looks[material][int(light * (SHADES - 1))]
            painter.setPen(pen)
            painter.setBrush(brush)
            painter.drawPolygon(points[model.faces[i]])

    def _floor(self, painter: QPainter) -> None:
        steps = np.linspace(0, 2 * np.pi, 49)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for radius, alpha in ((.42, 150), (.36, 70), (.54, 50)):
            ring = np.column_stack((radius * np.sin(steps),
                                    radius * np.cos(steps),
                                    np.full(len(steps), -1.0)))
            painter.setPen(QPen(QColor(79, 209, 224, alpha), 1.6))
            painter.drawPolyline(QPolygonF(
                [QPointF(x, y) for x, y in self._project(ring)[0].tolist()]))
        middle = QPointF(*self._project(np.array([[0, 0, -1.0]]))[0][0])
        glow = QRadialGradient(middle, self.height() * .24)
        glow.setColorAt(0, QColor(79, 209, 224, 60))
        glow.setColorAt(1, QColor(79, 209, 224, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(glow)
        painter.drawEllipse(middle, self.height() * .24, self.height() * .07)
