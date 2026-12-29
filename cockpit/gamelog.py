"""What the game writes in its own log: your weapons, injuries and contracts.

The telemetry has none of this except the one tracked contract. The log file
is only read, never written, and nothing from it leaves this computer.
"""
from __future__ import annotations

import json
import re
import threading
import time
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

from .gear import kind_of_gun, mod_of, weight_of
from .servers import Visits

DATA = Path(__file__).with_name("data") / "handheld.json"
SLOTS = (("wep_stocked_2", "BACK 1"), ("wep_stocked_3", "BACK 2"),
         ("wep_sidearm", "SIDEARM"), ("utility_attach_1", "UTILITY 1"),
         ("utility_attach_2", "UTILITY 2"))
HAND = "weapon_attach_hand_right"
ARMOR = ("Armor_Helmet", "Armor_Torso", "Armor_Arms", "Armor_Legs", "backpack")
MOUNTS = ("optics_attach", "barrel_attach", "underbarrel_attach")
USED_UP = re.compile(r"consumable|^drink|^food", re.I)
USED_UP_SECONDS = 20                # a used MedPen is never reported as gone
FRESH_SECONDS = 600
CHUNK = 2_000_000
DEMO_CONTRACTS = ("017a47e2-00ba-446f-bacc-db1c1a899958",
                  "c7ddca23-7abd-4b5e-8697-cd7e750476df")

_STAMP = re.compile(r"<(\d{4}-\d\d-\d\dT[\d:.]+Z)>\s?")
_ITEM = re.compile(r"<AttachmentReceived>.*?Attachment\[[^,\]]*, ([^,\]]*), "
                   r"(\d+)\].*?Port\[([^\]]*)\]")
_NOTICE = re.compile(r'Added notification "(.*)" \[\d+\]', re.S)
_IDS = re.compile(r"MissionId: \[([^\]]*)\](?:, ObjectiveId: \[([^\]]*)\])?")
_INJURY = re.compile(r"(\w+) Injury Detected - (.+?) - Tier (\d)")
_ENDED = re.compile(r"<MissionEnded>.*?mission_id (\S+)|"
                    r"<EndMission>.*?MissionId\[([^\]]*)\]")
_REFINED = re.compile(r"(?:An?|(\d+)) Refinery Work Orders? "
                      r"ha(?:s|ve) been Completed at (.+)", re.I)
_CONTRACT = re.compile(r"missionId \[([^\]]+)\].*?"
                       r"contractDefinitionId ?\[([^\]]+)\]")
_NOBODY = re.compile(r"^[0-]*$")


@lru_cache(maxsize=1)
def _names() -> dict:
    return json.loads(DATA.read_text(encoding="utf-8"))


@lru_cache(maxsize=256)
def item_name(code: str) -> str:
    """'gmni_rifle_ballistic_01_mr01' -> 'S71 Rifle'."""
    words = code.casefold().split("_")
    for count in range(len(words), 1, -1):
        name = _names().get("_".join(words[:count]))
        if name:
            return name
    for word in ("keycard", "drink", "food"):
        if word in words:
            return word.capitalize()
    plain = [word for word in words if not re.fullmatch(r"\d+|gpi", word)]
    return " ".join(plain).capitalize()


def _seconds(line: str) -> float:
    found = _STAMP.match(line)
    try:
        return datetime.fromisoformat(
            found[1].replace("Z", "+00:00")).timestamp()
    except (TypeError, ValueError):
        return time.time()


