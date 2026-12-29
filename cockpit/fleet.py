"""Shapes for particular ships, modelled by hand to be recognisable.

Built from the same simple parts as the general shapes. They are this
project's own low-detail models, not files taken from the game.
"""
from __future__ import annotations

import numpy as np

from . import hulls
from .hulls import (ACCENT, GLASS, HULL, _block, _both, _box, _engine, _glow,
                    _loft, _plate, _tube, _wing)


def _guns(x, z, front, back, radius=.016):
    return _loft([(back, z, radius * 1.6, radius * 1.6),
                  (front, z, radius, radius)], ACCENT, x)


def _drum(x, y, z, radius, half):
    """An upright eight-sided tank."""
    if hulls._fine:
        return _plate([(x + radius * np.sin(a), y + radius * np.cos(a), z)
                       for a in np.arange(24) * np.pi / 12], half, ACCENT)
    c = radius * .41
    return _plate([(x + c, y + radius, z), (x + radius, y + c, z),
                   (x + radius, y - c, z), (x + c, y - radius, z),
                   (x - c, y - radius, z), (x - radius, y - c, z),
                   (x - radius, y + c, z), (x - c, y + radius, z)], half,
                  ACCENT)


def origin_100():
    out = _loft([(-.92, .04, .13, .07), (-.45, .05, .19, .12),
                 (.10, .02, .21, .13), (.50, -.02, .18, .11),
                 (.80, -.06, .11, .07), (1.02, -.09, .02, .02)], chamfer=.6)
    out += _loft([(.18, .13, .05, .02), (.34, .12, .11, .07),
                  (.56, .06, .12, .07), (.80, -.02, .06, .04)], GLASS)
    # Wings that grow out of the body, their tips swept up into an arch.
    out += _both(_wing([(.13, .22, -.94, .03, .10), (.30, -.10, -.96, .02,
                                                    .06),
                        (.50, -.42, -.98, .02, .04),
                        (.58, -.56, -.90, .05, .025)]))
    out += _both(_wing([(.57, -.60, -.90, .06, .022),
                        (.50, -.82, -1.0, .22, .022),
                        (.34, -.92, -1.05, .31, .02),
                        (.0, -.95, -1.05, .33, .02)], ACCENT))
    out += _both(_drum(.33, -.62, .075, .13, .012))
    out += _both(_guns(.20, -.12, .66, .35))
    return out + _both(_engine(.20, -1.02, .02, .07, .16))


def prospector():
    # The big machinery block at the back, the spine, and the cab in front.
    out = _loft([(-.96, .04, .22, .14), (-.84, .05, .31, .20),
                 (-.40, .06, .31, .21), (-.26, .07, .20, .15)], chamfer=.7)
    out += _loft([(-.30, .12, .15, .10), (.22, .12, .15, .10)], HULL, 0, .7)
    out += _loft([(.18, .06, .20, .17), (.36, .04, .26, .18),
                  (.66, .0, .23, .14), (.98, -.05, .13, .06)], chamfer=.65)
    out += _loft([(.44, .16, .11, .04), (.62, .11, .17, .07),
                  (.88, .01, .14, .06), (1.0, -.04, .08, .03)], GLASS)
    # Raised intakes along the roof.
    out += _both(_loft([(-.92, .23, .06, .05), (-.60, .27, .08, .06),
                        (-.24, .24, .06, .04)], ACCENT, .19, .7))
    for y in (.13, -.13):                       # the four ore pods
        out += _both(_drum(.30, y, -.04, .125, .16))
        out += _both(_drum(.30, y, .125, .07, .02))
    out += _both(_plate([(.25, -.42, .05), (.46, -.44, .05), (.46, -.72, .05),
                         (.25, -.78, .05)], .05))
    out += _both(_loft([(-.86, .05, .10, .11), (-.74, .05, .14, .15),
                        (-.38, .05, .14, .15), (-.22, .05, .08, .09)], HULL,
                       .56, .6))
    # The jaw below the cab, and the mining laser between its prongs.
    out += _both(_loft([(.34, -.15, .06, .07), (.72, -.18, .045, .05),
                        (1.04, -.17, .015, .02)], ACCENT, .17, .7))
    out += _loft([(.40, -.20, .05, .04), (.78, -.23, .045, .04),
                  (.84, -.23, .07, .055), (1.0, -.23, .03, .025)], ACCENT)
    out += _both(_loft([(.30, -.02, .05, .06), (.44, -.02, .06, .07),
                        (.56, -.02, .03, .04)], ACCENT, .30, .7))
    return out + _both(_engine(.56, -.96, .05, .11, .14)
                       + _engine(.13, -1.04, .03, .09, .10))


