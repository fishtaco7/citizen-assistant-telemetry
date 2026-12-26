"""How hard a rock is, and whether your mining laser can break it.

The rule is the one players worked out: a rock needs power of a fifth of its
mass, and resistance takes its share off the power that reaches it.
"""
from __future__ import annotations

import difflib
import json
import re
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name("data") / "rocks.json"
POWER_PER_KG = 0.2
TIGHT = 0.9                         # above this share it only just breaks
MAX_LASERS = 3
GOOD, WARN, BAD = "#5ed68a", "#ffb020", "#e86a6a"
LABELS = ("mass", "resistance", "instability")
_TOKEN = re.compile(r"[^\W\d_]+|-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")


@lru_cache(maxsize=1)
def tables() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


def _named(kind: str, name: str) -> dict | None:
    return next((row for row in tables()[kind] if row["name"] == name), None)


def _word(value: float, steps) -> tuple[str, str]:
    for top, word, color in steps:
        if value < top:
            return word, color
    raise AssertionError


def facts(ore: str) -> dict:
    """What is in a rock of this ore, and how it behaves under the laser."""
    row = tables()["ores"].get(ore)
    if row is None:
        return {"parts": [], "crack": []}
    top = float("inf")
    crack = [("RESISTANCE", _word(row["resistance"], (
                 (0, "EASY", GOOD), (.4, "FAIR", GOOD), (.62, "TOUGH", WARN),
                 (top, "HARD", BAD)))),
             ("INSTABILITY", _word(row["instability"], (
                 (100, "CALM", GOOD), (450, "JUMPY", WARN),
                 (top, "WILD", BAD)))),
             ("GREEN ZONE", _word(row["thinness"], (
                 (.3, "WIDE", GOOD), (1, "MEDIUM", WARN),
                 (top, "NARROW", BAD)))),
             ("BLAST", _word(row["blast"], (
                 (30, "SMALL", GOOD), (150, "BIG", WARN),
                 (top, "HUGE", BAD))))]
    return {"parts": [{"name": name, "low": low, "high": high}
                      for name, low, high in row["parts"]],
            "crack": [{"title": title, "word": word, "color": color}
                      for title, (word, color) in crack]}


def clean_setup(setup: dict) -> dict:
    """A laser that exists, with no more modules than it has slots."""
    laser = _named("lasers", setup.get("name")) or tables()["lasers"][0]
    modules = [name for name in setup.get("modules") or []
               if _named("modules", name)]
    try:
        count = min(MAX_LASERS, max(1, int(setup.get("count") or 1)))
    except (TypeError, ValueError):
        count = 1
    return {"name": laser["name"], "count": count,
            "modules": modules[:laser["slots"]]}


def _force(setup: dict) -> tuple[float, float, float]:
    """(lowest power, full power, resistance factor) of the whole setup."""
    laser = _named("lasers", setup["name"])
    power, resistance = 1.0, 1 + laser["resistance"] / 100
    for name in setup["modules"]:
        module = _named("modules", name)
        power *= 1 + module["power"] / 100
        resistance *= 1 + module["resistance"] / 100
    return (laser["min"] * power, laser["max"] * power * setup["count"],
            resistance)


def _needed(mass: float, resistance: float) -> float:
    left = 1 - min(1.0, max(0.0, resistance))
    return mass * POWER_PER_KG / left if left > 0 else float("inf")


def advise(rock: dict, setup: dict, gadget: str = "",
           counted: bool = False) -> dict:
    """The verdict. ``counted``: the resistance shown already has the laser in
    it, as in the turret of a mining ship."""
    setup = clean_setup(setup)
    lowest, full, factor = _force(setup)
    factor = 1.0 if counted else factor

    def share(name: str) -> float:
        piece = _named("gadgets", name)
        extra = 1 + (piece["resistance"] if piece else 0) / 100
        return _needed(rock["mass"], rock["resistance"] / 100
                       * factor * extra) / full

    if not rock.get("mass"):
        return {"have": False,
                "limits": [{"resistance": r, "mass": round(
                    full * max(0.0, 1 - min(1, r / 100 * factor))
                    / POWER_PER_KG, -2)} for r in (0, 25, 50)]}
    part = share(gadget)
    title, color, text = "IT BREAKS", GOOD, "Plenty of power to spare."
    if part > 1:
        title, color = "CAN'T BREAK IT", BAD
        helps = [(name, share(name)) for name in
                 (row["name"] for row in tables()["gadgets"])
                 if share(name) <= 1]
        text = (f"With {helps[0][0]} on the rock you can: "
                f"about {helps[0][1]:.0%}." if helps else
                "No gadget is enough. It takes more or stronger lasers.")
    elif part * full < lowest:
        title, color = "GO CAREFULLY", WARN
        text = "Even the lowest laser power fills this rock. Back off early."
    elif part > TIGHT:
        title, color = "ONLY JUST", WARN
        text = "Stay in range and hold it near full power."
    return {"have": True, "share": min(part, 9.99), "title": title,
            "color": color, "text": text, "breaks": part <= 1}


def parse_rock(lines: list[str]) -> dict | None:
    """Mass, resistance and instability from the lines of a scan readout."""
    found: dict = {}
    waiting = ""
    for line in lines:
        for token in _TOKEN.findall(line):
            if token[0].isalpha():
                match = (difflib.get_close_matches(token.casefold(), LABELS,
                                                   1, 0.78)
                         if len(token) > 3 else [])
                waiting = match[0] if match else waiting
            elif waiting:
                found.setdefault(waiting, float(token.replace(",", "")))
                waiting = ""
    if (not found.get("mass") or "resistance" not in found
            or not 0 <= found["resistance"] <= 100):
        return None
    return {"mass": found["mass"], "resistance": found["resistance"],
            "instability": found.get("instability", -1)}
