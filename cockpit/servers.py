"""The servers you have been on, from the log files the game keeps.

A server also has a name in words, such as brave_example. The game's telemetry
has a field for it, which may be empty; the game also shows it on the screen
while you join, so it is read there too.
"""
from __future__ import annotations

import json
import re
import time
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, QObject, QThread, Signal

from .config import config_dir

FILE_NAME = "servers.json"
PLACES = {"use": "US East", "usw": "US West", "euw": "Europe",
          "euc": "Europe", "ape": "Asia", "apse": "Australia"}
_MARKS = (b"<Join PU>", b"Requesting game mode", b"<SystemQuit>")
_NAME = re.compile(r"(?<![\w./\\@-])([a-z]{3,}(?:_[a-z]{2,}){1,3}"
                   r"|[A-Z]{3,}(?:_[A-Z]{2,}){1,3})(?![\w./\\-])")
_STAMP = re.compile(r"<(\d{4}-\d\d-\d\dT[\d:.]+)Z>")
_SHARD = re.compile(r"<Join PU>.*?shard\[([^\]]+)\]")


def _seconds(text: str) -> float:
    """The last time stamp in a piece of the log, or 0."""
    found = _STAMP.findall(text)
    try:
        return datetime.fromisoformat(found[-1] + "+00:00").timestamp()
    except (IndexError, ValueError):
        return 0.0


def find_name(lines: list[str]) -> str:
    """The one server name in the words on the screen, or ''."""
    names = {name.lower() for line in lines for name in _NAME.findall(line)}
    return names.pop() if len(names) == 1 else ""


class Visits:
    """Follows one log: which servers were joined, and when they were left."""

    def __init__(self):
        self.list: list[dict] = []      # {at, shard, left: None while on it}
        self.menu = False               # at the main menu
        self.loading = False            # joining: the loading screen is up

    def _leave(self, when: float) -> None:
        if self.list and self.list[-1]["left"] is None:
            self.list[-1]["left"] = when

    def feed(self, line: str) -> None:
        if "<Join PU>" in line:
            found, when = _SHARD.search(line), _seconds(line[:40])
            if found and when:
                self._leave(when)
                self.list.append({"at": int(when), "shard": found[1],
                                  "left": None})
                self.menu, self.loading = False, True
        elif "Loading screen for" in line and " closed" in line:
            self.loading = False
        elif "Requesting game mode" in line:
            self.menu = "SC_Frontend" in line
            if self.menu:
                self.loading = False
                self._leave(_seconds(line[:40]))
        elif "<SystemQuit>" in line:
            self._leave(_seconds(line[:40]))
            self.menu = self.loading = False
        elif "<Context Establisher Done>" in line and "SC_Frontend" in line:
            self.menu = not self.list or self.list[-1]["left"] is not None


def read_log(raw: bytes) -> list[dict]:
    """Every visit in one finished log."""
    visits, places = Visits(), []
    for mark in _MARKS:                 # far quicker than line by line
        at = raw.find(mark)
        while at >= 0:
            places.append(at)
            at = raw.find(mark, at + 1)
    for at in sorted(places):
        start, end = raw.rfind(b"\n", 0, at) + 1, raw.find(b"\n", at)
        visits.feed(raw[start:end if end >= 0 else None]
                    .decode("utf-8", "replace"))
    visits._leave(_seconds(raw[-20_000:].decode("utf-8", "replace")))
    return visits.list


def split(shard: str) -> tuple[str, str, str]:
    """'pub_use1b_13459838_090' -> number, region, build of the server."""
    kind, _, rest = shard.partition("_")
    zone, _, rest = rest.partition("_")
    build, _, number = rest.rpartition("_")
    code = re.match(r"[a-z]*", zone)[0]
    place = PLACES.get(code) or zone.upper()
    if kind not in ("pub", ""):
        place += f" · {kind.upper()}"
    return number or shard, place, build


def day_name(when: float, now: float) -> str:
    day, today = datetime.fromtimestamp(when), datetime.fromtimestamp(now)
    ago = (today.date() - day.date()).days
    if ago in (0, 1):
        return ("Today", "Yesterday")[ago]
    return (f"{day:%a} {day.day} {day:%b}"
            + (f" {day.year}" if day.year != today.year else ""))