def starlancer():
    out = _loft([(-.98, .0, .20, .09), (-.86, .02, .24, .14),
                 (-.35, .04, .24, .17), (.10, .03, .20, .16),
                 (.50, .0, .13, .12), (.84, -.04, .10, .08),
                 (1.02, -.07, .06, .04)], chamfer=.65)
    out += _loft([(.58, .09, .07, .03), (.74, .05, .09, .05),
                  (.94, -.03, .06, .04)], GLASS)
    out += _loft([(-.72, .19, .11, .04), (-.34, .23, .13, .06),
                  (-.02, .21, .10, .05), (.22, .15, .05, .02)], ACCENT)
    # Long engine bodies held close to the hull.
    out += _both(_loft([(-.80, .0, .09, .09), (-.62, .01, .13, .13),
                        (-.05, .01, .13, .13), (.16, .0, .10, .09),
                        (.26, -.01, .05, .05)], HULL, .34, .65))
    out += _both(_loft([(-.60, .15, .06, .03), (-.10, .15, .06, .03)],
                       ACCENT, .34, .7))
    # Swept wings low at the back.
    out += _both(_wing([(.44, -.10, -.66, -.02, .04), (.56, -.32, -.80, -.04,
                                                      .03),
                        (.66, -.50, -.88, -.06, .015)]))
    out += _drum(0, -.16, .27, .08, .025)
    out += _both(_guns(.035, .30, .12, -.14, .012)
                 + _guns(.16, -.09, .84, .56, .014))
    return out + _both(_engine(.34, -.92, .0, .085, .14)
                       + _engine(.11, -1.05, .0, .08, .10))


def cutlass():
    out = _loft([(-.92, .06, .20, .13), (-.80, .05, .27, .19),
                 (-.05, .01, .27, .20), (.32, -.02, .20, .17),
                 (.72, -.07, .15, .13), (1.0, -.13, .06, .05)], chamfer=.6)
    out += _loft([(.36, .11, .08, .05), (.54, .07, .13, .08),
                  (.80, -.01, .11, .07), (.98, -.09, .05, .03)], GLASS)
    # Broad front wings that hang down a little, with the guns at the tips.
    out += _both(_wing([(.14, .62, .10, -.02, .06), (.38, .66, .22, -.07, .04),
                        (.60, .74, .34, -.12, .03)]))
    out += _both(_loft([(.24, -.13, .035, .06), (.52, -.13, .045, .08),
                        (.84, -.13, .025, .04)], ACCENT, .62, .7))
    out += _both(_guns(.62, -.13, .98, .78, .014))
    out += _both(_wing([(.22, -.20, -.74, .14, .06), (.50, -.32, -.72, .22,
                                                     .05)]))
    # The large swivelling engines, high at the back.
    out += _both(_loft([(-.86, .22, .11, .11), (-.72, .22, .155, .155),
                        (-.34, .22, .155, .155), (-.16, .22, .115, .115),
                        (-.12, .22, .08, .08)], HULL, .62, .6))
    out += _both(_plate([(.62, -.36, .36), (.62, -.66, .36), (.62, -.84, .50),
                         (.62, -.70, .50)], .014, ACCENT))
    out += _loft([(-.44, .23, .10, .04), (-.20, .26, .12, .06),
                  (.04, .21, .09, .03)], ACCENT)
    out += _both(_guns(.04, .30, .20, -.12, .012))
    return out + _both(_engine(.61, -.93, .22, .115, .12))