class PlayerLog:
    """Follows one play session, line by line."""

    def __init__(self):
        self.items: dict[str, tuple[str, str]] = {}     # port -> code, id
        self.worn: dict[str, tuple[str, str]] = {}      # the same for armour
        self.mods: dict[str, dict[str, str]] = {}       # gun id -> its parts
        self._gun = ""              # the gun that the next parts belong to
        self.held_since = 0.0
        self.injuries: dict[str, dict] = {}
        self.contracts: dict[str, dict] = {}
        self.finished: list[tuple[float, str]] = []     # time, contract
        self._told: set[str] = set()        # missions whose end is reported
        self._kinds: dict[str, str] = {}    # mission -> contract in the files
        self.servers = Visits()
        self._open = ""             # a notice that runs over several lines

    def feed(self, line: str) -> list[tuple[float, str, str]]:
        """Take one line; returns (time, text, tone) for the event log."""
        if self._open:
            self._open += "\n" + _STAMP.sub("", line, count=1)
            if '" [' not in line and self._open.count("\n") < 6:
                return []
            line, self._open = self._open, ""
        elif 'Added notification "' in line and '" [' not in line:
            self._open = line
            return []
        self.servers.feed(line)
        if "<AttachmentReceived>" in line:
            return self._item(line)
        elif "Added notification" in line:
            return self._notice(line)
        elif "contractDefinitionId" in line:
            found = _CONTRACT.search(line)
            if found:
                self._kinds[found[1]] = found[2]
                if found[1] in self.contracts:
                    self.contracts[found[1]]["id"] = found[2]
        elif "MissionEnded>" in line or "<EndMission>" in line:
            found = _ENDED.search(line)
            if found:
                return self._ended(line, found[1] or found[2])
        return []

    def _ended(self, line: str, mission: str) -> list[tuple[float, str, str]]:
        """The end is always logged; the notice on screen often is not."""
        job = self.contracts.pop(mission, None)
        if job is None:
            return []
        complete = "MISSION_STATE_COMPLETED" in line or "[Complete]" in line
        if not complete and "MISSION_STATE_FAILED" not in line \
                and "[Fail]" not in line:
            return []
        when = _seconds(line)
        if complete and job["id"]:
            self.finished.append((when, job["id"]))
        self._told.add(mission)
        return [(when, f"Contract {'complete' if complete else 'failed'}: "
                 f"{job['title'] or 'Contract'}", "good" if complete else "bad")]

    # -- weapons -------------------------------------------------------
    def _item(self, line: str) -> list[tuple[float, str, str]]:
        found = _ITEM.search(line)
        if not found:
            return []
        code, number, port = found.groups()
        if port == "Body_ItemPort":     # a new body: everything is put on anew
            for known in (self.items, self.worn, self.mods, self.injuries):
                known.clear()
            return []
        if port in ARMOR:
            self.worn[port] = (code, number)
            return []
        if port in MOUNTS:          # listed right after the gun they are on
            if self._gun:
                self.mods.setdefault(self._gun, {})[port] = mod_of(code)
            return []
        if code == "Default" or port not in (HAND, *dict(SLOTS)):
            return []
        self._gun = number
        events = []
        if port == HAND:
            # A helmet in the hand is no longer on the head.
            self.worn = {place: item for place, item in self.worn.items()
                         if item[1] != number}
            # What was held and never put back has been dropped.
            before = self.items.get(HAND)
            if before and before[1] != number:
                self._forget(before[1])
            self.held_since = _seconds(line)
            if not USED_UP.search(code):
                events = [(_seconds(line), f"Drew {item_name(code)}", "gear")]
        else:
            if self.items.get(HAND) == (code, number):
                events = [(_seconds(line), f"Put away {item_name(code)}",
                           "gear")]
            self._forget(number)
        self.items[port] = (code, number)
        return events

    def _forget(self, number: str) -> None:
        self.items = {port: item for port, item in self.items.items()
                      if item[1] != number}

    def personal(self, now: float) -> dict:
        held = self.items.get(HAND, ("", ""))[0]
        if USED_UP.search(held) and now - self.held_since > USED_UP_SECONDS:
            held = ""
        slots = [{"slot": label, "code": self.items.get(port, ("", ""))[0]}
                 for port, label in SLOTS]
        return {"hand": item_name(held) if held else "",
                "body": self.body(held),
                "slots": [{"slot": slot["slot"], "name":
                           item_name(slot["code"]) if slot["code"] else "",
                           "drawn": bool(held) and slot["code"] == held}
                          for slot in slots],
                "injuries": list(self.injuries.values())}

    def body(self, held: str) -> dict:
        """What the hologram shows, as plain words: the kind of helmet and
        the weight of each armour piece; every gun with its attachments."""
        look = ""
        if self.worn:
            codes = [self.worn.get(port, ("", ""))[0] for port in ARMOR]
            helmet = codes[0].casefold()
            style = ("bare" if weight_of(helmet) == "0" or helmet == "default"
                     else "bubble" if "undersuit" in helmet else "visor")
            look = " ".join([style, *map(weight_of, codes)])

        def shape(port: str) -> str:
            code, number = self.items.get(port, ("", ""))
            if not code or (port != HAND and held
                            and number == self.items[HAND][1]):
                return ""
            mods = "".join(sorted(self.mods.get(number, {}).values()))
            return f"{kind_of_gun(code)}:{mods}"
        return {"look": look, "hand": shape(HAND) if held else "",
                "slung": f"{shape('wep_stocked_2')}|{shape('wep_stocked_3')}",
                "hip": f"{shape('wep_sidearm')}|{shape('utility_attach_1')}"}

    # -- notices -------------------------------------------------------
    def _notice(self, line: str) -> list[tuple[float, str, str]]:
        found = _NOTICE.search(line)
        if not found:
            return []
        when = _seconds(line)
        text = " ".join(found[1].split()).strip(" :")
        hurt = _INJURY.search(text)
        if hurt:
            word, part, tier = hurt.groups()
            self.injuries[part.casefold()] = {
                "part": part, "tier": int(tier), "word": word}
            return [(when, f"{word} injury: {part.lower()}, tier {tier}",
                     "bad")]
        if text.startswith("Medical Bed: The bed has restored"):
            self.injuries.clear()
            return [(when, "Healed in a medical bed", "good")]
        refined = _REFINED.match(text)
        if refined:
            count, place = refined.groups()
            what = (f"{count} refinery orders" if int(count or 1) > 1
                    else "Refinery order")
            return [(when, f"{what} complete: {place}", "refinery")]
        kind, _, rest = text.partition(": ")
        rest = rest.strip()
        ids = _IDS.search(line)
        mission, objective = (ids[1], ids[2] or "") if ids else ("", "")
        if kind == "Contract Shared":
            return [(when, f"Contract shared: {rest}", "")]
        if _NOBODY.match(mission):
            return []
        if kind == "Contract Accepted":
            job = self.contracts.setdefault(mission,
                                            self._job(mission))
            job["title"] = rest
            return [(when, f"Contract accepted: {rest}", "")]
        if kind in ("Contract Complete", "Contract Failed",
                    "Contract Withdrawn"):
            if self.contracts.pop(mission, None) is None \
                    and mission in self._told:
                return []
            self._told.add(mission)
            if kind == "Contract Complete" and mission in self._kinds:
                self.finished.append((when, self._kinds[mission]))
            return [(when, f"{kind.capitalize()}: {rest}",
                     {"Complete": "good", "Failed": "bad"}.get(
                         kind.split()[1], ""))]
        if kind in ("New Objective", "Objective Complete", "Objective Failed",
                    "Objective Withdrawn"):
            goals = self.contracts.setdefault(
                mission, self._job(mission))["goals"]
            state = kind.split()[1]
            key = objective or rest
            if state == "Withdrawn":
                goals.pop(key, None)
                return []
            goals[key] = {"text": rest, "done": state == "Complete",
                          "failed": state == "Failed"}
            tone = {"Complete": "good", "Failed": "bad"}.get(state, "")
            return [(when, f"{kind.capitalize()}: {rest}", tone)]
        return []

    def _job(self, mission: str) -> dict:
        return {"title": "", "goals": {},
                "id": self._kinds.get(mission, "")}


