"""Rounded versions of the building parts, for drawing on the graphics card.

hulls.py describes every part with a few sections or corners. Its flat faces
are what the plain drawing uses; here the same descriptions become fine,
curved surfaces with bevelled edges.
"""
from __future__ import annotations

import numpy as np

CREASE = np.cos(np.radians(42))     # sharper edges than this stay sharp


def _curve(knots, values, at):
    """A smooth line through the values that never overshoots them."""
    knots, values = np.asarray(knots, float), np.asarray(values, float)
    if len(knots) < 3:
        return np.interp(at, knots, values)
    step = np.diff(knots)
    slope = np.diff(values) / step
    lean = np.zeros(len(knots))
    same = slope[:-1] * slope[1:] > 0
    w1, w2 = 2 * step[1:] + step[:-1], step[1:] + 2 * step[:-1]
    with np.errstate(divide="ignore", invalid="ignore"):
        mean = (w1 + w2) / (w1 / slope[:-1] + w2 / slope[1:])
    lean[1:-1] = np.where(same, mean, 0)
    lean[0], lean[-1] = slope[0], slope[-1]
    i = np.clip(np.searchsorted(knots, at) - 1, 0, len(step) - 1)
    t = (at - knots[i]) / step[i]
    return ((1 + 2 * t) * (1 - t) ** 2 * values[i]
            + t * (1 - t) ** 2 * step[i] * lean[i]
            + t * t * (3 - 2 * t) * values[i + 1]
            + t * t * (t - 1) * step[i] * lean[i + 1])


def _skin(loops, material):
    """Faces between loops of points, closed at both ends."""
    faces = []
    count = len(loops[0])
    for one, two in zip(loops, loops[1:]):
        faces += [([one[i], one[(i + 1) % count], two[(i + 1) % count],
                    two[i]], material) for i in range(count)]
    faces.append((list(loops[0][::-1]), material))
    faces.append((list(loops[-1]), material))
    return faces


def loft(sections, material, x=0.0, chamfer=0.55):
    sections = np.asarray(sections, float)
    if sections[0, 0] > sections[-1, 0]:
        sections = sections[::-1]
    ys = sections[:, 0]
    length = ys[-1] - ys[0]
    if length <= 0:
        return []
    # Rounded ends: the last bit curves in towards a slightly smaller face.
    ends = [min(length * .22, .30 * min(sections[i, 2], sections[i, 3]))
            for i in (0, -1)]
    at = [np.linspace(a, b, 4 if len(ys) > 2 else 3)[:-1]
          for a, b in zip(ys, ys[1:])]
    at = np.unique(np.concatenate(at + [ys[-1:]] + [
        ys[0] + ends[0] * np.array([.1, .4, 1]),
        ys[-1] - ends[1] * np.array([.1, .4, 1])]).round(6))
    z, w, h = (_curve(ys, sections[:, i], at) for i in (1, 2, 3))
    near = np.minimum((at - ys[0]) / ends[0], (ys[-1] - at) / ends[1])
    shrink = 1 - .24 * (1 - np.sqrt(1 - (1 - np.clip(near, 0, 1)) ** 2))
    power = 2 / np.clip(2.2 + 9 * (chamfer - .5), 2.2, 7)
    # Small parts need fewer points to look round.
    around = 4 * int(np.clip(2 + 32 * sections[:, 2:].max(), 2, 7))
    angle = np.pi / 2 - np.arange(around) * 2 * np.pi / around
    across = np.sign(np.cos(angle)) * np.abs(np.cos(angle)) ** power
    up = np.sign(np.sin(angle)) * np.abs(np.sin(angle)) ** power
    loops = [[(x + a * ww * s, y, zz + b * hh * s) for a, b in zip(across, up)]
             for y, zz, ww, hh, s in zip(at, z, w, h, shrink)]
    return _skin(loops, material)


def plate(outline, thickness, material):
    points = np.asarray(outline, float)
    normal = np.cross(points[1] - points[0], points[2] - points[0])
    normal /= np.linalg.norm(normal)
    middle = points.mean(axis=0)
    out = points - middle
    size = np.linalg.norm(out, axis=1, keepdims=True)
    inset = out * (1 - np.minimum(thickness * .8 / size, .35))
    loops = [middle + shape + normal * thickness * level
             for shape, level in ((inset, -1), (out, -.45), (out, .45),
                                  (inset, 1))]
    return _outward(_skin([list(map(tuple, loop)) for loop in loops],
                          material))


