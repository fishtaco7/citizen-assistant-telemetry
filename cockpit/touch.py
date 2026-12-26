"""Touch that leaves the mouse where it is.

Windows turns a touch that nobody handles into a mouse click, and moves the
real cursor there, away from the game. Here the touch is taken first and given
to the window as its own press, move and release, so nothing is left to turn
into a click.
"""
from __future__ import annotations

import ctypes
import sys
import time

from PySide6.QtCore import QCoreApplication, QEvent, QPointF, Qt
from PySide6.QtGui import QMouseEvent

UPDATE, DOWN, UP, CAPTURE_LOST = 0x0245, 0x0246, 0x0247, 0x024C
TOUCH = 2                           # PT_TOUCH; pens and mice are left alone
CANCELED = 0x8000                   # Windows took the touch back


class Touch:
    """Follows one finger; more fingers at the same time are ignored."""

    def __init__(self, window):
        self._window = window
        self._finger = None
        self._at = QPointF()

    def native(self, message: int) -> bool:
        """Take a Windows message; True if it was a touch and is done."""
        if sys.platform != "win32":
            return False
        from ctypes import wintypes
        msg = wintypes.MSG.from_address(message)
        if msg.message not in (UPDATE, DOWN, UP, CAPTURE_LOST):
            return False
        finger = msg.wParam & 0xFFFF
        if msg.message == CAPTURE_LOST:
            return self.feed(CAPTURE_LOST, finger, self._at)
        user32 = ctypes.windll.user32
        kind = wintypes.DWORD()
        if not user32.GetPointerType(finger, ctypes.byref(kind)) \
                or kind.value != TOUCH:
            return False
        place = wintypes.POINT(ctypes.c_short(msg.lParam & 0xFFFF).value,
                               ctypes.c_short(msg.lParam >> 16 & 0xFFFF).value)
        user32.ScreenToClient(wintypes.HWND(msg.hWnd), ctypes.byref(place))
        ratio = self._window.devicePixelRatio()
        what = msg.message
        if what == UP and msg.wParam >> 16 & CANCELED:
            what = CAPTURE_LOST
        self.feed(what, finger, QPointF(place.x / ratio, place.y / ratio))
        return True

    def feed(self, what: int, finger: int, at: QPointF) -> bool:
        if what == DOWN:
            if self._finger is None:
                self._finger = finger
                self._send(QEvent.Type.MouseButtonPress, at)
            return True
        if finger != self._finger:
            return False
        if what == UPDATE:
            if at != self._at:
                self._send(QEvent.Type.MouseMove, at)
        else:
            self._finger = None
            held = self._window.mouseGrabberItem()
            if what == CAPTURE_LOST and held is not None:
                held.ungrabMouse()          # let go without pressing it
            self._send(QEvent.Type.MouseButtonRelease, at)
        return True

    def _send(self, kind, at: QPointF) -> None:
        self._at = at
        left, none = Qt.MouseButton.LeftButton, Qt.MouseButton.NoButton
        event = QMouseEvent(
            kind, at, self._window.mapToGlobal(at),
            none if kind == QEvent.Type.MouseMove else left,
            none if kind == QEvent.Type.MouseButtonRelease else left,
            Qt.KeyboardModifier.NoModifier)
        event.setTimestamp(int(time.monotonic() * 1000))    # for flicking
        QCoreApplication.sendEvent(self._window, event)
