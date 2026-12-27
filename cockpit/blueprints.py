"""Blueprints: search, the contracts that award them, and the calculator.

Same data and maths as the Citizen Assistant overlay. The list of blueprints
you own is the overlay's own file, which is only ever read here.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot

from . import blueprint_calc
from .blueprint_crafting import CraftingData
from .blueprint_sets import BlueprintSets, SetInfo
from .config import overlay_dir

OWNED_NAME = "unlocked_blueprints.json"
STOCK_QUALITY = 500                 # what the game's shops sell
POOL_QUERY = 3                      # letters before missions are matched too


def _key(value: object) -> str:
    return str(value or "").strip().casefold()


def read_owned(path: Path) -> dict[str, tuple[str, str]]:
    """What the overlay has recorded: key -> name and day."""
    try:
        rows = json.loads(path.read_text(encoding="utf-8"))["blueprints"]
        rows = rows.values() if isinstance(rows, dict) else rows
        return {_key(row["item_name"]):
                (row["item_name"].strip(),
                 str(row.get("first_seen_iso") or "")[:10]) for row in rows}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return {}


def contract(info: SetInfo, unlocked: frozenset[str],
             sets: BlueprintSets) -> dict:
    """One contract that awards a blueprint, in words."""
    have, total = sets.progress(info.name, unlocked)
    required = info.requires
    if info.rank:
        required = info.rank + (f" · {int(info.reputation):,} rep"
                                if info.reputation else "")
    elif _key(required) == _key(info.faction):
        required = ""               # it would only repeat the faction
    system = _key(info.system)
    places = []
    for place in info.places:
        if _key(place) not in (system, f"{system} system", *map(_key, places)):
            places.append(place)
    places = places[:3] or ([info.location] if info.location else [])
    if info.system and info.system not in places:
        places.append(info.system)
    return {"title": info.name.rsplit(" · ", 1)[0], "faction": info.faction,
            "required": required, "guild": info.guild,
            "where": " · ".join(places),
            "progress": f"{have} of {total} owned" if total else ""}


class BlueprintBook(QObject):
    listChanged = Signal()
    recipeChanged = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.sets: BlueprintSets | None = None      # read on first use
        self.crafting: CraftingData | None = None
        self.owned_path = overlay_dir() / OWNED_NAME
        self._stamp: float | None = None
        self._owned: dict[str, tuple[str, str]] = {}
        self._unlocked: frozenset[str] = frozenset()
        self._entries: list[dict] = []
        self._rows: list[dict] = []
        self._query = ""
        self._mine = False          # list only the ones you own
        self._name = ""
        self._tier = 0
        self._materials: list[dict] = []
        self._qualities: list[int] = []
        self._recipe: dict = {}

    def owned_stamp(self) -> float:
        try:
            return self.owned_path.stat().st_mtime
        except OSError:
            return 0.0

    def owned_names(self) -> frozenset[str]:
        """Lower-case names, without loading the recipes."""
        return frozenset(read_owned(self.owned_path))

    # -- the list ------------------------------------------------------
    @Slot()
    def open(self) -> None:
        """Load on first use, and again when the overlay adds a blueprint."""
        stamp = self.owned_stamp()
        if self.sets is not None and stamp == self._stamp:
            return
        if self.sets is None:
            self.sets, self.crafting = BlueprintSets(), CraftingData()
        self._stamp = stamp
        self._owned = read_owned(self.owned_path)
        self._unlocked = self.sets.owned(self._owned)
        self._list_entries()
        self._search()
        if self._name:
            self._publish()

    def _list_entries(self) -> None:
        names: dict[str, str] = {}
        for info in self.sets.catalogue():
            for blueprint in info.blueprints:
                names.setdefault(_key(blueprint), blueprint.strip())
        # Recipes that nothing awards yet stay hidden, as in the overlay.
        for blueprint in self.crafting.names():
            if self.crafting.awarded(blueprint):
                names.setdefault(_key(blueprint), blueprint.strip())
        for key, (name, _day) in self._owned.items():
            names.setdefault(key, name)
        self._entries = []
        for key in sorted(names):
            name = names[key]
            where = self.where(name)
            craft = self.crafting.summary(name) or "No recipe data"
            self._entries.append(
                {"name": name, "where": where, "craft": craft, "pool": False,
                 "owned": key in self._owned, "key": key,
                 "text": f"{name} {where} {craft}".casefold()})

    def ordered(self, name: str) -> list[str]:
        """Contracts for a blueprint: part-owned and easiest first."""
        def score(set_name: str):
            info = self.sets.info_for(set_name)
            return (-self.sets.progress(set_name, self._unlocked)[0],
                    info.reputation + info.guild_reputation if info else 0.0,
                    set_name)
        return sorted(self.sets.sets_for(name), key=score)

    def where(self, name: str) -> str:
        choices = self.ordered(name)
        if not choices:
            day = self._owned.get(_key(name), ("", ""))[1]
            return (f"Unlocked {day}  ·  source unknown" if day
                    else "Source not mapped")
        have, total = self.sets.progress(choices[0], self._unlocked)
        parts = [f"{have} of {total} · {choices[0]}" if total else choices[0],
                 self.sets.requires_for(choices[0])]
        extra = len(choices) - 1
        if extra:
            parts.append(f"+{extra} more mission{'s' if extra > 1 else ''}")
        return "  ·  ".join(part for part in parts if part)

    def _search(self) -> None:
        needle = self._query.strip().casefold()
        pools, members = [], set()
        if len(needle) >= POOL_QUERY:
            for info in self.sets.catalogue():
                if needle in f"{info.name} {info.faction} {info.title}".casefold():
                    pools.append(info)
                    members.update(map(_key, info.blueprints))
        self._rows = []
        for info in () if self._mine else pools[:4]:
            words = contract(info, self._unlocked, self.sets)
            self._rows.append({
                "name": words["title"], "pool": True, "owned": False,
                "where": " · ".join(bit for bit in (info.faction, info.rank,
                                                    info.system) if bit),
                "craft": words["progress"]})
        self._rows += [entry for entry in self._entries
                       if (entry["owned"] or not self._mine)
                       and (not needle or entry["key"] in members
                            or needle in entry["text"])]
        self.listChanged.emit()

    @Property("QVariantList", notify=listChanged)
    def rows(self):
        return [{key: row[key] for key in ("name", "where", "craft", "pool",
                                           "owned")} for row in self._rows]

    @Property(str, notify=listChanged)
    def count(self):
        return f"{len(self._owned)} / {len(self._entries)} OWNED"

    @Property(str, notify=listChanged)
    def query(self):
        return self._query

    @Slot(str)
    def search(self, text: str) -> None:
        if text != self._query and self.sets is not None:
            self._query = text
            self._search()

    @Property(bool, notify=listChanged)
    def mine(self):
        """True while only the blueprints you own are listed."""
        return self._mine

    @Slot(bool)
    def showMine(self, mine: bool) -> None:
        if mine != self._mine and self.sets is not None:
            self._mine = mine
            self._search()

    # -- one blueprint -------------------------------------------------
    @Slot(str)
    def show(self, name: str) -> None:
        self._name = name
        self.setTier(0)

    @Slot(int)
    def setTier(self, tier: int) -> None:
        tiers = (self.crafting.get(self._name) or {}).get("tiers") or []
        self._tier = tier if 0 <= tier < len(tiers) else 0
        self._materials = [dict(material) for material in
                           (tiers[self._tier].get("materials") or []
                            if tiers else [])]
        self._qualities = [max(STOCK_QUALITY, self._floor(material))
                           for material in self._materials]
        self._publish()

    @staticmethod
    def _floor(material: dict) -> int:
        return int(material.get("minQuality") or 0)

    @Slot(int, int)
    def setQuality(self, index: int, value: int) -> None:
        if 0 <= index < len(self._materials):
            value = max(self._floor(self._materials[index]), min(1000, value))
            if value != self._qualities[index]:
                self._qualities[index] = value
                self._publish()

    @Slot(int)
    def setAll(self, value: int) -> None:
        self._qualities = [max(self._floor(material), min(1000, value))
                           for material in self._materials]
        self._publish()

    @Slot(int)
    def nextOption(self, index: int) -> None:
        """Swap to the next material this part can be made from."""
        material = self._materials[index]
        options = material.get("options") or []
        if len(options) < 2:
            return
        at = next((i for i, option in enumerate(options)
                   if option.get("name") == material.get("name")), -1)
        option = options[(at + 1) % len(options)]
        material.update({key: option.get(key) for key in
                         ("name", "quantity", "minQuality")})
        self._qualities[index] = max(self._floor(material),
                                     self._qualities[index])
        self._publish()

    @staticmethod
    def _stats(materials: list[dict], qualities: list[int]) -> list[dict]:
        found = blueprint_calc.changes(materials, qualities)
        return [{"name": stat["name"],
                 "value": f"{stat['delta']:+.0f}" if stat["percent"] is None
                 else f"{stat['percent']:+.2f}%",
                 "zero": not (stat["delta"] if stat["percent"] is None
                              else round(stat["percent"], 2))}
                for stat in sorted(found.values(), key=lambda s: s["name"])]

    def _publish(self) -> None:
        materials = []
        for material, quality in zip(self._materials, self._qualities):
            amount = float(material.get("quantity") or 0)
            materials.append({
                "slot": str(material.get("slot") or "Part"),
                "name": str(material.get("name") or ""),
                "amount": (f"×{amount:g}" if material.get("type") == "item"
                           else f"{amount:g} SCU"),
                "quality": quality, "floor": self._floor(material),
                "options": len(material.get("options") or []),
                "effect": "  ·  ".join(f"{stat['name']} {stat['value']}" for
                                       stat in self._stats([material],
                                                           [quality]))})
        self._recipe = {
            "name": self._name, "owned": _key(self._name) in self._owned,
            "contracts": [contract(self.sets.info_for(name), self._unlocked,
                                   self.sets)
                          for name in self.ordered(self._name)],
            "materials": materials, "tier": self._tier,
            "tiers": len((self.crafting.get(self._name) or {}).get("tiers")
                         or []),
            "quality": round(blueprint_calc.average_quality(
                self._qualities, self._materials)),
            "stats": self._stats(self._materials, self._qualities)}
        self.recipeChanged.emit()

    @Property("QVariantMap", notify=recipeChanged)
    def recipe(self):
        return self._recipe