def m80():
    out = _loft([(-.72, .04, .13, .07), (-.35, .06, .17, .10),
                 (.10, .05, .17, .11), (.45, .02, .12, .08),
                 (.78, -.02, .055, .04), (1.05, -.05, .008, .008)])
    out += _loft([(.06, .15, .05, .02), (.28, .14, .09, .06),
                  (.55, .08, .07, .045), (.80, .01, .02, .015)], GLASS)
    # A blended delta from the canopy back.
    out += _both(_wing([(.08, .52, -.72, .03, .10), (.22, .22, -.74, .01,
                                                    .055),
                        (.44, -.28, -.78, -.04, .025),
                        (.58, -.50, -.76, -.07, .012)]))
    out += _both(_plate([(.10, .10, .13), (.24, -.12, .10), (.20, -.46, .10),
                         (.10, -.50, .13)], .010, ACCENT))
    # Twin leaning fins and the tailplanes behind them.
    out += _both(_wing([(.17, -.50, -.86, .06, .02), (.27, -.68, -.98, .22,
                                                     .015),
                        (.33, -.82, -1.04, .32, .008)], ACCENT))
    out += _both(_wing([(.12, -.62, -.94, .03, .02), (.46, -.90, -1.08, .01,
                                                     .010)], ACCENT))
    out += _both(_guns(.46, -.12, .02, -.44, .016))
    return out + _both(_engine(.085, -.96, .04, .07, .24))


def hornet():
    out = _loft([(-.50, .04, .15, .11), (-.20, .05, .22, .13),
                 (.12, .04, .22, .13), (.40, .0, .13, .11),
                 (.70, -.04, .085, .075), (.98, -.09, .035, .03)], chamfer=.6)
    out += _loft([(.34, .10, .06, .03), (.48, .09, .085, .06),
                  (.66, .04, .07, .045), (.80, -.01, .03, .02)], GLASS)
    # The round turret mount on its back.
    out += _drum(0, .02, .185, .20, .022)
    out += _drum(0, .02, .215, .12, .018)
    # Cheeks beside the body, with the engines' intakes.
    out += _both(_block([
        (-.42, ((.12, -.10), (.26, -.08), (.29, .03), (.24, .12),
                (.12, .13))),
        (.10, ((.12, -.10), (.29, -.09), (.33, .02), (.28, .13),
               (.12, .15))),
        (.30, ((.10, -.07), (.20, -.07), (.23, .01), (.20, .08),
               (.10, .09)))]))
    # Wide wings, a little swept back, with a smaller pair behind them.
    out += _both(_wing([(.28, .26, -.20, .03, .045), (.60, .10, -.18, -.01,
                                                      .028),
                        (1.0, -.08, -.17, -.06, .010)]))
    out += _both(_wing([(.26, -.10, -.42, .05, .025), (.60, -.34, -.46, .09,
                                                       .010)], ACCENT))
    out += _both(_guns(.93, -.09, .34, -.10, .015))
    out += _both(_guns(.93, -.13, .28, -.06, .012))
    # Two long booms that rise to the tail wing between them.
    out += _both(_block([
        (-1.0, ((.33, .36), (.41, .37), (.41, .40), (.34, .40))),
        (-.80, ((.27, .27), (.35, .28), (.35, .35), (.28, .35))),
        (-.20, ((.17, .08), (.29, .08), (.28, .18), (.18, .19)))]))
    out += _plate([(-.30, -.72, .30), (.30, -.72, .30), (.30, -.88, .34),
                   (-.30, -.88, .34)], .012)
    out += _both(_engine(.085, -.76, .03, .085, .34))
    return out


def mole():
    # A flat-topped tug: a broad cab that narrows towards the machinery.
    out = _block([
        (-.78, ((-.10, -.13), (.10, -.13), (.14, .0), (.12, .12),
                (-.12, .12), (-.14, .0))),
        (-.30, ((-.15, -.17), (.15, -.17), (.20, .0), (.16, .16),
                (-.16, .16), (-.20, .0))),
        (.20, ((-.18, -.18), (.18, -.18), (.24, .0), (.19, .17),
               (-.19, .17), (-.24, .0))),
        (.58, ((-.19, -.16), (.19, -.16), (.27, .0), (.21, .15),
               (-.21, .15), (-.27, .0))),
        (.98, ((-.12, -.12), (.12, -.12), (.17, -.02), (.14, .08),
               (-.14, .08), (-.17, -.02)))])
    out += _plate([(-.125, .994, .05), (.125, .994, .05), (.145, .988, -.02),
                   (-.145, .988, -.02)], .010, GLASS)
    out += _both(_plate([(.165, .93, .045), (.215, .62, .10),
                         (.245, .62, .04), (.185, .93, .0)], .010, GLASS))
    out += _both(_box(.10, .19, .22, .72, .15, .19))
    out += _box(-.12, .12, -.62, .30, .15, .185, ACCENT)
    out += _drum(0, -.18, .20, .07, .02)
    # Mining arms: one under the nose, one on either side.
    out += _box(-.05, .05, .40, .80, -.24, -.16, ACCENT)
    out += _tube(0, -.24, ((.62, .03), (.70, .06), (.92, .055), (.98, .03)),
                 ACCENT)
    out += _both(_box(.22, .40, -.02, .10, -.05, .05, ACCENT))
    out += _both(_tube(.40, .0, ((-.08, .05), (.0, .075), (.26, .07),
                                 (.36, .04), (.52, .025)), ACCENT))
    # Four armoured slabs in an X, and a round engine on either side.
    for z in (1, -1):
        out += _both(_plate([(.20, -.36, z * .09), (.44, -.42, z * .28),
                             (.50, -.94, z * .32), (.42, -.98, z * .26),
                             (.18, -.62, z * .07)], .035))
    out += _both(_box(.12, .42, -.66, -.50, -.05, .05, ACCENT))
    out += _both(_tube(.52, .0, ((-.92, .10), (-.86, .135), (-.52, .135),
                                 (-.42, .09))))
    out += _both(_tube(.52, .0, ((-.94, .085), (-.90, .09)), ACCENT))
    out += _both(_glow(.52, -.945, .0, .065))
    return out


