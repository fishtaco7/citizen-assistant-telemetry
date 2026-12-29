"""Which warnings apply right now, and the sounds that go with them."""
from __future__ import annotations

import math
import os
import struct
import sys
import wave
from pathlib import Path

# In order of urgency: the first one that applies is shown and heard.
ALERTS = (
    # key, banner, spoken, in words for Settings, red (else amber), repeats
    ("missile", "INCOMING MISSILE", "Incoming missile",
     "The game's missile light turns red.", True, True),
    ("pullup", "PULL UP", "Pull up",
     "You are about to hit the ground.", True, True),
    ("oxygen", "OXYGEN LOW", "Oxygen low",
     "Your oxygen drops below 25%.", True, True),
    ("lock", "MISSILE LOCK", "Missile lock",
     "The game's missile light turns amber.", False, True),
    ("hull", "HULL CRITICAL", "Hull critical",
     "The hull drops below 25%.", True, False),
    ("radiation", "RADIATION", "Radiation warning",
     "Radiation around you is above 0.5 rad/s.", True, True),
    ("shields", "SHIELDS DOWN", "Shields down",
     "All shields are gone while they are switched on.", False, False),
    ("fuel", "LOW FUEL", "Low fuel",
     "Hydrogen drops below 10%.", False, False),
    ("water", "WATER LOW", "Water low",
     "Your water drops below 25%.", False, False),
    ("food", "FOOD LOW", "Food low",
     "Your food drops below 25%.", False, False),
    ("refinery", "REFINERY DONE", "Refinery order complete",
     "The game's log says a refinery order is finished.", False, False),
    ("doors", "DOORS OPEN", "Doors open",
     "A door is open while you fly, or with the engines on.", False, True),
)
KEYS = tuple(alert[0] for alert in ALERTS)
SHOW_SECONDS = 4.0                  # how long a warning that is said once stays
SHOW_LONGER = {"refinery": 10.0}
NEWS_SECONDS = 60.0                 # how long news waits for urgent warnings
IMPACT_SECONDS = 5.0


def body(actor: dict) -> set[str]:
    """What you run out of. Temperature only flashes on the FPS tab."""
    vitals = actor.get("vitals", {})
    # The game leaves out numbers that are zero, but still sends "max".
    share = {name: gauge.get("current", 0.0) / gauge["max"]
             for name, gauge in vitals.items()
             if isinstance(gauge, dict) and gauge.get("max")}
    if share.get("health") == 0:
        return set()                # dead: nothing left to warn about
    out = {key for key, name in (("oxygen", "oxygen"), ("food", "hunger"),
                                 ("water", "thirst"))
           if share.get(name, 1.0) < 0.25}
    if actor.get("environment", {}).get("ambient_radiation_rate", 0) > 0.5:
        out.add("radiation")
    return out


def active(frame: dict) -> set[str]:
    """The warnings that apply to one frame of game data."""
    out = body(frame.get("actor", {}))
    vehicle = frame.get("vehicle", {}).get("state")
    if not vehicle:
        return out
    missile = vehicle.get("annunciators", {}).get("misl", "")
    if "MAJOR" in missile:
        out.add("missile")
    elif "MINOR" in missile:
        out.add("lock")
    flight = vehicle.get("flight", {})
    dials = flight.get("instruments", {})
    ship = "SPACESHIP" in vehicle.get("type", "")
    landed = flight.get("state", {}).get("is_landed", False)
    sinking = -dials.get("vertical_speed_indicator", 0.0)
    height = dials.get("radar_altitude")
    # "altitude" is only sent near a planet or moon.
    if (ship and "altitude" in dials and height and not landed
            and sinking > 25 and height < sinking * IMPACT_SECONDS):
        out.add("pullup")
    if 0 < vehicle.get("health", 1.0) < 0.25:
        out.add("hull")
    shields = vehicle.get("shields")
    if (shields and shields.get("faces") and shields.get("level", 1.0) <= 0.01
            and vehicle.get("power", {}).get("shield_generators")):
        out.add("shields")
    if ship and dials.get("hydrogen_fuel", 1.0) < 0.10 and not landed:
        out.add("fuel")
    # Open doors are normal while you load a parked ship.
    if (ship and vehicle.get("doors", {}).get("open_state", "")
            .endswith("_OPENED")
            and (not landed or vehicle.get("power", {}).get("engines"))):
        out.add("doors")
    return out


