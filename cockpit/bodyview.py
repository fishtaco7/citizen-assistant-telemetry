"""The hologram of you: your armour, your weapons and your injuries.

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

from .gear import (GUN, HEAD, LEFT_ARM, LEFT_LEG, LONG, PLATE, RIGHT_ARM,
                   RIGHT_LEG, SUIT, TORSO, gun, placed)
from .hulls import ACCENT, GLASS, Hull, _loft

FRAME_MS = 120                      # it turns slowly
TILT = math.radians(14)
DISTANCE = 6.0
LIGHT = np.array([-0.45, -0.62, 0.64])
SHADES = 20
PARTS = ("head", "torso", "left arm", "right arm", "left leg", "right leg")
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


def _shell(sections, material, lip=.012):
    """An armour plate: like ``_upright``, with its two ends bevelled."""
    first, last = sections[0], sections[-1]
    x, y, up, w, d = first
    a, b, top, c, e = last
    return _upright([(x, y, up - lip, w * .82, d * .82), *sections,
                     (a, b, top + lip, c * .82, e * .82)], material)


def _along(sections, material):
    """A part that points forward, through (x, y, z, radius)."""
    faces = _loft([(y, z, r, r) for _x, y, z, r in sections], material)
    ys = [s[1] for s in sections]
    xs = [s[0] for s in sections]
    return [([(x + float(np.interp(y, ys, xs)), y, z) for x, y, z in face],
             what) for face, what in faces]


def _head(style: str, weight: int) -> list:
    if style == "bare":
        return _upright([(0, 0, .70, .055, .055), (0, .01, .75, .065, .08),
                         (0, .01, .84, .085, .10), (0, .0, .93, .08, .095),
                         (0, .0, .98, .04, .05)], SUIT + HEAD)
    grow = 1 + .04 * weight
    out = _upright([(0, 0, .70, .06, .06), (0, .01, .76, .10 * grow, .11),
                    (0, .01, .88, .125 * grow, .14), (0, .0, .97, .095 * grow,
                                                      .11),
                    (0, .0, 1.01, .04, .05)],
                   (PLATE if weight else SUIT) + HEAD)
    if style == "bubble":           # an undersuit helmet is nearly all glass
        return out + _upright([(0, .09, .765, .07, .04), (0, .10, .80, .10,
                                                          .055),
                               (0, .10, .89, .108, .06), (0, .07, .965, .07,
                                                          .045)], GLASS)
    if weight < 3:
        return out + _upright([(0, .115, .785, .066, .035),
                               (0, .128, .86, .096, .045),
                               (0, .118, .925, .078, .04)], GLASS)
    for side in (-1, 1):            # ear pieces
        out += _shell([(side * .118, 0, .82, .022, .04),
                       (side * .122, 0, .90, .022, .04)], ACCENT)
    # Heavy: a narrow visor over a strong jaw, and a ridge on top.
    out += _upright([(0, .115, .84, .098, .04), (0, .125, .87, .105, .045),
                     (0, .115, .905, .095, .04)], GLASS)
    out += _upright([(0, .10, .725, .05, .045), (0, .115, .78, .075, .055),
                     (0, .115, .825, .07, .05)], ACCENT)
    return out + _upright([(0, -.01, .98, .022, .10), (0, -.01, 1.03, .015,
                                                       .07)], ACCENT)


def _torso(weight: int) -> list:
    out = _upright([(0, 0, -.09, .10, .085), (0, 0, -.02, .152, .108),
                    (0, 0, .09, .150, .108), (0, 0, .22, .128, .096),
                    (0, .01, .34, .158, .115), (0, .01, .48, .188, .128),
                    (0, 0, .60, .195, .118), (0, 0, .665, .135, .092),
                    (0, 0, .72, .070, .072)],
                   SUIT + TORSO)
    if not weight:                  # only the straps of the undersuit
        for x in (-.10, .10):
            out += _upright([(x, .09, .30, .018, .05), (x, .09, .60, .018,
                                                        .05)], ACCENT)
        return out
    plate, more = PLATE + TORSO, .014 * weight
    for side in (-1, 1):            # the chest, in two halves
        out += _shell([(side * .062, .085, .37, .045 + more / 2, .045 + more),
                       (side * .080, .105, .47, .068 + more / 2, .052 + more),
                       (side * .080, .095, .56, .070 + more / 2, .046 + more),
                       (side * .070, .075, .62, .052 + more / 2, .035
                        + more)], plate)
    out += _shell([(0, .10, .40, .012, .058 + more),
                   (0, .11, .58, .012, .050 + more)], ACCENT)
    out += _shell([(0, -.08, .34, .11 + more, .05),
                   (0, -.09, .48, .145 + more, .055),
                   (0, -.08, .60, .14 + more, .05)], plate)
    if weight > 1:                  # belly plates and a belt
        for row in range(3):
            out += _shell([(0, .060, .145 + .068 * row, .082 + more
                            + .006 * row, .050),
                           (0, .064, .180 + .068 * row, .088 + more
                            + .006 * row, .052)], plate, .008)
        out += _upright([(0, 0, .02, .165 + more / 2, .125),
                         (0, 0, .09, .165 + more / 2, .125)], ACCENT)
    if weight > 2:                  # a high collar and pouches
        out += _shell([(0, -.02, .645, .165, .125), (0, -.02, .70, .135,
                                                     .118)], plate)
        for x in (-.13, 0, .13):
            out += _upright([(x, .14, .03, .04, .035), (x, .14, .12, .04,
                                                        .035)], ACCENT)
    return out


def _pack(weight: int) -> list:
    if not weight:                  # the small life support of a suit
        return _upright([(0, -.13, .34, .07, .035), (0, -.13, .56, .08, .035)],
                        ACCENT)
    wide, deep = .11 + .02 * weight, .045 + .02 * weight
    out = _upright([(0, -.13 - deep, .20 - .03 * weight, wide * .85, deep * .8),
                    (0, -.13 - deep, .30, wide, deep),
                    (0, -.13 - deep, .60, wide, deep),
                    (0, -.12 - deep, .68, wide * .8, deep * .7)], ACCENT)
    if weight > 2:                  # side pods and a roll on top
        for x in (-wide - .035, wide + .035):
            out += _upright([(x, -.14 - deep, .24, .035, deep * .7),
                             (x, -.14 - deep, .52, .035, deep * .7)],
                            PLATE + TORSO)
        out += _upright([(0, -.13 - deep, .69, wide, .05),
                         (0, -.13 - deep, .76, wide, .05)], PLATE + TORSO)
    return out


def _arm(side: int, weight: int, hand: str) -> list:
    part = LEFT_ARM if side < 0 else RIGHT_ARM
    suit, plate = SUIT + part, PLATE + part
    out = _upright([(side * .335, -.02, .30, .053, .058),
                    (side * .30, 0, .58, .066, .072),
                    (side * .255, 0, .665, .072, .076),
                    (side * .20, 0, .715, .045, .06)], suit)
    if hand in LONG:
        reach, palm = (.42, .06) if side < 0 else (.24, .10)
        line = [(side * .345, -.05, .30), (side * .24, .12, .31),
                (palm, reach, .34)]
    elif hand and side > 0:
        line = [(.345, -.05, .30), (.32, .14, .31), (.27, .34, .34)]
    else:
        line = [(side * .345, -.02, .32), (side * .355, .03, .06),
                (side * .345, .05, -.02)]
    ahead = bool(hand) and (hand in LONG or side > 0)
    if ahead:
        out += _along([(*line[0], .054), (*line[1], .050), (*line[2], .042)],
                      suit)
    else:
        out += _upright([(x, y, z, w, w + .004) for (x, y, z), w in
                         zip(line[::-1], (.044, .048, .056))], suit)
    # A gloved hand.
    x, y, z = line[2]
    if ahead:
        out += _loft([(y - .02, z, .036, .040), (y + .05, z, .044, .046),
                      (y + .10, z - .01, .030, .036)], ACCENT, x, .6)
    else:
        out += _upright([(x, y, z - .10, .026, .034), (x, y, z - .05, .036,
                                                       .046),
                         (x, y, z + .01, .034, .040)], ACCENT)
    if not weight:
        return out
    big = .075 + .016 * weight      # shoulder guards
    out += _shell([(side * (.295 + .008 * weight), 0, .645 - big, big * .86,
                    big + .004),
                   (side * (.29 + .008 * weight), 0, .645 - big * .4, big,
                    big + .012),
                   (side * (.275 + .008 * weight), 0, .66, big * .92, big
                    + .006),
                   (side * .25, 0, .685 + .010 * weight, big * .58, big * .68)],
                  plate)
    if weight > 1:                  # a second plate below it
        out += _shell([(side * .318, -.005, .47, .060, .066),
                       (side * .308, 0, .53, .068, .076)], plate, .008)
    more = .008 + .006 * weight     # forearm guards, along the forearm
    a, b, c = (np.array(point) for point in line)
    first, last = a + (b - a) * .45, b + (c - b) * .45
    if ahead:
        out += _along([(*first, .053 + more), (*b, .050 + more),
                       (*last, .046 + more)], plate)
    else:
        out += _upright([(x, y, z, w + more, w + more) for (x, y, z), w in
                         ((last, .046), (first, .053))], plate)
    if weight > 1:                  # elbows
        out += _upright([(side * .34, -.05, .27, .045, .05),
                         (side * .34, -.05, .35, .045, .05)], ACCENT)
    return out


def _leg(side: int, weight: int) -> list:
    part = LEFT_LEG if side < 0 else RIGHT_LEG
    suit, plate = SUIT + part, PLATE + part
    out = _upright([(side * .135, -.015, -.93, .046, .052),
                    (side * .134, -.015, -.84, .046, .052),
                    (side * .131, -.028, -.69, .064, .074),
                    (side * .128, -.018, -.58, .060, .068),
                    (side * .125, .0, -.48, .055, .062),
                    (side * .122, .012, -.40, .062, .070),
                    (side * .112, .012, -.22, .084, .094),
                    (side * .098, .0, -.05, .088, .100),
                    (side * .085, 0, .03, .070, .085)], suit)
    # A boot: the shaft, the foot and a sole.
    out += _shell([(side * .135, -.018, -.89, .058, .066),
                   (side * .134, -.018, -.80, .058, .064)], ACCENT, .008)
    out += _loft([(-.105, -.935, .040, .036), (-.05, -.925, .054, .050),
                  (.06, -.935, .056, .042), (.15, -.955, .052, .026),
                  (.185, -.962, .030, .016)], suit, side * .137, .6)
    out += _loft([(-.11, -.985, .046, .014), (.06, -.985, .058, .014),
                  (.17, -.985, .048, .012)], ACCENT, side * .137, .6)
    if not weight:
        return out
    more = .010 * weight
    out += _shell([(side * .125, .045, -.505, .042 + more, .040),
                   (side * .125, .056, -.455, .050 + more, .046),
                   (side * .124, .045, -.405, .042 + more, .040)], ACCENT)
    out += _shell([(side * .134, .016, -.80, .046 + more, .048 + more),
                   (side * .132, .008, -.68, .056 + more, .064 + more),
                   (side * .128, .014, -.565, .050 + more, .056 + more)],
                  plate)
    out += _shell([(side * .124, .034, -.34, .054 + more, .056 + more),
                   (side * .120, .034, -.22, .070 + more, .070 + more),
                   (side * .112, .028, -.10, .074 + more, .076 + more)],
                  plate)
    if weight > 1:                  # a ridge down the shin
        out += _shell([(side * .134, .066 + more, -.79, .014, .016),
                       (side * .129, .066 + more, -.58, .018, .020)], ACCENT)
    if weight > 2:                  # hip guards
        out += _upright([(side * .215, 0, -.20, .025, .085),
                         (side * .205, 0, .0, .03, .095)], plate)
    return out


def parts(look: str = "", hand: str = "", slung: str = "",
          hip: str = "") -> list:
    """The figure for what the log says: see ``PlayerLog.body``."""
    style, head, torso, arms, legs, pack = (look or "visor 2 2 2 2 0").split()
    torso, arms, pack = int(torso), int(arms), int(pack)
    kind = hand.partition(":")[0]
    # A helmet is a little smaller than the shapes above.
    out = [([(x * .88, y * .88, .70 + (z - .70) * .88) for x, y, z in face],
            what) for face, what in _head(style, int(head))]
    out += _torso(torso) + _pack(pack)
    for side in (-1, 1):
        out += _arm(side, arms, kind) + _leg(side, int(legs))
    if kind in LONG:
        out += placed(gun(hand), .085, .24, .36)
    elif kind:
        out += placed(gun(hand), .265, .385, .40)
    behind = -.20 - (.09 + .04 * pack if pack else .02 * torso)
    for item, side in zip(slung.split("|"), (-1, 1)):
        if item:
            out += placed(gun(item), side * .12, behind, .40, True, side * .16)
    for item, side in zip(hip.split("|"), (1, -1)):
        if item:
            out += placed(gun(item), side * .235, .0, -.02, True)
    return out


@lru_cache(maxsize=24)
def figure(look: str = "", hand: str = "", slung: str = "",
           hip: str = "") -> Hull:
    return Hull(parts(look, hand, slung, hip))


@lru_cache(maxsize=16)
def _look(color: str) -> list:
    base = np.array(QColor(color).getRgb()[:3], float)
    out = []
    for shine in np.linspace(0, 1, SHADES):
        fill = base * (0.14 + 0.58 * shine ** 1.4)
        out.append((QPen(QColor(*(int(min(255, part * 1.1 + 15))
                                  for part in base), int(70 + 100 * shine)),
                         1),        # wider lines take far longer
                    QBrush(QColor(*(int(part) for part in fill), 240))))
    return out


class BodyView(QQuickPaintedItem):
    """Drawn flat, for computers where the solid model cannot be shown."""
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAntialiasing(True)
        self._injuries: list = []
        self._look = self._hand = self._slung = self._hip = ""
        self._motion, self._solid = True, False
        self._timer = QTimer(self)
        self._timer.setInterval(FRAME_MS)
        self._timer.timeout.connect(self.update)
        self.visibleChanged.connect(self._run)
        self.changed.connect(self._run)
        self._run()

    def _run(self) -> None:
        if self.isVisible() and self._motion and not self._solid:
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
    look = Property(str, *_property(str, "_look"), notify=changed)
    hand = Property(str, *_property(str, "_hand"), notify=changed)
    slung = Property(str, *_property(str, "_slung"), notify=changed)
    hip = Property(str, *_property(str, "_hip"), notify=changed)
    motion = Property(bool, *_property(bool, "_motion"), notify=changed)

    # A solid model stands on top of this: draw only the floor.
    solid = Property(bool, *_property(bool, "_solid"), notify=changed)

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
        if self._solid:
            return
        tiers = {hurt["part"].casefold(): hurt["tier"]
                 for hurt in self._injuries}
        pulse = 0.5 + 0.5 * math.sin(now * 4) if self._motion else 1.0
        looks = {ACCENT: _look("#2f93b0"), GLASS: _look("#ffbe5c"),
                 GUN: _look("#c9d6e2")}
        for i, part in enumerate(PARTS):
            hurt = TIERS.get(tiers.get(part))
            looks[SUIT + i] = _look(hurt or "#2f8ea6")
            looks[PLATE + i] = _look(hurt or "#6fd3e6")
        model = figure(self._look, self._hand, self._slung, self._hip)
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
            if material >= SUIT and PARTS[material % 10] in tiers:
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
