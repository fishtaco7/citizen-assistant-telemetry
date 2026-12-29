"""Citizen Assistant Telemetry: a cockpit for a second screen."""
from __future__ import annotations

import argparse
import os
import signal
import sys
from pathlib import Path

import PySide6

# Qt's screen plugins need the libraries next to PySide6. The Microsoft Store
# Python does not look there, and it ignores PATH, so the folder is registered.
if sys.platform == "win32":
    os.add_dll_directory(str(Path(PySide6.__file__).parent))

from PySide6.QtCore import QTimer, QUrl, Qt
from PySide6.QtGui import QColor, QGuiApplication, QIcon
from PySide6.QtQml import qmlRegisterType
from PySide6.QtQuick import QQuickView
from PySide6.QtWidgets import QApplication, QMessageBox

from .bodyview import BodyView
from . import updater
from .bridge import AREAS, Bridge
from .config import Config
from .region import RegionPicker
from .shipview import ShipView
from .touch import Touch
from .version import VERSION

HERE = Path(__file__).parent
TITLE = "Citizen Assistant Telemetry"


def solid_models() -> bool:
    """Whether the ship and the figure can be drawn on the graphics card."""
    if (os.environ.get("QT_QUICK_BACKEND") == "software"
            or QGuiApplication.platformName() == "offscreen"):
        return False
    try:
        from .solid import BodySolid, ShipSolid
    except ImportError:             # PySide6-Addons is not installed
        return False
    qmlRegisterType(ShipSolid, "Cockpit.Solid", 1, 0, "ShipSolid")
    qmlRegisterType(BodySolid, "Cockpit.Solid", 1, 0, "BodySolid")
    return True


GWL_EXSTYLE, WS_EX_NOACTIVATE = -20, 0x08000000
ACTIVATE, MOUSE_ACTIVATE, POINTER_ACTIVATE = 0x0006, 0x0021, 0x024B
STAY_BEHIND = 3                     # MA_NOACTIVATE and PA_NOACTIVATE


def is_edge(name: str, width: int, height: int) -> bool:
    """The Corsair Xeneon Edge: 2560 x 720, in either orientation."""
    return "XENEON EDGE" in name.upper() or {width, height} == {2560, 720}


def pick_screen(wanted: str):
    """The chosen screen, else a Xeneon Edge, else None for a window."""
    screens = QGuiApplication.screens()
    for screen in screens:
        if wanted and screen.name() == wanted:
            return screen
    for screen in screens:
        ratio = screen.devicePixelRatio()
        size = screen.geometry().size()
        if is_edge(f"{screen.name()} {screen.model()}",
                   round(size.width() * ratio), round(size.height() * ratio)):
            return screen
    return None


def front():
    import ctypes
    user32 = ctypes.windll.user32
    user32.GetForegroundWindow.restype = ctypes.c_void_p
    return user32.GetForegroundWindow()


def other_front():
    """The window in front, or None when it is one of this app's own."""
    import ctypes
    from ctypes import wintypes
    handle, owner = front(), wintypes.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(ctypes.c_void_p(handle),
                                                  ctypes.byref(owner))
    return handle if handle and owner.value != os.getpid() else None


def bring_front(handle) -> None:
    import ctypes
    ctypes.windll.user32.SetForegroundWindow(ctypes.c_void_p(handle))


