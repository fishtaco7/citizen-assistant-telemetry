"""Rules, bindings and lookups, without the game or a window."""
import tempfile
import io
import shutil
import subprocess
import zipfile
import time
import unittest
from unittest.mock import patch
from unittest import mock
from pathlib import Path

import cv2
import numpy as np

from cockpit import mininginfo, rules
from cockpit.alerts import (ALERTS, KEYS, ORES, RATE, AlertBoard, active,
                            make_tone)
from cockpit.blueprints import BlueprintBook
from cockpit.cargo import group_lines, parse as parse_ore
from cockpit.bodyview import figure
from cockpit.fleet import SHIPS
from cockpit.gear import SHAPES, kind_of_gun
from cockpit import alerts, contracts, updater
from cockpit.contracts import PayWatch
from cockpit.gamelog import LogReader, PlayerLog, item_name, merge
from cockpit.hulls import KINDS, hull, hull_for, kind_of
from cockpit.keybinds import Keybinds, pretty, read_rebinds
from cockpit.keysender import GAME, KeySender, parse
from cockpit.main import is_edge
from cockpit.mining import MiningData
from cockpit.pips import (PipFinder, PipReader, PipSettler, parse_output, read_output,
                          read_pips)
from cockpit.rocks import (RockSettler, advise, clean_crafted,
                           clean_setup, facts, parse_rock)
from cockpit.scanner import Settler, fill_gaps, with_room
from cockpit.servers import (ServerBook, Visits, day_name, find_name, length,
                             read_log, split)

PROFILE = """<ActionMaps><ActionProfiles profileName="default">
<actionmap name="spaceship_power">
 <action name="v_power_toggle"><rebind input="js2_button5"/></action>
 <action name="v_engineering_assignment_weapons_increase">
  <rebind input="kb1_f9+lshift"/></action>
 <action name="v_power_toggle_shields"><rebind input="kb1_ "/></action>
</actionmap></ActionProfiles></ActionMaps>"""


def frame(locomotion="ACTOR_LOCOMOTION_STATE_ON_FOOT", vehicle=False,
          mode="ACTOR_OPERATOR_MODE_FLIGHT"):
    out = {"game": {"state": "GAME_STATE_IN_GAME"},
           "actor": {"state": {"locomotion": locomotion,
                               "operator_mode": mode}}}
    if vehicle:
        out["vehicle"] = {"state": {}}
    return out


def ship(misl="NOMINAL", landed=False, climb=0.0, ground=None, **state):
    dials = {"vertical_speed_indicator": climb, "hydrogen_fuel": 0.8,
             "radar_altitude": ground or 0.0}
    if ground is not None:
        dials["altitude"] = ground
    dials.update(state.pop("dials", {}))
    return {"vehicle": {"state": {
        "type": "VEHICLE_TYPE_SPACESHIP", "health": 1.0,
        "annunciators": {"misl": f"ANNUNCIATOR_STATE_{misl}"},
        "shields": {"level": 1.0, "faces": [1.0]},
        "power": {"shield_generators": True},
        "flight": {"state": {"is_landed": landed}, "instruments": dials},
        **state}}}


OPEN = {"open_state": "DOOR_OPEN_STATE_OPENED"}


