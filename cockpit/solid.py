"""The ship and the figure as holograms for the graphics card.

Every corner carries its colour, what it is made of in the colour's fourth
number, and how far it is from an edge; Solid.qml makes them glow.
"""
from __future__ import annotations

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
LIGHT, DEEP = "#46c4e4", "#2f8fd0"      # what the holograms are made of
# One worker builds the shapes, so a new gun never makes the screen stutter.
_worker = ThreadPoolExecutor(1, "shapes")
CREASE = 0.88                       # two faces closer than 28 degrees are one
TIERS = {1: "#f0303c", 2: "#ff7a1a", 3: "#ffbe2a"}


def _rgb(color: str) -> np.ndarray:
    return np.array([int(color[i:i + 2], 16) for i in (1, 3, 5)]) / 255


def _table(paint: dict) -> np.ndarray:
    table = np.zeros((32, 4), np.float32)
    for material, (color, kind) in paint.items():
        table[material] = (*_rgb(color), kind)
    return table


def edges(points: np.ndarray, kind: np.ndarray) -> np.ndarray:
    """For every corner how far it is from its triangle's three edges, 0 to 1.

    The shader draws a line of light where that reaches 0. Edges inside a flat
    or softly curved surface are given 1 all along, so they stay unseen.
    """
    count = len(points) // 3
    if not count:
        return np.zeros((0, 3), np.float32)
    _, spot = np.unique(np.round(points, 4), axis=0, return_inverse=True)
    spot = spot.reshape(count, 3)
    corners = points.reshape(count, 3, 3)
    normal = np.cross(corners[:, 1] - corners[:, 0],
                      corners[:, 2] - corners[:, 0])
    normal /= np.maximum(np.linalg.norm(normal, axis=1), 1e-12)[:, None]
    # The edge across from each corner.
    ends = np.sort(np.stack((spot[:, [1, 2, 0]], spot[:, [2, 0, 1]]), 2), 2)
    key = (ends[..., 0] * (spot.max() + 1) + ends[..., 1]).ravel()
    owner = np.repeat(np.arange(count), 3)
    order = np.argsort(key, kind="stable")
    _, first, times = np.unique(key[order], return_index=True,
                                return_counts=True)
    sharp = np.ones(len(key), bool)
    pair = first[times == 2]
    one, two = order[pair], order[pair + 1]
    soft = (np.einsum("ij,ij->i", normal[owner[one]], normal[owner[two]])
            > CREASE) & (kind[::3][owner[one]] == kind[::3][owner[two]])
    sharp[one[soft]] = sharp[two[soft]] = False
    out = np.repeat(np.eye(3, dtype=np.float32)[None], count, axis=0)
    # out[triangle, corner, edge]
    out = np.where(sharp.reshape(count, 1, 3), out, 1.0)
    return out.reshape(-1, 3)


def _mesh(faces):
    points, normals, kind = triangles(faces)
    return points, normals, kind, edges(points, kind)


@lru_cache(maxsize=8)
def ship_mesh(name: str):
    with fine():
        return _mesh(builder_for(name)())


@lru_cache(maxsize=16)
def body_mesh(look: str, hand: str, slung: str, hip: str):
    with fine():
        return _mesh(bodyview.parts(look, hand, slung, hip))


SHIP_PAINT = {HULL: (LIGHT, PAINTED), ACCENT: (DEEP, METAL),
              GLASS: (LIGHT, CLEAR), ENGINE: ("#8fe4ff", GLOW)}


def body_paint(hurt: dict) -> np.ndarray:
    paint = {GUN: ("#bfeaf5", METAL), ACCENT: (DEEP, METAL),
             GLASS: (LIGHT, CLEAR), HULL: (LIGHT, PAINTED)}
    for part in range(6):
        paint[SUIT + part] = ("#3a9ad8", CLOTH)
        paint[PLATE + part] = (LIGHT, PAINTED)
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
        points, normals, kind, edge = mesh
        rows = np.empty((len(points), 13), np.float32)
        # The parts have z up; the 3D engine has y up and -z ahead.
        for at, source in ((0, points * 100), (3, normals)):
            rows[:, at] = source[:, 0]
            rows[:, at + 1] = source[:, 2]
            rows[:, at + 2] = -source[:, 1]
        rows[:, 6:10] = table[kind]
        rows[:, 10:] = edge
        self.clear()
        self.setStride(52)
        self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Triangles)
        kinds = QQuick3DGeometry.Attribute
        for what, start in ((kinds.PositionSemantic, 0),
                            (kinds.NormalSemantic, 12),
                            (kinds.ColorSemantic, 24),
                            (kinds.TangentSemantic, 40)):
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
                self._ask(ship_mesh, (name,), _table(SHIP_PAINT))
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
