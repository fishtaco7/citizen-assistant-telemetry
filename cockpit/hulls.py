"""Original ship shapes for the hologram, built from a few simple parts.

Every kind of ship has a shape here; fleet.py has some particular ships. None
are files from the game, whose artwork belongs to Cloud Imperium Games.
x is right, y is forward, z is up; a ship is about two units long.
"""
from __future__ import annotations

import re
from contextlib import contextmanager
from functools import lru_cache

import numpy as np

from . import smooth

HULL, GLASS, ENGINE, ACCENT = range(4)
_fine = False                       # building for the graphics card


@contextmanager
def fine():
    """Parts made inside this are smooth surfaces, not a few flat faces."""
    global _fine
    _fine = True
    try:
        yield
    finally:
        _fine = False

KINDS = (
    ("rover", r"cyclone|ursa|rover|ballista|nova|storm|spartan|roc|ptv|mule|"
              r"dragonfly|nox|x1|hoverquad|pulse|stv|centurion|atls|mtc"),
    ("miner", r"prospector|mole|orion|vulture|golem|reclaimer|salvation|"
              r"fortune|arrastra"),
    ("capital", r"idris|javelin|polaris|hammerhead|perseus|carrack|890|"
                r"kraken|nautilus|endeavor|galaxy|odyssey|pioneer|bengal|"
                r"merchantman"),
    ("hauler", r"hull|caterpillar|hercules|c1|c2|m2|a2|freelancer|cutlass|"
               r"starfarer|raft|constellation|andromeda|taurus|aquila|zeus|"
               r"railen|ironclad|corsair|spirit|valkyrie|nomad|titan|intrepid|"
               r"asgard|apollo|cutter|reliant|mercury|600i|400i|starlancer|"
               r"liberator|clipper|shiv|terrapin|expanse"),
)


def kind_of(name: str) -> str:
    words = name.casefold()
    for kind, pattern in KINDS:
        if re.search(rf"\b(?:{pattern})", words):
            return kind
    return "fighter"


def _loft(sections, material=HULL, x=0.0, chamfer=0.55):
    """A body through cross-sections (y, z, half width, half height)."""
    if _fine:
        return smooth.loft(sections, material, x, chamfer)
    ring = [(chamfer, 1), (1, .35), (1, -.45), (chamfer, -1),
            (-chamfer, -1), (-1, -.45), (-1, .35), (-chamfer, 1)]
    loops = [[(x + a * w, y, z + b * h) for a, b in ring]
             for y, z, w, h in sections]
    faces = []
    for one, two in zip(loops, loops[1:]):
        for i in range(8):
            j = (i + 1) % 8
            faces.append(([one[i], one[j], two[j], two[i]], material))
    faces.append((loops[0][::-1], material))
    faces.append((loops[-1], material))
    return faces


def _plate(outline, thickness, material=HULL):
    """A thin wing or fin: the outline is its middle line, in space."""
    if _fine:
        return smooth.plate(outline, thickness, material)
    points = np.asarray(outline, float)
    normal = np.cross(points[1] - points[0], points[2] - points[0])
    normal *= thickness / np.linalg.norm(normal)
    top, bottom = points + normal, points - normal
    count = len(points)
    faces = [([*map(tuple, top)], material),
             ([*map(tuple, bottom[::-1])], material)]
    for i in range(count):
        j = (i + 1) % count
        faces.append(([tuple(top[i]), tuple(bottom[i]), tuple(bottom[j]),
                       tuple(top[j])], material))
    return faces


def _wing(stations, material=HULL):
    """A thick wing that can melt into the body, through stations
    (x, front edge, back edge, z, half thickness), from root to tip."""
    if _fine:
        return smooth.wing(stations, material)
    loops = []
    for x, front, back, z, thick in stations:
        deep = front - back
        loops.append([(x, front, z), (x, front - .3 * deep, z + thick),
                      (x, front - .75 * deep, z + .75 * thick), (x, back, z),
                      (x, front - .75 * deep, z - .5 * thick),
                      (x, front - .3 * deep, z - .6 * thick)])
    faces = [loops[0], loops[-1]]
    for one, two in zip(loops, loops[1:]):
        faces += [[one[i], one[(i + 1) % 6], two[(i + 1) % 6], two[i]]
                  for i in range(6)]
    middles = [np.mean(loop, axis=0) for loop in loops]
    out = []
    for number, face in enumerate(faces):
        part = (number - 2) // 6
        middle = ((middles[part] + middles[part + 1]) / 2 if number > 1
                  else np.mean(middles, axis=0))
        a, b, c = (np.asarray(face[i]) for i in range(3))
        outward = np.dot(np.cross(b - a, c - a),
                         np.mean(face, axis=0) - middle)
        out.append((face if outward > 0 else face[::-1], material))
    return out