class AlertTests(unittest.TestCase):
    def test_each_warning_has_its_own_cause(self):
        down = {"level": 0.0, "faces": [0.0]}
        for frame_, wanted in (
                ({}, set()), (ship(), set()), (ship("OFF"), set()),
                (ship("MINOR_FLASHING"), {"lock"}),
                (ship("MAJOR_ON"), {"missile"}),
                (ship(climb=-60, ground=200), {"pullup"}),
                (ship(climb=-60, ground=2000), set()),
                (ship(climb=-60), set()),               # open space
                (ship(climb=-60, ground=200, landed=True), set()),
                (ship(health=0.2), {"hull"}),
                (ship(shields=down), {"shields"}),
                (ship(shields=down, power={}), set()),  # switched off
                (ship(shields={"level": 0.0}), set()),  # has none
                (ship(dials={"hydrogen_fuel": 0.05}), {"fuel"}),
                (ship(dials={"hydrogen_fuel": 0.0},
                      type="VEHICLE_TYPE_GROUND"), set()),
                (ship(doors=OPEN), {"doors"}),
                (ship(doors={"open_state": "DOOR_OPEN_STATE_CLOSED"}), set()),
                (ship(doors=OPEN, landed=True), set()),     # loading
                (ship(doors=OPEN, landed=True, power={"engines": True}),
                 {"doors"}),
                (ship(doors=OPEN, type="VEHICLE_TYPE_GROUND"), set())):
            self.assertEqual(active(frame_), wanted, frame_)

    def test_your_body_warns_on_foot_and_aboard(self):
        def you(frame_=None, rays=0.0, **levels):
            vitals = {name: {"current": value, "max": 100}
                      for name, value in {"health": 80, "oxygen": 90,
                                          "hunger": 25, "thirst": 60,
                                          **levels}.items()}
            for gauge in vitals.values():
                if not gauge["current"]:
                    del gauge["current"]        # as the game sends it
            return {**(frame_ or {}), "actor": {
                "vitals": vitals, "environment": {
                    "ambient_radiation_rate": rays,
                    "external_temperature": -200.0}}}
        for frame_, wanted in (
                (you(), set()),
                (you(oxygen=24), {"oxygen"}), (you(oxygen=0), {"oxygen"}),
                (you(hunger=10, thirst=10), {"food", "water"}),
                (you(rays=0.6), {"radiation"}),
                (you(body_temperature=44), set()),      # only flashes
                (you(body_temperature=20), set()),
                (you(health=0, oxygen=0), set()),       # dead
                (you(ship("MAJOR_ON"), oxygen=5), {"missile", "oxygen"}),
                ({"actor": {}}, set())):
            self.assertEqual(active(frame_), wanted, frame_)

    def test_every_warning_has_a_sound(self):
        for key in alerts.KEYS:
            self.assertGreater(len(alerts.make_tone(key, 0.5)), 1000)

    def test_most_urgent_first_and_silence_lasts_until_it_passes(self):
        board = AlertBoard()
        self.assertTrue(board.update({"lock"}, 0))
        self.assertTrue(board.update({"lock", "missile"}, 1))
        self.assertEqual(board.current, "missile")
        self.assertFalse(board.update({"lock"}, 1.5))   # a flicker
        self.assertFalse(board.update({"lock", "missile"}, 2))
        board.silence()
        board.update({"missile"}, 2.5)
        self.assertEqual(board.current, "")
        board.update(set(), 5)
        self.assertTrue(board.update({"missile"}, 6))   # a new one

    def test_a_warning_said_once_goes_away_but_waits_its_turn(self):
        board = AlertBoard()
        board.update({"hull", "missile"}, 0)
        board.update({"hull"}, 10)
        self.assertEqual(board.current, "hull")
        board.update({"hull"}, 15)
        self.assertEqual(board.current, "")

    def test_a_second_refinery_order_is_said_again(self):
        board = AlertBoard()
        self.assertTrue(board.update({"refinery"}, 0))
        board.update({"refinery"}, 9)
        self.assertEqual(board.current, "refinery")
        board.update({"refinery"}, 11)
        self.assertEqual(board.current, "")
        board.renew("refinery")
        self.assertTrue(board.update({"refinery"}, 12))
        board.silence()
        board.update({"refinery"}, 13)
        self.assertEqual(board.current, "")

    def test_every_warning_has_a_tone(self):
        for key in KEYS:
            samples = np.frombuffer(make_tone(key, 1.0), "<i2")
            self.assertGreater(len(samples), RATE // 4)
            self.assertGreater(abs(samples).max(), 25000)
            self.assertLess(abs(int(samples[-1])), 1500)
        self.assertEqual(len(ALERTS), len(set(KEYS)))


class BlueprintTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.book = BlueprintBook()
        self.book.owned_path = Path(self.folder.name) / "unlocked.json"

    def test_a_contract_name_finds_every_blueprint_it_awards(self):
        self.book.open()
        info = max(self.book.sets.catalogue(),
                   key=lambda info: len(info.blueprints))
        self.book.search(info.name)
        self.assertTrue(self.book.rows[0]["pool"])
        found = {row["name"].casefold() for row in self.book.rows}
        self.assertLessEqual({name.casefold() for name in info.blueprints},
                             found)

    def test_the_overlays_list_marks_what_you_own(self):
        self.book.open()
        self.assertFalse(any(row["owned"] for row in self.book.rows))
        self.book.owned_path.write_text(
            '{"blueprints": {"x": {"item_name": "Omnisky XVIII Cannon"}}}')
        self.book.open()                            # noticed by itself
        self.assertEqual([row["name"] for row in self.book.rows
                          if row["owned"]], ["Omnisky XVIII Cannon"])
        everything = len(self.book.rows)
        self.book.showMine(True)
        self.assertEqual([row["name"] for row in self.book.rows],
                         ["Omnisky XVIII Cannon"])
        self.book.search("nothing like it")
        self.assertEqual(self.book.rows, [])
        self.book.search("")
        self.book.showMine(False)
        self.assertEqual(len(self.book.rows), everything)
        self.book.owned_path.write_text("broken")
        self.book._stamp = None
        self.book.open()
        self.assertGreater(len(self.book.rows), 800)

    def test_quality_stays_within_what_a_part_accepts(self):
        self.book.open()
        self.book.show("Omnisky XVIII Cannon")
        self.book.setQuality(0, 5000)
        self.book.setQuality(1, -5)
        self.book.setQuality(9, 5)
        self.assertEqual([part["quality"] for part in
                          self.book.recipe["materials"]], [1000, 1, 500])


class FleetTests(unittest.TestCase):
    def test_ships_get_their_own_shape_and_stay_inside_the_ring(self):
        names = ("Origin 125a", "MISC Prospector", "MISC Starlancer TAC",
                 "Drake Cutlass Red", "Origin M80", "Anvil Hornet F7C",
                 "ARGO MOLE", "RSI Perseus", "RSI Salvation",
                 "Drake Ironclad Assault", "Gatac Railen", "Anvil Liberator",
                 "Aegis Avenger Titan", "RSI Ursa Medivac")
        shapes = {id(hull_for(name)) for name in names}
        self.assertEqual(len(shapes), len(SHIPS))
        for name in names:
            points = hull_for(name).points
            self.assertLess(np.hypot(points[:, 0], points[:, 1]).max(), 1.2)
        self.assertIs(hull_for("Aegis Idris-P"), hull("capital"))


class KeybindTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "actionmaps.xml"
            path.write_text(PROFILE, encoding="utf-8")
            cls.keys = Keybinds(path)

    def row(self, name):
        return self.keys._by_action[name]

    def test_rebind_replaces_only_its_own_device(self):
        self.assertEqual(self.row("v_power_toggle")["stick"],
                         "Stick 2 · Button 5")
        self.assertEqual(self.row("v_power_toggle")["keys"], "U")

    def test_rebound_and_unbound_keys(self):
        self.assertEqual(self.keys.keyboard(
            "v_engineering_assignment_weapons_increase"), "f9+lshift")
        self.assertEqual(self.keys.keyboard("v_power_toggle_shields"), "")

    def test_missing_or_broken_profile_gives_the_defaults(self):
        self.assertEqual(read_rebinds(None), {})
        self.assertEqual(read_rebinds(Path(__file__)), {})

    def test_search_covers_every_category(self):
        self.assertTrue(self.keys.search("", "landing"))
        self.assertEqual(self.keys.search("", "zzzz"), [])
        self.assertEqual(pretty("f5+lalt"), "L-Alt + F5")


class KeySenderTests(unittest.TestCase):
    def sender(self, front=GAME):
        self.sent = []
        return KeySender(lambda *event: self.sent.append(event),
                         lambda: front, lambda _seconds: None)

    def test_one_tap_is_one_press_and_everything_is_released(self):
        self.assertEqual(self.sender().press("f5+lalt"), "ok")
        self.assertEqual(self.sent, [(0x38, False, False), (0x3F, False, False),
                                     (0x3F, False, True), (0x38, False, True)])

    def test_nothing_is_sent_to_other_programs(self):
        self.assertNotEqual(self.sender("notepad.exe").press("f5"), "ok")
        self.assertEqual(self.sent, [])

    def test_unknown_or_missing_key_sends_nothing(self):
        for keys in ("", "mwheel_up", "f5+nonsense"):
            self.assertNotEqual(self.sender().press(keys), "ok")
        self.assertEqual(self.sent, [])

    def test_keys_are_released_after_an_error(self):
        def fail(seconds):
            if seconds > 0.03:
                raise RuntimeError
        sender = self.sender()
        sender._sleep = fail
        with self.assertRaises(RuntimeError):
            sender.press("f5")
        self.assertEqual(self.sent[-1], (0x3F, False, True))

    def test_every_default_power_key_can_be_pressed(self):
        keys = Keybinds()
        for system in ("weapons", "engine", "shields"):
            for step in ("increase", "decrease", "min", "max"):
                bound = keys.keyboard(
                    f"v_engineering_assignment_{system}_{step}")
                self.assertTrue(parse(bound), bound)


class TabTests(unittest.TestCase):
    def test_situations(self):
        seated = "ACTOR_LOCOMOTION_STATE_SEATED"
        mining = "ACTOR_OPERATOR_MODE_MINING"
        self.assertEqual(rules.situation({}), "")
        self.assertEqual(rules.situation(frame()), "foot")
        self.assertEqual(rules.situation(frame(seated, True)), "flight")
        self.assertEqual(rules.situation(frame(seated, True, mining)),
                         "mining")

    def test_a_scan_keeps_the_mining_tab(self):
        def at(mode, **ship):
            now = frame("ACTOR_LOCOMOTION_STATE_SEATED", True,
                        f"ACTOR_OPERATOR_MODE_{mode}")
            now["vehicle"] = {"state": ship}
            return rules.situation(now)
        for ship in ({"name": "MISC Prospector"}, {"name": "Argo MOLE"},
                     {"class_name": "ARGO_MOLE_Carbon"},
                     {"class_name": "DRAK_Golem"}, {"name": "Greycat ROC"}):
            self.assertEqual(at("SCANNING", **ship), "mining", ship)
            self.assertEqual(at("FLIGHT", **ship), "flight", ship)
        for name in ("Anvil Hornet F7C", "Drake Corsair", "Crocodile", ""):
            self.assertEqual(at("SCANNING", name=name), "", name)
        tabs = rules.TabSwitcher()
        miner = {"name": "MISC Prospector"}
        tabs.update(at("MINING", **miner), 0)
        self.assertEqual(tabs.update(at("MINING", **miner), 1), "mining")
        for now in (2, 3, 9):
            self.assertIsNone(tabs.update(at("SCANNING", **miner), now))

    def test_own_choice_stays_until_the_situation_changes(self):
        tabs = rules.TabSwitcher()
        self.assertIsNone(tabs.update("flight", 0))
        self.assertEqual(tabs.update("flight", 1), "flight")
        self.assertIsNone(tabs.update("flight", 50))    # player picked MFD
        self.assertIsNone(tabs.update("foot", 60))
        self.assertIsNone(tabs.update("flight", 60.2))  # only a flicker
        self.assertIsNone(tabs.update("foot", 61))
        self.assertEqual(tabs.update("foot", 62), "foot")

    def test_a_tap_during_a_change_wins(self):
        tabs = rules.TabSwitcher()
        tabs.update("flight", 0)
        tabs.picked()
        self.assertIsNone(tabs.update("flight", 5))
        self.assertIsNone(tabs.update("foot", 6))
        self.assertEqual(tabs.update("foot", 7), "foot")

    def test_log_reports_changes_once(self):
        log = rules.ChangeLog()
        first = frame()
        self.assertEqual(log.lines(first, []), [])
        wanted = frame()
        wanted["actor"]["state"]["crime_stat"] = 3
        self.assertEqual(log.lines(wanted, []), ["CrimeStat is now 3"])
        self.assertEqual(log.lines(wanted, []), [])


class MiningTests(unittest.TestCase):
    data = MiningData()

    def test_shared_number_names_both_ores_once(self):
        scan = mininginfo.lookup(self.data, 9600)
        self.assertEqual((scan["name"], scan["count"]), ("Savrilium", 3))
        self.assertIn("Aslarite", scan["others"])
        self.assertNotIn("ASLARITE", scan["detail"].upper())

    def test_a_near_miss_is_not_called_a_match(self):
        self.assertFalse(mininginfo.lookup(self.data, 9601)["found"])
        self.assertFalse(mininginfo.lookup(self.data, 0)["found"])

    def test_nyx_places(self):
        self.assertTrue(mininginfo.nyx_places("Savrilium"))

    def test_scan_needs_certainty_or_two_equal_reads(self):
        settle = Settler(lambda value: value != 13893)
        self.assertIsNone(settle.feed(13893, 1.0))      # the compass
        self.assertIsNone(settle.feed(9600, 0.9))
        self.assertEqual(settle.feed(9600, 0.9), 9600)
        self.assertIsNone(settle.feed(9600, 0.9))       # said once
        self.assertEqual(settle.feed(3200, 0.99), 3200)

    def test_an_equal_rock_after_a_pause_is_a_new_one(self):
        settle = Settler(lambda value: True)
        self.assertEqual(settle.feed(3200, 0.99, 10), 3200)
        self.assertIsNone(settle.feed(None, 0, 12))     # a flicker
        self.assertIsNone(settle.feed(3200, 0.99, 13))
        self.assertIsNone(settle.feed(None, 0, 19))
        self.assertEqual(settle.feed(3200, 0.99, 20), 3200)

    def test_every_reading_has_a_recorded_name(self):
        data = MiningData()
        bases = {ore.get(key) for ore in data.ores
                 for key in ("base", "nyx_base")} | {2000, 3000, 4000}
        for value in {base * count for base in bases - {None}
                      for count in range(1, 11)}:
            scan = mininginfo.lookup(data, value)
            if scan["found"]:
                for name in (scan["name"], *filter(
                        None, scan["others"].split(" or "))):
                    self.assertTrue((ORES / f"{name.lower()}.wav").exists(),
                                    name)
        self.assertTrue((ORES / "or.wav").exists())


def power_display(*systems, scale=1.0):
    """The game's display in the same style: solid lit blocks, dim others,
    leaning a little. A system is a list of blocks: 1 or 3 pips tall."""
    image = np.full((420, 600, 3), (70, 50, 38), np.uint8)
    for column, blocks in enumerate(systems):
        x, y = 40 + 200 * column, 330
        cv2.rectangle(image, (x - 10, 345), (x + 135, 410), (245, 235, 225), 3)
        for pips in blocks + [0, 0]:
            tall = 28 + 36 * (max(pips, 1) - 1)
            color = (250, 238, 226) if pips else (134, 92, 82)
            cv2.rectangle(image, (x, y - tall), (x + 125, y), color, -1)
            y -= tall + 8
    turn = cv2.getRotationMatrix2D((300, 210), -5, 0.92)
    image = cv2.warpAffine(image, turn, (600, 420), borderValue=(70, 50, 38))
    return cv2.resize(image, None, fx=scale, fy=scale,
                      interpolation=cv2.INTER_AREA)


def whole_display(*pips, left=8, total=22, blue=(255, 252, 112)):
    """The other style: light blue blocks, with OUTPUT, buttons and a glare."""
    image = np.full((500, 570, 3), (40, 34, 60), np.uint8)
    cv2.putText(image, "OUTPUT", (110, 45), cv2.FONT_HERSHEY_DUPLEX, 0.7,
                (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(image, f"{left} / {total}", (95, 110),
                cv2.FONT_HERSHEY_DUPLEX, 1.0, (255, 255, 255), 2, cv2.LINE_AA)
    cv2.putText(image, "0 / 0", (130, 180), cv2.FONT_HERSHEY_DUPLEX, 0.7,
                (190, 190, 190), 1, cv2.LINE_AA)
    for column, count in enumerate(pips):
        x = 240 + 125 * column
        cv2.rectangle(image, (x - 20, 235), (x + 100, 285), blue, 2)
        for n in range(4):
            y = 220 - 34 * n
            cv2.rectangle(image, (x, y - 30), (x + 80, y),
                          blue if n < count else (100, 92, 90),
                          -1 if n < count else 1)
        cv2.rectangle(image, (x + 88, 130), (x + 98, 190), blue, -1)
    turn = cv2.getRotationMatrix2D((285, 250), 7, 0.95)
    image = cv2.warpAffine(image, turn, (570, 500), borderValue=(40, 34, 60))
    cv2.fillPoly(image, [np.array([[0, 30], [80, 0], [95, 0], [0, 55]])],
                 (255, 255, 255))
    cv2.fillPoly(image, [np.array([[0, 60], [85, 60], [60, 90], [50, 260],
                                   [0, 260]])], (255, 255, 255))
    return image


class SlotTests(unittest.TestCase):
    def test_empty_slots_are_counted_but_glare_and_bare_hull_are_not(self):
        for lit in ((4, 1, 0), (3, 2, 0), (1, 4, 0), (4, 4, 0)):
            for size in (1.4, 1.0, 0.7):
                image = cv2.resize(whole_display(*lit), None, fx=size, fy=size)
                reader = PipReader()
                self.assertEqual(reader.read(image, (True, True, False)), dict(
                    zip(("weapons", "engines", "shields"), lit)))
                self.assertEqual(reader.room, {"weapons": 4, "engines": 4},
                                 (lit, size))

    def test_pips_hidden_by_a_glow_are_counted_down_to_the_common_line(self):
        blue = (255, 186, 94)
        image = whole_display(4, 4, 4, blue=blue)
        # The glow has the colour of the pips and runs into the lowest two.
        cv2.ellipse(image, (480, 205), (110, 45), 0, 0, 360, blue, -1)
        cv2.line(image, (385, 235), (480, 200), blue, 40)
        reader = PipReader()
        pips = reader.read(image, (True, True, True))
        self.assertEqual((pips["weapons"], pips["engines"]), (4, 4))

    def test_slots_hidden_for_a_moment_stay(self):
        from cockpit.pips import RoomSettler
        room = RoomSettler()
        changes = [room.feed({"engines": n}) for n in (4, 4, 2, 2, 2, 4, 4)]
        self.assertEqual((changes.count(True), room.value),
                         (1, {"engines": 4}))
        for _ in range(room.LESS):
            room.feed({"engines": 3})
        self.assertEqual(room.value, {"engines": 3})


class ShipChangeTests(unittest.TestCase):
    def test_the_same_pips_are_told_again_after_a_change_of_ship(self):
        from cockpit import scanner
        reader, seen = scanner.ScreenReader(lambda value: False, []), []
        reader.pipsRead.connect(seen.append)
        reader.online, reader.wanted = (True, True, False), {"pips"}
        reader.regions = {"pips": {"left": 0, "top": 0, "width": 570,
                                   "height": 500}}
        grabber = mock.MagicMock()
        grabber.grab.return_value = whole_display(4, 1, 0)
        with mock.patch.object(scanner.win32, "game_rect",
                               return_value=None), \
                mock.patch.object(reader, "_numbers"), \
                mock.patch.object(scanner.PipReader, "read_output",
                                  return_value=None):
            for now in range(4):
                reader._read_power(grabber, now)
            self.assertEqual(len(seen), 1)
            reader.start_over()
            for now in range(4, 8):
                reader._read_power(grabber, now)
        self.assertEqual(seen, 2 * [{"weapons": 4, "engines": 1,
                                     "shields": 0}])


class VoiceTests(unittest.TestCase):
    def test_every_warning_is_recorded(self):
        import wave
        from cockpit import alerts
        for key in KEYS:
            with wave.open(str(alerts.VOICE / f"{key}.wav")) as file:
                seconds = file.getnframes() / file.getframerate()
                sound = np.frombuffer(file.readframes(file.getnframes()), "<i2")
            self.assertTrue(0.3 < seconds < 2.5, key)
            self.assertGreater(np.abs(sound).max(), 15000, key)

    def test_windows_speaks_when_chosen_or_without_a_recording(self):
        from cockpit import alerts
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.dict("sys.modules", winsound=mock.MagicMock()):
            sounder = alerts.Sounder(Path(folder))
            sounder._quiet = False
            with mock.patch.object(sounder, "_say") as say, \
                    mock.patch.object(sounder, "_speak") as speak:
                for recorded, windows, by_windows in (
                        (True, False, 0), (True, True, 1), (False, False, 1)):
                    say.reset_mock()
                    speak.return_value = recorded
                    sounder.play("fuel", 0.1, "Low fuel", windows)
                    self.assertEqual(say.call_count, by_windows)


class LoudnessTests(unittest.TestCase):
    def test_full_volume_is_half_of_what_the_tone_can_be(self):
        from cockpit import alerts
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(alerts, "make_tone",
                                  return_value=b"\0\0") as tone, \
                mock.patch.dict("sys.modules", winsound=mock.MagicMock()):
            sounder = alerts.Sounder(Path(folder))
            sounder._quiet = False
            for setting, real in ((1.0, 0.5), (0.1, 0.05)):
                sounder.play("fuel", setting)
                self.assertAlmostEqual(tone.call_args.args[1], real)


class UpdateTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "app"
        for name, text in (("cockpit/version.py", 'VERSION = "1.9.0"\n'),
                           ("cockpit/a.py", "old"), ("mine.txt", "mine"),
                           ("requirements.txt", "x>=1\n")):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)

    def publish(self, version="1.10.0", **more):
        blob = io.BytesIO()
        with zipfile.ZipFile(blob, "w") as archive:
            for name, text in {
                    "cockpit/version.py": f'VERSION = "{version}"\n',
                    "cockpit/__main__.py": "", "cockpit/a.py": "new",
                    "cockpit/qml/b.qml": "new", "other/c.py": "no",
                    "requirements.txt": "x>=1\r\n", **more}.items():
                archive.writestr(f"citizen-assistant-telemetry-main/{name}",
                                 text)
        return mock.patch.object(updater, "_get",
                                 lambda *_args: blob.getvalue())

    def read(self, name):
        return (self.root / name).read_text()

    def test_new_files_replace_old_ones_and_yours_stay(self):
        with self.publish(), mock.patch.object(subprocess, "run") as pip:
            self.assertEqual(updater.apply(self.root), "1.10.0")
        self.assertEqual((self.read("cockpit/a.py"), self.read("mine.txt"),
                          self.read("cockpit/qml/b.qml")),
                         ("new", "mine", "new"))
        self.assertFalse((self.root / "other").exists())
        pip.assert_not_called()             # the same parts as before

    def test_nothing_changes_when_it_cannot_finish(self):
        real = shutil.copyfile

        def locked(source, target):
            if Path(target).name == "b.qml":
                raise PermissionError("in use")
            return real(source, target)
        with self.publish(), mock.patch.object(shutil, "copyfile", locked):
            with self.assertRaises(RuntimeError):
                updater.apply(self.root)
        self.assertEqual(self.read("cockpit/a.py"), "old")
        self.assertIn("1.9.0", self.read("cockpit/version.py"))
        self.assertFalse((self.root / "cockpit/__main__.py").exists())
        failed = mock.Mock(returncode=1)
        with self.publish(**{"requirements.txt": "x>=2\n"}), \
                mock.patch.object(subprocess, "run", return_value=failed):
            with self.assertRaises(RuntimeError):
                updater.apply(self.root)
        self.assertEqual(self.read("cockpit/a.py"), "old")

    def test_an_older_copy_is_never_installed(self):
        for version in ("1.9.0", "1.8.9"):
            with self.publish(version), self.assertRaises(RuntimeError):
                updater.apply(self.root)
        self.assertTrue(updater.is_newer("1.10.0", "1.9.9"))
        self.assertFalse(updater.is_newer("1.9", "1.9.0"))

    def test_the_update_covers_every_file_of_the_project(self):
        top = {path.name for path in updater.ROOT.iterdir()
               if path.name not in (".git", ".venv")}
        self.assertEqual(top - set(updater.FOLDERS) - set(updater.FILES),
                         set())


class PipTests(unittest.TestCase):
    def test_output_text(self):
        for text, want in (("0/38", (0, 38)), ("12 / 38", (12, 38)),
                           ("OUTPUT O/38", (0, 38)), ("38", None),
                           ("0/0", None), ("40/38", None), ("1234/38", None)):
            read = parse_output(text)
            self.assertEqual(read and (read["left"], read["total"]), want)

    def test_output_is_read_from_a_picture(self):
        from cockpit.ocr import SignatureOCR
        ocr = SignatureOCR()
        for left in (0, 3, 12):
            image = np.full((60, 190, 3), (60, 42, 32), np.uint8)
            cv2.putText(image, str(left), (10, 42), cv2.FONT_HERSHEY_DUPLEX,
                        1.1, (80, 170, 255), 2, cv2.LINE_AA)
            cv2.putText(image, "/ 38", (12 + 24 * len(str(left)), 42),
                        cv2.FONT_HERSHEY_DUPLEX, 1.1, (245, 220, 220), 2,
                        cv2.LINE_AA)
            self.assertEqual(read_output(image, ocr),
                             {"left": left, "total": 38})
        self.assertIsNone(read_output(np.zeros((40, 90, 3), np.uint8), ocr))

    def test_counts_single_and_joined_blocks_at_any_size(self):
        for scale in (1, 0.5, 0.25):
            self.assertEqual(
                read_pips(power_display([1, 1], [1], [3, 3, 1], scale=scale)),
                {"weapons": 2, "engines": 1, "shields": 7}, scale)

    def test_a_box_around_the_whole_display(self):
        for pips, online in (((3, 1, 0), (True, True, False)),
                             ((0, 2, 4), (False, True, True)),
                             ((1, 0, 3), (True, False, True)),
                             ((4, 2, 1), (True, True, True)),
                             ((0, 0, 2), (False, False, True))):
            self.assertEqual(
                read_pips(whole_display(*pips), online),
                dict(zip(("weapons", "engines", "shields"), pips)))
        # Columns that do not fit what is powered are never guessed.
        shown = whole_display(3, 1, 0)
        for online in (None, (True, False, False), (True, False, True)):
            self.assertIsNone(read_pips(shown, online), online)

    def test_the_light_in_the_cockpit_may_change_the_colour(self):
        reader, online = PipReader(), (True, True, False)
        for blue in ((255, 252, 112), (255, 186, 94), (250, 238, 226),
                     (240, 215, 60), (120, 200, 255)):
            image = whole_display(4, 1, 0, blue=blue)
            # A pink reflection that touches the lowest engine block.
            cv2.line(image, (340, 240), (560, 215), (200, 140, 255), 12)
            self.assertEqual(reader.read(image, online), {
                "weapons": 4, "engines": 1, "shields": 0}, blue)

    def test_output_is_found_on_the_whole_display(self):
        from cockpit.ocr import SignatureOCR
        ocr, reader = SignatureOCR(), PipReader()
        for left, pips in ((8, (3, 1, 0)), (12, (0, 2, 4))):
            image = whole_display(*pips, left=left)
            reader.read(image, [count > 0 for count in pips])
            self.assertEqual(reader.read_output(image, ocr),
                             {"left": left, "total": 22})
        self.assertIsNone(reader.read(np.zeros((400, 500, 3), np.uint8)))
        self.assertIsNone(reader.read_output(image, ocr))

    def test_the_display_is_found_anywhere_at_any_size(self):
        from cockpit.ocr import SignatureOCR
        ocr = SignatureOCR()
        for pips, online, at, size in (
                ((3, 1, 0), (True, True, False), (300, 700), 1.0),
                ((0, 2, 4), (False, True, True), (1700, 300), 1.3),
                ((4, 2, 1), (True, True, True), (1100, 600), 0.7)):
            shown = cv2.resize(whole_display(*pips), None, fx=size, fy=size,
                               interpolation=cv2.INTER_AREA)
            game = np.full((1400, 2560, 3), (30, 25, 22), np.uint8)
            cv2.rectangle(game, (900, 60), (980, 100), (255, 255, 255), -1)
            game[at[1]:at[1] + shown.shape[0],
                 at[0]:at[0] + shown.shape[1]] = shown
            finder, wanted = PipFinder(), dict(
                zip(("weapons", "engines", "shields"), pips))
            self.assertEqual(finder.search(game, online, ocr), wanted)
            self.assertEqual(finder.output, {"left": 8, "total": 22})
            # The view moves a little: the box goes along.
            for _ in range(4):
                game = np.roll(game, (-9, 14), (0, 1))
                self.assertEqual(finder.reader.read(
                    finder.cut(game, finder.box), online), wanted)
                finder.follow(game.shape[1], game.shape[0])

    def test_nothing_else_passes_for_the_display(self):
        from cockpit.ocr import SignatureOCR
        game = np.full((1200, 2000, 3), (30, 25, 22), np.uint8)
        for x, y in ((300, 700), (300, 740), (430, 740), (900, 200)):
            cv2.rectangle(game, (x, y), (x + 80, y + 30), (255, 252, 112), -1)
        finder = PipFinder()
        self.assertIsNone(finder.search(game, (True, True, False),
                                        SignatureOCR()))
        self.assertIsNone(finder.box)

    def test_searching_slows_down_until_something_is_switched(self):
        finder, now, on = PipFinder(), 0.0, (True, True, False)
        times = []
        while now < 60:
            if finder.due(now, on):
                times.append(now)
            now += 0.35
        self.assertLess(len(times), 11)
        self.assertGreater(times[-1] - times[-2], 11)
        self.assertTrue(finder.due(now, (True, True, True)))

    def test_empty_system_is_zero_and_no_display_is_unknown(self):
        self.assertEqual(read_pips(power_display([1], [], [3]))["engines"], 0)
        self.assertIsNone(read_pips(np.full((200, 300, 3), 30, np.uint8)))
        self.assertIsNone(read_pips(np.full((200, 300, 3), 250, np.uint8)))

    def test_needs_two_equal_reads_and_forgets_a_closed_display(self):
        pips, one, two = PipSettler(), {"weapons": 1}, {"weapons": 2}
        self.assertFalse(pips.feed(one))
        self.assertFalse(pips.feed(two))
        self.assertTrue(pips.feed(two))
        for _ in range(PipSettler.MISSES - 1):
            self.assertFalse(pips.feed(None))
        self.assertTrue(pips.feed(None))
        self.assertIsNone(pips.value)


class CargoTests(unittest.TestCase):
    ores = [ore["name"] for ore in MiningData().ores]

    def test_table_with_headings(self):
        rows = parse_ore(["MATERIAL  AMOUNT  QUALITY", "SAVRILIUM  4.25 SCU  742",
                      "INERT MATERIALS  6.10 SCU  0"], self.ores)
        self.assertEqual(rows, [{"name": "Savrilium", "amount": "4.25 SCU",
                                 "quality": "742"}])

    def test_other_layouts_and_a_misread_letter(self):
        rows = parse_ore(["Hephaestan1te 3.2%  Q455", "Go1d", "Savri1ium 2 SCU"],
                     self.ores)
        self.assertIn({"name": "Savrilium", "amount": "2 SCU", "quality": ""},
                      rows)
        self.assertEqual([row["name"] for row in rows],
                         ["Hephaestanite", "Gold", "Savrilium"])

    def test_the_mining_lasers_own_list(self):
        rows = parse_ore(["0.37 ScU  TUNGSTEN (ORE)  530",
                          "0.26 SCU  INERT MATERIALS  0"], self.ores)
        self.assertEqual(rows, [{"name": "Tungsten", "amount": "0.37 SCU",
                                 "quality": "530"}])

    def test_a_line_that_slides_off_keeps_what_was_read(self):
        def row(name, amount="", quality=""):
            return {"name": name, "amount": amount, "quality": quality}
        before = [row("Tungsten", "7.06 SCU", "363"),
                  row("Laranite", "0.47 SCU", "510")]
        now = [row("Tungsten", "7.50 SCU", "363"), row("Laranite")]
        self.assertEqual(fill_gaps(now, before), [now[0], before[1]])
        self.assertEqual(fill_gaps([row("Gold")], before), [row("Gold")])
        self.assertEqual(fill_gaps(now, []), now)

    def test_the_box_gets_room_but_stays_inside_the_game(self):
        game = {"left": 0, "top": 0, "width": 5120, "height": 2160}
        box = {"left": 3291, "top": 1836, "width": 480, "height": 324}
        self.assertEqual(with_room(box, game),
                         {"left": 3243, "top": 1788, "width": 576,
                          "height": 372})
        self.assertGreater(with_room(box)["height"], 500)
        away = {**box, "left": 9000}
        self.assertEqual(with_room(away, game), away)

    def test_words_on_one_line_stay_together(self):
        self.assertEqual(group_lines([(200, 11, 20, "742"), (5, 10, 20, "Gold"),
                                      (5, 40, 20, "Iron")]),
                         ["Gold  742", "Iron"])


def notice(text, mission="m1", goal=""):
    return (f'<2026-12-25T18:14:09.166Z> [Notice] <SHUDEvent_OnNotification> '
            f'Added notification "{text}" [12] to queue. New queue size: 2, '
            f'MissionId: [{mission}], ObjectiveId: [{goal}] [Missions]')


def item(code, number, port):
    return (f"<2026-12-24T23:25:16.100Z> [Notice] <AttachmentReceived> Player["
            f"me] Attachment[{code}_{number}, {code}, {number}] Status["
            f"persistent] Port[{port}] Elapsed[529.3] [Inventory]")


class ServerTests(unittest.TestCase):
    LOG = """<2026-12-27T21:00:00.000Z> [Notice] <Context Establisher Done> \
gamerules="SC_Frontend" x
<2026-12-27T21:18:34.500Z> [+] [CIG] {Join PU} [0] id[1] status[1] port[1]
<2026-12-27T21:18:34.500Z> [Notice] <Join PU> address[1.2.3.4] port[1] \
shard[pub_use1b_13459838_120] locationId[1] [Matchmaking]
<2026-12-27T21:50:34.000Z> Requesting game mode Frontend_Main/SC_Frontend
<2026-12-27T21:58:55.000Z> [Notice] <Join PU> address[1.2.3.4] port[1] \
shard[pub_euw1b_13459838_230] locationId[1] [Matchmaking]
<2026-12-27T22:58:55.000Z> [Notice] <Anything> else
"""

    def test_a_log_gives_each_visit_its_start_and_end(self):
        first, second = read_log(self.LOG.encode())
        self.assertEqual(first["left"] - first["at"], 1920)
        self.assertEqual(second["left"] - second["at"], 3600)
        self.assertEqual(split(first["shard"]), ("120", "US East", "13459838"))
        self.assertEqual(split(second["shard"])[1], "Europe")
        self.assertEqual(split("ptu_use1a_1_010")[1], "US East · PTU")
        self.assertEqual(read_log(b""), [])

    def test_the_log_says_when_the_main_menu_is_open(self):
        visits, seen = Visits(), []
        for line in self.LOG.splitlines():
            visits.feed(line)
            seen.append(visits.menu)
        self.assertEqual(seen, [True, True, False, True, False, False])
        visits.feed("<2026-12-27T23:00:00.000Z> [Notice] <SystemQuit> bye")
        self.assertFalse(visits.menu)
        self.assertIsNotNone(visits.list[-1]["left"])
        visits.feed(self.LOG.splitlines()[2])
        self.assertTrue(visits.loading)
        visits.feed("<2026-12-27T23:09:00.000Z> Loading screen for pu : "
                    "SC_Default closed after 60.1 seconds")
        self.assertFalse(visits.loading)
        menu = {"game": {"state": "GAME_STATE_FRONT_END"}}
        self.assertEqual(rules.situation(menu), "servers")
        self.assertEqual(rules.situation({}, True), "servers")
        self.assertEqual(rules.situation({"game": {}}, True), "")
        self.assertEqual(rules.situation(frame(), True), "foot")

    def test_visits_are_kept_and_counted_once(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "servers.json"
            config = {"clock_24h": True}
            book = ServerBook(config, path=path)
            visits = read_log(self.LOG.encode())
            book.follow([visits[0], {**visits[1], "left": None}], None)
            self.assertTrue(book.rows[0]["here"])
            book._on_found(visits, {"LIVE/a.log": 5})   # the same, from file
            self.assertEqual([row["stay"] for row in book.rows],
                             ["1 h", "32 min"])
            again = ServerBook(config, path=path)
            self.assertEqual(again.rows, book.rows)
            self.assertEqual(again._files, {"LIVE/a.log": 5})
            path.write_text("broken")
            self.assertEqual(ServerBook(config, path=path).rows, [])

    def test_the_name_in_words_is_found_among_other_text(self):
        for lines, name in (
                (["CONNECTING TO SERVER", "SHARD:humble_spectral"],
                 "humble_spectral"),
                (["DELIGHTFUL_FORCE_FIELD  42 ms"], "delightful_force_field"),
                (["pub_use1b_13459838_090", "Some_Player", "@ui_menu_play",
                  "a/some_file.txt", "Pilot_77"], ""),
                (["one_name", "other_name"], "")):
            self.assertEqual(find_name(lines), name)

    def test_the_name_is_read_once_from_the_menu(self):
        from PySide6.QtCore import QCoreApplication
        from cockpit import scanner

        QCoreApplication.instance() or QCoreApplication([])
        screen = np.full((720, 1280, 3), 18, np.uint8)
        for text, y in (("JOINING SERVER", 300), ("humble_spectral", 640)):
            cv2.putText(screen, text, (500, y), cv2.FONT_HERSHEY_DUPLEX, 0.9,
                        (230, 225, 210), 1, cv2.LINE_AA)
        game = {"left": 0, "top": 0, "width": 1280, "height": 720}
        reader, names = scanner.ScreenReader(lambda value: False, []), []
        reader.nameRead.connect(names.append)
        reader._front = lambda: scanner.GAME
        grabber = mock.Mock()
        grabber.grab.return_value = screen
        with patch.object(scanner.win32, "game_rect", lambda: game):
            reader._read_name(grabber, 5.0)             # in the game
            grabber.grab.assert_not_called()
            reader.wanted = frozenset({"menu"})
            blank = np.zeros_like(screen)
            for now in range(10, 45):           # the popup: 3 pictures only
                grabber.grab.return_value = screen if 36 <= now < 39 else blank
                reader._read_name(grabber, now)
                reader._read_name(grabber, now + 0.1)
            self.assertEqual(grabber.grab.call_count, 35)
            self.assertEqual(len(reader._looks), reader.LOOKS)
            self.assertIsNone(reader._words)            # nothing read yet
            reader.wanted = frozenset({"name"})
            reader.joined = time.time()
            for now in range(50, 53):                   # three reads find it
                self.assertEqual(names, [])
                reader._read_name(grabber, now)
            self.assertEqual((names, reader._looks), (["humble_spectral"], []))
            reader.wanted = frozenset()
            reader._read_name(grabber, 23)
            self.assertIsNone(reader._words)
            self.assertEqual(grabber.grab.call_count, 35)

    def test_a_name_is_kept_with_its_server(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "servers.json"
            config = {"clock_24h": True}
            book = ServerBook(config, path=path)
            visits = [{"at": at, "shard": f"pub_use1b_1_{number}",
                       "left": left} for at, number, left in
                      ((1000, "010", 2000), (3000, "020", 4000),
                       (5000, "010", None))]
            book._on_found(visits[:2], {"LIVE/a.log": 5})
            book.show("too_early")              # no server joined yet
            self.assertEqual(book.nameless, 0)
            book.follow(visits[2:], None)
            self.assertEqual(book.nameless, 5000)
            book.show("brave_example")
            self.assertEqual(book.nameless, 0)
            book.follow([{**visits[2], "left": 6000}], None)
            again = ServerBook(config, path=path)
            # The earlier visit to the same server gets its name as well.
            self.assertEqual([row["name"] for row in again.rows],
                             ["brave_example", "", "brave_example"])

    def test_the_games_own_name_for_a_server_wins(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "servers.json"
            book = ServerBook({"clock_24h": True}, path=path)
            book.told("pub_use1b_1_010", "too_early")   # not joined yet
            book.follow([{"at": 5000, "shard": "pub_use1b_1_010",
                          "left": None}], None)
            book.told("pub_use1b_1_010", "")            # often left empty
            book.told("pub_use1b_1_020", "the_last_one")
            self.assertEqual(book.nameless, 5000)
            book.show("misread_name")
            book.told("pub_use1b_1_010", "brave_example")
            again = ServerBook({"clock_24h": True}, path=path)
            self.assertEqual([row["name"] for row in again.rows],
                             ["brave_example"])

    def test_days_and_lengths_in_words(self):
        noon = 1798376400.0
        self.assertEqual(day_name(noon, noon), "Today")
        self.assertEqual(day_name(noon - 86400, noon), "Yesterday")
        self.assertRegex(day_name(noon - 5 * 86400, noon), r"^\w{3} \d+ Dec$")
        self.assertRegex(day_name(noon - 400 * 86400, noon), r" 2025$")
        self.assertEqual([length(s) for s in (20, 1500, 7200, 8040)],
                         ["Under a minute", "25 min", "2 h", "2 h 14 min"])


class GameLogTests(unittest.TestCase):
    RIFLE = ("gmni_rifle_ballistic_01_mr01", 7)

    def test_a_drawn_weapon_keeps_its_place_until_it_is_dropped(self):
        log = PlayerLog()
        log.feed(item(*self.RIFLE, "wep_stocked_3"))
        self.assertEqual(log.personal(0)["hand"], "")
        said = log.feed(item(*self.RIFLE, "weapon_attach_hand_right"))
        self.assertEqual(said[0][1:], ('Drew S71 "Purgatory Camo" Rifle',
                                       "gear"))
        me = log.personal(0)
        self.assertEqual(me["body"]["hand"], "s71:")
        self.assertTrue(me["slots"][1]["drawn"])
        self.assertTrue(log.feed(item(*self.RIFLE, "wep_stocked_3")))
        self.assertEqual(log.personal(0)["hand"], "")
        log.feed(item(*self.RIFLE, "weapon_attach_hand_right"))
        log.feed(item("grin_multitool_01", 8, "weapon_attach_hand_right"))
        self.assertEqual(log.personal(0)["slots"][1]["name"], "")

    def test_the_figure_wears_and_holds_what_the_log_says(self):
        log = PlayerLog()
        self.assertEqual(log.personal(0)["body"]["look"], "")
        for code, number, port in (
                ("rsi_odyssey_undersuit_helmet_01_01_01", 1, "Armor_Helmet"),
                ("cds_armor_heavy_core_02_01_xenothreat", 2, "Armor_Torso"),
                ("cds_combat_light_legs_04_01_xenothreat", 3, "Armor_Legs"),
                ("behr_sniper_ballistic_01_tint01", 4, "wep_stocked_2"),
                ("nvtc_optics_tsco_x4_s2_LAMP", 5, "optics_attach"),
                (*self.RIFLE, "wep_stocked_3"),
                ("arma_barrel_supp_s2_02", 6, "barrel_attach")):
            log.feed(item(code, number, port))
        self.assertEqual(log.personal(0)["body"],
                         {"look": "bubble 1 3 0 1 0", "hand": "",
                          "slung": "p6:s|s71:q", "hip": "|"})
        # Attachments stay with their gun; a held helmet is off the head.
        log.feed(item(*self.RIFLE, "weapon_attach_hand_right"))
        body = log.personal(0)["body"]
        self.assertEqual((body["hand"], body["slung"]), ("s71:q", "p6:s|"))
        log.feed(item("rsi_odyssey_undersuit_helmet_01_01_01", 1,
                      "weapon_attach_hand_right"))
        body = log.personal(0)["body"]
        self.assertEqual((body["hand"], body["look"]),
                         ("helmet:", "bare 0 3 0 1 0"))

    def test_every_gun_and_armour_weight_can_be_drawn(self):
        for kind in SHAPES:
            figure("visor 1 1 1 1 1", f"{kind}:cdqsu", f"{kind}:|{kind}:q")
        faces = [len(figure(f"visor {n} {n} {n} {n} {n}").materials)
                 for n in range(5)]
        self.assertEqual(faces, sorted(faces))
        self.assertEqual([kind_of_gun(code) for code in (
            "ksar_shotgun_energy_01", "crlf_medgun_01_red01", "Drink_bottle",
            "volt_smg_energy_01", "asad_rifle_energy_01", "")],
            ["shotgun", "medgun", "item", "smg", "rifle", ""])

    def test_a_new_body_has_no_injuries_and_no_weapons(self):
        log = PlayerLog()
        log.feed(item(*self.RIFLE, "wep_stocked_3"))
        said = log.feed(notice("Severe Injury Detected - Left arm - Tier 1 "
                               "Treatment Required : "))
        self.assertEqual(said[0][1], "Severe injury: left arm, tier 1")
        self.assertEqual(log.personal(0)["injuries"][0]["tier"], 1)
        log.feed(item("body_01", 9, "Body_ItemPort"))
        me = log.personal(0)
        self.assertEqual((me["injuries"], me["slots"][1]["name"]), ([], ""))

    def test_a_contract_from_start_to_end(self):
        log = PlayerLog()
        log.feed(notice("Contract Shared: Not mine yet: ",
                        "00000000-0000-0000-0000-000000000000"))
        self.assertEqual(log.contracts, {})
        log.feed(notice('Contract Accepted:  Stop "Hibrow" Halford: '))
        log.feed(notice("New Objective: Go to the depot: ", goal="a"))
        # The game breaks this notice over three lines.
        first, rest = notice("Objective Complete: Go to the depot|: ",
                             goal="a").split("|")
        self.assertEqual(log.feed(first), [])
        self.assertEqual(log.feed("<2026-12-25T18:14:09.166Z> " + rest)[0][1],
                         "Objective complete: Go to the depot")
        self.assertEqual(log.contracts["m1"]["title"],
                         'Stop "Hibrow" Halford')
        self.assertTrue(log.contracts["m1"]["goals"]["a"]["done"])
        log.feed("<2026-12-25T18:29:51.793Z> [Notice] <MissionEnded> Received "
                 "MissionEnded push message for: mission_id m1 - state X")
        self.assertEqual(log.contracts, {})

    def test_the_tracked_contract_is_listed_once_and_first(self):
        jobs = [{"title": "Haul", "id": "x", "goals": {"a": {
                    "text": "Deliver 0/5 boxes", "done": False,
                    "failed": False}}},
                {"title": "Fight", "id": "", "goals": {}}]
        out = merge({"title": "Haul", "objectives_total": 1,
                     "current_objective": {"text": "Deliver 3/5 boxes"}},
                    jobs)
        self.assertEqual([job["title"] for job in out], ["Haul", "Fight"])
        self.assertEqual([goal["text"] for goal in out[0]["goals"]],
                         ["Deliver 3/5 boxes"])
        self.assertEqual(merge({}, []), [])

    def test_half_written_lines_and_a_new_log(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Game.log"
            line = item(*self.RIFLE, "wep_stocked_3").encode()
            path.write_bytes(line[:60])
            reader = LogReader(path)
            reader.poll()
            path.write_bytes(line + b"\r\n")
            reader.poll()
            slot = reader.state["personal"]["slots"][1]
            self.assertEqual(slot["name"], 'S71 "Purgatory Camo" Rifle')
            path.write_bytes(b"new\n")
            reader.poll()
            self.assertEqual(reader.state["personal"]["slots"][1]["name"], "")

    def test_finished_refinery_orders_are_reported_once(self):
        log = PlayerLog()
        nobody = "00000000-0000-0000-0000-000000000000"
        text = "A Refinery Work Order has been Completed at Levski"
        self.assertEqual(log.feed(notice(text + ": ", nobody))[0][1:],
                         ("Refinery order complete: Levski", "refinery"))
        for echo in (f'<2026-10-06T18:24:27.915Z>    "{text}: " [2]',
                     "<2026-10-06T18:24:27.917Z> [Notice] <UpdateNotification"
                     f'Item> Notification "{text}: " [2], Action: Next [X]'):
            self.assertEqual(log.feed(echo), [])
        self.assertEqual(log.feed(notice(
            "3 Refinery Work Orders have been Completed at Levski: ",
            nobody))[0][1], "3 refinery orders complete: Levski")

    def test_item_names(self):
        for code, name in (("behr_rifle_ballistic_01_unknown9",
                            "P4-AR Rifle"),
                           ("Drink_bottle_cruz_01_lux_a", "Drink"),
                           ("GPI_ReadableChip_Keycard_A", "Keycard")):
            self.assertEqual(item_name(code), name)


class ContractTests(unittest.TestCase):
    HAUL = "017a47e2-00ba-446f-bacc-db1c1a899958"

    def test_the_log_names_the_contract(self):
        log = PlayerLog()
        log.feed("<2026-12-25T18:10:34.514Z> [Notice] <CLocalMissionPhase"
                 "Marker::CreateMarker> Creating objective marker: missionId "
                 "[m1], generator name [X], contract [Y], contractDefinitionId"
                 f"[{self.HAUL}], objectiveId [o]")
        log.feed(notice("Contract Accepted:  Haul: "))
        self.assertEqual(log.contracts["m1"]["id"], self.HAUL)
        # The end is logged first; the notice on screen may never come.
        said = log.feed("<2026-12-25T18:29:51.793Z> [Notice] <MissionEnded> "
                        "Received MissionEnded push message for: mission_id "
                        "m1 - mission_state MISSION_STATE_COMPLETED [X]")
        self.assertEqual(said[0][1:], ("Contract complete: Haul", "good"))
        self.assertEqual(log.feed(notice("Contract Complete: Haul: ")), [])
        self.assertEqual([row[1] for row in log.finished], [self.HAUL])

    def test_what_a_contract_gives(self):
        haul = contracts.facts(self.HAUL, frozenset(), {})
        self.assertEqual((haul["kind"], haul["rep"], haul["pay"],
                          haul["missing"]), ("hauling", 425, 0, 1))
        name = haul["blueprints"][0]["name"]
        haul = contracts.facts(self.HAUL, {name.casefold()}, {self.HAUL: 70_000})
        self.assertEqual((haul["pay"], haul["paidBefore"], haul["missing"]),
                         (70_000, True, 0))
        for unknown in ("", "nothing"):
            self.assertEqual(contracts.facts(unknown, (), {})["blueprints"], [])

    def test_every_pool_and_variant_exists(self):
        tables = contracts._tables()
        for entry in tables["contracts"].values():
            if isinstance(entry, str):
                self.assertIsInstance(tables["contracts"][entry], dict)
            else:
                self.assertTrue(set(entry.get("pools", ()))
                                <= set(tables["pools"]))

    def test_pay_is_learned_from_one_clear_rise(self):
        watch = PayWatch()
        watch.balance(0, 1000)
        watch.finished(20, "a")
        watch.balance(21, 46_000)
        self.assertEqual(watch.settle(25), {})
        self.assertEqual(watch.settle(28), {"a": 45_000})
        self.assertEqual(watch.settle(29), {})

    def test_unclear_pay_is_not_guessed(self):
        for balances, done in (
                ([(0, 1000), (21, 500)], ["a"]),                # you spent
                ([(0, 1000), (21, 2000), (23, 2500)], ["a"]),   # other money
                ([(0, 1000), (21, 2000)], ["a", "b"]),          # which one?
                ([(0, 1000)], ["a"]), ([(21, 2000)], ["a"])):
            watch = PayWatch()
            for at, value in balances:
                watch.balance(at, value)
            for contract in done:
                watch.finished(20, contract)
            self.assertEqual(watch.settle(40), {}, (balances, done))


class RockTests(unittest.TestCase):
    ROCK = {"mass": 7000, "resistance": 36, "instability": 214}
    ARBOR = {"name": "Arbor MH1"}

    def test_break_advice(self):
        weak = advise(self.ROCK, self.ARBOR)
        self.assertFalse(weak["breaks"])
        self.assertAlmostEqual(weak["share"], 1.088, 3)
        self.assertIn("OptiMax", weak["text"])
        self.assertTrue(advise(self.ROCK, self.ARBOR, "OptiMax")["breaks"])
        self.assertAlmostEqual(
            advise(self.ROCK, self.ARBOR, counted=True)["share"], 0.935, 3)
        two = advise(self.ROCK, {**self.ARBOR, "count": 2})
        self.assertAlmostEqual(two["share"], weak["share"] / 2)
        small = advise({"mass": 300, "resistance": 0}, {"name": "Helix I"})
        self.assertEqual(small["title"], "GO CAREFULLY")
        self.assertFalse(advise({"mass": 9, "resistance": 100}, self.ARBOR)
                         ["breaks"])
        self.assertFalse(advise({}, self.ARBOR)["have"])

    def test_a_crafted_laser_is_stronger(self):
        rock, setup = {"mass": 7000, "resistance": 0}, {"name": "Helix I"}
        plain = advise(rock, setup)["share"]
        made = advise(rock, setup, crafted={"Helix I": 25})["share"]
        self.assertAlmostEqual(made, plain / 1.25)
        self.assertEqual(advise(rock, setup, crafted={"Pitman": 25})["share"],
                         plain)                         # another laser
        self.assertEqual(clean_crafted({"Helix I": 900, "Pitman": 0, "?": 5,
                                        "Lancet MH1": "x"}), {"Helix I": 44})
        self.assertEqual(clean_crafted(None), {})

    def test_a_setup_never_has_more_modules_than_slots(self):
        self.assertEqual(clean_setup({"name": "gone", "count": "x",
                                      "modules": ["Surge", "?", "Brandt"]}),
                         {"name": "Arbor MH1", "count": 1,
                          "modules": ["Surge"]})

    def test_reads_the_scan_text(self):
        want = {"mass": 7250.5, "resistance": 36.0, "instability": 214.04}
        self.assertEqual(parse_rock(["MASS: 7,250.5", "RESlSTANCE  36%",
                                     "INSTABILITY: 214.04"]), want)
        self.assertEqual(parse_rock(["MASS", "7250.5", "RESISTANCE", "36 %",
                                     "INSTABILITY", "214.04"]), want)
        self.assertIsNone(parse_rock(["MASS: 7000"]))

    SCAN = ["TUNGSTEN (ORE)", "MASS:  117704", "RESISTANCE:  6%",
            "INSTABILITY:  46.42", "COMPOSITION  48.31 SCU",
            "SER  8.61%  LARANITE (RAW)  510", "14.65%  TUNGSTEN(ORE)  902",
            "68.12%  TUNGSTEN (ORE)  363", "8.60%  INERTMATERIALS"]

    def test_works_out_the_scu_of_each_material(self):
        rock = parse_rock(self.SCAN)
        self.assertEqual((rock["mass"], rock["total"]), (117704, 48.31))
        self.assertEqual([(part["name"], part["quality"], part["scu"])
                          for part in rock["parts"]],
                         [("Tungsten", "363", 32.91), ("Tungsten", "902", 7.08),
                          ("Laranite", "510", 4.16),
                          ("Inert materials", "", 4.15)])

    def test_a_lasered_rock_with_misread_letters(self):
        lines = ["MASS:  117704", "RESISTANCE:  -51%  3%",
                 "INSTABILITY:  +100%  92.85", "IMPOUBE",
                 "COMPOSITION  48.31 ScU", "8.6 1%  LArANIT E (rAW)  510",
                 "14.65%  TUNGSTENE(ORE) 902", "68.12%TUNGSTELI(ORE)   363",
                 "8.60  NERT MATERIALS"]
        rock, clean = parse_rock(lines), parse_rock(self.SCAN)
        self.assertEqual((rock["resistance"], rock["instability"]), (3, 92.85))
        self.assertEqual(rock["parts"], clean["parts"])

    def test_a_slip_does_not_change_what_is_shown(self):
        settler, clean = RockSettler(), parse_rock(self.SCAN)
        slip = parse_rock([line.replace("363", "303") for line in self.SCAN])
        self.assertFalse(settler.feed(clean))
        self.assertTrue(settler.feed(clean))            # the numbers
        settler.feed(slip)
        settler.feed(clean)
        self.assertEqual(settler.value, clean)
        for reading in (slip, None, {**clean, "mass": 1177041.0}, clean):
            self.assertFalse(settler.feed(reading))
        other = {"mass": 9000.0, "resistance": 5.0, "instability": 20.0}
        settler.feed(other)
        self.assertTrue(settler.feed(other))
        self.assertEqual(settler.value, other)          # no old materials

    def test_a_misread_composition_gives_no_amounts(self):
        for good, bad in (("68.12%", "63.12%"), ("48.31", "4831"),
                          ("8.61%", "")):
            lines = [line.replace(good, bad) for line in self.SCAN]
            rock = parse_rock(lines)
            self.assertEqual(rock["mass"], 117704)      # still of use
            self.assertNotIn("parts", rock)

    def test_other_text_is_no_rock(self):
        self.assertIsNone(parse_rock(["COMPOSITION", "GOLD 34%"]))

    def test_every_ship_ore_has_facts(self):
        for ore in MiningData().ores:
            self.assertEqual(len(facts(ore["name"])["crack"]), 4)


class HullTests(unittest.TestCase):
    def test_every_kind_can_be_built(self):
        for kind in ("fighter", *(kind for kind, _names in KINDS)):
            self.assertGreater(len(hull(kind).faces), 40, kind)

    def test_ships_get_a_fitting_shape(self):
        for name, kind in (("MISC Prospector", "miner"), ("ARGO MOLE", "miner"),
                           ("Anvil Hornet F7C", "fighter"),
                           ("Drake Cutlass Black", "hauler"),
                           ("RSI Polaris", "capital"), ("Greycat ROC", "rover"),
                           ("Something New", "fighter")):
            self.assertEqual(kind_of(name), kind, name)


class ScreenTests(unittest.TestCase):
    def test_finds_the_edge(self):
        self.assertTrue(is_edge("DISPLAY3", 2560, 720))
        self.assertTrue(is_edge("DISPLAY3", 720, 2560))
        self.assertTrue(is_edge("XENEON EDGE", 1280, 360))
        self.assertFalse(is_edge("DISPLAY1", 2560, 1440))



class ModelTests(unittest.TestCase):
    def test_solid_shapes_are_closed_and_look_outwards(self):
        import numpy as np
        from cockpit import bodyview, smooth
        from cockpit.hulls import ENGINE, builder_for, fine
        with fine():
            shapes = [builder_for(name)() for name in
                      ("RSI Salvation", "Anvil Hornet F7C", "Origin M80")]
            shapes.append(bodyview.parts("visor 3 3 2 3 3", "s71:qs"))
        for faces in shapes:
            # The glow of an engine is only a disc.
            points, normals, kind = smooth.triangles(
                [face for face in faces if face[1] != ENGINE])
            self.assertEqual(len(points), len(normals))
            self.assertEqual(len(points), 3 * (len(kind) // 3))
            self.assertTrue(np.isfinite(normals).all())
            a, b, c = points[::3], points[1::3], points[2::3]
            turn = np.cross(b - a, c - a)
            # A closed surface: its faces' areas cancel out.
            self.assertLess(np.abs(turn.sum(axis=0)).max(), .001)
            self.assertGreater(np.einsum("ij,ij->i", a, np.cross(b, c)).sum(),
                               0)

    def test_only_real_corners_of_a_shape_are_lit(self):
        import numpy as np
        from cockpit.solid import edges
        # Two triangles of a flat square, and one standing up on its side.
        a, b, c, d, top = ((0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0),
                           (.5, 0, 1))
        points = np.array([a, b, c, a, c, d, b, a, top], float)
        out = edges(points, np.zeros(9, int)).reshape(3, 3, 3)
        unlit = (out == 1).all(axis=1)          # triangle, edge
        self.assertEqual(unlit.tolist(), [[False, True, False],
                                          [False, False, True],
                                          [False, False, False]])
        other = edges(points, np.repeat([0, 1, 0], 3)).reshape(3, 3, 3)
        self.assertFalse((other == 1).all(axis=1).any())    # two materials
        self.assertEqual(len(edges(np.zeros((0, 3)), np.zeros(0, int))), 0)

    def test_an_outline_with_an_inward_corner_is_filled_once(self):
        from cockpit.smooth import _ears
        shape = [(0, 0, 0), (4, 0, 0), (4, 1, 0), (1, 1, 0), (1, 4, 0),
                 (0, 4, 0)]
        area = 0.0
        for a, b, c in _ears(shape):
            area += abs((b[0] - a[0]) * (c[1] - a[1])
                        - (b[1] - a[1]) * (c[0] - a[0])) / 2
        self.assertAlmostEqual(area, 7)

    def test_a_stronger_shield_side_grows_and_the_rest_shrink(self):
        from cockpit.shipview import shares
        self.assertEqual(shares([1.0] * 4), [1.0] * 4)
        front, back, left, right = shares([1.0, .7, .7, .7])
        self.assertGreater(front, 1)
        self.assertTrue(back == left == right < 1)
        self.assertEqual(shares([0.0] * 4), [0.0] * 4)
        self.assertEqual(shares([]), [])


class FrameTests(unittest.TestCase):
    def test_rate_needs_two_counts_of_the_same_monitor(self):
        from cockpit.frames import FrameCounter
        meter = FrameCounter()
        counts = iter((100, 260, 5, 2 ** 32 - 50, 50))
        meter.count = lambda _monitor: next(counts)
        self.assertEqual(meter.rate("A", 10.0), 0)
        self.assertEqual(meter.rate("A", 11.0), 160)
        self.assertEqual(meter.rate("B", 12.0), 0)      # the game moved
        self.assertEqual(meter.rate("", 13.0), 0)       # not in front
        self.assertEqual(meter.rate("B", 14.0), 0)
        self.assertEqual(meter.rate("B", 15.0), 100)    # the counter wraps


class HaulingTests(unittest.TestCase):
    def setUp(self):
        from cockpit import hauling
        self.h = hauling
        market = hauling.demo_market()
        self.found = hauling.routes(market["rows"], market["known"])

    def test_a_run_is_limited_by_hold_stock_and_money(self):
        gold = next(one for one in self.found if one["ware"] == "Gold")
        self.assertEqual(self.h.run(gold, 96, 0)["load"], 96)
        self.assertEqual(self.h.run(gold, 5000, 0)["load"], 412)
        trip = self.h.run(gold, 96, 100_000)
        self.assertEqual((trip["load"], trip["cost"]), (17, 17 * 5820))
        self.assertEqual(trip["profit"], 17 * 690)
        self.assertAlmostEqual(trip["time"], sum(trip["parts"].values()))
        self.assertIsNone(self.h.run(gold, 96, 100))

    def test_filters_and_order(self):
        best = self.h.best
        self.assertTrue(all(one["stock"] >= 200 for one in
                            best(self.found, 200, only=("stock",))))
        self.assertTrue(all(one["start"]["auto"] and one["stop"]["auto"]
                            for one in best(self.found, 96, only=("auto",))))
        self.assertFalse(any(one["heavy"] for one in
                             best(self.found, 96, only=("light",))))
        self.assertEqual([one["ware"] for one in
                          best(self.found, 96, words="gold 18")], ["Gold"])
        for sort, key, up in (("minute", "minute", False), ("fast", "time",
                              True), ("cheap", "cost", True)):
            values = [one[key] for one in best(self.found, 96, sort=sort)]
            self.assertEqual(values, sorted(values, reverse=not up))

    def test_contracts_and_the_newest_saved_prices(self):
        found, day = self.h.load_contracts()
        self.assertGreater(len(found), 250)
        self.assertEqual(day, "2026-06-01")
        nyx = self.h.pick(found, 96, "TRAINEE", nyx=True, fits=True)
        self.assertTrue(nyx and all(job["scu"] <= 96 for job in nyx))
        with tempfile.TemporaryDirectory() as folder:
            own, other = Path(folder) / "a.json", Path(folder) / "b.json"
            self.assertEqual(self.h.load_market(own, other), {})
            own.write_text('{"fetched": 5, "rows": [{}]}')
            other.write_text('{"fetched": 9, "rows": [{}, {}]}')
            self.assertEqual(len(self.h.load_market(own, other)["rows"]), 2)
            other.write_text("broken")
            self.assertEqual(self.h.load_market(own, other)["fetched"], 5)


class NotesTests(unittest.TestCase):
    def test_saved_once_copied_and_never_over_a_broken_file(self):
        from cockpit.notes import Notes
        with tempfile.TemporaryDirectory() as folder:
            own, other = Path(folder) / "n.txt", Path(folder) / "o.txt"
            other.write_text("from the overlay", encoding="utf-8")
            notes = Notes(True, None, own, other)
            self.assertEqual(notes.text, "from the overlay")
            notes.add("Größe → 5")
            notes.save()
            self.assertEqual(Notes(True, None, own, other).text,
                             "from the overlay\nGröße → 5\n")
            self.assertEqual(other.read_text(encoding="utf-8"),
                             "from the overlay")
            own.write_bytes(b"\xff\xfe\x00bad")
            broken = Notes(True, None, own, other)
            said = []
            broken.failed.connect(said.append)
            broken.add("x")
            broken.save()
            self.assertTrue(said)
            self.assertEqual(own.read_bytes(), b"\xff\xfe\x00bad")


if __name__ == "__main__":
    unittest.main()