def perseus():
    def cut(half, top, bottom, waist=.0, flat=.45):
        """The hull cut through: a wide, flat diamond without its points."""
        return ((-half * flat, bottom), (half * flat, bottom),
                (half, waist - .02), (half, waist + .015),
                (half * flat, top), (-half * flat, top), (-half, waist + .015),
                (-half, waist - .02))
    out = _block([(-.86, cut(.20, .07, -.08)), (-.62, cut(.30, .10, -.12)),
                  (-.18, cut(.34, .10, -.13)), (.20, cut(.31, .09, -.12)),
                  (.44, cut(.25, .075, -.10)), (.74, cut(.14, .045, -.06)),
                  (1.02, cut(.015, .005, -.012))])
    # The raised citadel towards the back, with the bridge in front.
    out += _block([
        (-.62, ((-.10, .08), (.10, .08), (.08, .17), (-.08, .17))),
        (-.30, ((-.13, .08), (.13, .08), (.09, .21), (-.09, .21))),
        (.02, ((-.13, .08), (.13, .08), (.08, .19), (-.08, .19))),
        (.16, ((-.12, .08), (.12, .08), (.09, .09), (-.09, .09)))])
    out += _plate([(-.075, .035, .183), (.075, .035, .183),
                   (.088, .125, .118), (-.088, .125, .118)], .006, GLASS)
    # Shoulders: flat wings with the tips cut off, swept back.
    out += _both(_plate([(.28, -.08, .03), (.36, -.22, .035),
                         (.47, -.36, .05), (.50, -.52, .055),
                         (.44, -.50, .05), (.36, -.52, .035),
                         (.24, -.56, .03)], .022))
    out += _both(_plate([(.14, -.10, .115), (.27, -.24, .085),
                         (.27, -.46, .085), (.14, -.42, .115)], .008, ACCENT))
    out += _both(_box(.325, .365, -.10, .10, -.05, .035, ACCENT))
    # Two big turrets on the nose and the tail, and one under the belly.
    for y, z, turned in ((.52, .075, 1), (-.72, .115, 1), (-.10, -.145, 1)):
        side = 1 if z > 0 else -1
        out += _drum(0, y, z + side * .015, .075, .025)
        out += _box(-.055, .055, y - .07, y + .08, z + side * .012,
                    z + side * .055)
        out += _both(_guns(.028, z + side * .035, y + .30, y + .06, .010))
    # Engine blocks at the back corners, each with fins.
    out += _both(_block([
        (-.94, ((.20, -.06), (.33, -.06), (.35, .0), (.33, .06),
                (.20, .06))),
        (-.54, ((.18, -.08), (.35, -.08), (.38, .0), (.35, .08),
                (.18, .08)))]))
    out += _both(_plate([(.33, -.62, .06), (.44, -.98, .15),
                         (.45, -1.0, .15), (.34, -.80, .06)], .008, ACCENT))
    out += _both(_plate([(.33, -.62, -.06), (.42, -.90, -.13),
                         (.43, -.94, -.13), (.34, -.80, -.06)], .008, ACCENT))
    for x, z in ((.235, .0), (.305, .0)):
        out += _both(_engine(x, -1.0, z, .040, .07))
    return out + _engine(0, -.94, .0, .055, .1)


