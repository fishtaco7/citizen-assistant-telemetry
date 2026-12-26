"""The Hauling tab: what is picked, what is listed, and fetching prices."""
from __future__ import annotations

import time

from PySide6.QtCore import Property, QObject, QThread, QTimer, Signal, Slot

from . import hauling
from .config import config_dir, overlay_dir

SHOWN = 120                         # rows; nobody scrolls further
CHOICES = {"hold": 96, "money": 0, "sort": "profit", "only": [],
           "rank": "ALL", "nyx": False, "fits": True}
MOST_SCU = 5000


def money(value: float) -> str:
    return f"{value:,.0f}"


class _Loader(QThread):
    """Reads the saved prices, or fetches new ones."""
    done = Signal(object, str)
    step = Signal(int, int)

    def __init__(self, fetch: bool, parent=None):
        super().__init__(parent)
        self.fetch, self.stopped = fetch, False

    def run(self) -> None:
        folder, trouble = config_dir(), ""
        market: dict = {}
        try:
            if self.fetch:
                market = hauling.fetch_market(
                    folder / "routes.json", self.step.emit,
                    lambda: self.stopped)
        except Exception:
            trouble = "UEX could not be reached"
        if self.fetch and not self.stopped:
            try:
                hauling.fetch_contracts(folder / "contracts.json")
            except Exception:
                pass                # the built-in list still shows
        if not self.fetch:
            market = hauling.load_market(
                folder / "routes.json",
                overlay_dir() / "hauling_top_routes.json")
        found = (hauling.routes(market["rows"], market["known"])
                 if market else [])
        contracts = hauling.load_contracts(folder / "contracts.json")
        self.done.emit((market.get("fetched", 0), found, contracts), trouble)


