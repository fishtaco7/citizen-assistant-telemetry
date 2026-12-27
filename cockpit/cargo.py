"""Reads the list of mined ore from a box the player drew on the screen.

Works on the words, not on their exact place: every line that names an ore is
kept, with the amount and the quality found on that line.
"""
from __future__ import annotations

import difflib
import re

import cv2
import numpy as np

_NUMBER = r"\d{1,3}(?:[,.]\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?"
_AMOUNT = re.compile(rf"({_NUMBER})\s*(m?c?SCU)\b", re.I)
_PERCENT = re.compile(rf"({_NUMBER})\s*%")
_QUALITY = re.compile(r"\bQ(?:UALITY|TY|LTY)?\s*[:.]?\s*(\d{1,4})\b", re.I)
_LAST = re.compile(r"[A-Z)]\s*(\d{1,4})\s*$", re.I)     # "GOLD (ORE)  530"
_PLAIN = re.compile(r"(?<![\d.,])(\d{1,4})(?![\d.,%])")


def group_lines(words: list[tuple]) -> list[str]:
    """(x, y, height, text) -> the text of each line, left to right."""
    lines: list[list[tuple]] = []
    for word in sorted(words, key=lambda word: word[1]):
        if lines and abs(word[1] - lines[-1][-1][1]) < 0.6 * word[2]:
            lines[-1].append(word)
        else:
            lines.append([word])
    return ["  ".join(word[3] for word in sorted(line)) for line in lines]


def parse(lines: list[str], ores: list[str]) -> list[dict]:
    """Lines of text -> [{name, amount, quality}]; unknown parts stay ''."""
    known = {ore.casefold(): ore for ore in ores}
    heading = " ".join(lines).casefold()
    rows = []
    for line in lines:
        name = ""
        for word in re.findall(r"[^\W_]{4,}", line.casefold()):
            if sum(letter.isalpha() for letter in word) < 3:
                continue
            # The reader mixes up 1 and l, and 0 and o.
            word = word.replace("1", "l").replace("0", "o")
            match = difflib.get_close_matches(word, known, 1, 0.8)
            if match:
                name = known[match[0]]
                break
        if not name:
            continue
        amount = _AMOUNT.search(line)
        percent = _PERCENT.search(line)
        quality = _QUALITY.search(line)
        rest = _AMOUNT.sub(" ", line)
        value = quality[1] if quality else ""
        if not value and "quality" in heading:
            # A table with a QUALITY heading: the bare whole number is it.
            plain = [n for n in _PLAIN.findall(rest) if int(n) <= 1000]
            value = plain[-1] if plain else ""
        if not value and amount:
            last = _LAST.search(rest)       # the mining laser's own list
            value = last[1] if last and int(last[1]) <= 1000 else ""
        rows.append({"name": name, "quality": value,
                     "amount": (f"{amount[1]} {amount[2].lower().replace('scu', 'SCU')}"
                                if amount else
                                f"{percent[1]}%" if percent else "")})
    return rows


class CargoReader:
    def __init__(self, ores: list[str]):
        self.ores = ores
        self._engine = None

    def read(self, image: np.ndarray) -> list[dict]:
        return parse(self.lines(image), self.ores)

    def lines(self, image: np.ndarray) -> list[str]:
        """All text in the picture, line by line."""
        if self._engine is None:
            from rapidocr_onnxruntime import RapidOCR

            from .ocr import _single_threaded
            with _single_threaded():
                self._engine = RapidOCR(use_angle_cls=False)
        image = image[..., :3]
        scale = min(3.0, 1100 / max(image.shape[:2]))
        if scale > 1:
            image = cv2.resize(image, None, fx=scale, fy=scale,
                               interpolation=cv2.INTER_CUBIC)
        result = self._engine(np.ascontiguousarray(image))[0]
        words = []
        for box, text, score in result or []:
            if float(score) >= 0.5:
                ys = [point[1] for point in box]
                words.append((min(point[0] for point in box),
                              sum(ys) / 4, max(ys) - min(ys), text))
        return group_lines(words)