def find_log(profile: Path | None) -> Path | None:
    """The newest Game.log next to the game's settings file."""
    if profile is None:
        return None
    logs = [path / "Game.log" for path in profile.parents[6].iterdir()
            if (path / "Game.log").is_file()]
    return max(logs, key=lambda path: path.stat().st_mtime, default=None)


def merge(tracked: dict, jobs: list[dict]) -> list[dict]:
    """The contract the game tracks first, then the others from the log."""
    title = (tracked.get("title") or "").strip()
    goal = ((tracked.get("current_objective") or {}).get("text") or "").strip()
    match = None
    if title:
        same = [job for job in jobs if job["title"] == title]
        texts = [job for job in same or jobs if not job["title"] or same
                 if any(g["text"] == goal for g in job["goals"].values())]
        match = (texts or same or [None])[0]
    out = []
    if title:
        goals = [dict(g) for g in match["goals"].values()] if match else []
        if goal and all(g["done"] or g["text"] != goal for g in goals):
            # The counters in the game's own text move on; the log's do not.
            plain = re.sub(r"\d+", "", goal)
            goals = [g for g in goals if g["done"]
                     or re.sub(r"\d+", "", g["text"]) != plain]
            goals.append({"text": goal, "done": False, "failed": False})
        out.append({"title": title, "id": match["id"] if match else "",
                    "giver": tracked.get("giver_name") or "",
                    "tracked": True, "goals": goals,
                    "done": int(tracked.get("objectives_completed") or 0),
                    "total": int(tracked.get("objectives_total") or 0),
                    "ends": float(tracked.get("ends_at_unix_ms") or 0)})
    for job in reversed(jobs):
        if job is not match and (job["title"] or job["goals"]):
            goals = [dict(g) for g in job["goals"].values()]
            out.append({"title": job["title"] or "Contract",
                        "id": job["id"], "giver": "",
                        "tracked": False, "goals": goals,
                        "done": sum(g["done"] for g in goals),
                        "total": len(goals), "ends": 0.0})
    return out