def salvation():
    out = _block([
        (-.62, ((-.13, -.14), (.13, -.14), (.16, .0), (.12, .15),
                (-.12, .15), (-.16, .0))),
        (.36, ((-.14, -.16), (.14, -.16), (.18, .0), (.13, .17),
               (-.13, .17), (-.18, .0))),
        (.60, ((-.12, -.13), (.12, -.13), (.15, .0), (.11, .13),
               (-.11, .13), (-.15, .0)))])
    # The cab, all windows, and the frame that guards it.
    out += _block([
        (.58, ((-.10, -.10), (.10, -.10), (.13, .0), (.09, .11),
               (-.09, .11), (-.13, .0))),
        (.84, ((-.06, -.06), (.06, -.06), (.08, .0), (.055, .06),
               (-.055, .06), (-.08, .0)))], GLASS)
    out += _both(_guns(.10, .10, .90, .52, .010) + _guns(.13, -.09, .96, .50,
                                                         .012))
    # The drum on its back.
    out += _tube(0, .17, ((-.42, .10), (-.38, .125), (.12, .125), (.17, .10)))
    out += _tube(0, .17, ((-.16, .131), (-.12, .131)), ACCENT)
    out += _box(-.09, .09, .20, .50, .15, .22, ACCENT)
    # Above and below, arms reach out to the corners and slope down to them.
    slope = lambda x: .235 - .34 * x
    def arm(points, side, thick, material=HULL, sink=0):
        return _both(_plate([(x, y, side * (slope(x) - sink))
                             for x, y in points], thick, material))
    for side in (1, -1):
        out += arm([(.15, .16), (.42, .78), (.50, .78), (.52, .66),
                    (.33, .10), (.22, -.04), (.15, -.04)], side, .020)
        out += arm([(.15, -.04), (.22, -.04), (.33, .10), (.42, -.14),
                    (.63, -.56), (.64, -.74), (.46, -.74), (.24, -.30),
                    (.15, -.22)], side, .020)
        out += arm([(.33, .10), (.52, .66), (.57, .50), (.58, -.02),
                    (.42, -.14)], side, .012, ACCENT, .035)
        out += arm([(.24, -.42), (.48, -.76), (.64, -.76), (.62, -.98),
                    (.40, -.94), (.24, -.72)], side, .012, ACCENT, .045)
    # Rails outside, with the scraper heads at their front ends.
    out += _both(_guns(.61, .0, .96, -.06, .014))
    out += _both(_box(.56, .66, .92, 1.0, -.045, .045, ACCENT))
    out += _both(_box(.53, .60, .0, .50, -.045, .045))
    out += _both(_block([
        (-.90, ((.34, -.055), (.50, -.05), (.52, .0), (.50, .05),
                (.34, .055))),
        (-.40, ((.18, -.08), (.38, -.07), (.42, .0), (.38, .07),
                (.18, .08)))]))
    return out + _both(_engine(.43, -.98, .0, .055, .1)
                       + _engine(.075, -.74, .0, .055, .14))


