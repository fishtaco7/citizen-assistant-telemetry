"""Reads what the game shows but does not report: scan number, pips, ore, rock."""
from __future__ import annotations

import time

from PySide6.QtCore import QThread, Signal

from .capture import ScreenGrabber, is_region_valid
from .cargo import CargoReader
from .pips import PipSettler, read_output, read_pips
from .rocks import parse_rock

CONFIDENT = 0.97


class Settler:
    """Accepts an exact number once it is certain or has been read twice."""

    def __init__(self, exact):
        self._exact = exact         # value -> does it fit a rock exactly?
        self._last = None
        self.value = None

    def feed(self, value: int | None, confidence: float) -> int | None:
        """The newly accepted number, or None when nothing changed."""
        if value is None or not self._exact(value):
            self._last = None       # compass, mode labels and other HUD text
            return None
        sure = confidence >= CONFIDENT or value == self._last
        self._last = value
        if not sure or value == self.value:
            return None
        self.value = value
        return value


class ScreenReader(QThread):
    """Reads up to five boxes on the screen, each at its own pace."""
    scanned = Signal(int)
    pipsRead = Signal(object)       # {system: count}, or None when gone
    outputRead = Signal(object)     # {left, total} pips, or None when gone
    cargoRead = Signal(list)
    rockRead = Signal(dict)
    failed = Signal(str)

    PIPS_EVERY, CARGO_EVERY, ROCK_EVERY = 0.35, 5.0, 0.8

    def __init__(self, exact, ores, parent=None):
        super().__init__(parent)
        self.regions: dict[str, dict | None] = {}
        self.wanted: frozenset[str] = frozenset()   # areas worth reading now
        self._settler = Settler(exact)
        self._pips = PipSettler()
        self._output = PipSettler()
        self._ores = ores
        self._stop = False

    def stop(self) -> None:
        self._stop = True
        self.wait(4000)

    def _due(self, name: str) -> bool:
        return name in self.wanted and is_region_valid(self.regions.get(name))

    def run(self) -> None:
        grabber = ocr = cargo = seen = None
        view = rock = shown = None  # the last picture, reading and result
        next_pips = next_cargo = next_rock = 0.0
        try:
            while not self._stop:
                now = time.monotonic()
                try:
                    if grabber is None and self.wanted:
                        grabber = ScreenGrabber()
                    if self._due("scan"):
                        if ocr is None:
                            from .ocr import SignatureOCR
                            ocr = SignatureOCR()
                        read = ocr.read(grabber.grab(self.regions["scan"]),
                                        keep_crop=False)
                        value = self._settler.feed(read.value, read.confidence)
                        if value is not None:
                            self.scanned.emit(value)
                    else:
                        self._settler.value = None
                    if now >= next_pips:
                        next_pips = now + self.PIPS_EVERY
                        read = (read_pips(grabber.grab(self.regions["pips"]))
                                if self._due("pips") else None)
                        if self._pips.feed(read):
                            self.pipsRead.emit(self._pips.value)
                        read = None
                        if self._due("output"):
                            if ocr is None:
                                from .ocr import SignatureOCR
                                ocr = SignatureOCR()
                            read = read_output(
                                grabber.grab(self.regions["output"]), ocr)
                        if self._output.feed(read):
                            self.outputRead.emit(self._output.value)
                    if now >= next_cargo and self._due("cargo"):
                        next_cargo = now + self.CARGO_EVERY
                        image = grabber.grab(self.regions["cargo"])
                        # Reading words is slow: only when the picture changed.
                        small = image[::4, ::4].astype("int16")
                        if (seen is None or seen.shape != small.shape
                                or abs(small - seen).mean() > 1.5):
                            seen = small
                            if cargo is None:
                                cargo = CargoReader(self._ores)
                            rows = cargo.read(image)
                            if rows:
                                self.cargoRead.emit(rows)
                    if now >= next_rock and self._due("rock"):
                        next_rock = now + self.ROCK_EVERY
                        image = grabber.grab(self.regions["rock"])
                        small = image[::3, ::3].astype("int16")
                        if (rock != shown or view is None
                                or view.shape != small.shape
                                or abs(small - view).mean() > 1.5):
                            view = small
                            if cargo is None:
                                cargo = CargoReader(self._ores)
                            last, rock = rock, parse_rock(cargo.lines(image))
                            # Shown once two readings in a row agree.
                            if rock and rock == last and rock != shown:
                                shown = rock
                                self.rockRead.emit(rock)
                except Exception as exc:
                    self.failed.emit(f"Could not read the screen: {exc}")
                    self.msleep(3000)
                    continue
                self.msleep(150)
        finally:
            if grabber is not None:
                grabber.close()
