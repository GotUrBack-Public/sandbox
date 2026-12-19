# Datalib – Data management in the browser

Datalib stores structured records (for example customers, projects or
inventory) in a local SQLite database. You start it with **one command**. A
web interface then opens in the browser, and colleagues on the same network
can sign in with a **login code**.

**Proprietary project:** These instructions are for the owners of the project
and for people who have the permission the [LICENSE](LICENSE) requires. This
README grants no permission to use or distribute the project.

## Quick start

You need **Python 3.10 or newer**
([python.org/downloads](https://www.python.org/downloads/)). The first start
also needs an internet connection to download the packages.

| System | Start |
| --- | --- |
| Windows | Double-click `start.bat`, or run `.\start.bat` in PowerShell |
| macOS / Linux | `./start.sh`, or `python3 start.py` |

On the **first start** Datalib sets up its own Python environment (`.venv`)
and downloads the pinned package versions from
[requirements.txt](requirements.txt). This takes about 10 to 60 seconds, once.
Later starts are immediate.

The terminal then shows:

```text
================================================================
  DATALIB - data management is running
================================================================

  LOGIN CODE:   K7P2-Q9XM

  On this computer:     http://localhost:8765
  For colleagues on the network:
                        http://192.168.1.20:8765
...
```

- **On your own computer** the browser opens automatically and you are signed
  in right away.
- **Colleagues** open the network address shown and sign in with their name
  and the login code.
- **Stop:** press `Ctrl+C` in the terminal window.

Every start creates a new login code. All earlier sign-ins end then.

## Features

- **Collections** (for example "Customers") with record counts and a filter.
- **Records** can be created, edited and deleted. The editor has typed fields
  (Text, Number, Yes/No, Empty, List/Object) or a JSON mode.
- **Search** across IDs and contents, with pages of 50 records.
- **Working at the same time:** if someone changes a record while you are
  editing it, nothing is overwritten. Datalib shows the current version and
  you save again.
- **Import and export** as JSON or CSV (the CSV works in Excel and is
  protected against formula injection).
- **Activity log:** who created, changed, deleted, imported or exported what,
  and when.
- The view refreshes itself every 10 seconds. The top bar shows who else is
  online.

The rules for records are the same as in the Python library: an ID is unique
within its collection, and a record is a JSON object. See
[DATA_MANAGEMENT.md](DATA_MANAGEMENT.md).

## Options

All options work with `start.py`, `start.bat` and `start.sh`:

| Option | Environment variable | Effect |
| --- | --- | --- |
| `--port 9000` | `DATALIB_PORT` | Use another port (default 8765; if it is taken, the next free one is used). |
| `--local` | `DATALIB_LOCAL=1` | Only reachable from this computer, not from the network. |
| `--code ABCD-2345` | `DATALIB_ACCESS_CODE` | Fixed login code instead of a new one on every start (at least 6 characters). |
| `--data-dir PATH` | `DATALIB_DATA_DIR` | Folder for the database, backups and logs (default `./data`). |
| `--no-browser` | `DATALIB_NO_BROWSER=1` | Do not open the browser automatically (for example on a server). |

`python start.py --help` lists all options.

## Data, backups and logs

Everything is stored in the `data/` folder next to `start.py`:

- `data/datalib.db`: the database.
- `data/backups/`: a backup is made automatically on every start, and the 20
  newest are kept. To restore one, stop Datalib and copy a backup back to
  `data/datalib.db`.
- `data/logs/datalib.log`: sign-ins, failed attempts and server events.

The `data/` folder is excluded from Git by `.gitignore`. Do not commit
databases that contain personal data.

## Security

- Without a valid login code nothing is reachable except a status endpoint
  (`/api/health`).
- After 5 wrong codes, that address is locked out for 5 minutes.
- Sign-in uses a cookie that scripts cannot read (HttpOnly, SameSite=Strict).
  Requests from other websites are rejected. Stored content is never run as
  HTML.
- The network connection is **not encrypted (HTTP)**. Only use Datalib on
  trusted networks (company LAN, VPN), not on open Wi-Fi. Anyone listening on
  the same network could see the code.
- Anyone with the code can read and change everything. There are no
  per-person permissions.

## Troubleshooting

- **Colleagues cannot connect:** allow Python or the port in the firewall of
  the computer that runs Datalib. On Windows the firewall usually asks on the
  first start; allow "Private networks" there. Both computers must be on the
  same network.
- **"Could not create the Python environment" (Linux):**
  `sudo apt install python3-venv` (or the package named in the message), then
  start again.
- **Packages do not download (company proxy):** set the `HTTPS_PROXY` and
  `HTTP_PROXY` environment variables and start again.
- **Reinstall:** delete the `.venv` folder and start again. The data in
  `data/` is kept.
- **"Too many wrong attempts":** wait 5 minutes or restart Datalib.

## Python library and demo

The library still works without the web interface and without extra packages:

```python
from datalib import DataStore

with DataStore("inventory.db") as db:
    db.create("items", "001", {"name": "Notebook", "quantity": 3})
    print(db.get("items", "001"))
    db.update("items", "001", {"name": "Notebook", "quantity": 5})
    print(db.list_records("items"))
    db.delete("items", "001")
```

The terminal demo with sample data: `python -m datalib`.

## Tests

```sh
python -m unittest discover -s tests -v
```

Without the web packages only the library tests run; the web tests are
skipped. To run all tests with the environment that `start.py` creates:

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m unittest discover -s tests -v
```

On Windows the path is `.venv\Scripts\python`.

## Project layout

- [start.py](start.py), `start.bat`, `start.sh`: one-command start.
- [datalib/storage.py](datalib/storage.py): SQLite storage.
- [datalib/web/](datalib/web/): web server, login code and interface.
- [datalib/__main__.py](datalib/__main__.py): terminal demo.
- [tests/](tests/): automated tests.
- [requirements.txt](requirements.txt): pinned package versions for the web
  interface.
- [DATA_MANAGEMENT.md](DATA_MANAGEMENT.md): API and data rules.
- [LICENSE](LICENSE): proprietary license.
