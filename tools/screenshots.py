"""Save a picture of every tab, using made-up data: tools/screenshots.py OUT"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from PySide6.QtCore import QObject  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from cockpit.bridge import Bridge  # noqa: E402
from cockpit.config import Config  # noqa: E402
from cockpit.main import Window  # noqa: E402
from cockpit.simulator import PASSPHRASE, Simulator  # noqa: E402

out = Path(sys.argv[1])
size = tuple(map(int, sys.argv[2].split("x"))) if len(sys.argv) > 2 else (2560, 720)
app = QApplication([])
for scene, tabs in (("flight", ("flight", "mfd", "hauling", "notes", "keys")), ("foot", ("foot",)),
                    ("quantum", ("flight",)), ("landed", ("flight",)), ("mining", ("mining", "blueprints"))):
    game = Simulator(scene)
    bridge = Bridge(Config(out / "config.json"), game.address, PASSPHRASE)
    window = Window(bridge)
    window.resize(*size)
    window.show()
    until = time.monotonic() + 1.8
    while time.monotonic() < until:
        app.processEvents()
        time.sleep(0.01)
    print(scene, "-> tab picked by itself:", bridge.tab, bridge.status)
    if scene == "mining":
        bridge.lookUp(9600)
    for tab in tabs:
        bridge.setTab(tab)
        if tab == "blueprints":
            bridge.book.open()
            bridge.book.search("omnisky")
            bridge.book.show("Omnisky XVIII Cannon")
            bridge.book.setQuality(0, 860)
        for _ in range(30):
            app.processEvents()
            time.sleep(0.01)
        window.grabWindow().save(str(out / f"{scene}-{tab}.png"))
        if tab == "foot":
            game.vitals = {"oxygen": 18, "thirst": 9, "body_temperature": 41}
            for _ in range(45):
                app.processEvents()
                time.sleep(0.01)
            window.grabWindow().save(str(out / "foot-low.png"))
            game.vitals = {}
    if scene == "flight":
        window.rootObject().setProperty("setupOpen", True)
        for _ in range(20):
            app.processEvents()
            time.sleep(0.01)
        settings = window.rootObject().findChild(QObject, "settings")
        for page in ("game", "alerts", "display", "controls", "reading",
                     "about"):
            settings.setProperty("page", page)
            for _ in range(10):
                app.processEvents()
                time.sleep(0.01)
            window.grabWindow().save(str(out / f"settings-{page}.png"))
        window.rootObject().setProperty("setupOpen", False)
        bridge.setTab("flight")
        bridge.testAlert("missile")
        for _ in range(40):
            app.processEvents()
            time.sleep(0.01)
        window.grabWindow().save(str(out / "alert.png"))
        bridge.silenceAlert()
        bridge.testAlert("doors")
        for _ in range(40):
            app.processEvents()
            time.sleep(0.01)
        window.grabWindow().save(str(out / "alert-doors.png"))
        bridge.silenceAlert()
        bridge._on_refined("Levski")
        for _ in range(40):
            app.processEvents()
            time.sleep(0.01)
        window.grabWindow().save(str(out / "alert-refinery.png"))
    window.close()
    bridge.close()
    game.stop()