def length(seconds: float) -> str:
    minutes = int(seconds // 60)
    if minutes < 1:
        return "Under a minute"
    hours, minutes = divmod(minutes, 60)
    return (f"{hours} h {minutes} min" if hours and minutes else
            f"{hours} h" if hours else f"{minutes} min")


class _Scan(QThread):
    """Reads the old logs that have not been read before."""
    found = Signal(list, dict)          # visits, {file: its size}

    def __init__(self, folders: list[Path], known: dict, parent=None):
        super().__init__(parent)
        self._folders, self._known = folders, dict(known)
        self.stopped = False

    def run(self) -> None:
        visits, files = [], {}
        for folder in self._folders:
            try:
                logs = sorted(folder.glob("*.log"))
            except OSError:
                continue
            for path in logs:
                if self.stopped:
                    return              # tried again on the next start
                name = f"{folder.parent.name}/{path.name}"
                try:
                    size = path.stat().st_size
                    if self._known.get(name) == size:
                        continue
                    visits += read_log(path.read_bytes())
                    files[name] = size
                except OSError:
                    continue
                self.msleep(2)          # the game comes first
        self.found.emit(visits, files)


class ServerBook(QObject):
    changed = Signal()

    def __init__(self, config, demo: bool = False, parent=None,
                 path: Path | None = None):
        super().__init__(parent)
        self._config = config
        self._path = None if demo else path or config_dir() / FILE_NAME
        self._visits: dict[int, dict] = {}
        self._files: dict[str, int] = {}
        self._live: list[dict] = []
        self._scan: _Scan | None = None
        self._rows: list[dict] = []
        self._often: list[dict] = []
        if demo:
            words = {"090": "independent_clouds", "240": "humble_spectral"}
            now = int(time.time())
            for hours, shard, stay in (
                    (.4, "use1b_13459838_090", 0), (13, "use1b_13459838_240", 29),
                    (15, "use1b_13459838_210", 45), (22, "ape1a_13459838_010", 71),
                    (30, "use1b_13459838_240", 134), (54, "euw1b_13459838_080", 48),
                    (400, "use1b_12545750_080", 95)):
                at = now - int(hours * 3600)
                self._visits[at] = {"at": at, "shard": "pub_" + shard,
                                    "left": at + stay * 60 if stay else None,
                                    "name": words.get(shard[-3:], "")}
        else:
            try:
                raw = json.loads(self._path.read_text(encoding="utf-8"))
                self._files = dict(raw["files"])
                self._visits = {int(row["at"]): {
                    "at": int(row["at"]), "shard": str(row["shard"]),
                    "left": row["left"],
                    "name": str(row.get("name", ""))} for row in raw["visits"]}
            except (OSError, ValueError, KeyError, TypeError):
                pass                    # the logs are read again
        self.refresh()

    # -- where the visits come from -------------------------------------
    def look(self, log: Path | None) -> None:
        """Read the logs of earlier sessions, next to this Game.log."""
        if self._path is None or log is None or self.reading:
            return
        try:
            folders = [path / "logbackups" for path in
                       log.parent.parent.iterdir()
                       if (path / "logbackups").is_dir()]
        except OSError:
            return
        self._scan = _Scan(folders, self._files, self)
        self._scan.found.connect(self._on_found)
        self._scan.finished.connect(self.changed)
        self._scan.start()
        self.changed.emit()

    def _on_found(self, visits: list, files: dict) -> None:
        if files:
            self._files.update(files)
            self._add(visits)
            self._save()

    def follow(self, visits: list[dict], ended: float | None) -> None:
        """This session's visits. ``ended``: when the game was closed."""
        visits = [{**row, "left": row["left"] or ended} for row in visits]
        if visits != self._live and self._path is not None:
            self._live = visits
            if self._add(visits):
                self._save()

    # -- its name in words -------------------------------------------------
    @property
    def nameless(self) -> int:
        """When the last server was joined, if its name is not known yet."""
        at = self._live[-1]["at"] if self._live else 0
        return 0 if not at or self._visits[at].get("name") else at

    def show(self, name: str) -> None:
        """This name was on the screen just before joining."""
        if self.nameless:
            self._visits[self.nameless]["name"] = name
            self._save()
            self.refresh()

    def told(self, shard: str, name: str) -> None:
        """The game itself said how the server you are on is called."""
        last = self._visits.get(self._live[-1]["at"]) if self._live else None
        if name and last and last["shard"] == shard \
                and last.get("name") != name:
            last["name"] = name
            self._save()
            self.refresh()

    def _add(self, visits: list[dict]) -> bool:
        new = False
        for row in visits:
            old = self._visits.get(row["at"])
            if old is None or (row["left"] and row["left"] != old["left"]):
                self._visits[row["at"]] = {
                    "name": (old or {}).get("name", ""), **row}
                new = True
        if new:
            self.refresh()
        return new

    def _save(self) -> None:
        try:
            draft = self._path.with_suffix(".tmp")
            draft.write_text(json.dumps(
                {"files": self._files, "visits": list(self._visits.values())}),
                encoding="utf-8")
            draft.replace(self._path)
        except OSError:
            pass                        # the logs are read again next time

    def close(self) -> None:
        if self._scan is not None:
            self._scan.stopped = True
            self._scan.wait(4000)

    # -- what the page shows ---------------------------------------------
    def refresh(self) -> None:
        now = time.time()
        clock = "%H:%M" if self._config["clock_24h"] else "%I:%M %p"
        visits = sorted(self._visits.values(), key=lambda row: -row["at"])
        newest = split(visits[0]["shard"])[2] if visits else ""
        totals: dict[str, dict] = {}
        names = {row["shard"]: row["name"] for row in reversed(visits)
                 if row.get("name")}
        self._rows = []
        for index, visit in enumerate(visits):
            number, region, build = split(visit["shard"])
            here = index == 0 and visit["left"] is None
            stay = max(0, (now if here else visit["left"] or visit["at"])
                       - visit["at"])
            row = {"shard": visit["shard"], "number": number,
                   "name": visit.get("name") or names.get(visit["shard"], ""),
                   "region": region, "old": build != newest, "here": here,
                   "day": day_name(visit["at"], now),
                   "clock": time.strftime(clock, time.localtime(
                       visit["at"])).lstrip("0" if "%I" in clock else ""),
                   "stay": "You are here" if here else length(stay)
                   if visit["left"] else ""}
            self._rows.append(row)
            total = totals.setdefault(visit["shard"],
                                      {**row, "visits": 0, "seconds": 0})
            total["visits"] += 1
            total["seconds"] += stay
        for row in self._rows:
            row["visits"] = totals[row["shard"]]["visits"]
        self._often = sorted(
            ({**row, "total": length(row["seconds"])}
             for row in totals.values() if not row["old"]),
            key=lambda row: (-row["visits"], -row["seconds"]))
        self.changed.emit()

    @Property("QVariantList", notify=changed)
    def rows(self):
        """Every visit, the newest first."""
        return self._rows

    @Property("QVariantList", notify=changed)
    def often(self):
        """The servers of this patch, the most visited first."""
        return self._often

    @Property(bool, notify=changed)
    def reading(self):
        return self._scan is not None and self._scan.isRunning()
