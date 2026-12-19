"""Start the web interface: ``python -m datalib.web`` (normally via start.py)."""

from __future__ import annotations

import argparse
import getpass
import logging
import os
import socket
import sys
import threading
import webbrowser
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

DEFAULT_PORT = 8765
BACKUPS_TO_KEEP = 20
DB_NAME = "datalib.db"

log = logging.getLogger("datalib.web")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    env = os.environ
    parser = argparse.ArgumentParser(
        prog="start.py",
        description="Start the Datalib web interface.",
    )
    parser.add_argument(
        "--port", type=int, default=int(env.get("DATALIB_PORT", DEFAULT_PORT)),
        help=f"port to listen on (default {DEFAULT_PORT}; the next free port is "
             "used if it is taken)",
    )
    parser.add_argument(
        "--data-dir", default=env.get("DATALIB_DATA_DIR", "data"),
        help="folder for the database, backups and logs (default: ./data)",
    )
    parser.add_argument(
        "--local", action="store_true",
        default=env.get("DATALIB_LOCAL", "") == "1",
        help="only allow access from this computer, not from the network",
    )
    parser.add_argument(
        "--code", default=env.get("DATALIB_ACCESS_CODE"),
        help="use this login code instead of a new random one",
    )
    parser.add_argument(
        "--no-browser", action="store_true",
        default=env.get("DATALIB_NO_BROWSER", "") == "1",
        help="do not open the browser automatically",
    )
    args = parser.parse_args(argv)
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")
    return args


def setup_logging(log_dir: Path) -> None:
    log_dir.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        log_dir / "datalib.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger("datalib")
    root.setLevel(logging.INFO)
    root.handlers[:] = [handler]


def backup_database(db_path: Path, backup_dir: Path) -> Path | None:
    """Copy an existing database before it is opened and keep the newest copies."""
    if not db_path.exists():
        return None
    from ..storage import DataStore

    backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    target = backup_dir / f"datalib-{stamp}.db"
    with DataStore(db_path) as store:
        store.backup(target)
    backups = sorted(backup_dir.glob("datalib-*.db"))
    for old in backups[:-BACKUPS_TO_KEEP]:
        old.unlink(missing_ok=True)
    return target


def find_free_port(host: str, start: int, attempts: int = 20) -> int:
    for port in range(start, min(start + attempts, 65536)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            if sys.platform != "win32":
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                probe.bind((host, port))
            except OSError:
                continue
            return port
    raise SystemExit(f"No free port found between {start} and {start + attempts - 1}.")


def network_addresses() -> list[str]:
    """Return IPv4 addresses under which colleagues can reach this computer."""
    found: list[str] = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
            # No packet is sent; this only asks the OS which interface it would use.
            probe.connect(("10.255.255.255", 1))
            found.append(probe.getsockname()[0])
    except OSError:
        pass
    try:
        for address in socket.gethostbyname_ex(socket.gethostname())[2]:
            if address not in found:
                found.append(address)
    except OSError:
        pass
    return [a for a in found if not a.startswith("127.")]


def print_banner(code: str, port: int, local_only: bool, data_dir: Path) -> None:
    line = "=" * 64
    print()
    print(line)
    print("  DATALIB - Datenverwaltung laeuft")
    print(line)
    print()
    print(f"  LOGIN-CODE:   {code}")
    print()
    print(f"  Auf diesem Rechner:   http://localhost:{port}")
    if local_only:
        print("  Netzwerkzugriff ist ausgeschaltet (--local).")
    else:
        addresses = network_addresses()
        if addresses:
            print("  Fuer Kollegen im Netzwerk:")
            for address in addresses:
                print(f"                        http://{address}:{port}")
        else:
            print("  Keine Netzwerkadresse gefunden; Zugriff evtl. nur lokal.")
        print()
        print("  Gib Kollegen die Adresse und den Login-Code. Wer nicht")
        print("  verbinden kann: Firewall fuer Python bzw. diesen Port erlauben.")
    print()
    print(f"  Daten:   {data_dir.resolve()}")
    print("  Beenden: Strg+C (Ctrl+C) in diesem Fenster.")
    print(line)
    print(flush=True)


def main(argv: list[str] | None = None) -> None:
    args = parse_args(argv)
    try:
        import uvicorn
    except ImportError:
        raise SystemExit(
            "The web interface needs its dependencies. Start it with: python start.py"
        ) from None

    from ..storage import DataStore
    from .app import create_app
    from .auth import AccessControl

    data_dir = Path(args.data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    setup_logging(data_dir / "logs")
    db_path = data_dir / DB_NAME

    backup = backup_database(db_path, data_dir / "backups")
    if backup:
        log.info("backup written to %s", backup)

    try:
        access = AccessControl(args.code)
    except ValueError as error:
        raise SystemExit(f"Invalid --code: {error}") from None

    host = "127.0.0.1" if args.local else "0.0.0.0"
    port = find_free_port(host, args.port)

    store = DataStore(db_path)
    app = create_app(store, access)
    try:
        app.state.host_name = getpass.getuser() or "Host"
    except Exception:  # getuser can fail in unusual environments
        app.state.host_name = "Host"

    print_banner(access.display_code, port, args.local, data_dir)
    log.info("server starting on %s:%s (local only: %s)", host, port, args.local)

    if not args.no_browser:
        token = access.create_host_token()
        url = f"http://127.0.0.1:{port}/auth/host/{token}"
        threading.Timer(1.5, lambda: webbrowser.open(url)).start()

    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="warning",
        access_log=False,
        server_header=False,
    )
    try:
        uvicorn.Server(config).run()
    finally:
        store.close()
        log.info("server stopped")
        print("Datalib wurde beendet.")


if __name__ == "__main__":
    main()