class HaulBook(QObject):
    listChanged = Signal()
    detailChanged = Signal()
    statusChanged = Signal()
    choicesChanged = Signal()

    def __init__(self, config, demo: bool = False, parent=None):
        super().__init__(parent)
        self.config, self.demo = config, demo
        self._found: list[dict] = []
        self._contracts: list[dict] = []
        self._day = ""
        self._fetched = 0.0
        self._runs: list[dict] = []
        self._picked: list[dict] = []
        self._rows: list[dict] = []
        self._jobs: list[dict] = []
        self._chosen = ("", -1)     # "run" or "job", and its id
        self._detail: dict = {}
        self._words = ""
        self._trouble, self._progress = "", ""
        self._opened = False
        self._tried = 0.0
        self._loader: _Loader | None = None
        # Typing a word or holding a button asks for one new list, not ten.
        self._soon = QTimer(self)
        self._soon.setSingleShot(True)
        self._soon.setInterval(120)
        self._soon.timeout.connect(self._refresh)

    def close(self) -> None:
        if self._loader is not None:
            self._loader.stopped = True
            self._loader.wait()

    # -- the data ------------------------------------------------------
    @Slot()
    def open(self) -> None:
        """The tab is shown: read what is saved, and renew it when old."""
        if self.demo:
            if not self._opened:
                self._opened = True
                market = hauling.demo_market()
                self._on_done((market["fetched"], hauling.routes(
                    market["rows"], market["known"]),
                    hauling.load_contracts()), "")
        elif not self._opened:
            self._opened = True
            self._load(False)
        elif (time.time() - self._fetched > hauling.FRESH_SECONDS
              and time.monotonic() - self._tried > 600):
            self._load(True)

    @Slot()
    def renew(self) -> None:
        if not self.demo:
            self._load(True)

    def _load(self, fetch: bool) -> None:
        if self._loader is not None and self._loader.isRunning():
            return
        if fetch:
            self._tried = time.monotonic()
            self._progress = "GETTING PRICES"
        self._loader = _Loader(fetch, self)
        self._loader.done.connect(self._on_done)
        self._loader.step.connect(self._on_step)
        self._loader.finished.connect(self._on_finished)
        self._loader.start()
        self.statusChanged.emit()

    def _on_step(self, done: int, total: int) -> None:
        self._progress = f"GETTING PRICES {done} / {total}"
        self.statusChanged.emit()

    def _on_done(self, result, trouble: str) -> None:
        fetched, found, contracts = result
        if found:                   # else keep what is there
            self._fetched, self._found = fetched, found
        self._contracts, self._day = contracts
        self._trouble = trouble
        self._progress = ""
        self._refresh()
        self.statusChanged.emit()

    def _on_finished(self) -> None:
        self._progress = ""
        self.statusChanged.emit()
        if not self._loader.fetch:
            self.open()             # fetches when the saved prices are old

    @Property(str, notify=statusChanged)
    def status(self):
        if self._progress:
            return self._progress
        if not self._fetched:
            return self._trouble.upper() or "NO PRICES YET"
        age = (time.time() - self._fetched) / 60
        when = (f"{age:.0f} MIN" if age < 100 else f"{age / 60:.0f} H"
                if age < 2880 else f"{age / 1440:.0f} DAYS")
        return (f"{self._trouble.upper()} · " if self._trouble else ""
                ) + f"PRICES {when} OLD"

    @Property(bool, notify=statusChanged)
    def busy(self):
        return bool(self._progress)

    # -- choices -------------------------------------------------------
    def _all(self) -> dict:
        return {**CHOICES, **self.config["hauling"]}

    @Property("QVariantMap", notify=choicesChanged)
    def choices(self):
        return self._all()

    def _choose(self, **change) -> None:
        self.config.set("hauling", {**self._all(), **change})
        self.choicesChanged.emit()
        self._soon.start()

    @Slot(int)
    def setHold(self, scu: int) -> None:
        self._choose(hold=max(1, min(MOST_SCU, scu)))

    @Slot(float)
    def setMoney(self, most: float) -> None:
        self._choose(money=max(0, int(most)))

    @Slot(str)
    def setSort(self, sort: str) -> None:
        self._choose(sort=sort)

    @Slot(str)
    def toggleOnly(self, name: str) -> None:
        only = list(self._all()["only"])
        only.remove(name) if name in only else only.append(name)
        self._choose(only=only)

    @Slot(str)
    def setRank(self, rank: str) -> None:
        self._choose(rank=rank)

    @Slot(str)
    def toggle(self, name: str) -> None:
        self._choose(**{name: not self._all()[name]})

    @Slot(str)
    def search(self, words: str) -> None:
        if words != self._words:
            self._words = words
            self._soon.start()

    @Property(str, notify=listChanged)
    def query(self):
        return self._words

    # -- the lists -----------------------------------------------------
    def _refresh(self) -> None:
        now = self._all()
        self._runs = hauling.best(self._found, now["hold"], now["money"],
                                  now["sort"], tuple(now["only"]), self._words)
        self._picked = hauling.pick(self._contracts, now["hold"], now["rank"],
                                    now["nyx"], now["fits"], self._words)
        self._rows = [{
            "id": trip["id"], "ware": trip["ware"],
            "from": trip["start"]["name"], "to": trip["stop"]["name"],
            "profit": "+" + money(trip["profit"]),
            "facts": f"{trip['load']:,} SCU  ·  {money(trip['minute'])} / min"
                     f"  ·  {trip['time']:.0f} min",
            "short": trip["load"] < now["hold"]}
            for trip in self._runs[:SHOWN]]
        self._jobs = [{
            "id": job["id"], "title": job["title"],
            "rank": job["rank"].upper(), "sub": job["giver"],
            "pay": money(job["pay"]) if job["pay"] else "ON THE BOARD",
            "facts": f"{job['scu']:,} SCU  ·  {job['kind']}" + (
                f"  ·  {money(job['rate'])} / SCU" if job["rate"] else ""),
            "fits": job["scu"] <= now["hold"]} for job in self._picked]
        self.listChanged.emit()
        self._describe()

    @Property("QVariantList", notify=listChanged)
    def routes(self):
        return self._rows

    @Property("QVariantList", notify=listChanged)
    def contracts(self):
        return self._jobs

    @Property(str, notify=listChanged)
    def count(self):
        return (f"{len(self._runs):,} FOUND" if self._runs else "")

    # -- one route or contract -----------------------------------------
    @Slot(str, int)
    def show(self, kind: str, number: int) -> None:
        self._chosen = (kind, number)
        self._describe()

    def _describe(self) -> None:
        kind, number = self._chosen
        rows = self._runs if kind == "run" else self._picked
        one = next((row for row in rows if row["id"] == number), None)
        if one is None and self._runs:      # start with the best run
            kind, one = "run", self._runs[0]
        self._detail = ({} if one is None else self._about_run(one)
                        if kind == "run" else self._about_job(one))
        self.detailChanged.emit()

    @staticmethod
    def _about_run(trip: dict) -> dict:
        start, stop = trip["start"], trip["stop"]
        hold = trip["load"]
        kinds = {"city": "City", "station": "Station", "outpost": "Outpost"}

        def end(one):
            bits = [kinds.get(one["kind"], ""), one["place"], one["system"],
                    "auto-load" if one["auto"] else "load by hand"]
            return " · ".join(dict.fromkeys(bit for bit in bits if bit))

        parts = trip["parts"]
        return {
            "kind": "run", "id": trip["id"], "title": trip["ware"],
            "from": start["name"], "to": stop["name"],
            "fromSub": end(start), "toSub": end(stop),
            "big": f"+{money(trip['profit'])}",
            "facts": [
                ["BUY", f"{hold:,} SCU × {money(trip['buy'])}", ""],
                ["YOU PAY", money(trip["cost"]), "warn"],
                ["SELL AT", money(trip["sell"]), ""],
                ["PER SCU", f"+{money(trip['margin'])}  ({trip['roi']:.0f}%)",
                 "good"],
                ["PER MINUTE", money(trip["minute"]), "good"],
                ["STOCK", f"{trip['stock']:,} SCU",
                 "warn" if trip["stock"] <= hold else ""],
                ["THEY WANT", f"{trip['demand']:,} SCU" if trip["demand"]
                 else "Not reported",
                 "warn" if 0 < trip["demand"] < hold else ""],
                ["BOX SIZES", start["boxes"].replace(",", " ") or "—", ""],
                ["TIME", f"about {trip['time']:.0f} min", ""],
                ["", f"loading {parts['loading']:.0f} · quantum "
                     f"{parts['quantum']:.0f}"
                     + (f" · jump {parts['jump']:.0f}" if parts["jump"]
                        else "") + f" · landing {parts['landing']:.0f}", ""]],
            "note": "Player-reported prices from UEX. Check the terminal "
                    "before you buy.",
            "line": f"{trip['ware']}: {hold:,} SCU, {start['name']} → "
                    f"{stop['name']}, +{money(trip['profit'])} aUEC"}

    def _about_job(self, job: dict) -> dict:
        hold = self._all()["hold"]
        facts = [["PAY", money(job["pay"]) if job["pay"]
                  else "Shown on the board", "good"],
                 ["RANK", job["rank"], ""], ["CARGO", f"{job['scu']:,} SCU",
                                             ""],
                 ["YOUR HOLD", "It fits" if job["scu"] <= hold else
                  f"{job['scu'] - hold:,} SCU too much",
                  "good" if job["scu"] <= hold else "warn"]]
        if job["crate"]:
            facts.append(["BIGGEST BOX", f"{job['crate']} SCU", ""])
        if job["guild"]:
            facts.append(["ALSO NEEDS", job["guild"], "warn"])
        return {
            "kind": "job", "id": job["id"], "title": job["title"],
            "from": job["giver"], "to": "", "fromSub": " · ".join(
                bit for bit in (job["kind"], job["system"]) if bit),
            "toSub": "", "big": money(job["pay"]) if job["pay"] else "",
            "facts": facts, "drops": job["drops"],
            "note": "From the game's files. Where to pick up and deliver is "
                    "set when you accept." if job["nyx"] else
                    "Players saved this list" + (f" on {self._day}"
                                                 if self._day else "")
                    + ". It isn't live, so check the contract in mobiGlas.",
            "line": f"{job['title']}: {job['scu']:,} SCU" + (
                f", {money(job['pay'])} aUEC" if job["pay"] else "")}

    @Property("QVariantMap", notify=detailChanged)
    def detail(self):
        return self._detail
