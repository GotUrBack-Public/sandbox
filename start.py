#!/usr/bin/env python3
"""One-command start for the Datalib web interface.

    python start.py            (Windows: py start.py, or double-click start.bat)

On the first run this creates a private Python environment in ``.venv`` and
downloads the dependencies listed in ``requirements.txt``. Later runs start
immediately and only reinstall when ``requirements.txt`` changes. All options
(``--port``, ``--local``, ``--code`` ...) are passed on to the server; see
``python start.py --help``.

This file only uses the Python standard library.
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import venv
from pathlib import Path

MIN_PYTHON = (3, 10)
ROOT = Path(__file__).resolve().parent
VENV_DIR = ROOT / ".venv"
REQUIREMENTS = ROOT / "requirements.txt"
STAMP = VENV_DIR / ".datalib-requirements"


def say(message: str) -> None:
    print(f"[datalib] {message}", flush=True)


def venv_python(venv_dir: Path = VENV_DIR) -> Path:
    if os.name == "nt":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


def requirements_hash(path: Path = REQUIREMENTS) -> str:
    digest = hashlib.sha256(path.read_bytes())
    digest.update(f"{sys.version_info[0]}.{sys.version_info[1]}".encode())
    return digest.hexdigest()


def needs_install(stamp: Path = STAMP, path: Path = REQUIREMENTS) -> bool:
    try:
        return stamp.read_text(encoding="utf-8").strip() != requirements_hash(path)
    except OSError:
        return True


def create_environment() -> None:
    say("First start: setting up a private Python environment (.venv) ...")
    try:
        venv.EnvBuilder(with_pip=True, clear=True).create(VENV_DIR)
    except Exception as error:  # venv/ensurepip missing on some Linux systems
        hint = ""
        if sys.platform.startswith("linux"):
            version = f"{sys.version_info[0]}.{sys.version_info[1]}"
            hint = (
                "\nOn Debian/Ubuntu this usually means a package is missing:\n"
                f"    sudo apt install python{version}-venv\n"
            )
        raise SystemExit(
            f"Could not create the Python environment: {error}{hint}"
        ) from None


def install_requirements(python: Path) -> None:
    say("Downloading required packages (one time only, about 10-60 seconds) ...")
    command = [
        str(python), "-m", "pip", "install",
        "--disable-pip-version-check", "--no-input", "--quiet",
        "-r", str(REQUIREMENTS),
    ]
    result = subprocess.run(command, cwd=ROOT)
    if result.returncode != 0:
        raise SystemExit(
            "\nThe packages could not be installed.\n"
            "Check the internet connection. Behind a company proxy, set the\n"
            "HTTPS_PROXY/HTTP_PROXY environment variables and start again."
        )
    STAMP.write_text(requirements_hash(), encoding="utf-8")
    say("Packages installed.")


def ensure_environment() -> Path:
    python = venv_python()
    if not python.exists():
        create_environment()
    if needs_install():
        install_requirements(python)
    return python


def main(argv: list[str] | None = None) -> int:
    if sys.version_info < MIN_PYTHON:
        found = ".".join(map(str, sys.version_info[:3]))
        say(f"Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]} or newer is required "
            f"(found: {found}). Download: https://www.python.org/downloads/")
        return 1
    args = sys.argv[1:] if argv is None else argv
    python = ensure_environment()
    command = [str(python), "-m", "datalib.web", *args]
    process = subprocess.Popen(command, cwd=ROOT)
    try:
        return process.wait()
    except KeyboardInterrupt:
        # Ctrl+C reaches the server too; give it a moment to shut down cleanly.
        try:
            return process.wait(timeout=10)
        except (KeyboardInterrupt, subprocess.TimeoutExpired):
            process.kill()
            return 130


if __name__ == "__main__":
    sys.exit(main())