class AlertBoard:
    """Picks the warning to show. Silencing lasts until it has passed."""
    CLEAR_SECONDS = 1.5             # a light that flickers is still one warning

    def __init__(self):
        self.current = ""
        self._since: dict[str, float] = {}
        self._seen: dict[str, float] = {}
        self._shown: dict[str, float] = {}
        self._silenced: set[str] = set()

    def update(self, wanted: set[str], now: float) -> bool:
        """True when a different warning is shown than before."""
        for key in KEYS:
            if key in wanted:
                self._since.setdefault(key, now)
                self._seen[key] = now
            elif key in self._since and (now - self._seen[key]
                                         > self.CLEAR_SECONDS):
                del self._since[key]
                self._shown.pop(key, None)
                self._silenced.discard(key)
        before = self.current
        self.current = next(
            (key for key, *_text, repeats in ALERTS
             if key in self._since and key not in self._silenced
             and (repeats or now - self._shown.get(key, now)
                  < SHOW_LONGER.get(key, SHOW_SECONDS))), "")
        if self.current:
            self._shown.setdefault(self.current, now)
        return self.current != before

    def renew(self, key: str) -> None:
        """It happened again: show and say it once more."""
        for seen in (self._since, self._seen, self._shown):
            seen.pop(key, None)
        self._silenced.discard(key)
        if self.current == key:
            self.current = ""

    def silence(self) -> None:
        """Silence what applies now; anything new is still shown."""
        self._silenced |= set(self._since)
        self.current = ""


# -- sound ------------------------------------------------------------------
RATE = 22050
# (frequency at the start, at the end, seconds); 0 is a pause.
TONES = {"missile": ((950, 1500, .11), (0, 0, .03), (950, 1500, .11),
                     (0, 0, .03), (950, 1500, .11), (0, 0, .16)),
         "pullup": ((520, 980, .28), (0, 0, .10)),
         "lock": ((880, 880, .09), (0, 0, .41)),
         "hull": ((620, 440, .22), (0, 0, .06), (620, 440, .22)),
         "oxygen": ((880, 660, .20), (0, 0, .08), (880, 660, .20),
                    (0, 0, 3.0)),
         "radiation": (*((1250, 1250, .03), (0, 0, .07)) * 5, (0, 0, 3.0)),
         "water": ((494, 494, .14), (0, 0, .06), (392, 392, .20)),
         "food": ((392, 392, .14), (0, 0, .06), (330, 330, .20)),
         "shields": ((740, 370, .35),),
         "fuel": ((660, 660, .12), (0, 0, .08), (660, 660, .12)),
         "doors": ((587, 587, .14), (0, 0, .06), (440, 440, .22), (0, 0, 5.0)),
         "refinery": ((523, 523, .12), (0, 0, .03), (659, 659, .12),
                      (0, 0, .03), (784, 784, .26))}


VOICE = Path(__file__).parent / "voice"     # recorded by tools/make_voice.py
ORES = VOICE / "ore"                # what a scan found, "or" between two
LOUDEST = 0.5                       # what 100% in the settings stands for


def make_tone(key: str, volume: float) -> bytes:
    """16-bit mono samples, with soft edges so nothing clicks."""
    out = []
    for start, end, seconds in TONES[key]:
        count, phase = int(RATE * seconds), 0.0
        for i in range(count):
            phase += 2 * math.pi * (start + (end - start) * i / count) / RATE
            edge = min(1.0, i / 90, (count - i) / 90)
            sample = (math.sin(phase) + 0.35 * math.sin(3 * phase))
            out.append(int(32000 * volume * edge * sample) if start else 0)
    return struct.pack(f"<{len(out)}h", *out)


