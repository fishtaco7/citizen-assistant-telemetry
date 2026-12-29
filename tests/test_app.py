"""The whole app against a made-up game that speaks the real protocol."""
import ctypes
import os
import sys
import tempfile
import time
import unittest
from ctypes import wintypes
from unittest import mock
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")

from shiboken6 import VoidPtr  # noqa: E402
from PySide6.QtCore import QByteArray, QObject, QPoint, QPointF, Qt, qInstallMessageHandler  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import cockpit.main as main  # noqa: E402
from cockpit import rules, updater
from cockpit.bridge import SHIELDS, Bridge  # noqa: E402
from cockpit.client import TelemetryClient  # noqa: E402
from cockpit.config import Config  # noqa: E402
from cockpit.keybinds import Keybinds  # noqa: E402
from cockpit.orefinder import Hotspot, LiveData, Ore, Refinery  # noqa: E402
from cockpit.shipview import ShipView  # noqa: E402
from cockpit.touch import CAPTURE_LOST, DOWN, UP, UPDATE  # noqa: E402
from cockpit.simulator import PASSPHRASE, Simulator  # noqa: E402

LIMITER = "v_ifcs_speed_limiter_toggle"
app = QApplication.instance() or QApplication([])


def wait(check, seconds=6.0):
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        app.processEvents()
        if check():
            return True
        time.sleep(0.01)
    return False


class ClientTests(unittest.TestCase):
    def test_wrong_passphrase_is_reported_and_can_be_corrected(self):
        game = Simulator("foot")
        client = TelemetryClient(game.address, "wrong")
        client.start()
        try:
            self.assertTrue(wait(lambda: client.status == "passphrase"))
            self.assertEqual(client.frame, {})
            client.passphrase = PASSPHRASE
            self.assertTrue(wait(lambda: client.status == "live"))
        finally:
            client.stop()
            game.stop()

    def test_reconnects_after_the_game_restarts(self):
        game = Simulator("flight")
        port = int(game.address.rsplit(":", 1)[1])
        client = TelemetryClient(game.address, PASSPHRASE)
        client.start()
        try:
            self.assertTrue(wait(lambda: client.frame))
            game.stop()
            self.assertTrue(wait(lambda: client.status == "waiting"))
            self.assertEqual(client.frame, {})
            game = Simulator("flight", port)
            self.assertTrue(wait(lambda: client.frame, 12))
        finally:
            client.stop()
            game.stop()


class AppTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.messages = []
        qInstallMessageHandler(lambda _t, _c, text: self.messages.append(text))
        self.game = Simulator("flight")
        self.config = Config(Path(self.folder.name) / "config.json")
        self.bridge = Bridge(self.config, self.game.address, PASSPHRASE,
                             Keybinds())
        self.window = main.Window(self.bridge)
        self.window.resize(2560, 720)
        self.window.show()
        self.window.rootObject().setProperty("setupOpen", False)
        self.toasts = []
        self.bridge.toast.connect(lambda text, good:
                                  self.toasts.append((text, good)))
        self.assertTrue(wait(lambda: self.bridge.vehicle
                             and self.bridge.canAct))
        QTest.qWait(100)

    def tearDown(self):
        self.window.close()
        self.window.deleteLater()
        self.bridge.close()
        self.game.stop()
        qInstallMessageHandler(None)
        self.folder.cleanup()

    def press(self, x, y, hold=0):
        point = QPoint(x, y)
        left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(self.window, left, none, point)
        QTest.qWait(hold)
        QTest.mouseRelease(self.window, left, none, point)
        QTest.qWait(150)

    def names(self):
        return [name for name, _hold in self.game.sent]

    def test_a_finger_works_like_a_tap_without_the_mouse(self):
        self.bridge.setTab("mining")
        QTest.qWait(200)
        self.bridge.reader.rockRead.emit(
            {"mass": 7000.0, "resistance": 36.0, "instability": 214.0})
        feed = self.window._touch.feed
        chip = self.item("gadget-OptiMax")
        place = chip.mapToScene(QPointF(chip.width() / 2, chip.height() / 2))
        # Taken back by Windows, or another finger: nothing is pressed.
        feed(DOWN, 1, place)
        feed(CAPTURE_LOST, 1, place)
        self.assertFalse(feed(UP, 2, place))
        self.assertEqual(self.bridge.gadget, "")
        feed(DOWN, 1, place)
        feed(DOWN, 2, QPointF(5, 5))
        feed(UP, 1, place)
        self.assertEqual(self.bridge.gadget, "OptiMax")

    def test_the_cross_closes_the_settings_first_and_then_the_app(self):
        root, quits = self.window.rootObject(), []
        self.bridge.quitWanted.connect(lambda: quits.append(1))
        cross = self.item("closeButton")
        at = cross.mapToScene(QPointF(cross.width() / 2, cross.height() / 2))
        feed = self.window._touch.feed

        def touch(seconds):
            feed(DOWN, 1, at)
            QTest.qWait(int(seconds * 1000))
            feed(UP, 1, at)
            QTest.qWait(50)

        for seconds in (1.0, 0.05):             # held, and only tapped
            root.setProperty("setupOpen", True)
            touch(seconds)
            self.assertFalse(root.property("setupOpen"))
            self.assertEqual(quits, [])
        touch(0.05)
        self.assertEqual((quits, self.toasts[-1][0]), ([], "Hold to close"))
        touch(1.0)
        self.assertEqual(quits, [1])

    def test_a_hold_counts_while_the_screen_draws_slowly(self):
        quits = []
        self.bridge.quitWanted.connect(lambda: quits.append(1))
        cross = self.item("closeButton")
        at = cross.mapToScene(QPointF(cross.width() / 2, cross.height() / 2))
        self.window._touch.feed(DOWN, 1, at)
        time.sleep(0.9)                         # no frame is drawn meanwhile
        self.assertEqual(quits, [])
        self.window._touch.feed(UP, 1, at)
        QTest.qWait(50)
        self.assertEqual(quits, [1])

    def test_a_finger_scrolls_a_list(self):
        self.bridge.setTab("mining")
        QTest.qWait(300)
        lists = [item for item in self.window.rootObject().findChildren(QObject)
                 if item.inherits("QQuickListView") and item.isVisible()
                 and item.property("contentHeight") > item.height() + 200]
        ores = lists[0]
        at = ores.mapToScene(QPointF(ores.width() / 2, ores.height() - 20))
        feed = self.window._touch.feed
        feed(DOWN, 1, at)
        for step in range(1, 11):
            QTest.qWait(10)
            feed(UPDATE, 1, at - QPointF(0, step * 12))
        feed(UP, 1, at - QPointF(0, 120))
        self.assertTrue(wait(lambda: ores.property("contentY") > 50))

    def test_tap_sends_one_action_and_danger_needs_a_hold(self):
        self.bridge.setTab("mfd")
        QTest.qWait(150)
        self.tap("ifcs_speed_limiter")
        self.assertTrue(wait(lambda: self.names() == [LIMITER]))
        self.bridge.setTab("flight")
        QTest.qWait(150)
        self.press(1918, 228)                      # SHIELDS, a brush
        self.assertEqual(self.names(), [LIMITER])
        self.press(1918, 228, hold=1000)
        self.assertTrue(wait(lambda: self.names() ==
                             [LIMITER, "v_power_toggle_shields"]))
        self.assertTrue(wait(lambda: self.bridge.vehicle["power"]
                             ["shield_generators"] is False))

    def test_power_steps_press_the_players_own_key(self):
        pressed = []
        self.bridge.demo = False
        self.bridge.sender.press = (lambda keys, hold:
                                    pressed.append((keys, hold)) or "ok")
        self.press(1486, 451)                      # weapons +, still off
        self.assertEqual(pressed, [])
        self.assertIn("Settings", self.toasts[-1][0])
        self.bridge.save("key_presses", True)
        for x, y in ((1486, 451), (1365, 451), (1486, 527)):
            self.press(x, y)
        self.assertTrue(wait(lambda: len(pressed) == 3))
        self.assertEqual(pressed, [("f5", False), ("f5+lalt", False),
                                   ("f5", True)])
        self.assertEqual(self.game.sent, [])

    def settle(self):
        """Lists prepare rows ahead; leaving before that logs a message."""
        rows = self.window.engine().incubationController()
        self.assertTrue(wait(lambda: rows.incubatingObjectCount() == 0))

    def test_every_tab_and_page_loads_without_a_complaint(self):
        tabs = ("flight", "foot", "mfd", "mining", "finder", "hauling",
                "blueprints", "notes", "keys", "servers")
        for tab in tabs:
            self.bridge.setTab(tab)
            QTest.qWait(120)
            self.settle()
        self.window.rootObject().setProperty("setupOpen", True)
        settings = self.window.rootObject().findChild(QObject, "settings")
        for page in ("game", "alerts", "display", "controls", "reading",
                     "about"):
            settings.setProperty("page", page)
            QTest.qWait(60)
        self.window.rootObject().setProperty("setupOpen", False)
        self.bridge.setTab("mfd")
        for _ in range(7):
            for slot in range(4):
                self.bridge.turnMfd(slot, 1)
            QTest.qWait(60)
        self.game.stop()                            # and with no data at all
        self.assertTrue(wait(lambda: self.bridge.status == "waiting"))
        for tab in tabs:
            self.bridge.setTab(tab)
            QTest.qWait(80)
            self.settle()
        complaints = [text for text in self.messages if ".qml" in text]
        self.assertEqual(complaints, [])

    def test_ore_finder_filters_and_shows_the_chosen_ore(self):
        live = self.bridge.live = LiveData(Path(self.folder.name) / "ores")
        live.ores = [
            Ore("gold", "Gold", "Ship", 33000, 3585, hotspots=[
                Hotspot(1, "Pyro V-a (Ignis)", "Pyro", "Moon", 18.0)],
                refineries=[Refinery("Levski (Nyx)", 5)], vessel="Prospector",
                notes=["Extreme Heat Warning: hot.", "Refinery Yield Bonus: x"]),
            Ore("iron", "Iron", "Ship", 3400, 4270,
                top=Hotspot(1, "Pyro V-c", "Adir) (Pyro", "", 43.5)),
            Ore("beradom", "Beradom", "ROC", None, 4000),
            Ore("hadanite", "Hadanite", "FPS", None, 3000)]
        live._sort()
        self.bridge.finderChanged.emit()
        self.bridge.setTab("finder")
        QTest.qWait(200)
        ores = self.item("finderList")
        self.assertEqual(ores.property("count"), 4)
        self.assertEqual(self.bridge.finderRows[1]["top"],
                         "Pyro V-c (Adir), Pyro · 43.5%")
        for chip, count in (("ROC", 1), ("FPS", 1), ("SHIP", 2), ("NYX I", 1),
                            ("ALL", 4)):
            self.tap("find-" + chip)
            self.assertEqual(ores.property("count"), count, chip)
        self.tap("ore-gold")
        found = self.bridge.finder
        self.assertEqual((found["name"], len(found["spots"]),
                          found["refineries"][0]["bonus"], found["warnings"]),
                         ("Gold", 1, 5, ["Extreme Heat Warning: hot."]))
        self.assertTrue(found["nyx"])
        self.assertEqual(self.item("finderSpots").property("count"), 1)
        self.item("finderSearch").setProperty("text", "adir")
        QTest.qWait(50)
        self.assertEqual(ores.property("count"), 1)
        self.tap("finderClear")
        self.assertEqual(ores.property("count"), 4)

    def test_ore_finder_loads_the_list_and_says_when_it_cannot(self):
        live = self.bridge.live = LiveData(Path(self.folder.name) / "ores")
        self.bridge.demo, self.bridge._ore = False, ""
        with mock.patch("cockpit.orefinder._fetch", side_effect=OSError("no")):
            self.bridge.setTab("finder")
            self.assertTrue(wait(lambda:
                                 self.bridge.finder["state"] == "OFFLINE"))

        def index():
            live.ores, live.index_at = [Ore("gold", "Gold", "Ship")], time.time()
            live.error = ""
            live._sort()

        def detail(_slug):
            live.ores[0].hotspots = [Hotspot(1, "Aberdeen")]
            live.ores[0].detail_at = time.time()

        with mock.patch.object(live, "fetch_index", index), \
                mock.patch.object(live, "fetch_detail", detail):
            self.bridge.refreshOres()
            self.assertTrue(wait(lambda: self.bridge.finder.get("spots")))
        self.assertEqual((self.bridge.finder["state"], self.bridge.ore),
                         ("LIVE", "Gold"))

    def test_closing_the_window_ends_the_app(self):
        ended = []
        self.bridge.quitWanted.connect(lambda: ended.append(True))
        self.window.close()
        self.assertEqual(ended, [True])

    def test_hauling_lists_and_filters(self):
        self.bridge.setTab("hauling")
        book = self.bridge.hauling
        self.assertTrue(wait(lambda: len(book.routes) == 8))
        self.assertEqual(book.detail["title"], book.routes[0]["ware"])
        self.tap("hold-32")
        self.assertTrue(wait(lambda: "32 SCU" in book.routes[0]["facts"]))
        self.tap("only-light")
        self.assertTrue(wait(lambda: len(book.routes) < 8))
        self.tap("rank-TRAINEE")
        self.assertTrue(wait(lambda: {job["rank"] for job in book.contracts}
                             == {"TRAINEE"}))
        book.show("job", book.contracts[0]["id"])
        self.assertEqual(book.detail["kind"], "job")
        self.tap("haulNote")
        self.assertIn(book.contracts[0]["title"], self.bridge.notes.text)
        again = Config(self.config.path)
        self.assertEqual((again["hauling"]["hold"], again["hauling"]["rank"]),
                         (32, "TRAINEE"))

    @unittest.skipUnless(sys.platform == "win32", "Windows messages")
    def test_a_touch_leaves_the_game_in_front(self):
        def tell(what, word=0):
            msg = wintypes.MSG(None, what, word, 0)
            return self.window.nativeEvent(
                QByteArray(b"windows_generic_MSG"),
                VoidPtr(ctypes.addressof(msg)))
        game, own, raised = 4242, int(self.window.winId()), []
        self.window._second = True
        with mock.patch.object(main, "other_front", lambda: game), \
                mock.patch.object(main, "front", lambda: at[0]), \
                mock.patch.object(main, "bring_front", raised.append):
            at = [game]
            for ask in (main.MOUSE_ACTIVATE, main.POINTER_ACTIVATE):
                self.assertEqual(tell(ask), (True, main.STAY_BEHIND))
            tell(main.ACTIVATE, 1)              # but the game is in front
            QTest.qWait(30)
            self.assertEqual(raised, [])
            at[0] = own                         # it got there all the same
            tell(main.ACTIVATE, 1)
            self.assertTrue(wait(lambda: raised == [game]))
            self.window.keep_game_focus(False)  # typing needs it in front
            self.assertNotEqual(tell(main.MOUSE_ACTIVATE),
                                (True, main.STAY_BEHIND))
            tell(main.ACTIVATE, 1)
            QTest.qWait(30)
            self.assertEqual(raised, [game])
            self.window.keep_game_focus(True)
            self.assertEqual(raised, [game, game])

    def test_notes_are_typed_and_the_keyboard_goes_back(self):
        focus = []
        self.bridge.focusWanted.connect(focus.append)
        self.bridge.setTab("notes")
        QTest.qWait(150)
        self.window.requestActivate()
        self.tap("notesText")
        self.assertTrue(focus and focus[-1])
        for letter in "hello":
            QTest.keyClick(self.window, letter)
        self.assertIn("hello", self.bridge.notes.text)
        self.tap("noteDone")
        self.assertFalse(focus[-1])
        self.tap("notePlace")
        self.assertIn("Western Expanse", self.bridge.notes.text)
        self.tap("notesText")
        self.bridge.setTab("flight")                # leaving it is enough
        self.assertTrue(wait(lambda: not focus[-1]))

    def test_choices_are_remembered(self):
        self.bridge.turnMfd(0, 1)
        self.bridge.toggleDeck("v_lights")
        self.bridge.set_region("pips", {"left": 1, "top": 2, "width": 90,
                                        "height": 60})
        again = Config(self.config.path)
        for key in ("mfds", "deck", "pips_region"):
            self.assertEqual(again[key], self.config[key])
        self.assertTrue(again["auto_read"])

    def test_touching_a_shield_wall_presses_that_sides_key(self):
        pressed = []
        self.bridge.demo = False
        self.bridge.save("key_presses", True)
        self.bridge.sender.press = (lambda keys, hold:
                                    pressed.append(keys) or "ok")
        ship = self.window.rootObject().findChildren(ShipView)[0]
        spot = {side: ship.mapToScene(ship.labelAt(side)).toPoint()
                for side in ("front", "back", "left", "right")}
        self.press(spot["left"].x(), spot["left"].y())
        self.assertEqual(pressed, [])               # no key in the game yet
        self.assertIn("left", self.toasts[-1][0])
        for side, action in SHIELDS.items():
            self.bridge.keys._by_action[action]["keyboard"] = [side]
        for point in spot.values():
            self.press(point.x(), point.y())
        self.assertTrue(wait(lambda: len(pressed) == 4))
        self.assertEqual(pressed, list(spot))
        self.assertEqual(self.game.sent, [])

    def item(self, name):
        """Like findChild, but over what is drawn: list rows included."""
        queue = [self.window.rootObject()]
        while queue:
            item = queue.pop()
            if item.objectName() == name:
                return item
            queue += item.childItems()

    def tap(self, name):
        item = self.item(name)
        point = item.mapToScene(QPointF(item.width() / 2, item.height() / 2))
        self.press(round(point.x()), round(point.y()))

    def test_missile_light_raises_the_banner_and_a_touch_silences_it(self):
        played = []
        self.bridge.sounder.play = lambda key, *rest: played.append(
            (key, *rest))
        self.game.warnings["misl"] = 4
        self.assertTrue(wait(lambda: self.bridge.alert.get("key") == "lock"))
        self.game.warnings["misl"] = 6
        self.assertTrue(wait(lambda: self.bridge.alert.get("key")
                             == "missile"))
        self.assertFalse(self.bridge.alert["test"])
        self.assertEqual(played, [("lock", 0.6, "Missile lock", False),
                                  ("missile", 0.6, "Incoming missile",
                                   False)])
        self.press(1280, 150)
        self.assertEqual(self.bridge.alert, {})
        QTest.qWait(300)
        self.assertEqual(len(played), 2)
        self.assertEqual(self.game.sent, [])

    def test_finished_refinery_orders_raise_the_banner(self):
        played = []
        self.bridge.sounder.play = lambda key, *rest: played.append(
            (key, *rest))
        events = self.bridge._game_log.events
        events.append((time.time() - 3600, "Refinery order complete: Old",
                       "refinery"))
        QTest.qWait(300)
        self.assertEqual(self.bridge.alert, {})
        for place in ("Levski", "Ruin Station"):
            events.append((time.time(), f"Refinery order complete: {place}",
                           "refinery"))
        self.assertTrue(wait(lambda: self.bridge.alert.get("detail")
                             == "Levski, Ruin Station"))
        self.assertEqual(played, [("refinery", 0.6,
                                   "Refinery order complete", False)])
        self.press(1280, 150)
        QTest.qWait(300)
        self.assertEqual(self.bridge.alert, {})
        self.assertIn("Refinery order complete: Levski",
                      [line["text"] for line in self.bridge.log])
        self.bridge.setAlert("refinery", False)
        events.append((time.time(), "Refinery order complete: Levski",
                       "refinery"))
        QTest.qWait(300)
        self.assertEqual(self.bridge.alert, {})

    def test_open_doors_raise_a_reminder_that_can_close_them(self):
        self.game.doors_open = True
        self.assertTrue(wait(lambda: self.bridge.alert.get("key") == "doors"))
        self.assertEqual(self.item("statusLine").property("text"),
                         "DOORS OPEN")
        self.tap("closeDoors")
        self.assertTrue(wait(lambda: self.game.sent))
        self.assertEqual(self.game.sent[0][0], "v_close_all_doors")
        self.assertFalse(self.game.doors_open)
        QTest.qWait(300)
        self.assertEqual(self.bridge.alert, {})
        self.bridge.testAlert("doors")
        self.assertTrue(wait(lambda: self.bridge.alert.get("test")))
        self.tap("closeDoors")
        QTest.qWait(200)
        self.assertEqual(len(self.game.sent), 1)    # a test presses nothing

    def test_contracts_show_pay_and_lead_to_the_blueprint(self):
        self.bridge.setTab("foot")
        QTest.qWait(200)
        self.assertEqual(self.item("pay-0").property("text"), "68,250 aUEC")
        first = self.bridge.contracts[0]["blueprints"][0]["name"]
        self.tap("drop-0-0")
        self.assertEqual(self.bridge.tab, "blueprints")
        self.assertEqual(self.bridge.book.recipe["name"], first)

    def test_shields_are_hidden_in_navigation_mode_while_off(self):
        self.assertTrue(wait(lambda: self.bridge.tab == "flight"))
        QTest.qWait(300)
        self.settle()
        self.assertIsNotNone(self.item("ship-shields"))
        self.game.on["nav"] = True          # still up: still shown
        QTest.qWait(500)
        self.settle()
        self.assertIsNotNone(self.item("ship-shields"))
        self.game.on["shields"] = False
        self.assertTrue(wait(lambda: self.bridge.vehicle["power"].get(
            "shield_generators") is False or not self.bridge.vehicle[
                "shields"].get("level")))
        QTest.qWait(300)
        self.settle()
        self.assertIsNone(self.item("ship-shields"))
        self.assertIsNotNone(self.item("ship-health"))
        self.game.on["nav"] = False         # off in a fight: shown again
        QTest.qWait(500)
        self.settle()
        self.assertIsNotNone(self.item("ship-shields"))

    def test_the_main_menu_opens_the_servers(self):
        self.assertTrue(wait(lambda: self.bridge.tab == "flight"))
        frame = {"game": {"state": "GAME_STATE_FRONT_END"}}
        self.game.stop()
        self.assertTrue(wait(lambda: not self.bridge.client.frame, 8))
        self.bridge.client.stop()
        self.bridge.client.frame = frame
        self.assertTrue(wait(lambda: self.bridge.tab == "servers"))
        QTest.qWait(200)
        self.settle()
        self.assertEqual(self.item("lastServer").property("text"),
                         "independent_clouds")
        self.assertEqual(self.item("lastName").property("text"),
                         "pub_use1b_13459838_090")
        self.assertEqual(self.bridge.servers.rows[0]["stay"], "You are here")
        self.assertEqual(self.bridge.servers.often[0]["number"], "240")

    def test_the_server_name_comes_from_the_games_data(self):
        told = []
        self.bridge.servers.told = lambda *words: told.append(words)
        self.bridge.client.stop()
        for debug in ({"shard_id": "a_1", "shard_name": "brave_example "},
                      {"shard_id": "a_1"}):
            self.bridge.client.frame = {"game": {"debug": debug}}
            self.bridge.refresh()
        self.assertEqual(told[-2:], [("a_1", "brave_example"), ("a_1", "")])

    def test_a_scanned_rock_is_named_aloud(self):
        said = []
        self.bridge.sounder.name = lambda names, *_rest: said.append(names)
        self.bridge.reader.scanned.emit(3400)           # in a Hornet
        self.assertEqual(self.bridge.scan["name"], "Lindinium")
        self.assertEqual(said, [])
        self.game.scene = "mining"
        self.assertTrue(wait(lambda: rules.in_miner(self.bridge.client.frame)))
        self.bridge.reader.scanned.emit(3400)
        self.bridge.reader.scanned.emit(16000)
        self.assertEqual(said, [["Lindinium"],
                                ["Debris", "Savrilium", "ROC deposit"]])
        self.bridge.lookUp(4270)                    # typed by hand
        self.bridge.setTab("mining")
        QTest.qWait(200)
        self.tap("oreVoice")
        self.assertFalse(self.config["ore_voice"])
        self.bridge.reader.scanned.emit(4270)
        self.assertEqual(self.bridge.scan["name"], "Iron")
        self.assertEqual(len(said), 2)
        self.tap("settingsButton")
        self.tap("page-alerts")
        self.tap("choice-ore_voice")
        self.assertTrue(self.config["ore_voice"])
        self.assertEqual(said.pop(), ["Lindinium"])     # a sample
        self.game.warnings["misl"] = 6
        self.assertTrue(wait(lambda: self.bridge.alert.get("red")))
        self.bridge.reader.scanned.emit(3400)
        self.assertEqual(len(said), 2)

    def test_alert_settings(self):
        self.tap("settingsButton")
        self.tap("page-display")
        self.tap("page-alerts")
        self.tap("test-hull")
        self.assertTrue(wait(lambda: self.bridge.alert.get("test")))
        self.bridge.silenceAlert()
        self.tap("volume-more")
        self.assertEqual(self.config["alert_volume"], 0.61)
        self.tap("volume-less")
        self.tap("volume-drag")
        self.assertEqual(self.config["alert_volume"], 0.5)
        self.tap("voice-windows")
        self.assertTrue(self.config["alert_windows"])
        self.tap("voice-own")
        self.assertFalse(self.config["alert_windows"])
        self.tap("alert-missile")
        self.assertFalse(self.bridge.settings["alerts"]["missile"])
        self.game.warnings["misl"] = 6
        QTest.qWait(400)
        self.assertEqual(self.bridge.alert, {})

    def test_service_panel_only_on_the_ground(self):
        panel = self.item("servicePanel")
        self.assertFalse(panel.isVisible())
        self.game.scene = "landed"
        self.assertTrue(wait(panel.isVisible))
        QTest.qWait(200)
        self.tap("services")
        self.assertTrue(wait(lambda: self.names() == ["mobiglas"]))
        self.bridge.save("service_card", False)
        self.assertFalse(panel.isVisible())

    def test_blueprints_search_contracts_and_calculator(self):
        self.bridge.setTab("blueprints")
        QTest.qWait(150)
        book = self.bridge.book
        everything = len(book.rows)
        self.assertGreater(everything, 800)
        self.item("blueprintSearch").setProperty("text", "omnisky xviii")
        QTest.qWait(100)
        self.assertEqual([row["name"] for row in book.rows],
                         ["Omnisky XVIII Cannon"])
        self.press(400, 200)                        # the only row
        self.assertEqual(book.recipe["name"], "Omnisky XVIII Cannon")
        self.assertTrue(book.recipe["contracts"][0]["title"])
        self.tap("all-1000")
        self.assertEqual({stat["name"]: stat["value"]
                          for stat in book.recipe["stats"]},
                         {"Integrity": "+10.00%", "Impact Force": "+10.25%"})
        self.tap("quality-0")                       # the middle of the track
        self.assertLess(book.recipe["materials"][0]["quality"], 700)
        self.assertEqual(book.recipe["materials"][1]["quality"], 1000)
        self.bridge.setTab("mining")                # it is kept meanwhile
        QTest.qWait(80)
        self.bridge.setTab("blueprints")
        QTest.qWait(100)
        self.assertEqual(self.item("blueprintSearch").property("text"),
                         "omnisky xviii")
        self.assertEqual(book.recipe["materials"][1]["quality"], 1000)
        self.tap("blueprintClear")
        self.assertEqual(len(book.rows), everything)
        self.tap("blueprintsOwned")
        self.assertTrue(book.mine)
        self.assertTrue(all(row["owned"] for row in book.rows))
        self.tap("blueprintsOwned")
        self.assertEqual((book.mine, len(book.rows)), (False, everything))

    def test_the_rock_calculator_lists_what_is_inside(self):
        self.bridge.setTab("mining")
        QTest.qWait(300)
        parts = self.item("rockParts")
        self.assertEqual(parts.property("count"), 3)
        self.assertEqual(self.item("rockTotal").property("text"), "3.04 SCU")
        self.tap("gadget-OptiMax")
        self.bridge.reader.rockRead.emit(dict(self.bridge.rock))
        self.assertEqual(self.bridge.gadget, "OptiMax")     # the same rock
        self.bridge.reader.rockRead.emit(
            {"mass": 7000.0, "resistance": 36.0, "instability": 214.0})
        self.assertEqual((parts.property("count"), self.bridge.gadget), (0, ""))

    def test_contracts_show_on_flight(self):
        panel = self.item("flightContracts")
        self.assertTrue(wait(panel.isVisible))
        titles = [job["title"] for job in self.bridge.contracts]
        self.assertEqual(titles, ["Junior Haul: Ore for Levski",
                                  "Remove Hostile Forces"])
        self.assertTrue(self.bridge.contracts[0]["tracked"])
        self.assertEqual(self.bridge.contracts[0]["goals"][-1]["text"],
                         "Deliver 3/5 boxes to Levski")
        self.bridge.client.contract = {}
        self.bridge._game_log = None
        self.assertTrue(wait(lambda: not self.bridge.contracts))
        self.assertTrue(panel.isVisible())          # "No active contract"

    def test_on_foot_shows_what_you_carry_and_your_injuries(self):
        self.bridge.setTab("foot")
        QTest.qWait(150)
        body = self.item("body")
        self.assertEqual([body.property(name) for name in
                          ("look", "hand", "slung", "hip")],
                         ["visor 3 3 2 3 3", "s71:qs", "shotgun:|",
                          "pistol:|multitool:"])
        self.assertEqual(self.bridge.personal["hand"],
                         'S71 "Purgatory Camo" Rifle')
        self.assertEqual(len(body.property("injuries")), 1)
        self.bridge.clearInjury("Left arm")
        self.assertTrue(wait(lambda: not body.property("injuries")))
        self.assertIn("Minor injury: left arm, tier 3",
                      [line["text"] for line in self.bridge.log])

    def test_holding_a_laser_sets_its_crafted_power(self):
        self.bridge.setTab("mining")
        QTest.qWait(150)
        self.tap("chooseLaser")
        tile = self.item("laser-Helix I")
        at = tile.mapToScene(QPointF(tile.width() / 2,
                                     tile.height() / 2)).toPoint()
        left, none = Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier
        QTest.mousePress(self.window, left, none, at)
        QTest.qWait(900)
        QTest.mouseRelease(self.window, left, none, at)
        power = self.item("craftedPower")
        self.assertTrue(power.isVisible())
        self.assertEqual(self.bridge.laser["name"], "Helix I")
        self.item("craftedSlider").moved.emit(20)
        self.assertEqual(power.property("text"), "+20%")
        self.assertEqual(Config(self.config.path)["crafted"], {"Helix I": 20})
        self.tap("craftedReset")
        self.assertEqual(self.bridge.crafted, {})
        self.tap("craftedDone")
        self.tap("laser-Pitman")                    # a tap only chooses
        self.assertFalse(power.isVisible())
        self.assertEqual(self.bridge.laser["name"], "Pitman")

    def test_break_advice_follows_laser_and_gadget(self):
        self.bridge.setTab("mining")
        QTest.qWait(150)
        self.bridge.reader.rockRead.emit(
            {"mass": 7000.0, "resistance": 36.0, "instability": 214.0})
        verdict = self.item("verdict")
        self.assertEqual(verdict.property("text"), "CAN'T BREAK IT")
        self.tap("gadget-OptiMax")
        self.assertEqual(verdict.property("text"), "ONLY JUST")
        self.tap("gadget-OptiMax")
        self.tap("chooseLaser")
        self.tap("laser-Helix I")
        for name in ("Rieger-C3", "Surge", "Focus"):    # it has two slots
            self.tap(f"module-{name}")
        self.assertIn("2 module slots", self.toasts[-1][0])
        self.tap("laserDone")
        self.assertEqual(verdict.property("text"), "IT BREAKS")
        self.assertEqual(Config(self.config.path)["laser"],
                         {"name": "Helix I", "count": 1,
                          "modules": ["Rieger-C3", "Surge"]})

    def test_signature_search_and_targets(self):
        self.bridge.setTab("mining")
        QTest.qWait(150)
        ores, search = self.item("oreList"), self.item("oreSearch")
        self.assertEqual(ores.property("count"), 26)
        for text, count in (("gold", 1), ("7170", 1), ("zzz", 0)):
            search.setProperty("text", text)
            self.assertEqual(ores.property("count"), count, text)
        self.tap("oreClear")
        self.assertEqual(ores.property("count"), 26)
        self.tap("show-targets")
        self.assertEqual(ores.property("count"), 0)
        self.tap("show-all")
        self.tap("star-Gold")
        self.tap("show-targets")
        self.assertEqual(ores.property("count"), 1)
        self.assertEqual(Config(self.config.path)["targets"], ["Gold"])

    def test_the_bottom_bar_names_what_needs_you(self):
        self.game.warnings = {"shld": 6, "cool": 1}
        self.assertTrue(wait(lambda: self.item("needs-shld")))
        self.assertEqual(self.item("needs-shld").property("text"), "SHIELDS")
        self.assertTrue(wait(lambda: not self.item("needs-cool")))

    def test_low_levels_flash_until_they_are_better(self):
        self.bridge.setTab("foot")
        QTest.qWait(200)
        names = ("OXYGEN", "FOOD", "WATER", "BODY", "RADIATION")
        red = lambda: [name for name in names
                       if self.item(f"stat-{name}").property("critical")]
        self.assertEqual(red(), [])
        self.game.vitals = {"oxygen": 0, "hunger": 24, "thirst": 25,
                            "body_temperature": 33}
        self.assertTrue(wait(lambda: red() == ["OXYGEN", "FOOD", "BODY"]))
        seen = set()
        self.assertTrue(wait(lambda: seen.add(
            self.item("stat-OXYGEN").property("lit")) or len(seen) == 2))
        self.assertEqual(self.item("stat-OXYGEN").property("value"), "0%")
        self.assertTrue(wait(lambda: self.bridge.alert))
        self.bridge.silenceAlert()          # the banner's words go first
        QTest.qWait(300)
        self.assertEqual(self.item("statusLine").property("text"),
                         "CRITICAL: OXYGEN, FOOD, BODY")
        self.game.vitals = {}
        self.assertTrue(wait(lambda: red() == []))
        QTest.qWait(1800)       # a silenced warning rests until it is over
        self.assertFalse(self.item("stat-OXYGEN").property("lit"))
        for low in (["OXYGEN", "WATER"], []):       # as in the demo
            self.bridge.act("toggleEquipHelmet")
            self.assertTrue(wait(lambda: red() == low))
            if low:         # one banner at a time, the most urgent first
                self.assertTrue(wait(lambda: self.bridge.alert.get("text")
                                     == "OXYGEN LOW"))
                self.bridge.silenceAlert()
                QTest.qWait(300)
            self.assertEqual(self.bridge.alert, {})
        self.game.vitals = {"body_temperature": 30}
        self.assertTrue(wait(lambda: red() == ["BODY"]))
        QTest.qWait(300)
        self.assertEqual(self.bridge.alert, {})     # flashes, but no warning
        self.game.stop()                    # no data is not an emergency
        self.assertTrue(wait(lambda: self.bridge.status == "waiting"))
        self.assertEqual(red(), [])
        for name in ("OXYGEN", "AIR"):
            self.assertEqual(self.item(f"stat-{name}").property("value"), "—")

    def test_vtol_and_lights_are_on_the_flight_settings(self):
        self.bridge.setTab("mfd")
        QTest.qWait(200)
        for name, action in (("vtol", "v_vtol_toggle"), ("lights", "v_lights")):
            self.assertTrue(wait(lambda: self.item(name).property("sub")
                                 == "OFF"))
            self.tap(name)
            self.assertTrue(wait(lambda: self.item(name).property("sub")
                                 == "ON"), name)
            self.assertEqual(self.names()[-1], action)

    def test_only_a_cold_body_flashes_among_the_tiles(self):
        self.bridge.setTab("foot")
        QTest.qWait(200)
        red = lambda: [name for name in ("AIR", "OUTSIDE", "BODY", "RADIATION",
                                         "CRIMESTAT", "DRUG LEVEL")
                       if self.item(f"stat-{name}").property("critical")]
        self.game.surroundings = {"external_temperature": -120,
                                  "ambient_radiation_rate": 0.9}
        self.game.vitals = {"body_temperature": 41}
        self.assertTrue(wait(lambda: "0.90" in self.item(
            "stat-RADIATION").property("value")))
        self.assertEqual(red(), [])
        self.game.vitals = {"body_temperature": 33}
        self.assertTrue(wait(lambda: red() == ["BODY"]))
        self.game.vitals = {}
        self.assertTrue(wait(lambda: red() == []))

    def test_update_button_checks_then_installs_then_restarts(self):
        restarts = []
        self.bridge.restartWanted.connect(lambda: restarts.append(1))
        self.tap("settingsButton")
        self.tap("page-about")
        text = lambda: self.item("updateText").property("text")
        button = lambda: self.item("updateButton").property("text")
        with mock.patch.object(updater, "published", return_value="0.0.1"):
            self.tap("updateButton")
            self.assertTrue(wait(lambda: text()
                                 == "You have the newest version."))
        with mock.patch.object(updater, "published", side_effect=OSError):
            self.tap("updateButton")
            self.assertTrue(wait(lambda: "could not be reached" in text()))
        self.assertEqual(button(), "CHECK FOR UPDATE")
        with mock.patch.object(updater, "published", return_value="99.0"):
            self.tap("updateButton")
            self.assertTrue(wait(lambda: button() == "UPDATE"))
        with mock.patch.object(updater, "apply",
                               side_effect=RuntimeError("a file is in use")):
            self.tap("updateButton")
            self.assertTrue(wait(lambda: "a file is in use" in text()))
        self.assertEqual((button(), restarts), ("UPDATE", []))
        with mock.patch.object(updater, "apply", return_value="99.0"):
            self.tap("updateButton")
            self.assertTrue(wait(lambda: restarts))

    def test_available_pips_are_shown(self):
        word = lambda: self.item("spareWord").property("text")
        self.bridge.setTab("flight")
        QTest.qWait(200)
        self.assertEqual((self.bridge.output["left"], word()),
                         (3, "AVAILABLE"))
        self.bridge._demo_pips("v_engineering_assignment_weapons_max")
        QTest.qWait(50)
        self.assertEqual((self.bridge.pips["weapons"], word()),
                         (7, "ALL 20 PIPS IN USE"))
        self.bridge._demo_pips("v_engineering_assignment_engine_decrease")
        self.assertEqual(self.bridge.output["left"], 1)
        self.bridge.reader.outputRead.emit(None)
        QTest.qWait(50)
        self.assertEqual((word(), self.bridge.output["old"]),
                         ("AVAILABLE", True))       # out of view: kept
        self.bridge.demo = False
        self.bridge._same_ship({"vehicle": {"state": {"name": "Another"}}})
        QTest.qWait(50)
        self.assertEqual(word(), "TAP TO SHOW AVAILABLE PIPS")

    def test_the_reader_learns_the_ship_and_what_is_on(self):
        self.bridge.setTab("flight")
        self.assertTrue(wait(lambda: self.bridge.vehicle.get("power")))
        self.bridge.refresh()
        power = self.bridge.vehicle["power"]
        self.assertEqual(self.bridge.reader.online, tuple(
            power[name] for name in
            ("weapons", "engines", "shield_generators")))
        self.assertTrue(any(self.bridge.reader.online))
        self.assertEqual(self.bridge._ship, self.bridge.vehicle["name"])
        self.assertTrue(self.bridge._ship)

    def test_empty_slots_are_shown_beside_the_lit_ones(self):
        self.bridge.setTab("flight")
        QTest.qWait(200)
        engines = self.item("pips-engines")
        self.bridge.reader.pipsRead.emit({"weapons": 4, "engines": 1,
                                          "shields": 0})
        self.bridge.reader.roomRead.emit({"weapons": 4, "engines": 4})
        QTest.qWait(100)
        self.assertEqual((engines.property("count"), engines.property("cells")),
                         (1, 4))
        self.bridge.demo = False
        self.bridge._same_ship({"vehicle": {"state": {"name": "Another"}}})
        QTest.qWait(50)
        self.assertEqual((self.bridge.room, engines.property("cells")),
                         ({}, 0))

    def test_pips_and_ore_reach_the_screen(self):
        self.bridge.reader.pipsRead.emit({"weapons": 2, "engines": 3,
                                          "shields": 7})
        self.bridge.reader.cargoRead.emit([{"name": "Gold", "quality": "388",
                                            "amount": "1.50 SCU"}])
        QTest.qWait(100)
        self.assertEqual(self.bridge.pips["shields"], 7)
        self.assertEqual(self.bridge.cargo[0]["quality"], "388")
        self.bridge.reader.pipsRead.emit(None)
        QTest.qWait(50)
        self.assertEqual((self.bridge.pips["shields"],
                          self.bridge.pips["old"]), (7, True))


if __name__ == "__main__":
    unittest.main()
