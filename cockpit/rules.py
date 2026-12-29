"""Which tab fits the moment, and what changed since the last frame."""
from __future__ import annotations

import re

MINING_MODES = ("ACTOR_OPERATOR_MODE_MINING", "ACTOR_OPERATOR_MODE_SCANNING")
MINING_SHIPS = re.compile(
    r"prospector|golem|orion|arrastra|(?<![a-z])(mole|roc)(?![a-z])", re.I)
MISSILE = ("ANNUNCIATOR_STATE_MAJOR_FLASHING", "ANNUNCIATOR_STATE_MAJOR_ON",
           "ANNUNCIATOR_STATE_MINOR_FLASHING", "ANNUNCIATOR_STATE_MINOR_ON")

EVENT_TEXT = {
    "GAME_EVENT_TYPE_ACTOR_SPAWN": "Spawned",
    "GAME_EVENT_TYPE_ACTOR_DEAD": "Died",
    "GAME_EVENT_TYPE_ACTOR_ENTER_SEAT": "Took a seat",
    "GAME_EVENT_TYPE_ACTOR_LEAVE_SEAT": "Left the seat",
    "GAME_EVENT_TYPE_ACTOR_RESPAWN": "Respawned",
    "GAME_EVENT_TYPE_ACTOR_DOWNED": "Incapacitated",
}


def in_miner(frame: dict) -> bool:
    """The player sits in a ship or vehicle made for mining."""
    ship = frame.get("vehicle", {}).get("state", {})
    return bool(MINING_SHIPS.search(
        f"{ship.get('name', '')} {ship.get('class_name', '')}"))


def situation(frame: dict, menu: bool = False) -> str:
    """'foot', 'flight', 'mining', 'servers', or '' to leave the tab alone.

    ``menu``: the log says the main menu is open, which counts without data.
    """
    game = frame.get("game", {}).get("state")
    if game == "GAME_STATE_FRONT_END" or (menu and not frame):
        return "servers"
    if game != "GAME_STATE_IN_GAME":
        return ""
    state = frame.get("actor", {}).get("state")
    if not state:
        return ""
    if "vehicle" not in frame:
        return ("" if state.get("locomotion") == "ACTOR_LOCOMOTION_STATE_SEATED"
                else "foot")
    mode = state.get("operator_mode")
    if mode == "ACTOR_OPERATOR_MODE_SCANNING":
        # Miners scan for rocks between lasers; elsewhere a scan changes nothing.
        return "mining" if in_miner(frame) else ""
    return "mining" if mode == "ACTOR_OPERATOR_MODE_MINING" else "flight"


class TabSwitcher:
    """Follows the situation, but leaves the player's own choice alone.

    A tab picked by hand stays until the situation changes. The new one has
    to last a moment, so a seat animation does not flip the screen about.
    """
    SETTLE = 0.6

    def __init__(self):
        self.current = ""
        self._next = ""
        self._since = 0.0

    def picked(self) -> None:
        """The player chose a tab, which also settles a change under way."""
        if self._next:
            self.current, self._next = self._next, ""

    def update(self, wanted: str, now: float) -> str | None:
        """The tab to switch to, or None to leave the screen as it is."""
        if not wanted or wanted == self.current:
            self._next = ""
            return None
        if wanted != self._next:
            self._next, self._since = wanted, now
        if now - self._since < self.SETTLE:
            return None
        self.current, self._next = wanted, ""
        return wanted


class ChangeLog:
    """Turns frames into short lines for the event list."""

    def __init__(self):
        self._last: dict = {}

    def lines(self, frame: dict, events: list[str]) -> list[str]:
        out = [EVENT_TEXT[event] for event in events if event in EVENT_TEXT]
        if not frame.get("actor"):
            return out
        state = frame["actor"].get("state", {})
        places = state.get("location", {}).get("hierarchy", [])
        now = {
            "place": places[-1].get("display_name", "") if places else "",
            "armistice": bool(state.get("location", {}).get("armistice_zone")),
            "crime": int(state.get("crime_stat", 0)),
            "air": bool(frame["actor"].get("environment", {})
                        .get("breathable_atmosphere")),
            "missile": frame.get("vehicle", {}).get("state", {})
            .get("annunciators", {}).get("misl") in MISSILE,
        }
        last, self._last = self._last, now
        if not last:
            return out
        if now["place"] and now["place"] != last["place"]:
            out.append(f"Arrived at {now['place']}")
        if now["armistice"] != last["armistice"]:
            out.append("Entered an armistice zone" if now["armistice"]
                       else "Left the armistice zone")
        if now["crime"] != last["crime"]:
            out.append(f"CrimeStat is now {now['crime']}")
        if now["air"] != last["air"]:
            out.append("Air is breathable" if now["air"]
                       else "Air is not breathable")
        if now["missile"] and not last["missile"]:
            out.append("Incoming missile")
        return out
