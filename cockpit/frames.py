"""How many frames a second reach the monitor the game is on.

The game's own number leaves out the frames that frame generation adds.
Windows counts every picture a monitor is given; that count is read here, and
the game itself is never touched.
"""
from __future__ import annotations

import ctypes
import struct
import sys
import time
from ctypes import wintypes

GAME = "Star Citizen"
PER_MONITOR = 7                     # D3DKMT_QUERYSTATISTICS_VIDPNSOURCE
RESULT, QUERY = 24, 800             # where they are in the structure


class _Monitor(ctypes.Structure):
    _fields_ = [("size", wintypes.DWORD), ("area", wintypes.RECT),
                ("work", wintypes.RECT), ("flags", wintypes.DWORD),
                ("name", wintypes.WCHAR * 32)]


class _Adapter(ctypes.Structure):
    _fields_ = [("name", wintypes.WCHAR * 32), ("handle", wintypes.UINT),
                ("low", wintypes.DWORD), ("high", wintypes.LONG),
                ("source", wintypes.UINT)]


def game_monitor() -> str:
    """The monitor of the game's window; '' unless it is in front."""
    if sys.platform != "win32":
        return ""
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    user32.MonitorFromWindow.restype = ctypes.c_void_p
    window = ctypes.c_void_p(user32.GetForegroundWindow())
    title = ctypes.create_unicode_buffer(64)
    user32.GetWindowTextW(window, title, 64)
    if title.value.strip() != GAME:
        return ""
    monitor = _Monitor(size=ctypes.sizeof(_Monitor))
    user32.GetMonitorInfoW(ctypes.c_void_p(user32.MonitorFromWindow(window, 2)),
                           ctypes.byref(monitor))
    return monitor.name


class FrameCounter:
    def __init__(self):
        self._names: dict[str, tuple] = {}
        self._last = ("", 0, 0.0)

    def count(self, monitor: str) -> int | None:
        gdi = ctypes.windll.gdi32
        if monitor not in self._names:
            adapter = _Adapter(name=monitor)
            if gdi.D3DKMTOpenAdapterFromGdiDisplayName(ctypes.byref(adapter)):
                return None
            gdi.D3DKMTCloseAdapter(ctypes.byref(ctypes.c_uint(adapter.handle)))
            self._names[monitor] = (adapter.low, adapter.high, adapter.source)
        low, high, source = self._names[monitor]
        block = (ctypes.c_ubyte * 1024)()
        struct.pack_into("<IIi", block, 0, PER_MONITOR, low, high)
        struct.pack_into("<I", block, QUERY, source)
        if gdi.D3DKMTQueryStatistics(block):
            self._names.pop(monitor)        # the graphics driver restarted
            return None
        return struct.unpack_from("<I", block, RESULT)[0]

    def rate(self, monitor: str, now: float | None = None) -> float:
        """Frames a second since the last call; 0 if that is not known."""
        now = time.monotonic() if now is None else now
        count = self.count(monitor) if monitor else None
        before, start, since = self._last
        self._last = (monitor if count is not None else "", count or 0, now)
        if count is None or before != monitor or not .2 < now - since < 5:
            return 0.0
        return ((count - start) & 0xffffffff) / (now - since)
