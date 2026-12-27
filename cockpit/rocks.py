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
CRAFTED = (-36, 44)                # percent: two parts, each 0.8 to 1.2 times
GOOD, WARN, BAD = "#5ed68a", "#ffb020", "#e86a6a"
LABELS = ("mass", "resistance", "instability")
_TOKEN = re.compile(r"[^\W\d_]+|-?\d{1,3}(?:,\d{3})+(?:\.\d+)?|-?\d+(?:\.\d+)?")

_TOTAL = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*SCU\b", re.I)
_PART = re.compile(r"(\d{1,3}(?:\.\d ?\d?)?)\s*(?:%|(?<=\.\d\d)\s)\s*"
                   r"([A-Z][A-Z' ]{2,})(?:\([A-Z ]*\)?)?\s*(\d{1,4})?\s*$",
                   re.I)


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


def clean_crafted(crafted) -> dict:
    """laser -> percent of extra power, for the lasers that have any."""
    least, most = CRAFTED
    return {name: max(least, min(most, int(percent)))
            for name, percent in (crafted.items()
                                  if isinstance(crafted, dict) else ())
            if _named("lasers", name) and isinstance(percent, (int, float))
            and int(percent)}


def _force(setup: dict, crafted: float) -> tuple[float, float, float]:
    """(lowest power, full power, resistance factor) of the whole setup."""
    laser = _named("lasers", setup["name"])
    power, resistance = 1 + crafted / 100, 1 + laser["resistance"] / 100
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
           counted: bool = False, crafted: dict | None = None) -> dict:
    """The verdict. ``counted``: the resistance shown already has the laser in
    it, as in the turret of a mining ship."""
    setup = clean_setup(setup)
    lowest, full, factor = _force(
        setup, clean_crafted(crafted).get(setup["name"], 0))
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


def _material(text: str) -> str:
    """The material a line names, also with a letter or two misread."""
    text = "".join(text.split()).title()
    if difflib.get_close_matches(text, ("Inertmaterials",), 1, 0.7):
        return "Inert materials"
    return next(iter(difflib.get_close_matches(text, tables()["ores"],
                                               1, 0.75)), text)


def parse_parts(lines: list[str], mass: float) -> dict:
    """The COMPOSITION list: every material with its share as SCU.

    Empty unless the shares add up to the whole rock and its size suits its
    mass, so that a misread digit is never turned into an amount.
    """
    total, rows = 0.0, []
    for line in lines:
        size = _TOTAL.search(line)
        part = None if size else _PART.search(line)
        if part:
            name = _material(part[2])
            inert = name == "Inert materials"
            rows.append({"name": name, "inert": inert,
                         "percent": float(part[1].replace(" ", "")),
                         "quality": "" if inert else part[3] or ""})
        elif size and not total:
            total = float(size[1].replace(",", ""))
    if (not total or not 200 <= mass / total <= 20000
            or abs(sum(row["percent"] for row in rows) - 100) > 0.5):
        return {}
    for row in rows:
        row["scu"] = round(total * row["percent"] / 100, 2)
    rows.sort(key=lambda row: (row["inert"], -row["percent"]))
    return {"total": total, "parts": rows}


def parse_rock(lines: list[str]) -> dict | None:
    """Mass, resistance and instability from the lines of a scan readout.

    A laser or gadget on the rock puts its effect before the value, as in
    "RESISTANCE: -51% 3%", so the last number of a line is the one.
    """
    found: dict = {}
    waiting = ""
    for line in lines:
        here = ""                       # what this line has given a value
        for token in _TOKEN.findall(line):
            if token[0].isalpha():
                match = (difflib.get_close_matches(token.casefold(), LABELS,
                                                   1, 0.78)
                         if len(token) > 3 else [])
                waiting = match[0] if match else waiting
            elif waiting or here:
                if waiting and waiting not in found:
                    here = waiting
                if here:
                    found[here] = float(token.replace(",", ""))
                waiting = ""
    if (not found.get("mass") or "resistance" not in found
            or not 0 <= found["resistance"] <= 100):
        return None
    return {"mass": found["mass"], "resistance": found["resistance"],
            "instability": found.get("instability", -1),
            **parse_parts(lines, found["mass"])}


class RockSettler:
    """Trusts what two readings agree on, as single ones have slips.

    The numbers must agree in a row, because a laser changes them. A rock's
    materials never change, so for those the reading seen most often counts.
    """

    def __init__(self):
        self._last, self._seen = None, {}
        self.value: dict = {}

    @property
    def done(self) -> bool:
        return "parts" in self.value

    def feed(self, rock: dict | None) -> bool:
        """True when there is something new to show."""
        if not rock:
            self._last = None
            return False
        numbers = {name: rock[name] for name in LABELS}
        sure, self._last = numbers == self._last, numbers
        value = dict(self.value)
        if sure:
            if numbers["mass"] != value.get("mass"):
                value, self._seen = {}, {}          # another rock
            value.update(numbers)
        if "parts" in rock and rock["mass"] == value.get("mass"):
            key = str((rock["total"], rock["parts"]))
            count = self._seen.get(key, (0,))[0] + 1
            self._seen[key] = (count, rock["total"], rock["parts"])
            best = max(self._seen.values(), key=lambda seen: seen[0])
            if best[0] > 1:
                value.update(total=best[1], parts=best[2])
        if value == self.value:
            return False
        self.value = value
        return True
