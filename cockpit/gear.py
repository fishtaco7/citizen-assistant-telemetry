"""Guns and armour for the hologram of you, built from simple parts.

The game's log names what you wear and carry. Those names give the kind of
gun, its attachments and the weight of each armour piece; the shapes here are
this project's own drawings, not files taken from the game.
"""
from __future__ import annotations

import re

import numpy as np

from .hulls import ACCENT, GLASS, _loft, _plate

GUN, SUIT, PLATE = 5, 10, 20        # suit and plate: one number per body part
HEAD, TORSO, LEFT_ARM, RIGHT_ARM, LEFT_LEG, RIGHT_LEG = range(6)

# The first that fits the game's name for the item.
KINDS = (
    ("medgun", r"medgun"), ("tractor", r"_tractor_"),
    ("multitool", r"multitool|salvage_repair"), ("melee", r"melee|knife"),
    ("helmet", r"helmet"), ("s71", r"gmni_rifle"), ("parallax", r"volt_rifle"),
    ("p6", r"behr_sniper"), ("vendetta", r"_hmg_"), ("pistol", r"_pistol_"),
    ("smg", r"_smg_"), ("shotgun", r"_shotgun_"), ("sniper", r"_sniper_"),
    ("lmg", r"_lmg_"), ("launcher", r"launcher"),
    ("rifle", r"_rifle_|crossbow"),
)
LONG = {"tractor", "s71", "parallax", "p6", "vendetta", "smg", "shotgun",
        "sniper", "lmg", "launcher", "rifle"}
MODS = (("s", r"optics_tsco"), ("d", r"optics_(?:holo|rdot)"),
        ("q", r"barrel_supp"), ("c", r"barrel_(?:comp|stab)"),
        ("u", r"ubarrel_"))
WEIGHTS = (("4", r"superheavy"), ("3", r"heavy"), ("2", r"medium"),
           ("1", r"light"))


def kind_of_gun(code: str) -> str:
    words = code.casefold()
    return next((kind for kind, pattern in KINDS
                 if re.search(pattern, words)), "item" if code else "")


def mod_of(code: str) -> str:
    return next((letter for letter, pattern in MODS
                 if re.search(pattern, code.casefold())), "")


def weight_of(code: str) -> str:
    """'0' nothing, '1' light, '2' medium, '3' heavy, '4' super heavy."""
    if not code or code == "Default":
        return "0"
    return next((number for number, pattern in WEIGHTS
                 if re.search(pattern, code.casefold())), "1")


# -- guns: muzzle along +y, the grip at the origin ---------------------
def _bar(y1, y2, z, wide, high, x=0.0, material=GUN):
    return _loft([(y1, z, wide, high), (y2, z, wide, high)], material, x, .7)


def _drop(y, z, lean, long, wide=.015, deep=.03, material=GUN):
    """A grip or a magazine below the gun; lean moves its foot along y."""
    side = [(y - deep, z), (y + deep, z), (y + deep + lean, z - long),
            (y - deep + lean, z - long)]
    return _plate([(0.0, a, b) for a, b in side], wide, material)


def _s71():
    return (_bar(-.10, .20, .02, .024, .04) + _bar(.20, .40, .02, .018, .026)
            + _bar(.40, .60, .025, .008, .008)
            + _loft([(-.42, -.01, .016, .055), (-.38, .0, .018, .05),
                     (-.10, .02, .016, .022)], GUN)
            + _drop(-.03, -.02, -.04, .11) + _drop(.12, -.02, .04, .13))


def _parallax():
    return (_bar(-.34, .10, .02, .032, .055) + _bar(.10, .34, .03, .028, .038)
            + _bar(-.30, .02, .085, .018, .016, material=ACCENT)
            + _loft([(.34, .03, .034, .034), (.42, .03, .036, .036),
                     (.50, .03, .022, .022)], ACCENT)
            + _drop(-.02, -.03, -.03, .11) + _drop(-.20, -.03, -.02, .10))


def _p6():
    return (_bar(-.12, .24, .02, .024, .042) + _bar(.24, .50, .03, .014, .02)
            + _bar(.50, .84, .03, .008, .008)
            + _bar(.80, .88, .03, .014, .014)
            + _loft([(-.44, .0, .016, .06), (-.40, .01, .018, .05),
                     (-.12, .02, .014, .022)], GUN)
            + _drop(-.04, -.02, -.04, .11) + _drop(.10, -.02, .0, .10, .02,
                                                   .045))


def _vendetta():
    out = _bar(-.30, .10, .0, .045, .07) + _loft(
        [(.10, .0, .05, .05), (.16, .0, .062, .062), (.52, .0, .062, .062),
         (.56, .0, .05, .05)], ACCENT)
    for x, z in ((.028, .0), (-.028, .0), (.0, .028), (.0, -.028)):
        out += _bar(.56, .66, z, .010, .010, x)
    out += _bar(-.18, .30, .11, .010, .010)                # carrying handle
    out += _drop(-.18, .10, .0, .05, .01, .012) + _drop(.28, .10, .0, .05,
                                                        .01, .012)
    return out + _drop(-.20, -.06, -.03, .10) + _drop(.02, -.06, .0, .12, .05,
                                                      .07, ACCENT)


def _tractor():
    ring = [(.0, .30 + .10 * np.cos(a), .0 + .10 * np.sin(a))
            for a in np.linspace(0, 2 * np.pi, 11)[:-1]]
    return (_bar(-.22, .22, .02, .035, .05) + _plate(ring, .035, ACCENT)
            + _bar(-.28, .10, -.07, .014, .014)
            + _drop(-.10, -.03, -.03, .10) + _bar(.0, .16, .085, .02, .02,
                                                  material=ACCENT))


