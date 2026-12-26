"""Everything the Mining tab shows for a scan number or an ore."""
from __future__ import annotations

from .mining import MiningData
from .orefinder import nyx_grounds, nyx_regions
from .rocks import facts

RARITY = {5: ("Legendary", "#ffb020"), 4: ("Epic", "#c77dff"),
          3: ("Rare", "#4fd1e0"), 2: ("Uncommon", "#90be6d"),
          1: ("Common", "#8d99ae"), 0: ("Deposit", "#ffb020")}


def lookup(data: MiningData, value: int) -> dict:
    """The exact reading of a number; a near miss is only a suggestion."""
    matches = data.lookup(value) if value else []
    top = matches[0] if matches else None
    if top is None or not top.exact:
        near = data.nearest(value, 1) if value else []
        return {"value": value, "found": False,
                "note": (f"Nothing reads exactly {value:,}. Closest is "
                         f"{near[0].name} ×{near[0].count} at "
                         f"{near[0].target:,}." if near else
                         "Type the number from your scan.")}
    # The other ores of the same number get a line of their own.
    detail = " · ".join(bit for bit in (part.strip() for part in
                                        (top.secondary or "").split(" · "))
                        if not bit.startswith("OR "))
    word, color = RARITY.get(top.rarity, RARITY[1])
    return {"value": value, "found": True, "name": top.label,
            "count": top.count, "rarity": word, "color": color,
            "place": top.place, "others": " or ".join(top.others),
            "detail": detail,
            "ore": top.name if top.kind == "ship" else "",
            **facts(top.name if top.kind == "ship" else "")}


def ore_table(data: MiningData) -> list[dict]:
    rows = []
    for ore in sorted(data.ores, key=lambda o: (-int(o.get("rarity", 1)),
                                                o["name"])):
        word, color = RARITY.get(int(ore.get("rarity", 1)), RARITY[1])
        rows.append({"name": ore["name"], "rarity": word, "color": color,
                     "values": [f"{int(ore['base']) * n:,}"
                                for n in range(1, 7)],
                     "nyx": f"{int(ore['nyx_base']):,}"
                     if ore.get("nyx_base") else "—"})
    return rows


def nyx_places(ore: str) -> list[dict]:
    rows = [{"title": f"{ground.ground}", "right": f"{ground.share:g}%",
             "sub": "Nyx I · ground type"
             + (f" · likely {ground.biome}" if ground.biome else "")}
            for ground in nyx_grounds(ore)]
    rows += [{"title": f"{region}", "right": "",
              "sub": f"Nyx I · {biome.lower()} · near {', '.join(hubs)}"}
             for region, biome, hubs in nyx_regions(ore)]
    return rows
