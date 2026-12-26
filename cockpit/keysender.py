"""Press one of the game's own keys, for controls its telemetry API lacks.

Off unless the player turns it on. One tap on the screen is one key press,
like a Stream Deck, and nothing is sent unless Star Citizen is in front.
"""
from __future__ import annotations

import ctypes
import sys
import threading
import time
from ctypes import wintypes

GAME = "starcitizen.exe"
TAP_SECONDS = 0.06
HOLD_SECONDS = 0.45             # the game's "set to max" needs 0.25

# Scan codes, because the game reads the keyboard below the layout level.
SCAN = {"escape": 0x01, "minus": 0x0C, "equals": 0x0D, "backspace": 0x0E,
        "tab": 0x0F, "lbracket": 0x1A, "rbracket": 0x1B, "enter": 0x1C,
        "lctrl": 0x1D, "semicolon": 0x27, "apostrophe": 0x28, "tilde": 0x29,
        "lshift": 0x2A, "backslash": 0x2B, "comma": 0x33, "period": 0x34,
        "slash": 0x35, "rshift": 0x36, "lalt": 0x38, "space": 0x39,
        "capslock": 0x3A, "f11": 0x57, "f12": 0x58,
        "np_7": 0x47, "np_8": 0x48, "np_9": 0x49, "np_subtract": 0x4A,
        "np_4": 0x4B, "np_5": 0x4C, "np_6": 0x4D, "np_add": 0x4E,
        "np_1": 0x4F, "np_2": 0x50, "np_3": 0x51, "np_0": 0x52,
        "np_period": 0x53, "np_multiply": 0x37}
SCAN.update({f"f{n}": 0x3A + n for n in range(1, 11)})
SCAN.update({str(n): 0x01 + n for n in range(1, 10)}, **{"0": 0x0B})
for _row, _first in (("qwertyuiop", 0x10), ("asdfghjkl", 0x1E),
                     ("zxcvbnm", 0x2C)):
    SCAN.update({key: _first + i for i, key in enumerate(_row)})
EXTENDED = {"ralt": 0x38, "rctrl": 0x1D, "insert": 0x52, "delete": 0x53,
            "home": 0x47, "end": 0x4F, "pgup": 0x49, "pgdn": 0x51,
            "up": 0x48, "down": 0x50, "left": 0x4B, "right": 0x4D}
_MODIFIERS = ("lalt", "ralt", "lshift", "rshift", "lctrl", "rctrl")


def parse(keys: str) -> list[tuple[int, bool]] | None:
    """'f5+lalt' -> scan codes with the modifiers first; None if unknown."""
    parts = [part.strip() for part in keys.split("+") if part.strip()]
    parts.sort(key=lambda part: part not in _MODIFIERS)
    codes = []
    for part in parts:
        if part in SCAN:
            codes.append((SCAN[part], False))
        elif part in EXTENDED:
            codes.append((EXTENDED[part], True))
        else:
            return None
    return codes or None


class _Key(ctypes.Structure):
    _fields_ = [("vk", wintypes.WORD), ("scan", wintypes.WORD),
                ("flags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("extra", ctypes.c_size_t)]


class _Union(ctypes.Union):
    _fields_ = [("key", _Key), ("size", ctypes.c_byte * 32)]


class _Input(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("data", _Union)]


def _send(code: int, extended: bool, up: bool) -> None:
    event = _Input(type=1)
    event.data.key = _Key(0, code, 0x8 | (0x1 if extended else 0)
                          | (0x2 if up else 0), 0, 0)
    ctypes.windll.user32.SendInput(1, ctypes.byref(event),
                                   ctypes.sizeof(_Input))


def foreground_program() -> str:
    if sys.platform != "win32":
        return ""
    user32, kernel32 = ctypes.windll.user32, ctypes.windll.kernel32
    user32.GetForegroundWindow.restype = wintypes.HWND
    kernel32.OpenProcess.restype = wintypes.HANDLE
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(
        wintypes.HWND(user32.GetForegroundWindow()), ctypes.byref(pid))
    handle = kernel32.OpenProcess(0x1000, False, pid.value)
    if not handle:
        return ""
    try:
        size = wintypes.DWORD(512)
        name = ctypes.create_unicode_buffer(size.value)
        kernel32.QueryFullProcessImageNameW(wintypes.HANDLE(handle), 0, name,
                                            ctypes.byref(size))
        return name.value.replace("\\", "/").rsplit("/", 1)[-1].lower()
    finally:
        kernel32.CloseHandle(wintypes.HANDLE(handle))


class KeySender:
    def __init__(self, send=_send, foreground=foreground_program,
                 sleep=time.sleep):
        self._send, self._foreground, self._sleep = send, foreground, sleep
        self._lock = threading.Lock()

    def press(self, keys: str, hold: bool = False) -> str:
        """Press and release; returns 'ok' or why nothing was sent."""
        codes = parse(keys)
        if codes is None:
            return "No keyboard key is set for this in the game"
        if self._foreground() != GAME:
            return "Click into Star Citizen first"
        with self._lock:
            pressed = []
            try:
                for code in codes:
                    self._send(*code, False)
                    pressed.append(code)
                    self._sleep(0.02)
                self._sleep(HOLD_SECONDS if hold else TAP_SECONDS)
            finally:
                for code in reversed(pressed):
                    self._send(*code, True)
        return "ok"