def _medgun():
    return (_bar(-.06, .15, .02, .022, .035)
            + _bar(-.03, .08, .062, .010, .010, material=GLASS)
            + _drop(-.03, -.01, -.02, .13) + _drop(.10, -.01, -.03, .12, .012,
                                                   .014)
            + _bar(-.07, .09, -.13, .012, .012))


def _multitool():
    return (_bar(-.05, .16, .03, .022, .030)
            + _loft([(.16, .03, .028, .034), (.22, .03, .016, .018)], ACCENT)
            + _drop(-.03, .0, -.05, .12)
            + _loft([(.02, -.05, .022, .022), (.05, -.05, .032, .032),
                     (.15, -.05, .032, .032), (.18, -.05, .02, .02)], ACCENT))


def _pistol():
    return (_bar(-.05, .17, .02, .016, .026) + _bar(.17, .20, .025, .009, .009)
            + _drop(-.02, .0, -.035, .11))


def _smg():
    return (_bar(-.12, .18, .02, .022, .038) + _bar(.18, .28, .02, .010, .010)
            + _bar(-.28, -.12, .02, .010, .018) + _drop(-.03, -.01, -.03, .10)
            + _drop(.08, -.01, .02, .15, .012, .022))


def _shotgun():
    return (_bar(-.10, .18, .02, .024, .040) + _bar(.18, .54, .035, .013, .013)
            + _bar(.18, .50, .0, .013, .013)
            + _bar(.24, .38, .0, .024, .026, material=ACCENT)
            + _loft([(-.38, -.03, .017, .055), (-.10, .015, .016, .025)], GUN)
            + _drop(-.05, -.01, -.04, .09))


def _lmg():
    return (_bar(-.14, .24, .02, .030, .048) + _bar(.24, .56, .03, .012, .012)
            + _loft([(-.40, .0, .018, .06), (-.14, .02, .018, .03)], GUN)
            + _drop(-.05, -.02, -.03, .10)
            + _drop(.10, -.02, .0, .13, .045, .06, ACCENT)
            + _drop(.44, .02, .03, .12, .006, .008))


def _launcher():
    return (_loft([(-.40, .04, .05, .05), (-.34, .04, .042, .042),
                   (.34, .04, .042, .042), (.40, .04, .055, .055)], GUN)
            + _drop(-.02, .0, -.03, .11) + _bar(.0, .10, .11, .02, .025,
                                                material=ACCENT))


def _melee():
    return (_bar(-.05, .05, .0, .012, .016)
            + _loft([(.05, .0, .006, .02), (.17, .0, .004, .018),
                     (.23, .006, .001, .002)], ACCENT))


def _helmet():
    return (_loft([(-.10, .0, .07, .08), (-.02, .0, .11, .12),
                   (.08, .0, .10, .11), (.13, .0, .06, .07)], PLATE + HEAD)
            + _loft([(.09, .01, .08, .05), (.14, .01, .05, .035)], GLASS))


SHAPES = {"s71": _s71, "parallax": _parallax, "p6": _p6, "rifle": _s71,
          "vendetta": _vendetta, "tractor": _tractor, "medgun": _medgun,
          "multitool": _multitool, "pistol": _pistol, "smg": _smg,
          "shotgun": _shotgun, "sniper": _p6, "lmg": _lmg,
          "launcher": _launcher, "melee": _melee, "helmet": _helmet,
          "item": lambda: _bar(-.05, .09, .0, .05, .05)}
# Where the muzzle is, and the height of the rail and of the barrel.
MUZZLE = {"s71": (.60, .065, .025), "rifle": (.60, .065, .025),
          "parallax": (.50, .08, .03), "p6": (.88, .065, .03),
          "sniper": (.88, .065, .03), "vendetta": (.66, .12, .0),
          "smg": (.28, .06, .02), "shotgun": (.54, .065, .035),
          "lmg": (.56, .07, .03), "pistol": (.20, .05, .025)}


def gun(item: str) -> list:
    """The shape for 'kind:attachments', such as 's71:sq'."""
    kind, _, mods = item.partition(":")
    out = SHAPES.get(kind, SHAPES["item"])()
    if kind not in MUZZLE:
        return out
    muzzle, rail, barrel = MUZZLE[kind]
    if "s" in mods:                 # a telescope
        out += _loft([(-.08, rail + .035, .024, .024),
                      (-.03, rail + .035, .017, .017),
                      (.09, rail + .035, .017, .017),
                      (.16, rail + .035, .028, .028)], ACCENT)
        out += _bar(-.01, .07, rail + .01, .010, .014)
    elif "d" in mods:               # a red dot or holographic sight
        out += _bar(-.02, .07, rail + .008, .016, .010)
        out += _loft([(.03, rail + .042, .022, .026),
                      (.045, rail + .042, .022, .026)], GLASS)
    if "q" in mods:                 # a suppressor
        out += _bar(muzzle, muzzle + .18, barrel, .019, .019, material=ACCENT)
    elif "c" in mods:
        out += _bar(muzzle, muzzle + .06, barrel, .016, .016, material=ACCENT)
    if "u" in mods and kind != "pistol":
        out += _bar(.24, .34, -.03, .014, .014, material=ACCENT)
    return out


def placed(faces, x, y, z, upright=False, lean=0.0):
    """Moved to its place; upright turns the muzzle to the ground."""
    out = []
    c, s = np.cos(lean), np.sin(lean)
    for face, material in faces:
        points = [(a, c1, -b) if upright else (a, b, c1) for a, b, c1 in face]
        out.append(([(a * c - b1 * s + x, b + y, a * s + b1 * c + z)
                     for a, b, b1 in points], material))
    return out