def ironclad():
    # A long armoured box whose sides stick out half way up.
    def cut(half, top, bottom):
        return ((-half * .86, bottom), (half * .86, bottom), (half, -.05),
                (half, .04), (half * .84, top), (-half * .84, top),
                (-half, .04), (-half, -.05))
    out = _block([(-.66, cut(.31, .13, -.13)), (-.56, cut(.35, .145, -.15)),
                  (.56, cut(.35, .13, -.15)), (.68, cut(.33, .11, -.12))])
    # The roof doors of the hold.
    for y in np.arange(5) * .165 - .17:
        out += _both(_box(.012, .245, y, y + .145, .135, .152, ACCENT))
    out += _both(_box(.255, .30, -.20, .66, .12, .165))
    # The command block on the back, stepped, with its windows.
    out += _block([
        (-.60, ((-.20, .13), (.20, .13), (.16, .24), (-.16, .24))),
        (-.34, ((-.22, .13), (.22, .13), (.17, .25), (-.17, .25))),
        (-.22, ((-.17, .13), (.17, .13), (.13, .19), (-.13, .19)))])
    out += _block([
        (-.54, ((-.09, .24), (.09, .24), (.07, .29), (-.07, .29))),
        (-.40, ((-.09, .24), (.09, .24), (.07, .28), (-.07, .28)))], ACCENT)
    out += _plate([(-.13, -.325, .243), (.13, -.325, .243),
                   (.11, -.235, .200), (-.11, -.235, .200)], .006, GLASS)
    # The loading door in front, between two heavy towers with feet.
    out += _box(-.20, .20, .66, .72, -.10, .07, ACCENT)
    out += _both(_block([
        (.60, ((.19, -.13), (.36, -.13), (.40, .0), (.36, .13),
               (.19, .12))),
        (.86, ((.21, -.12), (.36, -.12), (.39, .0), (.35, .10),
               (.21, .09))),
        (.95, ((.23, -.08), (.32, -.08), (.34, -.01), (.31, .05),
               (.23, .05)))]))
    out += _both(_guns(.35, .06, 1.08, .84, .010)
                 + _guns(.27, -.02, 1.03, .90, .014))
    out += _both(_plate([(.36, .78, -.08), (.45, .88, -.21),
                         (.45, .97, -.21), (.38, .90, -.08)], .014, ACCENT))
    # Long pipes and gun mounts down the sides.
    for z in (.085, -.085):
        out += _both(_tube(.345, z, ((-.50, .020), (.54, .020)), ACCENT))
    for y in (.34, -.06, -.44):
        out += _both(_box(.33, .40, y - .08, y + .08, -.06, .05, ACCENT))
        out += _both(_guns(.395, .0, y + .24, y + .06, .010))
    # Eight engines in two rows.
    for x in (.105, .285):
        for z in (.10, -.075):
            out += _both(_tube(x, z, ((-.98, .070), (-.94, .078),
                                      (-.80, .078), (-.78, .068),
                                      (-.62, .074))))
            out += _both(_tube(x, z, ((-1.0, .058), (-.97, .062)), ACCENT))
            out += _both(_glow(x, -1.004, z, .046))
    return out


def railen():
    # Taller than it is long: four blades in an X carry a small body.
    out = _block([
        (-.02, ((-.16, -.18), (.16, -.18), (.24, .0), (.16, .20),
                (-.16, .20), (-.24, .0))),
        (.30, ((-.13, -.17), (.13, -.17), (.20, .0), (.13, .21),
               (-.13, .21), (-.20, .0))),
        (.50, ((-.07, -.09), (.07, -.09), (.11, .02), (.07, .13),
               (-.07, .13), (-.11, .02)))])
    out += _plate([(-.055, .497, .125), (.055, .497, .125), (.09, .497, .035),
                   (-.09, .497, .035)], .012, GLASS)
    for side in (1, -1):
        def blade(points, thick, material=HULL, back=0):
            return _both(_plate([(x, .62 - .34 * z - back, side * z)
                                 for x, z in points], thick, material))
        # The blades face forward and lean back towards their tips.
        out += blade([(.10, .04), (.24, .02), (.36, .10), (.68, .78),
                      (.56, .86), (.28, .46), (.20, .47), (.09, .36)], .024)
        out += blade([(.17, .10), (.26, .10), (.55, .70), (.50, .72)], .030,
                     ACCENT)
        # Thrusters behind each blade.
        out += _both(_block([
            (-.14, ((.29, side * .30), (.37, side * .30), (.40, side * .36),
                    (.37, side * .42), (.29, side * .42))),
            (.34, ((.28, side * .28), (.38, side * .28), (.42, side * .36),
                   (.38, side * .44), (.28, side * .44)))]))
        out += _both(_glow(.34, -.15, side * .36, .04))
        out += _box(-.07, .07, -.10, .30, side * .20, side * .30)
    # A ring drive on either side.
    ring = [(.50, .20 + .16 * np.cos(a), .16 * np.sin(a))
            for a in np.linspace(0, 2 * np.pi, 25)[:-1]]
    out += _both(_plate(ring, .022))
    out += _both(_plate([(.53, .20 + (y - .20) * .55, z * .55)
                         for _x, y, z in ring], .020, ACCENT))
    out += _both(_box(.20, .49, .14, .26, -.04, .04, ACCENT))
    out += _both(_guns(.62, .0, .50, .20, .009))
    # The cargo: stacked six-sided pods, held behind the body.
    for row in range(3):
        for column in range(4 if row != 1 else 5):
            y = -.10 - column * .145 - (.0 if row == 1 else .0725)
            z = (row - 1) * .125
            pod = [(0, y + .078 * np.sin(a), z + .078 * np.cos(a))
                   for a in np.arange(6) * np.pi / 3]
            for x in (-.17, .0, .17):
                out += _plate([(x, b, c) for _a, b, c in pod],
                              .075 if row != 1 or x else .08,
                              HULL if (row + column) % 2 else ACCENT)
    return out + _engine(0, -.20, .26, .05, .12)


