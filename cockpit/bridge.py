"""What the screens can see and do. QML talks to this object only."""
from __future__ import annotations

import time

from PySide6.QtCore import Property, QObject, QThread, QTimer, Signal, Slot
from PySide6.QtGui import QGuiApplication

from . import (alerts, contracts, gamelog, mininginfo, rocks, rules,
               updater)
from .blueprints import BlueprintBook
from .client import TelemetryClient
from .frames import FrameCounter, game_monitor
from .haulbook import HaulBook
from .config import Config, config_dir, protect
from .keybinds import DANGEROUS, Keybinds, find_profile, pretty
from .keysender import KeySender
from .mining import MiningData
from .notes import Notes
from .orefinder import LiveData
from .scanner import ScreenReader
from .servers import ServerBook

REFRESH_MS = 100                    # ten screen updates a second is plenty
LOG_LINES = 60
AREAS = {"scan": "region", "pips": "pips_region",
         "output": "output_region", "cargo": "cargo_region",
         "rock": "rock_region"}
SHIELDS = {"front": "v_shield_raise_level_forward",
           "back": "v_shield_raise_level_back",
           "left": "v_shield_raise_level_left",
           "right": "v_shield_raise_level_right",
           "even": "v_shield_reset_level"}
DEMO_ROOM = {"weapons": 8, "engines": 8, "shields": 10}
DEMO_OUTPUT = 20                    # pips the demo ship can share out
DEMO_ROCK = rocks.parse_rock([
    "MASS: 7400", "RESISTANCE: 41%", "INSTABILITY: 388",
    "COMPOSITION 3.04 SCU", "61.20% SAVRILIUM (ORE) 742",
    "8.35% GOLD (ORE) 388", "30.45% INERT MATERIALS 0"])
DEMO_PAID = dict(zip(gamelog.DEMO_CONTRACTS, (68_250, 45_000)))
DEMO_CARGO = [{"name": "Savrilium", "amount": "4.25 SCU", "quality": "742"},
              {"name": "Gold", "amount": "1.50 SCU", "quality": "388"},
              {"name": "Aslarite", "amount": "6.10 SCU", "quality": "615"}]


class _Updater(QThread):
    """Asks GitHub for the newest version, or installs it."""
    done = Signal(str, str)         # version, what went wrong

    def __init__(self, install: bool, parent=None):
        super().__init__(parent)
        self.install = install

    def run(self) -> None:
        try:
            self.done.emit(updater.apply() if self.install
                           else updater.published(), "")
        except RuntimeError as exc:
            self.done.emit("", str(exc))
        except Exception:
            self.done.emit("", "GitHub could not be reached")


class _OreLoader(QThread):
    """Fetches the ore list and one ore's hotspots from scminer.rocks."""

    def __init__(self, live: LiveData, ore: str, parent=None,
                 again: bool = False):
        super().__init__(parent)
        self.live, self.ore, self.again = live, ore, again

    def run(self) -> None:
        try:
            if self.again or self.live.needs_index():
                self.live.fetch_index()
            found = self.live.find(self.ore)
            if found is not None and (self.again
                                      or self.live.needs_detail(found)):
                self.live.fetch_detail(found.slug)
        except Exception as exc:    # the built-in Nyx I data still shows
            self.live.error = str(exc) or "offline"


