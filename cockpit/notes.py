"""Your notes: one plain text file that is saved while you type.

The overlay's notes are only ever read. On the first start they are copied.
"""
from __future__ import annotations

import os
from pathlib import Path

from PySide6.QtCore import Property, QObject, QTimer, Signal, Slot

from .config import config_dir, overlay_dir

FILE_NAME = "notes.txt"
SAVE_MS = 700
MOST = 100_000                      # characters


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8")
    except (OSError, ValueError):
        return ""


class Notes(QObject):
    changed = Signal()
    failed = Signal(str)

    def __init__(self, keep: bool = True, parent=None,
                 path: Path | None = None, overlay: Path | None = None):
        """``keep`` is off in the demo: nothing is read or written."""
        super().__init__(parent)
        self.path = (path or config_dir() / FILE_NAME) if keep else None
        self.overlay = (overlay or overlay_dir() / FILE_NAME) if keep else None
        self._text = "" if keep else ("Levski: refinery order ready 21:40\n"
                                      "Buy a second OptiMax gadget")
        self._saved = self._text
        if keep:
            try:
                self._text = self._saved = self.path.read_text(
                    encoding="utf-8")
            except FileNotFoundError:
                self._text = _read(self.overlay)
            except (OSError, ValueError):
                self.path = None    # never write over a file we cannot read
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(SAVE_MS)
        self._timer.timeout.connect(self.save)

    @Property(str, notify=changed)
    def text(self):
        return self._text

    @Property(bool, notify=changed)
    def hasOverlay(self):
        return self.overlay is not None and bool(_read(self.overlay).strip())

    @Slot(str)
    def edit(self, text: str) -> None:
        text = text[:MOST]
        if text != self._text:
            self._text = text
            self._timer.start()

    @Slot(str)
    def add(self, line: str) -> None:
        """Put a line at the end."""
        old = self._text.rstrip("\n")
        self.edit((old + "\n" if old else "") + line + "\n")
        self.changed.emit()

    @Slot()
    def copyOverlay(self) -> None:
        if self.hasOverlay:
            self.add(_read(self.overlay).strip())

    @Slot()
    def save(self) -> None:
        self._timer.stop()
        if self._text == self._saved:
            return
        if self.path is None:
            if self.overlay is not None:
                self.failed.emit("notes.txt can't be read, so nothing is saved")
            return
        temporary = self.path.with_suffix(".tmp")
        try:
            temporary.write_text(self._text, encoding="utf-8")
            os.replace(temporary, self.path)
            self._saved = self._text
        except OSError:
            self.failed.emit("The notes could not be saved")
