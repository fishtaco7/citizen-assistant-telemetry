"""The game's key bindings: its defaults plus the player's own changes.

Only read, never written. A rebind replaces the default of that device.
"""
from __future__ import annotations

import json
import os
import re
import string
import xml.etree.ElementTree as ET
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).with_name("data")
DEVICES = {"kb": "keyboard", "mo": "mouse", "gp": "gamepad", "js": "joystick"}
PROFILE = "user/client/0/Profiles/default/actionmaps.xml"
NAMES = {"lalt": "L-Alt", "ralt": "R-Alt", "lshift": "L-Shift",
         "rshift": "R-Shift", "lctrl": "L-Ctrl", "rctrl": "R-Ctrl",
         "mwheel_up": "Wheel up", "mwheel_down": "Wheel down",
         "mouse1": "Left click", "mouse2": "Right click",
         "mouse3": "Middle click", "pgup": "Page up", "pgdn": "Page down"}


def find_profile() -> Path | None:
    """The actionmaps.xml of the installed game, LIVE first."""
    roots = []
    if os.name == "nt":
        for drive in string.ascii_uppercase:
            for base in ("Program Files/Roberts Space Industries",
                         "Roberts Space Industries", "Games", "StarCitizen"):
                roots.append(Path(f"{drive}:/{base}/StarCitizen"))
    roots.append(Path.home() / "starcitizen")
    found = []
    for root in roots:
        for channel in ("LIVE", "PTU", "EPTU"):
            path = root / channel / PROFILE
            try:
                if path.is_file():
                    found.append((channel != "LIVE", -path.stat().st_mtime,
                                  path))
            except OSError:
                continue
    return min(found)[2] if found else None


def pretty(value: str) -> str:
    """'js2_button5' -> 'Stick 2 · Button 5'; 'f5+lalt' -> 'L-Alt + F5'."""
    stick = re.match(r"js(\d+)_(.*)", value)
    prefix = ""
    if stick:
        prefix, value = f"Stick {stick[1]} · ", stick[2]
    parts = [part.strip() for part in value.split("+") if part.strip()]
    parts.sort(key=lambda part: part not in _MODIFIERS)
    words = []
    for part in parts:
        if re.fullmatch(r"[a-z]|f\d+", part):
            words.append(part.upper())
            continue
        text = NAMES.get(part) or re.sub(
            r"([a-z])(\d+)$", r"\1 \2", part.replace("_", " "))
        words.append(text[:1].upper() + text[1:])
    return prefix + " + ".join(words)


_MODIFIERS = ("lalt", "ralt", "lshift", "rshift", "lctrl", "rctrl")


def read_rebinds(path: Path | None) -> dict[tuple[str, str], dict[str, list]]:
    """(map, action) -> device -> inputs. An empty list means unbound."""
    out: dict[tuple[str, str], dict[str, list]] = {}
    if path is None:
        return out
    try:
        root = ET.parse(path).getroot()
    except (OSError, ET.ParseError):
        return out
    for group in root.iter("actionmap"):
        for action in group.findall("action"):
            row = out.setdefault((group.get("name"), action.get("name")), {})
            for rebind in action.findall("rebind"):
                match = re.match(r"([a-z]+)(\d+)_(.*)",
                                 (rebind.get("input") or "").strip())
                if not match or match[1] not in DEVICES:
                    continue
                inputs = row.setdefault(DEVICES[match[1]], [])
                value = match[3].strip()
                if value:
                    inputs.append(f"js{match[2]}_{value}"
                                  if match[1] == "js" else value)
    return out


@lru_cache(maxsize=1)
def _defaults() -> dict:
    return json.loads((DATA / "keybinds.json").read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def remote_actions() -> dict:
    """Actions the game accepts from an app (seen in 5.0)."""
    return json.loads((DATA / "actions.json").read_text(encoding="utf-8"))


# Losing the ship, its cargo, power or shields: these need a held button.
DANGEROUS = {"v_self_destruct", "v_eject", "v_emergency_exit",
             "v_power_set_off", "v_power_toggle", "v_power_set_thrusters_off",
             "v_power_toggle_thrusters", "v_power_toggle_shields",
             "v_power_toggle_weapons", "v_power_set_shields_off",
             "v_power_set_weapons_off", "v_toggle_qdrive_engagement",
             "v_jettison_volatile_cargo"}


class Keybinds:
    def __init__(self, path: Path | None = None):
        rebinds = read_rebinds(path)
        self.groups: list[dict] = []
        self._by_action: dict[str, dict] = {}
        for group in _defaults()["maps"]:
            rows = []
            for action in group["actions"]:
                own = rebinds.get((group["name"], action["name"]), {})
                keys = {device: own.get(device, action.get(device, []))
                        for device in DEVICES.values()}
                row = {"name": action["name"], "label": action["label"],
                       "keyboard": keys["keyboard"], "mine": bool(own),
                       "keys": ", ".join(pretty(key) for key in
                                         keys["keyboard"] + keys["mouse"]),
                       "stick": ", ".join(pretty(key)
                                          for key in keys["joystick"]),
                       "pad": ", ".join(pretty(key)
                                        for key in keys["gamepad"]),
                       "remote": action["name"] in remote_actions(),
                       "danger": action["name"] in DANGEROUS}
                rows.append(row)
                self._by_action.setdefault(action["name"], row)
            self.groups.append({"name": group["name"],
                                "label": group["label"], "rows": rows})

    def label(self, action: str) -> str:
        row = self._by_action.get(action)
        if row:
            return row["label"]
        return re.sub(r"^v_|_", " ", action).strip().capitalize()

    def keyboard(self, action: str) -> str:
        """The first keyboard key of an action, or '' when it has none."""
        row = self._by_action.get(action)
        return row["keyboard"][0] if row and row["keyboard"] else ""

    def search(self, group: str, text: str) -> list[dict]:
        needle = text.strip().casefold()
        rows = []
        for entry in self.groups:
            if needle or entry["name"] == group:
                for row in entry["rows"]:
                    hay = f"{row['label']} {row['keys']} {row['stick']}"
                    if needle in hay.casefold():
                        rows.append({**row, "group": entry["label"]})
        return rows[:300]
