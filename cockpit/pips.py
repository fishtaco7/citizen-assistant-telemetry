"""Counts the power blocks on the ship's own POWER MANAGEMENT display.

The game does not report them, so they are read from a box on the screen. A lit
block is solid and nearly white or light blue, depending on the ship; blocks
that belong together are drawn as one tall block and count for as many as fit.

The box may hold just the three columns, or the whole display. Only powered
systems have lit blocks, and the game does report which ones are powered: that
tells which column is which.
"""
from __future__ import annotations

import re

import cv2
import numpy as np

SYSTEMS = ("weapons", "engines", "shields")
# Measured on two ships' displays: one block and the gap above it, and that
# gap, per block width.
STYLES = ((0.285, 0.06), (0.41, 0.045))
# The least a lit block has in its strongest colour and in the next one. The
# light in the cockpit changes them: from nearly white to a deep blue.
# Blue, green and red of the ones measured so far.
COLOURS = ((255, 253, 114), (255, 186, 94), (250, 238, 226))
LEVELS = ((205, 185), (215, 130), (180, 95))
COLUMN = 1.55                       # from one column to the next, likewise
MAX_PIPS = 24


def _shades(image: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """The strongest colour of every point, and the one after it."""
    blue, green, red = cv2.split(image[..., :3])
    low, high = cv2.min(blue, green), cv2.max(blue, green)
    return cv2.max(high, red), cv2.max(low, cv2.min(high, red))


def _lit(shades: tuple, level: tuple) -> np.ndarray:
    first, second = (cv2.threshold(shade, least, 255, cv2.THRESH_BINARY)[1]
                     for shade, least in zip(shades, level))
    return cv2.bitwise_and(first, second)


def _seen(image: np.ndarray, first=None, sizes=None):
    """Lit blocks, one try after another: (their colour, the blocks).

    Going by colour keeps a block apart from a bright reflection behind it.
    """
    for colour in ((first,) if first is not None else ()) + COLOURS:
        yield colour, _coloured(image, colour, sizes)
    shades = _shades(image)
    for level in LEVELS:                # a colour not met before
        blocks = _blocks(_lit(shades, level), sizes)
        if blocks:
            colour = _colour(image, blocks)
            yield colour, _coloured(image, colour, sizes)
            yield colour, blocks


def _colour(image: np.ndarray, blocks: list) -> tuple:
    return tuple(float(part) for part in np.median(
        [image[int(y), int(x), :3] for x, y, *_rest in blocks], axis=0))


def _coloured(image: np.ndarray, colour: tuple, sizes=None) -> list:
    return _blocks(cv2.inRange(image[..., :3],
                               tuple(part - 45 for part in colour),
                               tuple(part + 45 for part in colour)), sizes)


def _blocks(mask: np.ndarray, sizes=None, min_fill: float = 0.72) -> list:
    """Solid slanted boxes as (centre x, centre y, width, height, slope)."""
    found = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    least, most = sizes or (0.09 * mask.shape[1], 0.32 * mask.shape[1])
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not least < w < most or h < 3:
            continue
        # The display leans, so width follows the block's own top edge.
        corners = cv2.boxPoints(cv2.minAreaRect(contour))
        sides = [corners[1] - corners[0], corners[2] - corners[1]]
        sides.sort(key=lambda side: abs(side[1]) - abs(side[0]))
        width, height = (float(np.hypot(*side)) for side in sides)
        area = cv2.countNonZero(mask[y:y + h, x:x + w])
        # Hollow frames, words, curves and flat strips are not blocks.
        if (width < 1 or height < 0.15 * width or area / max(width * height, 1) < min_fill
                or cv2.contourArea(contour) < 0.6 * width * height):
            continue
        slope = float(sides[0][1] / sides[0][0]) if sides[0][0] else 0.0
        found.append((x + w / 2, y + h / 2, width, height, slope))
    return found


def _empty(image: np.ndarray, top: tuple, up: float, style: tuple) -> int:
    """How many unused slots are drawn above the highest lit block.

    A slot is a dark box with a faint outline, as wide as the lit blocks. The
    display is slanted, not turned: up is how far a column moves sideways for
    every step up.
    """
    x, y, width, height, slope = top
    pitch, gap = style
    unit, side, tall = 64, 41, 0.6 + MAX_PIPS * pitch
    rows = int(min(tall, y / width + 0.2) * unit)
    if rows < pitch * unit:
        return 0
    # Straightened: every row is level, and row 0 is the lit block's top.
    along = width / unit / float(np.hypot(1, slope))
    rise = width / unit
    start_x, start_y = x + up * height / 2, y - height / 2
    strip = cv2.warpAffine(
        image[..., :3], np.array(
            [[along, up * rise, start_x - side * along],
             [slope * along, -rise, start_y - side * slope * along]]),
        (2 * side + 1, rows), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderMode=cv2.BORDER_REPLICATE).max(axis=2).astype(np.float32)
    found, low, middle, reach, over = 0, gap * unit, float(side), 5, 8
    while found < MAX_PIPS:
        for size in range(1, 5):        # several may be drawn as one
            high = low + (size * pitch - gap) * unit
            a, b = int(low) + 5, int(high) - 4
            left, right = int(middle) - 32, int(middle) + 32
            if high + over >= rows or b - a < 3:
                return found
            inside = strip[a:b, left + 8:right - 7]
            dark = float(np.median(inside))
            sides = strip[a:b].mean(axis=0) - dark
            west = sides[max(0, left - reach):left + reach + 1]
            east = sides[right - reach:right + reach + 1]
            lines = strip[:, left + 8:right - 7].mean(axis=1) - dark
            roof = lines[int(high) - over:int(high) + over + 1]
            floor = lines[max(0, int(low) - reach):int(low) + reach]
            edges = west.max(), east.max(), roof.max()
            # Fainter than this is nothing, brighter is glare on the hull,
            # and an edge of the hull has no sides to go with it.
            if (min(*edges, floor.max()) > (5 if size == 1 else 9)
                    and max(edges) < 120
                    and edges[2] < 2.5 * min(edges[:2])):
                break
        else:
            return found
        found += size
        middle += ((int(west.argmax()) + max(0, left - reach) + right - reach
                    + int(east.argmax())) / 2 - middle) / 2
        low = int(high) - over + int(roof.argmax()) + gap * unit
    return found


class PipReader:
    """Reads one display; remembers which style of blocks it has."""

    def __init__(self):
        self._style = STYLES[0]
        self._colour: tuple | None = None
        self.number: tuple | None = None    # where OUTPUT should be
        self.top = 0.0                      # the highest block
        self.room: dict[str, int] | None = None     # lit and empty slots

    def read(self, image: np.ndarray, online=None) -> dict[str, int] | None:
        """Pips per system, or None when the display is not in the box.

        online: whether weapons, engines and shields are powered, if known.
        """
        self.number = self.room = None
        if image is None or image.size == 0 or image.shape[1] < 45:
            return None
        for _tried, blocks in _seen(image, self._colour):
            pips = self._count(blocks, image, online)
            if pips:
                self._colour = _colour(image, blocks)
                return pips
        return None

    def _count(self, blocks, image, online) -> dict[str, int] | None:
        if not blocks:
            return None
        usual = float(np.median([block[2] for block in blocks]))
        lean = float(np.median([block[4] for block in blocks]))
        alike = [block for block in blocks if 0.75 < block[2] / usual < 1.3
                 and abs(block[4] - lean) < 0.15]
        if not alike:
            return None
        columns = self._columns(alike, usual, online)
        if columns is None:
            # Not known which is which: then the box has to be the columns.
            if len(alike) < len(blocks) or usual < 0.18 * image.shape[1]:
                return None
            columns = [min(2, int(3 * block[0] / image.shape[1]))
                       for block in alike]
        self._learn(alike)
        pitch, gap = self._style
        out = dict.fromkeys(SYSTEMS, 0)
        # Every column fills up from the same line. A glow behind the glass
        # can hide lit blocks, so what is missing down to that line counts.
        base = max(y - lean * x + height / 2
                   for x, y, _width, height, _slope in alike)
        floor = dict.fromkeys(columns, base)
        for column, (x, y, width, height, _slope) in sorted(
                zip(columns, alike), key=lambda one: -one[1][1]):
            middle, name = y - lean * x, SYSTEMS[column]
            hidden = (floor[column] - middle - height / 2) / width / pitch
            out[name] += max(0, round(hidden)) + max(1, round(
                (height / width + gap) / pitch))
            floor[column] = middle - height / 2 - gap * width
        if max(out.values()) > MAX_PIPS:
            return None
        self.room = self._slots(image, alike, columns, out)
        self.top = min(block[1] for block in alike)
        low = max(range(len(alike)), key=lambda n: alike[n][1])
        self.number = (alike[low][0] - columns[low] * COLUMN * usual,
                       alike[low][1], usual, alike[low][4])
        return out

    def _slots(self, image, blocks, columns, lit) -> dict[str, int]:
        """Every slot of the systems that are on, used or not."""
        piles = {column: sorted((block for block, its in zip(blocks, columns)
                                 if its == column), key=lambda one: one[1])
                 for column in set(columns)}
        leans = [(pile[0][0] - pile[-1][0]) / (pile[-1][1] - pile[0][1])
                 for pile in piles.values() if len(pile) > 1]
        up = float(np.median(leans)) if leans else 0.0
        return {SYSTEMS[column]: lit[SYSTEMS[column]]
                + _empty(image, pile[0], up, self._style)
                for column, pile in piles.items()}

    @staticmethod
    def _columns(blocks, usual, online) -> list[int] | None:
        """The system of each block, from the ones the game says are on."""
        groups: list[list[float]] = []
        for x in sorted(block[0] for block in blocks):
            if groups and x - groups[-1][-1] < 0.6 * usual:
                groups[-1].append(x)
            else:
                groups.append([x])
        on = [n for n, powered in enumerate(online or ()) if powered]
        if not on or len(on) != len(groups):
            return None
        middles = [sum(group) / len(group) for group in groups]
        for n in range(1, len(on)):         # as far apart as they should be?
            steps = (middles[n] - middles[n - 1]) / (COLUMN * usual)
            if abs(steps - (on[n] - on[n - 1])) > 0.4:
                return None
        return [on[min(range(len(on)), key=lambda n: abs(middles[n]
                                                         - block[0]))]
                for block in blocks]

    def _learn(self, blocks) -> None:
        """Keep the style unless the other one clearly fits better."""
        def error(style):
            sizes = [(height / width + style[1]) / style[0]
                     for _x, _y, width, height, _slope in blocks]
            return max(abs(size - max(1, round(size))) for size in sizes)

        best = min(STYLES, key=error)
        if error(best) + 0.12 < error(self._style):
            self._style = best

    def read_output(self, image: np.ndarray, ocr) -> dict[str, int] | None:
        """OUTPUT, found left of the columns when the box includes it."""
        if self.number is None:
            return None
        x, y, unit, slope = self.number
        # Level the display first, so each line of words is a row.
        turn = cv2.getRotationMatrix2D((x, y), float(np.degrees(
            np.arctan(slope))), 1.0)
        level = cv2.warpAffine(image[..., :3], turn,
                               (image.shape[1], image.shape[0]))
        left, right = max(0, int(x - 2.4 * unit)), int(x - 0.72 * unit)
        top, bottom = max(0, int(y - 2.6 * unit)), int(y)
        if right - left < unit or bottom - top < 0.4 * unit:
            return None
        part = level[top:bottom, left:right]
        # Only what is the size of a letter: glare on the hull is not.
        _, marks, sizes, _ = cv2.connectedComponentsWithStats(
            (part.max(axis=2) > 200).astype(np.uint8))
        letters = ((sizes[:, 2] < 0.6 * unit) & (sizes[:, 3] < 0.6 * unit)
                   & (sizes[:, 3] > 0.15 * unit))
        letters[0] = False
        ink = letters[marks].sum(axis=1) > 2
        edges = np.flatnonzero(np.diff(np.r_[0, ink.astype(np.int8), 0]))
        for start, end in zip(edges[::2], edges[1::2]):
            if 0.18 * unit < end - start < 0.75 * unit:
                read = read_output(part[max(0, start - 4):end + 4], ocr)
                if read:
                    return read
        return None


class PipFinder:
    """Finds the display anywhere in the game's picture, on any ship.

    Every ship has it somewhere else, and it moves with the pilot's head. The
    blocks give it away, and OUTPUT beside them proves it.
    """
    FIRST, LAST = 2.0, 12.0             # seconds between searches: fetching
    TOP = 0.2                           # the picture costs time, so it slows
    WIDTHS = (36, 300)                  # of a block, in pixels of the game

    def __init__(self):
        self.reader = PipReader()
        self.box: tuple | None = None   # left, top, width, height in the game
        self.output: dict | None = None
        self._next, self._pause, self._online = 0.0, self.FIRST, None

    def lost(self) -> None:
        self.box = self.output = None

    def due(self, now: float, online) -> bool:
        """True when it is time to look through the whole picture again."""
        if online != self._online:          # something was switched: look now
            self._online, self._pause, self._next = online, self.FIRST, 0.0
        if self.box is not None or now < self._next:
            return False
        self._next = now + self._pause
        self._pause = min(self.LAST, 1.4 * self._pause)
        return True

    def search(self, image: np.ndarray, online, ocr) -> dict | None:
        """Look everywhere; remembers the place and returns the pips."""
        self.lost()
        if not any(online or ()):
            return None                 # nothing is lit
        small = cv2.resize(image, None, fx=0.5, fy=0.5,
                           interpolation=cv2.INTER_AREA)
        for _colour_, blocks in _seen(small, None,
                                      [size / 2 for size in self.WIDTHS]):
            pips = self._search(image, online, ocr, blocks)
            if pips:
                return pips
        return None

    def _search(self, image, online, ocr, found) -> dict | None:
        blocks = [(2 * x, 2 * y, 2 * width, 2 * height, slope)
                  for x, y, width, height, slope in found
                  if abs(slope) < 0.6]
        first = [bool(on) for on in online].index(True)
        tried = 0
        while blocks and tried < 6:
            x, y, unit, _height, slope = blocks[0]
            near = [b for b in blocks if 0.75 < b[2] / unit < 1.3
                    and abs(b[4] - slope) < 0.15 and abs(b[0] - x) < 4 * unit
                    and abs(b[1] - y) < 7 * unit]
            blocks = [b for b in blocks if b not in near]
            tried += 1
            starts: list[float] = []        # a bright spot may come first
            for start in sorted(b[0] for b in near):
                if not starts or start - starts[-1] > 0.6 * unit:
                    starts.append(start)
            for start in starts[:3]:
                rest = [b for b in near if b[0] >= start]
                left = start - first * COLUMN * unit
                # From the edges: blocks of a small display look like one.
                low = max(b[1] + b[3] / 2 for b in rest) - 0.2 * unit
                high = min(b[1] - b[3] / 2 for b in rest) + 0.2 * unit
                box = self._fit(image, left - 2.7 * unit, high - 2.5 * unit,
                                7.0 * unit, low - high + 3.6 * unit)
                part = self.cut(image, box)
                pips = self.reader.read(part, online)
                output = pips and self.reader.read_output(part, ocr)
                if output and sum(pips.values()) <= output["total"]:
                    self.box, self.output = box, output
                    self._pause = self.FIRST
                    return pips
        return None

    def follow(self, width: int, height: int) -> None:
        """After a reading: keep the display in the middle of the box."""
        x, low, unit, _slope = self.reader.number
        left, top = self.box[0] + x - 2.7 * unit, \
            self.box[1] + self.reader.top - 2.5 * unit
        self.box = self._fit(np.empty((height, width, 0)), left, top,
                             7.0 * unit, low - self.reader.top + 3.6 * unit)

    @staticmethod
    def _fit(image, left, top, width, height) -> tuple:
        x, y = max(0, int(left)), max(0, int(top))
        return (x, y, min(image.shape[1], int(left + width)) - x,
                min(image.shape[0], int(top + height)) - y)

    @staticmethod
    def cut(image: np.ndarray, box: tuple) -> np.ndarray:
        x, y, width, height = box
        return image[y:y + height, x:x + width]


def read_pips(image: np.ndarray, online=None) -> dict[str, int] | None:
    return PipReader().read(image, online)


_OUTPUT = re.compile(r"(?<!\d)(\d{1,3})\s*/\s*(\d{1,3})(?!\d)")


def parse_output(text: str) -> dict[str, int] | None:
    """The display's OUTPUT, "3 / 38": pips still free, and all of them."""
    match = _OUTPUT.search(text.replace("O", "0").replace("o", "0"))
    if not match:
        return None
    left, total = int(match[1]), int(match[2])
    return {"left": left, "total": total} if 0 < total >= left else None


def read_output(image: np.ndarray, ocr) -> dict[str, int] | None:
    """Reads OUTPUT with the scanner's quick number reader."""
    if image is None or image.size == 0:
        return None
    # The first number is amber at zero: brightness must not tell them apart.
    bright = cv2.cvtColor(image[..., :3].max(axis=2), cv2.COLOR_GRAY2BGR)
    return next((read for read in map(parse_output, ocr.texts(bright))
                 if read), None)


class RoomSettler:
    """Keeps how many slots each system has; glare may hide some for a while."""
    SURE, LESS = 2, 9               # readings alike to believe more, or fewer

    def __init__(self):
        self.value: dict[str, int] = {}
        self._seen: dict[str, tuple] = {}           # system: (slots, times)

    def feed(self, room: dict[str, int] | None) -> bool:
        """True when a number changed."""
        before = dict(self.value)
        for name, slots in (room or {}).items():
            last, times = self._seen.get(name, (None, 0))
            times = times + 1 if slots == last else 1
            self._seen[name] = slots, times
            if times >= (self.SURE if slots > self.value.get(name, 0)
                         else self.LESS):
                self.value[name] = slots
        return self.value != before


class PipSettler:
    """Shows a count after two equal reads, and drops it when it is gone."""
    MISSES = 6

    def __init__(self):
        self.value: dict[str, int] | None = None    # pips, or the output
        self._last = None
        self._missed = 0

    def feed(self, read: dict[str, int] | None) -> bool:
        """True when the shown value changed."""
        before = self.value
        if read is None:
            self._missed += 1
            if self._missed >= self.MISSES:
                self.value = None
        else:
            self._missed = 0
            if read == self._last:
                self.value = read
        self._last = read
        return self.value != before