def demo_lines() -> list[str]:
    """What the game would log for the demo's pilot, in its own format."""
    now = time.time()

    def line(ago: int, text: str) -> str:
        stamp = datetime.fromtimestamp(now - ago, timezone.utc)
        return f"<{stamp:%Y-%m-%dT%H:%M:%S}.000Z> [Notice] {text}"

    def item(ago: int, code: str, number: int, port: str) -> str:
        return line(ago, f"<AttachmentReceived> Player[DemoPilot] Attachment["
                    f"{code}_{number}, {code}, {number}] Status[persistent] "
                    f"Port[{port}] Elapsed[1.0] [Inventory]")

    def notice(ago: int, text: str, mission: str = "", goal: str = "") -> str:
        return line(ago, '<SHUDEvent_OnNotification> Added notification "'
                    f'{text}: " [1] to queue. New queue size: 1, MissionId: '
                    f"[{mission}], ObjectiveId: [{goal}] [Missions]")

    def kind(ago: int, mission: str, contract: str) -> str:
        return line(ago, "<CLocalMissionPhaseMarker::CreateMarker> Creating "
                    f"objective marker: missionId [{mission}], generator name "
                    f"[Demo], contract [Demo], contractDefinitionId[{contract}"
                    "], objectiveId [a] [Missions]")

    return [
        kind(841, "m1", DEMO_CONTRACTS[0]), kind(421, "m2", DEMO_CONTRACTS[1]),
        item(900, "rrs_specialist_heavy_helmet_04_04_01", 6, "Armor_Helmet"),
        item(900, "cds_armor_heavy_core_02_01_xenothreat", 7, "Armor_Torso"),
        item(900, "cds_combat_medium_arms_03_03_xenothreat", 8, "Armor_Arms"),
        item(900, "cds_armor_heavy_legs_02_04_xenothreat", 9, "Armor_Legs"),
        item(900, "rrs_combat_heavy_backpack_01_03_01", 10, "backpack"),
        item(900, "gmni_rifle_ballistic_01_mr01", 1, "wep_stocked_3"),
        item(900, "nvtc_optics_tsco_x4_s2", 11, "optics_attach"),
        item(900, "arma_barrel_supp_s2_02", 12, "barrel_attach"),
        item(900, "ksar_shotgun_energy_01", 2, "wep_stocked_2"),
        item(900, "klwe_pistol_energy_01", 3, "wep_sidearm"),
        item(900, "grin_multitool_01", 4, "utility_attach_1"),
        item(900, "utfl_melee_01", 5, "utility_attach_2"),
        notice(840, "Contract Accepted:  Junior Haul: Ore for Levski", "m1"),
        notice(840, "New Objective: Pick up 5 boxes at Rayari", "m1", "a"),
        notice(610, "Objective Complete: Pick up 5 boxes at Rayari",
               "m1", "a"),
        notice(609, "New Objective: Deliver 0/5 boxes to Levski", "m1", "b"),
        notice(420, "Contract Accepted:  Remove Hostile Forces", "m2"),
        notice(420, "New Objective: Go to Moraine Depot", "m2", "a"),
        notice(300, "Objective Complete: Go to Moraine Depot", "m2", "a"),
        notice(299, "New Objective: Neutralize the hostiles", "m2", "b"),
        item(280, "gmni_rifle_ballistic_01_mr01", 1,
             "weapon_attach_hand_right"),
        notice(190, "Minor Injury Detected - Left arm - Tier 3 Treatment "
               "Required ")]


