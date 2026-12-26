"""Trade routes and cargo contracts, and the sums behind them.

Prices and stock come from the public UEX API 2.0. Contract boards are in no
public API: those are a snapshot by the SCHaulingPlanner project (MIT), and
the Nyx I contracts from the game's files. The estimates of time are the same
as in the Citizen Assistant overlay. Nothing here knows about the screen.
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from .stations import clean_terminal_name

API = "https://api.uexcorp.uk/2.0"
CONTRACTS_URL = ("https://raw.githubusercontent.com/"
                 "FSCSOFT-Official/SCHaulingPlanner/main/missions.js")
DATA = Path(__file__).with_name("data")
WORKERS = 5
FRESH_SECONDS = 3600                # UEX itself refreshes once an hour

QUANTUM_GM_S = .35                  # a typical freighter's drive
DOCK_MINUTES, JUMP_MINUTES = .8, 3.5
CITIES = {"area18": 5.5, "lorville": 5.0, "newbabbage": 4.5, "orison": 5.0,
          "levski": 4.0}            # minutes to land and to climb out

SORTS = {"profit": lambda run: -run["profit"],
         "minute": lambda run: -run["minute"],
         "scu": lambda run: -run["margin"],
         "roi": lambda run: -run["roi"],
         "near": lambda run: run["gm"] or 1e9,
         "fast": lambda run: run["time"],
         "cheap": lambda run: run["cost"]}


def num(value) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _get(url: str, timeout: float = 25.0) -> str:
    request = urllib.request.Request(url, headers={
        "User-Agent": "Citizen-Assistant-Telemetry"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")


def _rows(path: str) -> list[dict]:
    answer = json.loads(_get(f"{API}/{path}"))
    if answer.get("status") not in (None, "ok"):
        raise RuntimeError(str(answer.get("message") or answer["status"]))
    return [row for row in answer.get("data") or [] if isinstance(row, dict)]


def _key(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", name.casefold())


def terminal(row: dict) -> dict:
    """What matters about one terminal of the UEX list."""
    city, outpost = num(row.get("id_city")), num(row.get("id_outpost"))
    station = num(row.get("id_space_station"))
    major = bool(city or station)
    return {"name": (row.get("displayname") or row.get("name") or "").strip(),
            "kind": "city" if city else "station" if station else
                    "outpost" if outpost else "",
            "moon": row.get("moon_name") or "", "major": major,
            "auto": bool(num(row.get("is_auto_load")) or (
                major and num(row.get("has_freight_elevator"))))}


def _end(row: dict, side: str, known: dict) -> dict:
    """One end of a route: from the terminal list, else from the route."""
    meta = known.get(str(int(num(row.get(f"id_terminal_{side}"))))) or {}
    raw = row.get(f"{side}_terminal_name") or ""
    ground = bool(num(row.get(f"is_on_ground_{side}")))
    station = bool(num(row.get(f"is_space_station_{side}")))
    lift = bool(num(row.get(f"has_freight_elevator_{side}")))
    name = meta.get("name") or clean_terminal_name(raw) or "Unknown"
    minutes = next((take for city, take in CITIES.items()
                    if city in _key(name)), None)
    kind = meta.get("kind") or ("station" if station else "city" if minutes
                                else "outpost" if ground else "")
    major = bool(meta.get("major", station or kind == "city"))
    return {"name": name, "kind": kind, "major": major,
            "auto": bool(meta["auto"] if "auto" in meta else major and lift),
            # A moon is easy to climb away from; a city or a planet is not.
            "heavy": kind == "city" or (kind == "outpost"
                                        and not meta.get("moon")),
            "air": .25 if kind in ("station", "") else minutes or (
                3.0 if kind == "outpost" else 4.0),
            "system": row.get(f"{side}_star_system_name") or "",
            "place": row.get(f"{side}_planet_name")
            or row.get(f"{side}_orbit_name") or "",
            "boxes": row.get(f"container_sizes_{side}") or ""}


def routes(rows: list[dict], known: dict) -> list[dict]:
    """The routes that can make money, each with its two ends."""
    found, seen = [], set()
    ends: dict[tuple, dict] = {}
    for row in rows:
        buy, sell = num(row.get("price_origin")), num(
            row.get("price_destination"))
        stock = int(num(row.get("scu_reachable")) or num(row.get("scu_origin")))
        pair = [(side, row.get(f"id_terminal_{side}"),
                 row.get(f"{side}_terminal_name"))
                for side in ("origin", "destination")]
        key = (row.get("commodity_name"), *pair)
        if sell <= buy or stock <= 0 or key in seen:
            continue
        seen.add(key)
        for one in pair:
            if one not in ends:
                ends[one] = _end(row, one[0], known)
        start, stop = (ends[one] for one in pair)
        found.append({
            "id": len(found), "ware": row.get("commodity_name") or "Unknown",
            "start": start, "stop": stop, "buy": buy, "sell": sell,
            "margin": sell - buy, "roi": 100 * (sell - buy) / buy if buy else 0,
            "stock": stock, "demand": int(num(row.get("scu_destination"))),
            "gm": num(row.get("distance")), "auto": start["auto"]
            and stop["auto"], "major": start["major"] and stop["major"],
            "heavy": start["heavy"] or stop["heavy"],
            "jump": start["system"] != stop["system"],
            "words": f"{row.get('commodity_name')} {start['name']} "
                     f"{stop['name']} {start['system']} {stop['system']} "
                     f"{start['place']} {stop['place']}".casefold()})
    return found


def _loading(end: dict, scu: int) -> float:
    return 1 + scu / 240 if end["auto"] else 2 + scu / 8


def run(route: dict, hold: int, money: float) -> dict | None:
    """One trip with this hold and this money; None if nothing fits."""
    scu = min(hold, route["stock"])
    if money > 0 and route["buy"] > 0:
        scu = min(scu, int(money // route["buy"]))
    if scu <= 0:
        return None
    start, stop = route["start"], route["stop"]
    fly = .8 + route["gm"] / QUANTUM_GM_S / 60 if route["gm"] > 0 else .3
    parts = {"loading": _loading(start, scu) + _loading(stop, scu),
             "quantum": fly, "jump": JUMP_MINUTES if route["jump"] else 0,
             "landing": start["air"] + stop["air"] + DOCK_MINUTES}
    minutes = max(1.0, sum(parts.values()))
    profit = scu * route["margin"]
    return {**route, "load": scu, "cost": scu * route["buy"],
            "profit": profit, "time": minutes, "minute": profit / minutes,
            "parts": parts}


def best(found: list[dict], hold: int, money: float = 0, sort: str = "profit",
         only: tuple = (), words: str = "") -> list[dict]:
    """The runs that pass the filters, best first."""
    wanted = words.casefold().split()
    out = []
    for route in found:
        if (("auto" in only and not route["auto"])
                or ("major" in only and not route["major"])
                or ("stock" in only and route["stock"] < hold)
                or ("light" in only and route["heavy"])
                or not all(word in route["words"] for word in wanted)):
            continue
        trip = run(route, hold, money)
        if trip:
            out.append(trip)
    order = SORTS.get(sort, SORTS["profit"])
    out.sort(key=lambda trip: (order(trip), -trip["profit"]))
    return out


# -- the market ------------------------------------------------------------
def load_market(own: Path, overlay: Path | None = None) -> dict:
    """The newest saved prices, ours or the overlay's (only read)."""
    found = []
    for path, market in ((own, True), (overlay, False)):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data["rows"]:
                found.append({"fetched": num(data.get("fetched")),
                              "rows": data["rows"],
                              "known": data.get("known") or {}})
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            pass
    return max(found, key=lambda market: market["fetched"], default={})