class Window(QQuickView):
    def __init__(self, bridge: Bridge):
        super().__init__()
        self._before = None         # the window that had the keyboard
        self._typing = False
        self._second = False        # fills a screen of its own
        self._touch = Touch(self)
        self.setTitle(TITLE)
        qmlRegisterType(ShipView, "Cockpit", 1, 0, "ShipView")
        qmlRegisterType(BodyView, "Cockpit", 1, 0, "BodyView")
        self.setColor(QColor("#05080c"))
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        self.rootContext().setContextProperty("Bridge", bridge)
        self.rootContext().setContextProperty("appVersion", VERSION)
        self.rootContext().setContextProperty("solidModels", solid_models())
        self.setSource(QUrl.fromLocalFile(str(HERE / "qml" / "Main.qml")))

        self._quit = bridge.quit

    def closeEvent(self, event):  # noqa: N802
        # Closing it ends the app, even with a box being drawn elsewhere.
        # Not in event(): that one freezes while the graphics card draws.
        self._quit()
        super().closeEvent(event)

    def nativeEvent(self, kind, message):
        if sys.platform == "win32" and not self._typing:
            from ctypes import wintypes
            msg = wintypes.MSG.from_address(int(message))
            if msg.message in (MOUSE_ACTIVATE, POINTER_ACTIVATE):
                # The style alone does not stop a touch: the game went to
                # the background and turned its sound off.
                self._before = other_front() or self._before
                return True, STAY_BEHIND
            if msg.message == ACTIVATE and msg.wParam & 0xFFFF:
                QTimer.singleShot(0, self._give_back)
        if self._touch.native(int(message)):
            return True, 0
        return super().nativeEvent(kind, message)

    def _give_back(self) -> None:
        """In front without a reason: the game gets its place back."""
        if (self._second and not self._typing and self._before
                and front() == int(self.winId())):
            bring_front(self._before)

    def place(self, wanted: str) -> None:
        screen = pick_screen(wanted)
        self._second = (screen is not None
                        and screen != QGuiApplication.primaryScreen())
        if sys.platform == "win32":
            self._before = other_front() or self._before
        if screen is None:
            self.setFlags(Qt.WindowType.Window)
            area = QGuiApplication.primaryScreen().availableGeometry()
            width = min(1600, area.width() - 80)
            self.resize(width, round(width * 720 / 2560))
            self.showNormal()
        else:
            flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
            if self._second:
                # iCUE keeps its own dashboard on top of a Xeneon Edge.
                flags |= Qt.WindowType.WindowStaysOnTopHint
            self.setFlags(flags)
            self.setScreen(screen)
            self.setGeometry(screen.geometry())
            self.showFullScreen()
        self.keep_game_focus(True)

    def keep_game_focus(self, keep: bool) -> None:
        """Touching this screen must not take the keyboard from the game."""
        if sys.platform != "win32":
            return
        import ctypes
        user32 = ctypes.windll.user32
        user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        user32.SetWindowLongPtrW.argtypes = (
            ctypes.c_void_p, ctypes.c_int, ctypes.c_ssize_t)
        handle = ctypes.c_void_p(int(self.winId()))
        style = user32.GetWindowLongPtrW(handle, GWL_EXSTYLE)
        style = (style | WS_EX_NOACTIVATE if keep
                 else style & ~WS_EX_NOACTIVATE)
        user32.SetWindowLongPtrW(handle, GWL_EXSTYLE, style)
        typed, self._typing = self._typing, not keep
        if not keep:
            # Typing: borrow the keyboard, and give it back afterwards.
            self._before = other_front() or self._before
            self.requestActivate()
        elif (typed and self._before
                and front() == int(self.winId())):
            bring_front(self._before)


def main() -> int:
    parser = argparse.ArgumentParser(prog="cockpit", description=TITLE)
    parser.add_argument("--demo", action="store_true",
                        help="run on made-up data, without the game")
    parser.add_argument("--version", action="version", version=VERSION)
    options = parser.parse_args()

    app = QApplication(sys.argv[:1])
    app.setApplicationName(TITLE)
    app.setWindowIcon(QIcon(str(HERE.parent / "app.ico")))
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    simulator = None
    config = Config()
    if options.demo:
        from .simulator import PASSPHRASE, Simulator
        simulator = Simulator()
        bridge = Bridge(config, simulator.address, PASSPHRASE)
    else:
        bridge = Bridge(config)

    window = Window(bridge)
    if window.status() == QQuickView.Status.Error:
        QMessageBox.critical(None, TITLE, "\n".join(
            error.toString() for error in window.errors()))
        bridge.close()
        return 1

    pickers = []

    def pick_region(area):
        picker = RegionPicker(AREAS[area])
        picker.picked.connect(lambda box: bridge.set_region(area, box))
        pickers[:] = [picker]
        picker.show()
        picker.activateWindow()

    bridge.regionWanted.connect(pick_region)
    bridge.focusWanted.connect(lambda on: window.keep_game_focus(not on))
    bridge.screenWanted.connect(window.place)
    bridge.quitWanted.connect(app.quit)

    def restart():
        if updater.restart(["--demo"] if options.demo else []):
            app.quit()
        else:
            bridge.toast.emit("Updated. Close the app and start it again",
                              True)

    bridge.restartWanted.connect(restart)
    if not options.demo:
        QTimer.singleShot(5000, lambda: bridge.look_for_update(quiet=True))
    # A second screen that is plugged in or wakes up later is picked up too.
    replace = QTimer(singleShot=True, interval=1500)
    replace.timeout.connect(lambda: window.place(config["screen"]))
    app.screenAdded.connect(lambda _screen: replace.start())
    app.screenRemoved.connect(lambda _screen: replace.start())

    window.place(config["screen"])
    code = app.exec()
    window.setSource(QUrl())
    bridge.close()
    if simulator is not None:
        simulator.stop()
    return code