def _outward(faces):
    """Faces of one closed part, turned so that they all look out."""
    volume = 0.0
    for face, _material in faces:
        a = np.asarray(face[0])
        for b, c in zip(face[1:], face[2:]):
            volume += np.dot(a, np.cross(b, c))
    if volume > 0:
        return faces
    return [(face[::-1], material) for face, material in faces]


def wing(stations, material):
    stations = np.asarray(stations, float)
    path = np.concatenate([[0], np.cumsum(np.linalg.norm(
        np.diff(stations[:, [0, 3]], axis=0), axis=1))])
    at = np.unique(np.concatenate([np.linspace(a, b, 5) for a, b in
                                   zip(path, path[1:])]).round(6))
    x, front, back, z, thick = (np.interp(at, path, stations[:, i])
                                for i in range(5))
    thick = thick * np.where(at >= at[-1], .45, 1)
    deep = np.array([0, .015, .06, .14, .26, .42, .6, .8, 1])
    high = np.array([0, .30, .58, .82, .98, 1, .86, .52, .10])
    loops = []
    for i in range(len(at)):
        line = front[i] - deep * (front[i] - back[i])
        top = [(x[i], y, z[i] + thick[i] * h) for y, h in zip(line, high)]
        low = [(x[i], y, z[i] - .6 * thick[i] * h)
               for y, h in zip(line[1:], high[1:])]
        loops.append(top + low[::-1])
    return _outward(_skin(loops, material))


def _ears(face) -> list:
    """Triangles that fill a flat outline, also one with inward corners."""
    points = np.asarray(face, float)
    normal = np.cross(points, np.roll(points, -1, axis=0)).sum(axis=0)
    left, out = list(range(len(points))), []

    def turn(i, j, k):
        return np.dot(np.cross(points[j] - points[i], points[k] - points[i]),
                      normal)

    while len(left) > 3:
        for at in range(len(left)):
            i, j, k = left[at - 1], left[at], left[(at + 1) % len(left)]
            if turn(i, j, k) > 0 and not any(
                    turn(i, j, p) >= 0 and turn(j, k, p) >= 0
                    and turn(k, i, p) >= 0 for p in left
                    if p not in (i, j, k)):
                break
        else:                       # a sliver: any corner will do
            i, j, k = left[-1], left[0], left[1]
        out.append((i, j, k))
        left.remove(j)
    return [[face[i] for i in ear] for ear in out + [tuple(left)]]


def triangles(faces):
    """Corners, normals and materials, three rows for every triangle."""
    corners, materials = [], []
    for face, material in faces:
        if len(face) == 4:
            a, b, c, d = face
            corners += [a, b, c, a, c, d]
            materials += [material] * 2
        elif len(face) < 12:        # a plate; its outline may bend inwards
            for ear in _ears(face):
                corners += ear
                materials.append(material)
        else:
            middle = tuple(np.mean(face, axis=0))
            for i, one in enumerate(face):
                corners += [middle, one, face[(i + 1) % len(face)]]
            materials += [material] * len(face)
    points = np.asarray(corners, float)
    a, b, c = points[::3], points[1::3], points[2::3]
    turn = np.cross(b - a, c - a)
    size = np.linalg.norm(turn, axis=1)
    keep = size > 1e-9
    points = points.reshape(-1, 3, 3)[keep].reshape(-1, 3)
    kind = np.repeat(np.asarray(materials)[keep], 3)
    weighted = np.repeat(turn[keep], 3, axis=0)
    flat = weighted / np.linalg.norm(weighted, axis=1, keepdims=True)
    # Corners that meet share a normal, unless the edge between them is sharp.
    key = np.round(points * 20000).astype(np.int64)
    _, group = np.unique(np.column_stack((key, kind)), axis=0,
                         return_inverse=True)
    order = np.argsort(group.ravel(), kind="stable")
    sorted_group = group.ravel()[order]
    normals = np.zeros_like(flat)
    longest = int(np.bincount(sorted_group).max())
    for shift in range(-min(longest, 40) + 1, min(longest, 40)):
        other = np.arange(len(order)) + shift
        ok = (other >= 0) & (other < len(order))
        mine, theirs = order[ok], order[other[ok]]
        same = sorted_group[ok] == sorted_group[other[ok]]
        mine, theirs = mine[same], theirs[same]
        soft = np.einsum("ij,ij->i", flat[mine], flat[theirs]) > CREASE
        np.add.at(normals, mine[soft], weighted[theirs[soft]])
    normals /= np.linalg.norm(normals, axis=1, keepdims=True)
    return points, normals, kind
