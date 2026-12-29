"""Reads what the game shows but does not report: scan number, pips, ore, rock."""
from __future__ import annotations

import time

import cv2
from PySide6.QtCore import QThread, Signal

from . import win32
from .capture import ScreenGrabber, is_region_valid
from .cargo import CargoReader
from .keysender import GAME, foreground_program
from .pips import (PipFinder, PipReader, PipSettler, RoomSettler,
                   read_output)
from .rocks import RockSettler, parse_rock
from .servers import find_name

CONFIDENT = 0.97
FORGET_SECONDS = 5.0               # without a number, the next is a new rock


class Settler:
    """Accepts an exact number once it is certain or has been read twice."""

    def __init__(self, exact):
        self._exact = exact         # value -> does it fit a rock exactly?
        self._last = None
        self._seen = 0.0
        self.value = None

    def feed(self, value: int | None, confidence: float,
             now: float = 0.0) -> int | None:
        """The newly accepted number, or None when nothing changed."""
        if value is None or not self._exact(value):
            self._last = None       # compass, mode labels and other HUD text
            if now - self._seen > FORGET_SECONDS:
                self.value = None
            return None
        self._seen = now
        sure = confidence >= CONFIDENT or value == self._last
        self._last = value
        if not sure or value == self.value:
            return None
        self.value = value
        return value


def with_room(region: dict, game: dict | None = None) -> dict:
    """The box with room around it, inside the game's window.

    The game's display slides about as the ship moves, mostly down, and a
    rock's list of materials varies in length.
    """
    side, below = round(region["width"] * 0.1), round(region["height"] * 0.55)
    left, top = region["left"] - side, region["top"] - side
    right = region["left"] + region["width"] + side
    bottom = region["top"] + region["height"] + below
    if game:
        left, top = max(left, game["left"]), max(top, game["top"])
        right = min(right, game["left"] + game["width"])
        bottom = min(bottom, game["top"] + game["height"])
    if right - left < 8 or bottom - top < 8:
        return region                   # drawn outside the game's window
    return {"left": left, "top": top,
            "width": right - left, "height": bottom - top}


def fill_gaps(rows: list[dict], before: list[dict]) -> list[dict]:
    """What a cut-off line lacks, from when that line could still be read."""
    out = []
    for index, row in enumerate(rows):
        old = before[index] if index < len(before) else {}
        if old.get("name") == row["name"]:
            row = {key: value or old[key] for key, value in row.items()}
        out.append(row)
    return out


class ScreenReader(QThread):
    """Reads the power display and up to five boxes, each at its own pace."""
    scanned = Signal(int)
    pipsRead = Signal(object)       # {system: count}, or None when gone
    roomRead = Signal(dict)         # {system: all its slots, used or not}
    outputRead = Signal(object)     # {left, total} pips, or None when gone
    cargoRead = Signal(list)
    rockRead = Signal(dict)
    nameRead = Signal(str)          # the server's name, while joining
    failed = Signal(str)

    PIPS_EVERY, CARGO_EVERY, ROCK_EVERY = 0.35, 5.0, 1.2
    LOOK_EVERY, LOOKS = 0.3, 27     # pictures of the menu, only in memory
    LOOK_WIDTH = 2560               # small letters are still readable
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
        self.joined = 0             # when the server without a name was joined
        self._looks: list[tuple] = []
        self._words = None
        self._next_output = 0.0
        self._again = False         # another ship: tell everything anew
        self._blind = 0             # readings in a row that saw nothing
        self._ocr = None
        self._ores = ores
        self._front = foreground_program
        self._stop = False

    def stop(self) -> None:
        self._stop = True
        self.wait(4000)

    def start_over(self) -> None:
        """What was read is no longer shown: report it again when seen."""
        self._again = True

    def _due(self, name: str) -> bool:
        return name in self.wanted and is_region_valid(self.regions.get(name))

    def _uncovered(self) -> bool:
        """Another window in front would be read as if it were the game."""
        return self._front() == GAME

    def _numbers(self):
        if self._ocr is None:
            from .ocr import SignatureOCR
            self._ocr = SignatureOCR()
        return self._ocr

    def _read_name(self, grabber, now: float) -> None:
        """The server's name, shown at the menu just before joining.

        It is in a small window that is gone in a moment, and reading a whole
        screen takes seconds. So the menu is only pictured, and the last
        pictures are read once, on joining: every third first, from the end.
        """
        if "menu" in self.wanted:
            if self._looks and now - self._looks[-1][0] < self.LOOK_EVERY:
                return
            game = win32.game_rect() if self._uncovered() else None
            if game:
                image = grabber.grab(game)
                step = self.LOOK_WIDTH / image.shape[1]
                if step < 1:
                    image = cv2.resize(image, None, fx=step, fy=step,
                                       interpolation=cv2.INTER_AREA)
                self._looks.append((now, time.time(), cv2.cvtColor(
                    image, cv2.COLOR_BGR2GRAY)))
                del self._looks[:-self.LOOKS]
        elif "name" in self.wanted and self._looks:
            if self._words is None:         # the first time since joining
                before = [look for look in self._looks
                          if look[1] <= self.joined + 1][::-1]
                self._looks = before[::3] + before[1::3] + before[2::3]
                self._words = CargoReader([])
                if not self._looks:
                    return
            image = self._looks.pop(0)[2]
            name = find_name(self._words.lines(
                cv2.cvtColor(image, cv2.COLOR_GRAY2BGR)))
            if name:
                self._looks.clear()
                self.nameRead.emit(name)
        elif self._looks or self._words:
            self._looks.clear()
            self._words = None          # nothing is kept while you play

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
        view, rock = None, RockSettler()    # the last picture and result
        held: list[dict] = []           # the ore on board, as last read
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
                        value = self._settler.feed(read.value, read.confidence,
                                                   now)
                        if value is not None:
                            self.scanned.emit(value)
                    else:
                        self._settler.value = None
                    if now >= next_pips:
                        next_pips = now + self.PIPS_EVERY
                        self._read_power(grabber, now)
                    if (now >= next_cargo and self._due("cargo")
                            and self._uncovered()):
                        next_cargo = now + self.CARGO_EVERY
                        image = grabber.grab(with_room(
                            self.regions["cargo"], win32.game_rect()))
                        # Reading words is slow: only when the picture changed.
                        small = image[::4, ::4].astype("int16")
                        if (seen is None or seen.shape != small.shape
                                or abs(small - seen).mean() > 1.5):
                            seen = small
                            if cargo is None:
                                cargo = CargoReader(self._ores)
                            rows = cargo.read(image)
                            if rows:
                                rows = held = fill_gaps(rows, held)
                                self.cargoRead.emit(rows)
                    if (now >= next_rock and self._due("rock")
                            and self._uncovered()):
                        image = grabber.grab(with_room(
                            self.regions["rock"], win32.game_rect()))
                        small = image[::3, ::3].astype("int16")
                        if (not rock.done or view is None
                                or view.shape != small.shape
                                or abs(small - view).mean() > 1.5):
                            view = small
                            if cargo is None:
                                cargo = CargoReader(self._ores)
                            if rock.feed(parse_rock(cargo.lines(image))):
                                self.rockRead.emit(dict(rock.value))
                        # A pause after each, so the scan number has its turn.
                        next_rock = time.monotonic() + (
                            self.ROCK_EVERY if rock.done else 0.3)
                    self._read_name(grabber, now)
                except Exception as exc:
                    self.failed.emit(f"Could not read the screen: {exc}")
                    self.msleep(3000)
                    continue
                self.msleep(150)
        finally:
            if grabber is not None:
                grabber.close()
