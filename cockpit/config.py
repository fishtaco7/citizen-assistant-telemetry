"""Settings, kept apart from the Citizen Assistant overlay's own folder."""
from __future__ import annotations

import base64
import ctypes
import json
import os
import sys
from ctypes import wintypes
from pathlib import Path

APP_NAME = "Citizen Assistant Telemetry"
OVERLAY_NAME = "Citizen Assistant"

DEFAULTS: dict = {
    "address": "127.0.0.1:2942",
    "passphrase": "",               # encrypted for this Windows user
    "auto_switch": True,
    "key_presses": False,           # power +/- press the game's own keys
    "auto_read": False,             # read the four areas below
    "region": None,                 # physical pixels, as in the overlay
    "pips_region": None,            # the ship's power display
    "output_region": None,          # its OUTPUT number, "3 / 38"
    "cargo_region": None,           # the list of ore on board
    "rock_region": None,            # mass and resistance of a scanned rock
    "laser": {"name": "Arbor MH1", "count": 1, "modules": []},
    "crafted": {},                  # laser -> percent of power from crafting
    "laser_counted": False,         # shown resistance has the laser in it
    "targets": [],                  # ores marked with a star
    "hauling": {},                  # hold, money, sorting and filters
    "game_log": True,               # weapons, injuries and contracts
    "paid": {},                     # contract -> what it paid you last
    "alerts": {},                   # warning -> False when switched off
    "alert_volume": 0.6,            # 0 is silent
    "alert_voice": True,
    "alert_windows": False,         # spoken by Windows, not the app's voice
    "ore_voice": True,              # says what a scanned rock is
    "ship_motion": True,            # the hologram sways
    "service_card": True,           # repair, rearm, refuel when landed
    "clock_24h": True,
    "screen": "",                   # empty = find the Xeneon Edge
    "mfds": ["status", "power", "config", "weapons"],
    "deck": ["v_flightready", "v_lights", "v_toggle_landing_system",
             "v_atc_request", "v_master_mode_cycle", "v_set_mining_mode",
             "v_set_scan_mode", "v_set_quantum_mode", "mobiglas", "v_starmap",
             "visor_wipe", "toggle_flashlight"],
}


def _base() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA") or Path.home())
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    return Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")


def overlay_dir() -> Path:
    """The Citizen Assistant overlay's folder, which is only read."""
    return _base() / OVERLAY_NAME


def config_dir() -> Path:
    folder = _base() / APP_NAME
    folder.mkdir(parents=True, exist_ok=True)
    return folder


# -- the passphrase is a secret: keep it readable by this Windows user only --
class _Blob(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD),
                ("data", ctypes.POINTER(ctypes.c_char))]


def _dpapi(name: str, raw: bytes) -> bytes:
    buffer = ctypes.create_string_buffer(raw, len(raw))
    source = _Blob(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_char)))
    result = _Blob()
    call = getattr(ctypes.windll.crypt32, name)
    if not call(ctypes.byref(source), None, None, None, None, 0,
                ctypes.byref(result)):
        raise OSError("Windows could not protect the passphrase")
    try:
        return ctypes.string_at(result.data, result.size)
    finally:
        ctypes.windll.kernel32.LocalFree(result.data)


def protect(text: str) -> str:
    if not text or sys.platform != "win32":
        return ""                   # elsewhere it is asked for each time
    return base64.b64encode(_dpapi("CryptProtectData", text.encode())).decode()


def unprotect(text: str) -> str:
    if not text or sys.platform != "win32":
        return ""
    try:
        return _dpapi("CryptUnprotectData", base64.b64decode(text)).decode()
    except (OSError, ValueError):
        return ""


class Config:
    def __init__(self, path: Path | None = None):
        self.path = path or config_dir() / "config.json"
        self.data = dict(DEFAULTS)
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
            self.data.update({k: v for k, v in raw.items() if k in DEFAULTS})
        except (OSError, ValueError):
            self.data["region"] = self._overlay_region()

    @staticmethod
    def _overlay_region():
        """Start with the scan area already set in the overlay."""
        try:
            path = overlay_dir() / "config.json"
            return json.loads(path.read_text(encoding="utf-8")).get("region")
        except (OSError, ValueError, AttributeError):
            return None

    def __getitem__(self, key):
        return self.data[key]

    def set(self, key, value) -> None:
        self.data[key] = value
        temporary = self.path.with_suffix(".tmp")
        try:
            temporary.write_text(json.dumps(self.data, indent=2),
                                 encoding="utf-8")
            os.replace(temporary, self.path)
        except OSError:
            pass

    @property
    def passphrase(self) -> str:
        return unprotect(self.data["passphrase"])
