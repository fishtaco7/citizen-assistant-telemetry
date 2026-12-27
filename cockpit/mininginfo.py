"""Everything the Mining tab shows for a scan number or an ore."""
from __future__ import annotations

from .mining import MiningData
from .orefinder import LiveData, nyx_grounds, nyx_regions
from .rocks import facts

KINDS = {"Ship": "#4fd1e0", "ROC": "#ffb020", "FPS": "#c77dff"}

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


def _spot(name: str, system: str) -> str:
    """"Pyro V-a" in "Ignis) (Pyro" is how scminer's list comes out."""
    nick, _, star = system.rpartition(") (")
    return f"{name} ({nick}), {star}" if nick else f"{name}, {system}"


def finder_rows(live: LiveData) -> list[dict]:
    """Every ore, dearest first, with its best place."""
    rows = []
    for ore in live.ores:
        top, grounds = ore.top_hotspot, nyx_grounds(ore.name)
        regions = dict.fromkeys(row[0] for row in nyx_regions(ore.name))
        biomes = dict.fromkeys(word.strip() for ground in grounds
                               for word in ground.biome.split(",")
                               if word.strip())
        rows.append({
            "name": ore.name, "slug": ore.slug, "kind": ore.category,
            "color": KINDS.get(ore.category, "#8294a6"),
            "price": f"{ore.price:,}" if ore.price else "MARKET",
            "scan": f"RS {ore.signature:,}" if ore.signature
            else "VOLATILE" if ore.volatile else "",
            "top": f"{_spot(top.name, top.system)} · {top.abundance:g}%"
            if top else "No hotspot data",
            "nyx": " · ".join(bit for bit in (
                ", ".join(biomes).capitalize() or
                (grounds[0].ground if grounds else ""),
                ", ".join(regions)) if bit),
            "nyxScan": f"RS {grounds[0].signature:,}"
            if grounds and grounds[0].signature else ""})
    return rows


def finder_detail(live: LiveData, name: str) -> dict:
    """Everything known about one ore; {} when it is not on the list."""
    ore = live.find(name)
    if ore is None:
        return {}
    gear = (("SHIP", ore.vessel), ("LASER", ore.laser), ("GADGET", ore.gadget))
    return {
        "slug": ore.slug, "name": ore.name, "loaded": ore.has_detail,
        "color": KINDS.get(ore.category, "#8294a6"),
        "facts": "  ·  ".join(bit for bit in (
            {"Ship": "Mined by ship", "ROC": "Mined by ROC",
             "FPS": "Mined by hand"}.get(ore.category, ""),
            f"{ore.price:,} aUEC / SCU" if ore.price else "",
            f"RS {ore.signature:,}" if ore.signature else "",
            "Volatile" if ore.volatile else "") if bit),
        "spots": [{"rank": spot.rank, "name": spot.name,
                   "share": spot.abundance, "gear": spot.gear,
                   "sub": " · ".join(bit for bit in (
                       spot.system, spot.kind, spot.hazard) if bit)}
                  for spot in ore.hotspots],
        "refineries": [{"name": row.name, "bonus": row.bonus}
                       for row in ore.refineries],
        "gear": [{"title": title, "text": text}
                 for title, text in gear if text],
        "warnings": [note for note in ore.notes if "Warning:" in note],
        "nyx": nyx_places(ore.name)}
