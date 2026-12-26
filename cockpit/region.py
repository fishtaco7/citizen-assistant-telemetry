"""Drag a box around the scan number on the game's screen."""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import QWidget

from . import win32


def to_physical(rect: QRect) -> dict:
    """Qt's logical rectangle -> physical pixels, as the screen reader needs."""
    screen = (QGuiApplication.screenAt(rect.center())
              or QGuiApplication.primaryScreen())
    geo, ratio = screen.geometry(), float(screen.devicePixelRatio() or 1.0)
    # Qt keeps a screen's top-left corner in physical pixels on Windows.
    left, top = geo.x(), geo.y()
    size = (round(geo.width() * ratio), round(geo.height() * ratio))
    same = [m for m in win32.monitors()
            if abs(m["width"] - size[0]) < 3 and abs(m["height"] - size[1]) < 3]
    if same:
        best = min(same, key=lambda m: abs(m["left"] - left)
                   + abs(m["top"] - top))
        left, top = best["left"], best["top"]
    return {"left": round(left + (rect.x() - geo.x()) * ratio),
            "top": round(top + (rect.y() - geo.y()) * ratio),
            "width": round(rect.width() * ratio),
            "height": round(rect.height() * ratio)}


class RegionPicker(QWidget):
    picked = Signal(dict)

    HELP = {"region": "Scan a rock, then drag a box tightly around its number.",
            "pips_region": "Open Power Management on a ship display. Drag a box "
            "from the left edge of WEAPONS to the right edge of SHIELDS, "
            "around their icons and blocks.",
            "output_region": "Open Power Management on a ship display. Drag a "
            "box tightly around the two numbers under OUTPUT, like 3 / 38.",
            "cargo_region": "Show your mined ore on a ship display, then drag "
            "a box around the whole list with its headings.",
            "rock_region": "Aim at a rock in mining mode, then drag a box "
            "around its mass, resistance and instability, names included."}

    def __init__(self, kind: str = "region"):
        super().__init__(None, Qt.WindowType.FramelessWindowHint
                         | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        area = QRect()
        for screen in QGuiApplication.screens():
            area = area.united(screen.geometry())
        self.setGeometry(area)
        self._from = None
        self._rect = QRect()
        self._kind = kind

    def mousePressEvent(self, event):  # noqa: N802
        self._from = event.position().toPoint()

    def mouseMoveEvent(self, event):  # noqa: N802
        if self._from is not None:
            self._rect = QRect(self._from,
                               event.position().toPoint()).normalized()
            self.update()

    def mouseReleaseEvent(self, event):  # noqa: N802
        rect, self._from = self._rect, None
        if rect.width() >= 8 and rect.height() >= 8:
            self.picked.emit(to_physical(
                QRect(self.mapToGlobal(rect.topLeft()), rect.size())))
            self.close()

    def keyPressEvent(self, event):  # noqa: N802
        if event.key() == Qt.Key.Key_Escape:
            self.close()

    def paintEvent(self, event):  # noqa: N802
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(4, 7, 11, 140))
        painter.setPen(QColor("#e8f0f8"))
        painter.setFont(QFont("Segoe UI", 14, QFont.Weight.DemiBold))
        for screen in QGuiApplication.screens():
            box = screen.geometry().translated(-self.x(), -self.y())
            painter.drawText(box.adjusted(0, 60, 0, 0),
                             Qt.AlignmentFlag.AlignHCenter,
                             self.HELP[self._kind] + " Esc cancels.")
        if not self._rect.isNull():
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_Clear)
            painter.fillRect(self._rect, Qt.GlobalColor.transparent)
            painter.setCompositionMode(
                QPainter.CompositionMode.CompositionMode_SourceOver)
            painter.setPen(QPen(QColor("#4fd1e0"), 2))
            painter.drawRect(self._rect)