def liberator():
    # Two long hulls with the flight deck lying open between them.
    def ring(top, roof, shoulder, waist, bottom):
        """One side of the ship, cut through; its inner wall is upright."""
        return ((.225, bottom[1]), bottom, waist, shoulder, (roof, top),
                (.245, top))
    out = _both(_block([
        (-.80, ring(.09, .32, (.36, .05), (.40, -.01), (.35, -.06))),
        (-.62, ring(.15, .35, (.41, .08), (.46, -.03), (.40, -.12))),
        (-.30, ring(.175, .36, (.44, .10), (.50, -.04), (.42, -.145))),
        (.17, ring(.175, .36, (.46, .10), (.54, -.05), (.43, -.145))),
        (.50, ring(.115, .34, (.47, .05), (.53, -.05), (.42, -.13))),
        (.95, ring(.065, .33, (.44, .015), (.48, -.04), (.39, -.095)))]))
    # Noses: a dark mouth, and the bumper that sticks out below it.
    out += _both(_box(.25, .33, .95, .975, -.03, .05, ACCENT))
    out += _both(_block([(.90, ((.24, -.10), (.47, -.10), (.50, -.05),
                                (.24, -.05))),
                         (1.02, ((.26, -.085), (.43, -.085), (.45, -.055),
                                 (.26, -.055)))], ACCENT))
    # Low deck and gate in front, the ramp up, and the high deck behind.
    out += _box(-.225, .225, .24, .95, -.13, -.055)
    out += _box(-.225, .225, .93, .97, -.12, .0, ACCENT)
    out += _block([(.24, ((-.225, -.055), (.225, -.055), (.225, .085),
                          (-.225, .085))),
                   (.54, ((-.225, -.056), (.225, -.056), (.225, -.05),
                          (-.225, -.05)))], ACCENT)
    out += _box(-.225, .225, -.93, .24, -.13, .085)
    out += _block([(-.99, ((-.18, -.02), (.18, -.02), (.18, .05),
                           (-.18, .05))),
                   (-.93, ((-.21, -.11), (.21, -.11), (.21, .075),
                           (-.21, .075)))], ACCENT)
    for back, front, z in ((.60, .90, -.053), (-.25, .20, .087),
                           (-.85, -.37, .087)):         # the landing pads
        out += _box(-.175, .175, back, front, z, z + .006, ACCENT)
        out += _both(_box(.155, .175, back, front, z + .006, z + .011))
        for y in (back, front - .02):
            out += _box(-.155, .155, y, y + .02, z + .006, z + .011)
    # Side pods, and the round thrusters in the gap in front of them.
    out += _both(_block([
        (-.56, ((.40, -.09), (.52, -.09), (.555, -.02), (.52, .065),
                (.40, .08))),
        (-.22, ((.40, -.10), (.54, -.10), (.575, -.03), (.54, .07),
                (.40, .09))),
        (-.15, ((.40, -.08), (.51, -.08), (.54, -.03), (.51, .04),
                (.40, .06)))]))
    for z in (.03, -.055):
        wheel = [(.505, -.075 + .04 * np.cos(a), z + .04 * np.sin(a))
                 for a in np.linspace(0, 2 * np.pi, 17)[:-1]]
        out += _both(_plate(wheel, .045, ACCENT))
    # Engines behind the hulls, on heavy shafts that lie on the roof.
    out += _both(_box(.27, .385, -.50, -.26, .16, .19))
    out += _both(_tube(.33, .155, ((-.74, .055), (-.60, .055), (-.59, .045),
                                   (-.32, .045)), ACCENT))
    out += _both(_tube(.33, .12, ((-1.0, .108), (-.98, .116), (-.90, .116),
                                  (-.885, .108), (-.87, .118), (-.76, .118),
                                  (-.70, .07))))
    out += _both(_tube(.33, .12, ((-1.012, .088), (-.98, .094)), ACCENT))
    out += _both(_glow(.33, -1.014, .12, .040))
    for a in np.arange(9) * 2 * np.pi / 9:
        out += _both(_glow(.33 + .066 * np.sin(a), -1.014,
                           .12 + .066 * np.cos(a), .014))
    # The cockpit is on the right hull only, where the roof starts to rise.
    out += _block([(.28, ((.26, .15), (.35, .15), (.335, .205),
                          (.275, .205))),
                   (.40, ((.26, .13), (.35, .13), (.335, .20), (.275, .20))),
                   (.50, ((.26, .11), (.35, .11), (.345, .125),
                          (.265, .125)))])
    out += _plate([(.278, .412, .196), (.332, .412, .196),
                   (.340, .488, .137), (.270, .488, .137)], .004, GLASS)
    out += _both(_box(.26, .35, .0, .26, .172, .186))
    for x in (.305, -.305):                     # a gun on each roof
        out += _drum(x, -.05, .195, .036, .018)
        out += _guns(x - .012, .215, .10, -.05, .007)
        out += _guns(x + .012, .215, .10, -.05, .007)
    # Plates and slits along the outer sides.
    out += _both(_plate([(.405, .88, .046), (.43, .88, .030),
                         (.440, .70, .043), (.41, .70, .062)], .008, ACCENT))
    out += _both(_box(.215, .229, .30, .90, -.03, .03, ACCENT))
    return out


