"""Updates this folder from the app's public GitHub repository.

The download is unpacked in a temporary folder and checked before anything is
copied, and the old files come back if copying fails. Settings live in AppData
and are never touched.
"""
from __future__ import annotations

import io
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from .version import VERSION

REPO = "fishtaco7/citizen-assistant-telemetry"
VERSION_URL = f"https://raw.githubusercontent.com/{REPO}/main/cockpit/version.py"
ARCHIVE_URL = f"https://codeload.github.com/{REPO}/zip/refs/heads/main"
ROOT = Path(__file__).resolve().parents[1]

FOLDERS = ("cockpit", "proto", "tests", "tools")
FILES = ("README.md", "LICENSE", "app.ico", "requirements.txt", "setup.bat",
         "run.bat", "run-demo.bat", ".gitignore", ".gitattributes")
NO_WINDOW = 0x08000000


def _get(url: str, timeout: float) -> bytes:
    request = urllib.request.Request(url, headers={
        "User-Agent": "Citizen-Assistant-Telemetry",
        "Cache-Control": "no-cache"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _version(text: str) -> str:
    match = re.search(r'VERSION\s*=\s*"(\d+(?:\.\d+)*)"', text)
    if not match:
        raise RuntimeError("GitHub sent something unexpected")
    return match[1]


def is_newer(version: str, than: str = VERSION) -> bool:
    return ([int(part) for part in version.split(".")]
            > [int(part) for part in than.split(".")])


def published(timeout: float = 15.0) -> str:
    """The version on GitHub. The time keeps its cache from sending an old one."""
    return _version(_get(f"{VERSION_URL}?t={int(time.time())}",
                         timeout).decode("utf-8", "replace"))


def _wanted(source: Path) -> list[Path]:
    found = [source / name for name in FILES if (source / name).is_file()]
    for folder in FOLDERS:
        found += [path for path in (source / folder).rglob("*")
                  if path.is_file() and "__pycache__" not in path.parts]
    return [path.relative_to(source) for path in found]


def _install_parts(source: Path, root: Path) -> None:
    """New Python parts go in first: the new files may need them."""
    new, old = source / "requirements.txt", root / "requirements.txt"
    if not new.is_file() or (old.is_file()
                             and new.read_text().split()
                             == old.read_text().split()):
        return
    python = Path(sys.executable)
    if python.stem.lower() == "pythonw":
        python = python.with_name("python" + python.suffix)
    done = subprocess.run([str(python), "-m", "pip", "install", "-r", str(new)],
                          capture_output=True, stdin=subprocess.DEVNULL,
                          creationflags=NO_WINDOW if sys.platform == "win32"
                          else 0)
    if done.returncode:
        raise RuntimeError("a new Python part could not be installed")


def _replace(source: Path, root: Path, backup: Path) -> None:
    done: list[Path] = []
    try:
        for name in _wanted(source):
            target = root / name
            if target.is_file():
                if target.read_bytes() == (source / name).read_bytes():
                    continue
                (backup / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(target, backup / name)
            target.parent.mkdir(parents=True, exist_ok=True)
            done.append(name)
            shutil.copyfile(source / name, target)
    except OSError as exc:
        for name in done:
            if (backup / name).is_file():
                shutil.copyfile(backup / name, root / name)
            else:
                (root / name).unlink(missing_ok=True)
        raise RuntimeError("a file could not be replaced, so nothing "
                           "was changed") from exc


def apply(root: Path = ROOT, timeout: float = 120.0) -> str:
    """Put the newest files in place. They load at the next start."""
    blob = _get(ARCHIVE_URL, timeout)
    with tempfile.TemporaryDirectory(prefix="cat-update-") as folder:
        with zipfile.ZipFile(io.BytesIO(blob)) as archive:
            archive.extractall(Path(folder) / "new")
        # GitHub puts everything in one folder.
        source = next((Path(folder) / "new").iterdir(), None)
        if source is None or not (source / "cockpit/__main__.py").is_file():
            raise RuntimeError("the download was not complete")
        version = _version((source / "cockpit/version.py")
                           .read_text(encoding="utf-8"))
        have = _version((root / "cockpit/version.py")
                        .read_text(encoding="utf-8"))
        if not is_newer(version, have):
            raise RuntimeError("GitHub is still preparing it, try again in a "
                               "few minutes")
        _install_parts(source, root)
        _replace(source, root, Path(folder) / "old")
    return version


def restart(extra: list[str]) -> bool:
    """Start the app again, outside whatever started this one."""
    args = [sys.executable, "-m", "cockpit", *extra]
    if sys.platform != "win32":
        subprocess.Popen(args, cwd=ROOT, start_new_session=True)
        return True
    detached = 0x00000008 | NO_WINDOW
    for flags in (detached | 0x01000000, detached):
        try:
            subprocess.Popen(args, cwd=ROOT, creationflags=flags)
            return True
        except OSError:
            continue
    return False
