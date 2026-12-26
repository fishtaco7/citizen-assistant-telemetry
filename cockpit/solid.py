"""The ship and the figure as solid models for the graphics card.

Every corner carries its paint in its colour, and what it is made of in the
colour's fourth number; Solid.qml lights them.
"""
from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache

import numpy as np
from PySide6.QtCore import Property, QByteArray, QObject, Signal
from PySide6.QtGui import QVector3D
from PySide6.QtQuick3D import QQuick3DGeometry

from . import bodyview
from .gear import GUN, PLATE, SUIT
from .hulls import ACCENT, ENGINE, GLASS, HULL, builder_for, fine
from .smooth import triangles

PAINTED, METAL, CLEAR, GLOW, CLOTH, HURT = 0.0, 0.2, 0.4, 0.6, 0.8, 1.0
# Main paint and second colour for each maker, chosen for this app.
PAINTS = ((r"origin", "#d9dee2", "#59636c"), (r"drake", "#6c6a61", "#b57a26"),
          (r"misc", "#a7adb0", "#4d5c66"), (r"anvil", "#7f8a7c", "#454d48"),
          (r"aegis", "#8b96a3", "#3d4854"), (r"argo", "#c9cbc8", "#c9772c"),
          (r"rsi|roberts", "#b9c0c6", "#3f5f86"),
          (r"crusader", "#c3cad0", "#4c6a78"), (r"gatac", "#93a59a", "#3d6a62"))
# One worker builds the shapes, so a new gun never makes the screen stutter.
_worker = ThreadPoolExecutor(1, "shapes")
TIERS = {1: "#f0303c", 2: "#ff7a1a", 3: "#ffbe2a"}


def _rgb(color: str) -> np.ndarray:
    """The colour as light, which is what the shading works with."""
    part = np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return part ** 2.2


def _table(paint: dict) -> np.ndarray:
    table = np.zeros((32, 4), np.float32)
    for material, (color, kind) in paint.items():
        table[material] = (*_rgb(color), kind)
    return table


@lru_cache(maxsize=8)
def ship_mesh(name: str):
    with fine():
        return triangles(builder_for(name)())


@lru_cache(maxsize=16)
def body_mesh(look: str, hand: str, slung: str, hip: str):
    with fine():
        return triangles(bodyview.parts(look, hand, slung, hip))


def ship_paint(name: str) -> np.ndarray:
    main, second = next(((a, b) for pattern, a, b in PAINTS
                         if re.search(pattern, name.casefold())),
                        ("#a4adb5", "#4a5660"))
    return _table({HULL: (main, PAINTED), ACCENT: (second, METAL),
                   GLASS: ("#0c2230", CLEAR), ENGINE: ("#8fdcff", GLOW)})


def body_paint(hurt: dict) -> np.ndarray:
    paint = {GUN: ("#3a3f45", METAL), ACCENT: ("#30363d", METAL),
             GLASS: ("#20180a", CLEAR), HULL: ("#8b949c", PAINTED)}
    for part in range(6):
        paint[SUIT + part] = ("#2c3b45", CLOTH)
        paint[PLATE + part] = ("#7f8b94", PAINTED)
        if part in hurt:
            tone = (TIERS.get(hurt[part], TIERS[3]), HURT)
            paint[SUIT + part] = paint[PLATE + part] = tone
    return _table(paint)


class _News(QObject):
    """Kept apart: Qt crashes on a model class with a second signal."""
    built = Signal(object)


class _Solid(QQuick3DGeometry):
    changed = Signal()

    def _start(self) -> None:
        self._wanted: tuple = ()
        self._news = _News()
        self._news.built.connect(self._on_built)

    def _ask(self, build, words: tuple, table: np.ndarray) -> None:
        """Build a shape in the background, then show it."""
        self._wanted = wanted = (words, table.tobytes())

        news = self._news

        def work():
            if self._wanted == wanted:
                mesh = build(*words)
                try:
                    news.built.emit((wanted, mesh, table))
                except RuntimeError:
                    pass            # closed meanwhile
        _worker.submit(work)

    def _on_built(self, result) -> None:
        wanted, mesh, table = result
        if wanted == self._wanted:
            self._show(mesh, table)

    def _show(self, mesh, table: np.ndarray) -> None:
        points, normals, kind = mesh
        rows = np.empty((len(points), 10), np.float32)
        # The parts have z up; the 3D engine has y up and -z ahead.
        for at, source in ((0, points * 100), (3, normals)):
            rows[:, at] = source[:, 0]
            rows[:, at + 1] = source[:, 2]
            rows[:, at + 2] = -source[:, 1]
        rows[:, 6:] = table[kind]
        self.clear()
        self.setStride(40)
        self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
        kinds = QQuick3DGeometry.Attribute
        for what, start in ((kinds.PositionSemantic, 0),
                            (kinds.NormalSemantic, 12),
                            (kinds.ColorSemantic, 24)):
            self.addAttribute(what, start, kinds.F32Type)
        low, high = rows[:, :3].min(axis=0), rows[:, :3].max(axis=0)
        self.setBounds(QVector3D(*map(float, low)),
                       QVector3D(*map(float, high)))
        self.setVertexData(QByteArray(rows.tobytes()))
        self.update()


class ShipSolid(_Solid):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._start()
        self._name = ""

    def _get(self) -> str:
        return self._name

    def _set(self, name: str) -> None:
        if name != self._name:
            self._name = name
            if name:
                self._ask(ship_mesh, (name,), ship_paint(name))
            self.changed.emit()

    name = Property(str, _get, _set, notify=_Solid.changed)


class BodySolid(_Solid):
    def __init__(self, parent=None):
        super().__init__(parent)
        self._start()
        self._wears = ["", "", "", ""]
        self._injuries: list = []
        self._drawn = None

    def _refresh(self) -> None:
        hurt = {bodyview.PARTS.index(one["part"].casefold()): one["tier"]
                for one in self._injuries
                if one["part"].casefold() in bodyview.PARTS}
        now = (tuple(self._wears), tuple(sorted(hurt.items())))
        if now != self._drawn:
            self._drawn = now
            self._ask(body_mesh, tuple(self._wears), body_paint(hurt))

    def _worn(index):               # noqa: N805
        def read(self):
            return self._wears[index]

        def write(self, value):
            if value != self._wears[index]:
                self._wears[index] = value
                self._refresh()
                self.changed.emit()
        return read, write

    def _get_injuries(self):
        return self._injuries

    def _set_injuries(self, value):
        self._injuries = value
        self._refresh()
        self.changed.emit()

    look = Property(str, *_worn(0), notify=_Solid.changed)
    hand = Property(str, *_worn(1), notify=_Solid.changed)
    slung = Property(str, *_worn(2), notify=_Solid.changed)
    hip = Property(str, *_worn(3), notify=_Solid.changed)
    injuries = Property("QVariantList", _get_injuries, _set_injuries,
                        notify=_Solid.changed)