def _block(rings, material=HULL):
    """Armour with hard edges, through rings (y, ((x, z), ...)) that all have
    the same number of corners. Each ring should bulge outwards."""
    loops = [[(x, y, z) for x, z in corners] for y, corners in rings]
    count = len(loops[0])
    faces = [loops[0][::-1], loops[-1]]
    for one, two in zip(loops, loops[1:]):
        for i in range(count):
            a, b, c, d = one[i], one[(i + 1) % count], two[(i + 1) % count], two[i]
            # Four corners are seldom level, so every side is two triangles.
            faces += [[a, b, c], [a, c, d]]
    inside = np.mean([point for loop in loops for point in loop], axis=0)
    volume = 0
    for face in faces:
        corners = np.asarray(face) - inside
        for b, c in zip(corners[1:], corners[2:]):
            volume += np.dot(corners[0], np.cross(b, c))
    return [(face if volume > 0 else face[::-1], material) for face in faces]


def _box(x1, x2, y1, y2, z1, z2, material=HULL):
    ring = ((x1, z1), (x2, z1), (x2, z2), (x1, z2))
    return _block([(y1, ring), (y2, ring)], material)


def _tube(x, z, profile, material=HULL):
    """A round body along the ship, through (y, radius)."""
    angles = np.linspace(0, 2 * np.pi, 25 if _fine else 11)[:-1]
    return _block([(y, [(x + r * np.cos(a), z + r * np.sin(a))
                        for a in angles]) for y, r in profile], material)


def _glow(x, y, z, radius):
    """The lit end of an engine, seen from behind."""
    angles = np.linspace(0, 2 * np.pi, 25 if _fine else 9)[:-1]
    return [([(x + radius * np.cos(a), y, z + radius * np.sin(a))
              for a in angles], ENGINE)]


def _engine(x, y, z, radius, length=0.3):
    out = _loft([(y, z, radius * .8, radius * .8),
                 (y + length * .3, z, radius, radius),
                 (y + length, z, radius * .75, radius * .75)], ACCENT, x, .5)
    angles = np.linspace(0, 2 * np.pi, 25 if _fine else 9)[:-1]
    disc = [(x + radius * .62 * np.cos(a), y - .012,
             z + radius * .62 * np.sin(a)) for a in angles]
    return out + [(disc, ENGINE)]


def _both(faces):
    """The part and its mirror image on the other side."""
    return faces + [([(-x, y, z) for x, y, z in face][::-1], material)
                    for face, material in faces]


def _fighter():
    out = _loft([(-.72, .02, .13, .10), (-.35, .03, .20, .13),
                 (.10, .02, .17, .12), (.55, -.01, .09, .07),
                 (1.0, -.03, .02, .018)])
    out += _loft([(-.02, .13, .06, .03), (.14, .17, .085, .07),
                  (.36, .12, .06, .05), (.52, .06, .02, .02)], GLASS)
    out += _both(_loft([(-.62, -.01, .09, .08), (-.1, -.01, .10, .09),
                        (.16, -.02, .06, .05)], HULL, .25))
    out += _both(_plate([(.28, .12, 0), (.95, -.34, -.07), (.97, -.55, -.07),
                         (.30, -.48, 0)], .016))
    out += _both(_plate([(.10, .62, -.02), (.34, .40, -.03), (.33, .30, -.03),
                         (.10, .40, -.02)], .010, ACCENT))
    out += _both(_plate([(.27, -.28, .07), (.42, -.62, .36), (.42, -.78, .36),
                         (.27, -.62, .07)], .012, ACCENT))
    out += _both(_loft([(-.30, -.09, .022, .022), (.22, -.09, .016, .016)],
                       ACCENT, .70))
    return out + _both(_engine(.25, -.84, -.01, .095))


def _miner():
    out = _loft([(-.60, .02, .24, .17), (-.1, .04, .30, .21),
                 (.35, .03, .27, .20), (.62, -.01, .17, .13)])
    out += _loft([(.18, .16, .15, .08), (.42, .13, .20, .13),
                  (.66, .02, .13, .11), (.74, -.03, .06, .05)], GLASS)
    out += _both(_loft([(-.62, -.05, .13, .13), (-.52, -.05, .16, .16),
                        (-.02, -.05, .16, .16), (.08, -.05, .13, .13)],
                       ACCENT, .52, .7))
    out += _both(_plate([(.26, .05, .12), (.60, -.05, .16), (.60, -.42, .16),
                         (.26, -.38, .12)], .025))
    out += _loft([(.30, -.24, .05, .045), (.72, -.27, .045, .04),
                  (.78, -.27, .07, .06), (.92, -.27, .055, .05),
                  (1.02, -.27, .02, .02)], ACCENT)
    return out + _both(_engine(.62, -.76, .20, .10)
                       + _engine(.17, -.80, .03, .09))