def avenger():
    out = _loft([(-.96, .03, .12, .09), (-.50, .05, .15, .13),
                 (.05, .04, .16, .14), (.45, .0, .13, .11),
                 (.80, -.05, .07, .06), (1.02, -.08, .02, .02)], chamfer=.6)
    out += _loft([(.24, .13, .05, .02), (.42, .10, .09, .06),
                  (.62, .04, .08, .05), (.82, -.02, .03, .025)], GLASS)
    # One wide delta, almost from the nose to the engine.
    out += _both(_wing([(.09, .66, -.70, .0, .09), (.24, .34, -.72, -.01,
                                                   .055),
                        (.50, -.10, -.68, -.04, .03),
                        (.72, -.38, -.66, -.07, .012)]))
    out += _loft([(-.80, .17, .09, .03), (-.30, .20, .10, .04),
                  (.14, .17, .07, .03)], ACCENT)
    out += _both(_wing([(.20, -.34, -.70, .06, .02), (.27, -.60, -.86, .24,
                                                     .010)], ACCENT))
    out += _guns(0, -.16, 1.04, .55, .02)
    out += _both(_guns(.40, -.08, .30, -.10, .015))
    return out + _engine(0, -1.06, .04, .115, .16)


def ursa():
    out = _loft([(-.92, .06, .32, .14), (-.80, .07, .37, .19),
                 (.10, .07, .37, .19), (.42, .04, .36, .16),
                 (.92, -.06, .30, .07)], chamfer=.8)
    out += _loft([(.24, .23, .20, .02), (.44, .18, .27, .04),
                  (.88, .01, .24, .03)], GLASS)
    out += _loft([(-.74, .27, .20, .03), (-.10, .28, .20, .03)], ACCENT)
    out += _drum(-.16, .06, .31, .09, .04)      # the roof gun
    out += _guns(-.19, .36, .42, .06, .014) + _guns(-.13, .36, .42, .06, .014)
    for y in (.58, -.20, -.70):
        for radius, x, half in ((.185, .50, .065), (.09, .575, .015)):
            wheel = [(x, y + radius * np.cos(a), -.10 + radius * np.sin(a))
                     for a in np.linspace(0, 2 * np.pi, 13)[:-1]]
            out += _both(_plate(wheel, half, ACCENT if half > .02 else HULL))
        out += _both(_loft([(y - .17, .12, .07, .03), (y + .17, .12, .07,
                                                      .03)], HULL, .50, .7))
    return out


# Tried in this order against the name the game reports.
SHIPS = (
    (r"\b1[023][05][aic]\b|\b100 series", origin_100),
    (r"prospector", prospector), (r"starlancer", starlancer),
    (r"cutlass", cutlass), (r"\bm[58]0\b", m80), (r"hornet", hornet),
    (r"\bmole\b", mole), (r"perseus", perseus), (r"salvation", salvation),
    (r"ironclad", ironclad), (r"railen", railen), (r"liberator", liberator),
    (r"avenger", avenger), (r"\bursa\b|\blynx\b", ursa),
)
