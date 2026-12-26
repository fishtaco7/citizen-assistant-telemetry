"""Counts the power blocks on the ship's own POWER MANAGEMENT display.

The game does not report them, so they are read from a box on the screen. The
box runs from the left edge of the weapons column to the right edge of the
shields column. A lit block is solid and nearly white; blocks that belong
together are drawn as one tall block and count for as many as fit in it.
"""
from __future__ import annotations

import re

import cv2
import numpy as np

SYSTEMS = ("weapons", "engines", "shields")
# Measured on the display: one block and the gap above it, per block width.
PITCH, GAP = 0.285, 0.06
MAX_PIPS = 24


def _blocks(mask: np.ndarray, min_fill: float) -> list[tuple]:
    """Solid slanted boxes as (centre x, centre y, width, height)."""
    found = []
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
    columns = mask.shape[1] / 3
    for contour in contours:
        x, y, w, h = cv2.boundingRect(contour)
        if not 0.35 * columns < w < 0.95 * columns or h < 3:
            continue
        # The display leans, so width follows the block's own top edge.
        corners = cv2.boxPoints(cv2.minAreaRect(contour))
        sides = [corners[1] - corners[0], corners[2] - corners[1]]
        sides.sort(key=lambda side: abs(side[1]) - abs(side[0]))
        width, height = (float(np.hypot(*side)) for side in sides)
        area = cv2.countNonZero(mask[y:y + h, x:x + w])
        if width < 1 or area / max(width * height, 1) < min_fill:
            continue
        found.append((x + w / 2, y + h / 2, width, height))
    return found


def read_pips(image: np.ndarray) -> dict[str, int] | None:
    """Pips per system, or None when the display is not in the box."""
    if image is None or image.size == 0 or image.shape[1] < 45:
        return None
    image = image[..., :3]
    low = image.min(axis=2)
    high = image.max(axis=2)
    lit = ((low > 150) & (high > 205)).astype(np.uint8) * 255
    blocks = _blocks(lit, 0.72)
    if not blocks:
        return None
    usual = float(np.median([block[2] for block in blocks]))
    out = dict.fromkeys(SYSTEMS, 0)
    for x, _y, width, height in blocks:
        if not 0.7 < width / usual < 1.4:
            return None                     # something else is on the display
        pips = round((height / width + GAP) / PITCH)
        out[SYSTEMS[min(2, int(3 * x / image.shape[1]))]] += max(1, pips)
    return out if max(out.values()) <= MAX_PIPS else None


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