def _hauler():
    out = _loft([(-.78, .02, .27, .20), (-.70, .02, .31, .23),
                 (.22, .02, .31, .23), (.40, .03, .22, .17),
                 (.66, .01, .19, .14), (.96, -.05, .07, .05)])
    out += _loft([(.42, .15, .12, .05), (.60, .12, .15, .07),
                  (.80, .03, .09, .05)], GLASS)
    for y in (-.50, -.22, .06):
        out += _loft([(y - .10, .25, .24, .035), (y + .10, .25, .24, .035)],
                     ACCENT)
    out += _both(_plate([(.29, .10, .08), (.60, -.18, .10), (.60, -.52, .10),
                         (.29, -.50, .08)], .025))
    return out + _both(_engine(.63, -.70, .10, .125, .55)
                       + _engine(.17, -.92, .02, .10, .2))


def _capital():
    out = _loft([(-.85, 0, .24, .15), (-.50, 0, .32, .18), (.0, 0, .27, .16),
                 (.50, -.01, .18, .12), (.85, -.03, .13, .08),
                 (1.05, -.04, .05, .04)], chamfer=.7)
    out += _loft([(-.60, .20, .13, .07), (-.30, .22, .15, .09),
                  (-.10, .19, .08, .05)], ACCENT)
    out += _loft([(-.24, .30, .09, .03), (-.12, .28, .08, .03)], GLASS)
    out += _both(_plate([(.25, -.05, 0), (.58, -.42, -.02), (.58, -.74, -.02),
                         (.26, -.70, 0)], .03))
    for y in (.12, .42):
        out += _both(_loft([(y - .06, .13, .045, .035), (y + .05, .13, .04,
                                                          .03)], ACCENT, .11))
    return out + _both(_engine(.12, -.98, 0, .085, .2)
                       + _engine(.52, -.88, -.02, .075, .3))


def _rover():
    out = _loft([(-.70, .04, .30, .12), (-.2, .06, .33, .15),
                 (.35, .04, .30, .12), (.72, -.02, .22, .06)])
    out += _loft([(-.25, .22, .20, .07), (.05, .24, .22, .09),
                  (.34, .16, .20, .04)], GLASS)
    for y in (-.48, .02, .50):
        wheel = [(y + .17 * np.cos(a), -.10 + .17 * np.sin(a))
                 for a in np.linspace(0, 2 * np.pi, 11)[:-1]]
        out += _both(_plate([(.42, py, pz) for py, pz in wheel], .055, ACCENT))
    return out


KIND_SHAPES = {"fighter": _fighter, "miner": _miner, "hauler": _hauler,
               "capital": _capital, "rover": _rover}


class Hull:
    """A shape prepared for drawing: points, faces, and what never changes."""

    def __init__(self, parts):
        points, self.faces = [], []
        for corners, _material in parts:
            self.faces.append(slice(len(points), len(points) + len(corners)))
            points.extend(corners)
        self.points = np.asarray(points, float)
        self.materials = [material for _corners, material in parts]
        first = np.array([face.start for face in self.faces])
        sizes = np.array([len(corners) for corners, _material in parts])
        self.first = first
        self.middles = (np.add.reduceat(self.points, first)
                        / sizes[:, None])
        a, b, c = (self.points[first + i] for i in range(3))
        normals = np.cross(b - a, c - a)
        length = np.linalg.norm(normals, axis=1, keepdims=True)
        self.normals = normals / np.where(length > 0, length, 1)


def builder_for(name: str):
    """The ship's own shape if there is one, else that of its kind."""
    from .fleet import SHIPS
    for pattern, build in SHIPS:
        if re.search(pattern, name.casefold()):
            return build
    return KIND_SHAPES[kind_of(name)]


@lru_cache(maxsize=32)
def hull_for(name: str) -> Hull:
    build = builder_for(name)
    if build in KIND_SHAPES.values():
        return hull(kind_of(name))
    return Hull(build())


@lru_cache(maxsize=None)
def hull(kind: str) -> Hull:
    return Hull(KIND_SHAPES[kind]())