KEEP = ("commodity_name", "price_origin", "price_destination", "scu_origin",
        "scu_destination", "scu_reachable", "distance") + tuple(
    name.format(side) for side in ("origin", "destination") for name in (
        "{}_terminal_name", "{}_star_system_name", "{}_planet_name",
        "{}_orbit_name", "id_terminal_{}", "container_sizes_{}",
        "has_freight_elevator_{}", "is_on_ground_{}", "is_space_station_{}"))


def fetch_market(save: Path, progress=lambda done, total: None,
                 stopped=lambda: False) -> dict:
    """Ask UEX for every ware. One request each, so it takes a while."""
    wares = [row for row in _rows("commodities")
             if row.get("is_available_live") and num(row.get("price_buy")) > 0
             and num(row.get("price_sell")) > 0]
    known = {str(int(num(row.get("id")))): terminal(row)
             for row in _rows("terminals")}
    rows, missed = [], 0
    with ThreadPoolExecutor(WORKERS) as pool:
        waiting = [pool.submit(_rows, "commodities_routes?id_commodity="
                               f"{int(num(ware.get('id')))}") for ware in wares]
        for done, answer in enumerate(as_completed(waiting), 1):
            if stopped():
                pool.shutdown(wait=True, cancel_futures=True)
                return {}
            try:
                rows += [{key: row.get(key) for key in KEEP}
                         for row in answer.result()]
            except Exception:
                missed += 1
            progress(done, len(waiting))
    if not rows or missed > len(wares) / 2:
        raise RuntimeError("UEX sent no routes")
    market = {"fetched": time.time(), "rows": rows, "known": known}
    write(save, market)
    return market


def write(path: Path, data: dict) -> None:
    temporary = path.with_suffix(".tmp")
    try:
        temporary.write_text(json.dumps(data, separators=(",", ":")),
                             encoding="utf-8")
        os.replace(temporary, path)
    except OSError:
        pass