class Sounder:
    """Plays the tone of a warning and says its name."""

    def __init__(self, folder: Path):
        self._folder = folder
        self._voice = self._clip = self._ore = None
        self._words: list[Path] = []        # still to be said
        self._quiet = (sys.platform != "win32"
                       or os.environ.get("QT_QPA_PLATFORM") == "offscreen")

    def play(self, key: str, volume: float, spoken: str = "",
             windows: bool = False) -> None:
        self.stop()
        volume *= LOUDEST
        if self._quiet or volume <= 0:
            return
        import winsound
        path = self._folder / f"{key}-{round(volume * 100)}.wav"
        try:
            if not path.exists():
                self._folder.mkdir(parents=True, exist_ok=True)
                with wave.open(str(path), "wb") as file:
                    file.setnchannels(1)
                    file.setsampwidth(2)
                    file.setframerate(RATE)
                    file.writeframes(make_tone(key, volume))
            repeats = next(alert[5] for alert in ALERTS if alert[0] == key)
            winsound.PlaySound(str(path), winsound.SND_FILENAME
                               | winsound.SND_ASYNC | winsound.SND_NODEFAULT
                               | (winsound.SND_LOOP if repeats else 0))
        except (OSError, RuntimeError):
            pass
        if spoken and (windows or not self._speak(key, volume)):
            self._say(spoken, volume)

    def warm_up(self, windows: bool = False) -> None:
        """Load the voice ahead of time, so the first warning isn't late."""
        if self._quiet:
            return
        if not windows:
            if self._clip is None:
                from PySide6.QtMultimedia import QSoundEffect
                self._clip = QSoundEffect()
        elif self._voice is None:
            from PySide6.QtTextToSpeech import QTextToSpeech
            self._voice = QTextToSpeech()

    def name(self, names: list[str], volume: float,
             windows: bool = False) -> None:
        """Say what a scan found: "Lindinium", or "Debris or Savrilium"."""
        volume *= LOUDEST
        if self._quiet or volume <= 0 or not names:
            return
        clips = [ORES / f"{word.lower()}.wav"
                 for word in " | or | ".join(names).split(" | ")]
        if windows or not all(clip.exists() for clip in clips):
            self._say(" or ".join(names), volume)
            return
        try:
            from PySide6.QtMultimedia import QMediaDevices, QSoundEffect
            if self._ore is None:
                self._ore = QSoundEffect()
                self._ore.playingChanged.connect(self._next_word)
            self._words = []
            self._ore.stop()
            self._ore.setAudioDevice(QMediaDevices.defaultAudioOutput())
            self._ore.setVolume(min(1.0, volume * 2))
            self._words = clips
            self._next_word()
        except Exception:
            self._words = []

    def _next_word(self) -> None:
        if self._words and not self._ore.isPlaying():
            from PySide6.QtCore import QUrl
            self._ore.setSource(QUrl.fromLocalFile(str(self._words.pop(0))))
            self._ore.play()

    def _speak(self, key: str, volume: float) -> bool:
        """Play the app's own voice; False when that is not possible."""
        path = VOICE / f"{key}.wav"
        if not path.exists():
            return False
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QMediaDevices
            self.warm_up()
            self._clip.setAudioDevice(QMediaDevices.defaultAudioOutput())
            self._clip.setSource(QUrl.fromLocalFile(str(path)))
            # The recordings are softer than the tones they have to top.
            self._clip.setVolume(min(1.0, volume * 2))
            self._clip.play()
            return True
        except Exception:
            return False

    def _say(self, text: str, volume: float) -> None:
        try:
            self.warm_up(windows=True)
            self._voice.setVolume(min(1.0, volume * 1.3))
            self._voice.say(text)
        except Exception:
            pass                    # no voice installed: the tone still plays

    def stop(self) -> None:
        if not self._quiet:
            import winsound
            winsound.PlaySound(None, 0)
        self._words = []
        for clip in (self._clip, self._ore):
            if clip is not None:
                clip.stop()