class LogReader(threading.Thread):
    """Reads new lines twice a second. ``state`` is replaced, never changed."""
    PAUSE = 0.5

    def __init__(self, path: Path | None):
        super().__init__(name="game-log", daemon=True)
        self.path = path
        self.state: dict = {"personal": PlayerLog().personal(0), "jobs": [],
                            "visits": [], "menu": False, "loading": False}
        self.events: deque = deque(maxlen=200)
        self.finished: deque = deque(maxlen=20)
        self._log = PlayerLog()
        self._at = 0
        self._rest = b""
        self._grown = 0.0
        self._more = False
        self._quit = threading.Event()

    def stop(self) -> None:
        self._quit.set()

    def run(self) -> None:
        while self.path is not None and not self._quit.is_set():
            try:
                self.poll()
            except OSError:
                pass                # the game is starting, or not installed
            # A long log is caught up in pieces, so the screen stays smooth.
            self._quit.wait(0.03 if self._more else self.PAUSE)

    def poll(self) -> None:
        info = self.path.stat()
        if info.st_size < self._at:     # the game started a new log
            self._log, self._at, self._rest = PlayerLog(), 0, b""
        if info.st_size > self._at:
            with open(self.path, "rb") as file:
                file.seek(self._at)
                new = file.read(CHUNK)
            self._at += len(new)
            self._grown = max(info.st_mtime, time.time() if self._grown else 0)
            *lines, self._rest = (self._rest + new).split(b"\n")
            for line in lines:
                self.events.extend(self._log.feed(
                    line.decode("utf-8", "replace").rstrip("\r")))
        self._more = info.st_size > self._at
        if self._more:
            return
        self._publish()

    def _publish(self) -> None:
        self.finished.extend(self._log.finished)
        self._log.finished.clear()
        self.state = {
            "personal": self._log.personal(time.time()),
            "visits": [dict(row) for row in self._log.servers.list],
            "menu": self._log.servers.menu,
            "loading": self._log.servers.loading,
            "jobs": [{"title": job["title"], "id": job["id"],
                      "goals": dict(job["goals"])}
                     for job in self._log.contracts.values()]}

    @property
    def grown(self) -> float:
        """When the game last wrote to it."""
        return self._grown

    @property
    def fresh(self) -> bool:
        """False for the log of a game that is no longer running."""
        return time.time() - self._grown < FRESH_SECONDS

    def show(self, lines: list[str]) -> None:
        """Take these lines in place of a file, for the demo."""
        for line in lines:
            self.events.extend(self._log.feed(line))
        self._grown = float("inf")
        self._publish()

    def heal(self, part: str) -> None:
        """The player says so: the game does not log every treatment."""
        self._log.injuries.pop(part.casefold(), None)
        self._publish()
