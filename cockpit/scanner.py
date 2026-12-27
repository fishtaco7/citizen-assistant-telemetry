"""Reads what the game shows but does not report: scan number, pips, ore, rock."""
from __future__ import annotations

import time

from PySide6.QtCore import QThread, Signal

from . import win32
from .capture import ScreenGrabber, is_region_valid
from .cargo import CargoReader
from .pips import (PipFinder, PipReader, PipSettler, RoomSettler,
                   read_output)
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
    """Reads the power display and up to five boxes, each at its own pace."""
    scanned = Signal(int)
    pipsRead = Signal(object)       # {system: count}, or None when gone
    roomRead = Signal(dict)         # {system: all its slots, used or not}
    outputRead = Signal(object)     # {left, total} pips, or None when gone
    cargoRead = Signal(list)
    rockRead = Signal(dict)
    failed = Signal(str)

    PIPS_EVERY, CARGO_EVERY, ROCK_EVERY = 0.35, 5.0, 0.8
    OUTPUT_EVERY = 1.5              # sooner while the numbers are changing

    def __init__(self, exact, ores, parent=None):
        super().__init__(parent)
        self.regions: dict[str, dict | None] = {}
        self.wanted: frozenset[str] = frozenset()   # areas worth reading now
        self._settler = Settler(exact)
        # Which of weapons, engines and shields the game says are powered.
        self.online: tuple | None = None
        self._pips = PipSettler()
        self._output, self._room = PipSettler(), RoomSettler()
        self._finder, self._boxed = PipFinder(), PipReader()
        self._next_output = 0.0
        self._again = False         # another ship: tell everything anew
        self._blind = 0             # readings in a row that saw nothing
        self._ocr = None
        self._ores = ores
        self._stop = False

    def stop(self) -> None:
        self._stop = True
        self.wait(4000)

    def start_over(self) -> None:
        """What was read is no longer shown: report it again when seen."""
        self._again = True

    def _due(self, name: str) -> bool:
        return name in self.wanted and is_region_valid(self.regions.get(name))

    def _numbers(self):
        if self._ocr is None:
            from .ocr import SignatureOCR
            self._ocr = SignatureOCR()
        return self._ocr

    def _read_power(self, grabber, now: float) -> None:
        """Pips and OUTPUT: found by itself, or in the boxes drawn for them."""
        if self._again:
            self._again = False
            self._pips, self._output = PipSettler(), PipSettler()
            self._room = RoomSettler()
            self._finder, self._next_output = PipFinder(), 0.0
        finder, reader, image, read = self._finder, None, None, None
        game = win32.game_rect() if ("pips" in self.wanted
                                     and any(self.online or ())) else None
        if game is None:
            finder.lost()
        elif finder.box is not None:
            left, top, width, height = finder.box
            image = grabber.grab({"left": game["left"] + left, "top":
                                  game["top"] + top, "width": width,
                                  "height": height})
            reader = finder.reader
            read = reader.read(image, self.online)
            self._blind = 0 if read else self._blind + 1
            if read:
                finder.follow(game["width"], game["height"])
            elif self._blind >= 4:
                finder.lost()               # closed, or another ship
        elif finder.due(now, self.online):
            # No ship has its displays in the top of the picture.
            skip = int(finder.TOP * game["height"])
            read = finder.search(
                grabber.grab({**game, "top": game["top"] + skip,
                              "height": game["height"] - skip}),
                self.online, self._numbers())
            if finder.box is not None:
                left, top, width, height = finder.box
                finder.box = (left, top + skip, width, height)
            self._blind = 0
        if finder.box is None and self._due("pips"):
            image = grabber.grab(self.regions["pips"])
            reader = self._boxed
            read = reader.read(image, self.online)
        if read and self._room.feed(reader.room):
            self.roomRead.emit(dict(self._room.value))
        if self._pips.feed(read):
            self.pipsRead.emit(self._pips.value)
            self._next_output = 0.0

        there = reader is not None and reader.number is not None
        own = not there and self._due("output")
        if (there or own) and now < self._next_output:
            return
        output = None
        if there:
            output = reader.read_output(image, self._numbers())
        if output is None and self._due("output"):
            output = read_output(grabber.grab(self.regions["output"]),
                                 self._numbers())
        if self._output.feed(output):
            self.outputRead.emit(self._output.value)
        if output == self._output.value:
            self._next_output = now + self.OUTPUT_EVERY

    def run(self) -> None:
        grabber = cargo = seen = None
        view = rock = shown = None  # the last picture, reading and result
        next_pips = next_cargo = next_rock = 0.0
        try:
            while not self._stop:
                now = time.monotonic()
                try:
                    if grabber is None and self.wanted:
                        grabber = ScreenGrabber()
                    if self._due("scan"):
                        read = self._numbers().read(
                            grabber.grab(self.regions["scan"]),
                            keep_crop=False)
                        value = self._settler.feed(read.value, read.confidence)
                        if value is not None:
                            self.scanned.emit(value)
                    else:
                        self._settler.value = None
                    if now >= next_pips:
                        next_pips = now + self.PIPS_EVERY
                        self._read_power(grabber, now)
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