# -- the contracts ---------------------------------------------------------
def _contract(row: dict) -> dict:
    """One contract, from our own files or from the project's."""
    drops = [{"scu": int(num(drop.get("scu"))), "ware": drop.get("cargo") or "",
              "to": drop.get("destination") or "",
              "from": ", ".join(drop.get("pickups") or [])}
             for drop in row.get("deliveries") or []]
    pickups = row.get("pickups") or row.get("pickupLocations") or []
    stops = row.get("destinations") or []
    title = row.get("title") or ""
    if not title:
        title = (pickups[0] if pickups else "?") + " → " + (
            stops[0] if len(stops) == 1 else f"{len(stops)} stops")
    scu = int(num(row.get("scu", row.get("totalSCU"))))
    out = {"title": title, "giver": row.get("contractor") or "",
           "rank": row.get("rank") or "", "guild": row.get("guild") or "",
           "kind": row.get("type") or row.get("missionType") or "",
           "system": row.get("system") or "", "scu": scu,
           "pay": int(num(row.get("reward"))),
           "crate": int(num(row.get("maxCrate"))), "drops": drops,
           "nyx": bool(row.get("title"))}
    out["rate"] = out["pay"] / scu if scu else 0
    out["words"] = " ".join([title, out["giver"], out["system"], *pickups,
                             *stops, *(drop["ware"] for drop in drops)
                             ]).casefold()
    return out


def load_contracts(own: Path | None = None) -> tuple[list[dict], str]:
    """All contracts, and the day the snapshot was made."""
    def read(path):
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if data.get("missions") else {}
        except (OSError, ValueError, AttributeError):
            return {}

    data = (read(own) if own else {}) or read(DATA / "hauling_missions.json")
    rows = data["missions"] + read(DATA / "nyx_contracts.json")["missions"]
    found = [{**_contract(row), "id": index} for index, row in enumerate(rows)]
    return found, str((data.get("meta") or {}).get("captured") or "")


def fetch_contracts(save: Path) -> None:
    raw = _get(CONTRACTS_URL)
    data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
    rows = [row for row in data["missions"] if isinstance(row, dict)]
    days = [str(row.get("sourceFile")).split("_")[1].replace(".", "-")
            for row in rows if str(row.get("sourceFile")).count("_") > 1]
    [_contract(row) for row in rows]        # it must be readable
    if rows:
        write(save, {"meta": {"captured": max(days, default="")},
                     "missions": rows})


def pick(found: list[dict], hold: int, rank: str = "ALL", nyx: bool = False,
         fits: bool = False, words: str = "") -> list[dict]:
    wanted = words.casefold().split()
    out = [one for one in found
           if rank in ("ALL", one["rank"].upper())
           and (not nyx or one["system"] == "Nyx")
           and (not fits or one["scu"] <= hold)
           and all(word in one["words"] for word in wanted)]
    out.sort(key=lambda one: (-one["rate"], -one["pay"], one["scu"]))
    return out


def demo_market() -> dict:
    """A few made-up routes, so that the demo needs no internet."""
    places = {"1": ("Levski", "city", "Nyx", ""),
              "2": ("Port Tressler", "station", "Stanton", ""),
              "3": ("Area 18", "city", "Stanton", ""),
              "4": ("Ruin Station", "station", "Pyro", ""),
              "5": ("Rayari Deltana", "outpost", "Stanton", "Calliope"),
              "6": ("Everus Harbor", "station", "Stanton", "")}
    known = {key: {"name": name, "kind": kind, "moon": moon,
                   "major": kind != "outpost", "auto": kind != "outpost"}
             for key, (name, kind, _system, moon) in places.items()}
    rows = []
    for ware, start, stop, buy, sell, stock, gm in (
            ("Gold", "2", "3", 5820, 6510, 412, 31),
            ("Laranite", "5", "6", 2650, 3080, 96, 44),
            ("Medical Supplies", "6", "1", 1790, 2360, 640, 152),
            ("Agricium", "5", "3", 2310, 2720, 188, 38),
            ("Titanium", "3", "2", 810, 905, 1450, 31),
            ("Quantum Fuel", "4", "1", 3120, 3900, 220, 97),
            ("Stims", "6", "4", 2980, 3890, 74, 118),
            ("Processed Food", "2", "6", 150, 178, 2100, 42)):
        rows.append({
            "commodity_name": ware, "price_origin": buy,
            "price_destination": sell, "scu_origin": stock,
            "scu_reachable": stock, "scu_destination": stock * 2,
            "distance": gm, "id_terminal_origin": start,
            "id_terminal_destination": stop,
            "origin_star_system_name": places[start][2],
            "destination_star_system_name": places[stop][2],
            "container_sizes_origin": "1,2,4,8,16",
            "container_sizes_destination": "1,2,4,8,16,24,32"})
    return {"fetched": time.time(), "rows": rows, "known": known}