class Bridge(QObject):
    frameChanged = Signal()
    statusChanged = Signal()
    contractChanged = Signal()
    actionsChanged = Signal()
    settingsChanged = Signal()
    tabChanged = Signal()
    logChanged = Signal()
    keysChanged = Signal()
    scanChanged = Signal()
    placesChanged = Signal()
    finderChanged = Signal()
    pipsChanged = Signal()
    cargoChanged = Signal()
    alertChanged = Signal()
    personalChanged = Signal()
    contractsChanged = Signal()
    rockChanged = Signal()
    toast = Signal(str, bool)               # text, good
    regionWanted = Signal(str)
    focusWanted = Signal(bool)              # a text field needs the keyboard
    screenWanted = Signal(str)
    quitWanted = Signal()
    updateChanged = Signal()
    restartWanted = Signal()
    fpsChanged = Signal()
    _done = Signal(str, str)

    def __init__(self, config: Config, address: str = "", passphrase: str = "",
                 keys: Keybinds | None = None, sender: KeySender | None = None,
                 parent=None):
        super().__init__(parent)
        self.config = config
        self.demo = bool(address)
        self._profile = None if keys else find_profile()
        self._profile_time = self._profile_stamp()
        self.keys = keys or Keybinds(self._profile)
        self.sender = sender or KeySender()
        self.data = MiningData()
        self.live = LiveData()
        self._book = BlueprintBook(self)
        self._hauling = HaulBook(config, self.demo, self)
        self._notes = Notes(not self.demo, self)
        self._servers = ServerBook(config, self.demo, self)
        self._notes.failed.connect(lambda text: self.toast.emit(text, False))
        self._frames, self._fps = FrameCounter(), 0
        self._weights = [1.0] * 4           # of the demo ship's shields
        self._frame: dict = {}
        self._raw: dict | None = self._frame
        self._status = "off"
        self._contract: dict = {}
        self._actions: dict = {}
        self._tab = "flight"
        self._menu = False                  # the log says: at the main menu
        self._loading = False               # and: joining a server
        self._log: list[dict] = []
        self._scan = mininginfo.lookup(self.data, 0)
        self._ore = ""
        self._loader: _OreLoader | None = None
        self._room: dict = dict(DEMO_ROOM) if self.demo else {}
        self._pips: dict = ({"weapons": 4, "engines": 6, "shields": 7}
                            if self.demo else {})
        self._output: dict = ({"left": 3, "total": DEMO_OUTPUT}
                              if self.demo else {})
        if self.demo:
            self._scan = mininginfo.lookup(self.data, 9600)
            self._ore = self._scan["ore"]
        self._ship = ""
        self._cargo: list = DEMO_CARGO if self.demo else []
        self._cargo_time = "demo" if self.demo else ""
        self._rock: dict = DEMO_ROCK if self.demo else {}
        self._gadget = ""
        self._personal: dict = gamelog.PlayerLog().personal(0)
        self._contracts: list = []
        self._facts: dict[str, dict] = {}   # contract -> what it gives
        self._pay = contracts.PayWatch()
        self._owned_time = self._book.owned_stamp()
        self._game_log: gamelog.LogReader | None = None
        self.sounder = alerts.Sounder(config_dir() / "sounds")
        self._board = alerts.AlertBoard()
        self._alert: dict = {}
        self._testing = ("", 0.0)
        self._refined: list[str] = []       # stations with finished orders
        self._refined_until = 0.0
        self._switcher = rules.TabSwitcher()
        self._changes = rules.ChangeLog()
        self._done.connect(self._on_done)
        self._update = {"text": "", "ready": "", "busy": False}
        self._updater: _Updater | None = None

        self.client = TelemetryClient(address or config["address"],
                                      passphrase or config.passphrase)
        self.client.start()
        self.reader = ScreenReader(self._is_rock,
                                   [ore["name"] for ore in self.data.ores],
                                   self)
        self.reader.regions = {area: config[key] for area, key in AREAS.items()}
        self.reader.scanned.connect(self._on_scan)
        self.reader.pipsRead.connect(self._on_pips)
        self.reader.outputRead.connect(self._on_output)
        self.reader.roomRead.connect(self._on_room)
        self.reader.cargoRead.connect(self._on_cargo)
        self.reader.failed.connect(lambda text: self.toast.emit(text, False))
        self.reader.start()

        self.reader.rockRead.connect(self._on_rock)
        self.reader.nameRead.connect(self._servers.show)
        self._follow_log()

        self._timer = QTimer(self)
        self._timer.timeout.connect(self.refresh)
        self._timer.start(REFRESH_MS)
        self._second = QTimer(self)
        self._second.timeout.connect(self._count_frames)
        if not self.demo:
            self._second.start(1000)
        self._slow = QTimer(self)
        self._slow.timeout.connect(self._reload_keys)
        self._slow.start(3000)
        if config["alert_voice"]:
            QTimer.singleShot(1500, self, lambda: self.sounder.warm_up(
                config["alert_windows"]))

    def close(self) -> None:
        self.sounder.stop()
        self._timer.stop()
        self._slow.stop()
        self._second.stop()
        self._notes.save()
        self._hauling.close()
        self._servers.close()
        self.reader.stop()
        if self._game_log is not None:
            self._game_log.stop()
        self.client.stop()
        if self._loader is not None:
            self._loader.wait(5000)
        if self._updater is not None:
            self._updater.wait()        # never leave files half copied

    def _is_rock(self, value: int) -> bool:
        matches = self.data.lookup(value)
        return bool(matches) and matches[0].exact

    # -- the game ------------------------------------------------------
    @Slot()
    def refresh(self) -> None:
        client = self.client
        if client.status != self._status:
            self._status = client.status
            self.statusChanged.emit()
        frame = client.frame
        mode = frame.get("actor", {}).get("state", {}).get("operator_mode")
        # Without the game's data, the open Mining tab says it is wanted.
        scanning = (mode in rules.MINING_MODES if client.status == "live"
                    else self._tab == "mining")
        told = frame.get("game", {}).get("debug", {})
        self._servers.told(told.get("shard_id", ""),
                           told.get("shard_name", "").strip())
        wanted = set()
        if self.config["auto_read"] and not self.demo:
            if scanning:
                wanted |= {"scan", "cargo", "rock"}
            if "vehicle" in frame or client.status != "live":
                wanted |= {"pips", "output"}
        if self.config["auto_read"] and not self.demo:
            self.reader.joined = self._servers.nameless
            if self._menu:
                wanted.add("menu")
            elif self._loading and self.reader.joined:
                wanted.add("name")
        self.reader.wanted = frozenset(wanted)
        power = frame.get("vehicle", {}).get("state", {}).get("power")
        self.reader.online = power and tuple(
            bool(power.get(name)) for name in
            ("weapons", "engines", "shield_generators"))
        self._watch(frame)
        self._read_log(client.contract)
        if self.config["auto_switch"]:
            tab = self._switcher.update(rules.situation(frame, self._menu),
                                        time.monotonic())
            if tab:
                self._show(tab)
        if frame is self._raw:
            return
        self._frame = self._demo_shields(frame) if self.demo else frame
        self._raw = frame
        self._same_ship(frame)
        self.frameChanged.emit()
        if client.contract != self._contract:
            self._contract = client.contract
            self.contractChanged.emit()
        if client.actions != self._actions:
            self._actions = client.actions
            self.actionsChanged.emit()

        for line in self._changes.lines(frame, client.take_events()):
            self._note(time.time(), line)

    def _note(self, when: float, text: str, tone: str = "") -> None:
        """Add a line to the event log, newest first."""
        # Swapping weapons is quick: it never pushes the other lines out.
        if (tone == "gear" and self._log and self._log[0]["tone"] == "gear"
                and 0 <= when - self._log[0]["at"] < 20):
            self._log.pop(0)
        self._log.append({"at": when, "text": text, "tone": tone, "time":
                          time.strftime("%H:%M:%S", time.localtime(when))})
        self._log.sort(key=lambda line: -line["at"])
        del self._log[LOG_LINES:]
        self.logChanged.emit()

    # -- the game's own log --------------------------------------------
    def _follow_log(self) -> None:
        if self._game_log is not None:
            self._game_log.stop()
            self._game_log = None
        if self.demo:
            self._game_log = gamelog.LogReader(None)
            self._game_log.show(gamelog.demo_lines())
        elif self.config["game_log"]:
            self._game_log = gamelog.LogReader(gamelog.find_log(self._profile))
            self._game_log.start()
            self._servers.look(self._game_log.path)

    def _read_log(self, tracked: dict) -> None:
        reader = self._game_log
        # The log of a game that has been closed says nothing about now.
        known = reader is not None and (self._status == "live"
                                        or reader.fresh)
        state = (reader.state if known else
                 {"personal": gamelog.PlayerLog().personal(0), "jobs": []})
        self._menu = state.get("menu", False)
        self._loading = state.get("loading", False)
        if reader is not None:
            self._servers.follow(reader.state["visits"],
                                 None if known else reader.grown)
        while known and reader.events:
            when, text, tone = reader.events.popleft()
            if tone == "refinery":
                tone = "good"
                # Orders from before the app was opened are only listed.
                if time.time() - when < alerts.NEWS_SECONDS:
                    self._on_refined(text.partition(": ")[2])
            self._note(when, text, tone)
        if state["personal"] != self._personal:
            self._personal = state["personal"]
            self.personalChanged.emit()
        self._learn_pay(reader)
        jobs = gamelog.merge(tracked, state["jobs"])
        for job in jobs:
            known = self._contract_facts(job["id"])
            job.update(known, giver=job["giver"] or known["giver"])
        if jobs != self._contracts:
            self._contracts = jobs
            self.contractsChanged.emit()

    def _contract_facts(self, contract: str) -> dict:
        if contract not in self._facts:
            paid = DEMO_PAID if self.demo else self.config["paid"]
            self._facts[contract] = contracts.facts(
                contract, self._book.owned_names(), paid)
        return self._facts[contract]

    def _learn_pay(self, reader) -> None:
        now = time.monotonic()
        state = self.client.frame.get("actor", {}).get("state", {})
        self._pay.balance(now, int(state["uec_balance"])
                          if "uec_balance" in state else None)
        while reader is not None and reader.finished:
            when, contract = reader.finished.popleft()
            if time.time() - when < 5:
                self._pay.finished(now, contract)
        learned = self._pay.settle(now)
        if learned:
            self.config.set("paid", {**self.config["paid"], **learned})
            self._facts.clear()

    @Slot(str)
    def showBlueprint(self, name: str) -> None:
        self._book.open()
        self._book.show(name)
        self._show("blueprints")

    @Property("QVariantMap", notify=personalChanged)
    def personal(self):
        """What you carry, what is in your hand, and your injuries."""
        return self._personal

    @Property("QVariantList", notify=contractsChanged)
    def contracts(self):
        return self._contracts

    @Slot(str)
    def clearInjury(self, part: str) -> None:
        if self._game_log is not None:
            self._game_log.heal(part)

    @Property("QVariantMap", notify=frameChanged)
    def vehicle(self):
        return self._frame.get("vehicle", {}).get("state", {})

    @Property("QVariantMap", notify=frameChanged)
    def weapons(self):
        return self._frame.get("weapons", {})

    @Property("QVariantMap", notify=frameChanged)
    def actor(self):
        return self._frame.get("actor", {})

    @Property("QVariantMap", notify=frameChanged)
    def game(self):
        return self._frame.get("game", {})

    @Property("QVariantMap", notify=pipsChanged)
    def pips(self):
        """Pips per system as seen on the ship's display; empty if unseen."""
        return self._pips

    @Property("QVariantMap", notify=pipsChanged)
    def room(self):
        """All slots of each system, used or not; empty if unseen."""
        return self._room

    def _on_room(self, room) -> None:
        self._room = room
        self.pipsChanged.emit()

    @Property("QVariantMap", notify=pipsChanged)
    def output(self):
        """Pips still free, and all of them: {left, total}; empty if unseen."""
        return self._output

    def _on_output(self, output) -> None:
        # Out of view: the last ones stay, marked as old.
        self._output = output or {**self._output, "old": True}
        self.pipsChanged.emit()

    def _on_pips(self, pips) -> None:
        self._pips = pips or {**self._pips, "old": True}
        self.pipsChanged.emit()

    def _same_ship(self, frame: dict) -> None:
        """Another ship, or none: what was seen on the last one is gone."""
        ship = frame.get("vehicle", {}).get("state", {}).get("name", "")
        if ship != self._ship:
            self._ship = ship
            if not self.demo:
                self._pips, self._output, self._room = {}, {}, {}
                self.reader.start_over()
                self.pipsChanged.emit()

    @Property("QVariantList", notify=cargoChanged)
    def cargo(self):
        return self._cargo

    @Property(str, notify=cargoChanged)
    def cargoTime(self):
        return self._cargo_time

    def _on_cargo(self, rows: list) -> None:
        self._cargo, self._cargo_time = rows, time.strftime("%H:%M")
        self.cargoChanged.emit()

    @Slot()
    def clearCargo(self) -> None:
        self._cargo, self._cargo_time = [], ""
        self.cargoChanged.emit()

    @Property("QVariantMap", notify=contractChanged)
    def contract(self):
        return self._contract

    @Property("QVariantList", notify=logChanged)
    def log(self):
        return self._log

    @Property(str, notify=statusChanged)
    def status(self):
        return self._status

    @Property(bool, constant=True)
    def isDemo(self):
        return self.demo

    @Property(bool, notify=actionsChanged)
    def canAct(self):
        return bool(self._actions)

    # -- warnings ------------------------------------------------------
    def _on_refined(self, station: str) -> None:
        now = time.monotonic()
        if now >= self._refined_until:
            self._refined = []
        if station not in self._refined:
            self._refined.append(station)
        self._refined_until = now + alerts.NEWS_SECONDS
        self._board.renew("refinery")

    def _watch(self, frame: dict) -> None:
        now = time.monotonic()
        wanted = alerts.active(frame)
        if now < self._refined_until:
            wanted.add("refinery")
        wanted = {key for key in wanted if self.config["alerts"].get(key, True)}
        test, until = self._testing
        if test in wanted or now >= until:  # the real thing ends a test
            test = ""
            self._testing = ("", 0.0)
        changed = self._board.update(wanted | {test} - {""}, now)
        shown = self._board.current
        if not changed and self._alert.get("test", False) == bool(
                test and test == shown):
            return
        self._alert = {}
        for name, text, spoken, _about, red, _repeats in alerts.ALERTS:
            if name == shown:
                self._alert = {"key": name, "text": text, "red": red,
                               "test": name == test,
                               "detail": ", ".join(self._refined)
                               if name == "refinery" and name != test else ""}
                if changed:
                    self.sounder.play(
                        name, self.config["alert_volume"],
                        spoken if self.config["alert_voice"] else "",
                        self.config["alert_windows"])
        if not shown:
            self.sounder.stop()
        self.alertChanged.emit()

    @Property("QVariantMap", notify=alertChanged)
    def alert(self):
        return self._alert

    @Property("QVariantList", constant=True)
    def alertList(self):
        return [{"key": key, "text": text, "about": about, "red": red}
                for key, text, _spoken, about, red, _repeats in alerts.ALERTS]

    @Slot(str)
    def testAlert(self, key: str) -> None:
        self._testing = (key, time.monotonic() + 4.0)
        self._board = alerts.AlertBoard()

    @Slot()
    def silenceAlert(self) -> None:
        self._testing = ("", 0.0)
        self._board.silence()
        self._alert = {}
        self.sounder.stop()
        self.alertChanged.emit()

    def _name_ore(self, names: list[str]) -> None:
        self.sounder.name(names, self.config["alert_volume"],
                          self.config["alert_windows"])

    def _on_scan(self, value: int) -> None:
        """A rock's number was read from the game screen."""
        self.lookUp(value)
        # Other ships scan for other things. Without the game's data the ship
        # is unknown, and only the open Mining tab gets a scan read at all.
        mining = (self.client.status != "live"
                  or rules.in_miner(self.client.frame))
        # A red warning has the floor; the rock is still on the Mining tab.
        if (self.config["ore_voice"] and mining and self._scan["found"]
                and not self._alert.get("red")):
            self._name_ore([self._scan["name"], *filter(
                None, self._scan["others"].split(" or "))])

    @Slot(str, bool)
    def setAlert(self, key: str, on: bool) -> None:
        self.save("alerts", {**self.config["alerts"], key: on})

    # -- updates -------------------------------------------------------
    @Property("QVariantMap", notify=updateChanged)
    def update(self):
        """{text, ready: the version waiting, busy}"""
        return self._update

    def _tell(self, text: str, ready: str = "", busy: bool = False) -> None:
        self._update = {"text": text, "ready": ready, "busy": busy}
        self.updateChanged.emit()

    @Slot()
    def updateApp(self) -> None:
        """First tap looks for a version, the next one installs it."""
        self.look_for_update(quiet=False)

    def look_for_update(self, quiet: bool) -> None:
        if self._update["busy"]:
            return
        ready = self._update["ready"]
        install = bool(ready) and not quiet
        if not quiet:
            self._tell(f"Installing version {ready} ..." if install
                       else "Asking GitHub ...", ready, True)
        if self._updater is not None:
            self._updater.wait()
        self._updater = _Updater(install, self)
        self._updater.done.connect(
            lambda version, wrong: self._updated(version, wrong, install,
                                                 quiet))
        self._updater.start()

    def _updated(self, version: str, wrong: str, install: bool,
                 quiet: bool) -> None:
        if wrong:
            if not quiet:
                self._tell(f"Not updated: {wrong}.",
                           self._update["ready"] if install else "")
        elif install:
            self._tell(f"Version {version} is installed. Restarting ...",
                       busy=True)
            self.restartWanted.emit()
        elif updater.is_newer(version):
            self._tell(f"Version {version} is ready to install.", version)
            if quiet:
                self.toast.emit(f"Version {version} is ready: "
                                "SETTINGS > ABOUT", True)
        elif not quiet:
            self._tell("You have the newest version.")

    # -- doing things --------------------------------------------------
    @Slot(str)
    def act(self, action: str) -> None:
        """One tap sends one documented game action."""
        if self._status != "live":
            self.toast.emit("Not connected to the game", False)
        elif not self._actions:
            self.toast.emit("Turn on Game Telemetry Actions in the game",
                            False)
        elif action not in self._actions:
            self.toast.emit("The game does not accept this from an app",
                            False)
        else:
            self.client.trigger(action, self._done.emit)

    @Slot(str, bool)
    def pressKey(self, action: str, hold: bool = False) -> None:
        """Press the key the game has for an action its API leaves out."""
        if self.demo:
            self._demo_pips(action)
            self.toast.emit(f"Demo: {self.keys.label(action)}", True)
        elif not self.config["key_presses"]:
            self.toast.emit("Turn on key presses in Settings first", False)
        else:
            keys = self.keys.keyboard(action)
            if not keys:
                self.toast.emit("In the game, set a keyboard key for: "
                                + self.keys.label(action), False)
                return
            self.client._pool.submit(
                lambda: self._done.emit(action, self.sender.press(keys, hold)))

    @Slot(str)
    def raiseShield(self, side: str) -> None:
        """Move shield strength to one side, or spread it evenly."""
        if side in SHIELDS:
            if self.demo and side == "even":
                self._weights = [1.0] * 4
            elif self.demo:
                self._weights = [
                    max(.25, min(2.0, weight + (.3 if name == side else -.1)))
                    for name, weight in zip(SHIELDS, self._weights)]
            self.pressKey(SHIELDS[side], False)

    def _demo_shields(self, frame: dict) -> dict:
        state = frame.get("vehicle", {}).get("state", {})
        faces = state.get("shields", {}).get("faces", [])
        if len(faces) != 4:
            return frame
        shields = {**state["shields"], "faces": [
            min(1.0, face * weight)
            for face, weight in zip(faces, self._weights)]}
        return {**frame, "vehicle": {**frame["vehicle"], "state":
                                     {**state, "shields": shields}}}

    def _demo_pips(self, action: str) -> None:
        parts = action.replace("v_engineering_assignment_", "").split("_")
        if parts == ["reset"]:
            self._on_pips({"weapons": 4, "engines": 6, "shields": 7})
        elif len(parts) == 2:
            name = "engines" if parts[0] == "engine" else parts[0]
            now = self._pips.get(name, 0)
            most = min(DEMO_ROOM[name], now + self._output["left"])
            self._on_pips({**self._pips, name: {
                "increase": min(most, now + 1), "decrease": max(0, now - 1),
                "min": 0, "max": most}[parts[1]]})
        self._on_output({"left": DEMO_OUTPUT - sum(self._pips.values()),
                         "total": DEMO_OUTPUT})

    def _profile_stamp(self) -> float:
        try:
            return self._profile.stat().st_mtime if self._profile else 0.0
        except OSError:
            return 0.0

    def _reload_keys(self) -> None:
        """Pick up bindings changed in the game while this app is open."""
        stamp = self._profile_stamp()
        if stamp and stamp != self._profile_time:
            self._profile_time = stamp
            self.keys = Keybinds(self._profile)
            self.keysChanged.emit()
        owned = self._book.owned_stamp()
        if owned != self._owned_time:   # the overlay recorded a blueprint
            self._owned_time = owned
            self._facts.clear()

    @Property("QVariantList", notify=keysChanged)
    def pressedKeys(self):
        """The bindings this app presses, and the key each one has now."""
        steps = {"weapons": "weapons", "engine": "engines",
                 "shields": "shields"}
        rows = [(f"Power {word} {sign}",
                 f"v_engineering_assignment_{part}_{way}")
                for part, word in steps.items()
                for sign, way in (("−", "decrease"), ("+", "increase"))]
        rows += [("Shields even" if side == "even" else f"Shields {side}",
                  action) for side, action in SHIELDS.items()]
        return [{"label": label, "key": pretty(self.keys.keyboard(action))}
                for label, action in rows]

    @Slot(str, str)
    def _on_done(self, action: str, result: str) -> None:
        good = result == "ok"
        self.toast.emit(self.keys.label(action) if good else result, good)

    @Slot(str, result=bool)
    def isDangerous(self, action: str) -> bool:
        return action in DANGEROUS

    @Slot(str, result=str)
    def label(self, action: str) -> str:
        return self.keys.label(action)

    # -- tabs and settings ---------------------------------------------
    @Property(str, notify=tabChanged)
    def tab(self):
        return self._tab

    @Slot(str)
    def setTab(self, tab: str) -> None:
        """A tab the player tapped."""
        self._switcher.picked()
        self._show(tab)

    def _show(self, tab: str) -> None:
        if tab != self._tab:
            self._tab = tab
            self.tabChanged.emit()
            if tab == "finder":
                self._open_finder()
            elif tab == "servers":
                self._servers.refresh()     # "Today" may be yesterday by now

    @Property("QVariantMap", notify=settingsChanged)
    def settings(self):
        values = {key: self.config[key] for key in
                  ("auto_switch", "key_presses", "auto_read", "mfds", "deck",
                   "screen", "alert_volume", "alert_voice",
                   "alert_windows", "ore_voice", "ship_motion",
                   "service_card", "clock_24h", "game_log",
                   "targets", "laser_counted")}
        values["alerts"] = {key: self.config["alerts"].get(key, True)
                            for key in alerts.KEYS}
        values["areas"] = {area: bool(self.config[key])
                           for area, key in AREAS.items()}
        values["paired"] = bool(self.client.passphrase)
        values["screens"] = [screen.name()
                             for screen in QGuiApplication.screens()]
        return values

    @Slot(str, "QVariant")
    def save(self, key: str, value) -> None:
        if hasattr(value, "toVariant"):
            value = value.toVariant()
        self.config.set(key, value)
        self.settingsChanged.emit()
        if key == "game_log":
            self._follow_log()
        if key == "clock_24h":
            self._servers.refresh()
        if key == "ore_voice" and value:
            self._name_ore(["Lindinium"])       # how it will sound
        if key == "screen":
            self.screenWanted.emit(value)

    @Slot()
    def pastePassphrase(self) -> None:
        """Take the passphrase the player just copied in the game."""
        clipboard = QGuiApplication.clipboard()
        text = clipboard.text().strip()
        if not text or len(text) > 128 or not (text.isascii()
                                               and text.isprintable()):
            self.toast.emit("Copy the passphrase in the game first", False)
            return
        if not self.demo:
            self.client.passphrase = text
        self.config.set("passphrase", protect(text))
        clipboard.clear()
        self.settingsChanged.emit()
        self.toast.emit("Passphrase saved. Connecting…", True)

    @Slot()
    def forgetPassphrase(self) -> None:
        self.client.passphrase = ""
        self.config.set("passphrase", "")
        self.settingsChanged.emit()

    @Slot(int, int)
    def turnMfd(self, index: int, step: int) -> None:
        pages = ["status", "power", "config", "weapons", "travel", "systems",
                 "contract"]
        shown = list(self.config["mfds"])
        at = pages.index(shown[index]) if shown[index] in pages else 0
        shown[index] = pages[(at + step) % len(pages)]
        self.save("mfds", shown)

    @Slot(str)
    def toggleDeck(self, action: str) -> None:
        deck = list(self.config["deck"])
        if action in deck:
            deck.remove(action)
        elif len(deck) >= 15:
            self.toast.emit("The button deck is full (15)", False)
            return
        else:
            deck.append(action)
        self.save("deck", deck)

    @Slot(str)
    def pickRegion(self, area: str) -> None:
        self.regionWanted.emit(area)

    def set_region(self, area: str, region: dict) -> None:
        self.reader.regions = {**self.reader.regions, area: region}
        self.config.set("auto_read", True)
        self.save(AREAS[area], region)

    @Slot(bool)
    def wantFocus(self, wanted: bool) -> None:
        self.focusWanted.emit(wanted)

    @Slot()
    def quit(self) -> None:
        self.quitWanted.emit()

    # -- keybinds ------------------------------------------------------
    @Property("QVariantList", constant=True)
    def keyGroups(self):
        return [{"name": group["name"], "label": group["label"]}
                for group in self.keys.groups]

    @Slot(str, str, result="QVariantList")
    def keyRows(self, group: str, text: str):
        return self.keys.search(group, text)

    @Property(QObject, constant=True)
    def hauling(self):
        return self._hauling

    @Property(QObject, constant=True)
    def servers(self):
        return self._servers

    @Property(QObject, constant=True)
    def notes(self):
        return self._notes

    @Property(int, notify=fpsChanged)
    def fps(self):
        """What the game's monitor gets, generated frames too; 0: unknown."""
        return self._fps

    def _count_frames(self) -> None:
        shown = self._frames.rate(game_monitor())
        # Never less than the game says it draws: then it was not counted.
        drawn = self.game.get("debug", {}).get("fps", 0)
        fps = round(shown) if shown >= drawn * .97 else 0
        if fps != self._fps:
            self._fps = fps
            self.fpsChanged.emit()

    @Property(QObject, constant=True)
    def book(self):
        return self._book

    # -- mining --------------------------------------------------------
    @Property("QVariantMap", notify=scanChanged)
    def scan(self):
        return self._scan

    @Slot(str)
    def toggleTarget(self, ore: str) -> None:
        targets = self.config["targets"]
        self.save("targets", [name for name in targets if name != ore]
                  if ore in targets else [*targets, ore])

    # -- can this rock be broken? --------------------------------------
    def _on_rock(self, rock: dict) -> None:
        if rock["mass"] != self._rock.get("mass"):
            self._gadget = ""               # another rock
        self._rock = rock
        self.rockChanged.emit()

    @Property("QVariantMap", notify=rockChanged)
    def rock(self):
        return self._rock

    @Property("QVariantMap", notify=rockChanged)
    def advice(self):
        return rocks.advise(self._rock, self.config["laser"], self._gadget,
                            self.config["laser_counted"],
                            self.config["crafted"])

    @Property("QVariantMap", notify=rockChanged)
    def laser(self):
        setup = rocks.clean_setup(self.config["laser"])
        slots = next(row["slots"] for row in rocks.tables()["lasers"]
                     if row["name"] == setup["name"])
        return {**setup, "slots": slots}

    @Property("QVariantList", constant=True)
    def lasers(self):
        return rocks.tables()["lasers"]

    @Property("QVariantList", constant=True)
    def modules(self):
        return rocks.tables()["modules"]

    @Property("QVariantList", constant=True)
    def gadgets(self):
        return rocks.tables()["gadgets"]

    @Property(str, notify=rockChanged)
    def gadget(self):
        return self._gadget

    @Slot(str)
    def setGadget(self, name: str) -> None:
        self._gadget = "" if name == self._gadget else name
        self.rockChanged.emit()

    def _save_laser(self, **change) -> None:
        self.save("laser", rocks.clean_setup({**self.config["laser"],
                                              **change}))
        self.rockChanged.emit()

    @Slot(str)
    def setLaser(self, name: str) -> None:
        self._save_laser(name=name)

    @Property("QVariantMap", notify=rockChanged)
    def crafted(self):
        return rocks.clean_crafted(self.config["crafted"])

    @Slot(str, int)
    def setCrafted(self, name: str, percent: int) -> None:
        """How much power crafting gave this laser, in percent."""
        self.save("crafted", rocks.clean_crafted(
            {**self.crafted, name: percent}))
        self.rockChanged.emit()

    @Slot()
    def stepLasers(self) -> None:
        self._save_laser(count=self.laser["count"] % rocks.MAX_LASERS + 1)

    @Slot(str)
    def toggleModule(self, name: str) -> None:
        setup = self.laser
        fitted = list(setup["modules"])
        if name in fitted:
            fitted.remove(name)
        elif len(fitted) < setup["slots"]:
            fitted.append(name)
        else:
            self.toast.emit(f"{setup['name']} has {setup['slots']} module "
                            f"slot{'s' * (setup['slots'] != 1)}", False)
            return
        self._save_laser(modules=fitted)

    @Slot()
    def toggleCounted(self) -> None:
        self.save("laser_counted", not self.config["laser_counted"])
        self.rockChanged.emit()

    @Property("QVariantList", constant=True)
    def ores(self):
        return mininginfo.ore_table(self.data)

    @Slot(int)
    def lookUp(self, value: int) -> None:
        self._scan = mininginfo.lookup(self.data, value)
        self.scanChanged.emit()
        if self._scan.get("ore"):
            self.showOre(self._scan["ore"])

    @Property(str, notify=placesChanged)
    def ore(self):
        return self._ore

    @Slot(str)
    def showOre(self, ore: str) -> None:
        self._ore = ore
        self.placesChanged.emit()
        if self.demo or (self._loader is not None
                         and self._loader.isRunning()):
            return
        found = self.live.find(ore)
        if (self.live.needs_index() or found is None
                or self.live.needs_detail(found)):
            self._load(ore)

    def _load(self, ore: str, again: bool = False) -> None:
        if self.demo or (self._loader is not None
                         and self._loader.isRunning()):
            return
        self._loader = _OreLoader(self.live, ore, self, again)
        self._loader.finished.connect(self._on_loaded)
        self._loader.start()
        self.placesChanged.emit()

    def _on_loaded(self) -> None:
        self.finderChanged.emit()
        self.placesChanged.emit()
        if self._loader.ore != self._ore:   # another ore was picked meanwhile
            self.showOre(self._ore)
        elif self._tab == "finder":
            self._first_ore()

    def _open_finder(self) -> None:
        self._first_ore()
        if self.live.needs_index():
            self._load(self._ore)

    def _first_ore(self) -> None:
        """The dearest ore, so the tab never opens on an empty page."""
        if not self._ore and self.live.ores:
            self.showOre(self.live.ores[0].name)

    @Slot()
    def refreshOres(self) -> None:
        self._load(self._ore, True)

    @Property("QVariantList", notify=finderChanged)
    def finderRows(self):
        return mininginfo.finder_rows(self.live)

    @Property("QVariantMap", notify=placesChanged)
    def finder(self):
        """The chosen ore, and how fresh the list is."""
        busy = self._loader is not None and self._loader.isRunning()
        state = ("SYNCING" if busy else "OFFLINE" if self.live.error
                 else "LIVE" if self.live.loaded else "NO DATA")
        source = " · ".join(bit for bit in (
            "scminer.rocks", self.live.patch and f"patch {self.live.patch}",
            self.live.synced_text().lower()) if bit)
        return {"state": state, "source": source,
                **mininginfo.finder_detail(self.live, self._ore)}

