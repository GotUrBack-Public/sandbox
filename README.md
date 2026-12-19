# Sandbox — Data Management Library

A small Python library for storing and managing structured records in SQLite.
It supports create, read, update, delete and list operations, with either
in-memory storage or a local database file. No server or third-party runtime
dependencies are needed.

**Proprietary project:** These setup instructions are for the project owners
and anyone with the permission required by the [LICENSE](LICENSE). This
README does not grant permission to use or distribute the software.

## Preview the redesign

To review the blue-and-sand interface, [download this branch](https://github.com/GotUrBack-Public/sandbox/archive/refs/heads/feature/data-management-library.zip),
extract the ZIP, and open `prototype/index.html` in a browser. No Python setup
is needed for the prototype. It uses fictional data and browser storage.
See the [prototype guide, wireframes and component sheet](prototype/README.md).

## Requirements

- Python 3.10 or newer, with pip and SQLite support (included in standard Python).
- Git to obtain the repository.

## Install

From an authorized checkout of the feature branch:

```sh
git clone --branch feature/data-management-library https://github.com/GotUrBack-Public/sandbox.git
cd sandbox
python3 -m venv .venv
```

On macOS or Linux, activate the virtual environment:

```sh
source .venv/bin/activate
```

On Windows, use `py -3 -m venv .venv` instead of the `python3` command above, then
activate it in PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

Install the local package (pip may need to obtain the build tools):

```sh
python -m pip install .
```

## Run the demo

```sh
python -m datalib
```

You can also run `datalib-demo` after installation. The demo uses fictional
inventory records, creates a temporary SQLite database, reads and updates a
record, reopens the database to demonstrate persistence, and deletes the
record. It cleans up automatically and can be run repeatedly.

Expected output:

```text
Created: {'name': 'Notebook', 'quantity': 3}
Updated: {'name': 'Notebook', 'quantity': 5}
Records: [{'id': '001', 'data': {'name': 'Notebook', 'quantity': 5}}]
After reopening: {'name': 'Notebook', 'quantity': 5}
Deleted: True
Remaining records: []
```

## Use the library in Python

```python
from datalib import DataStore

with DataStore("inventory.db") as db:
    db.create("items", "001", {"name": "Notebook", "quantity": 3})
    print(db.get("items", "001"))
    db.update("items", "001", {"name": "Notebook", "quantity": 5})
    print(db.list_records("items"))
    db.delete("items", "001")
```

A collection groups records, and a record ID must be unique within its
collection. Use `DataStore()` for temporary in-memory storage, or pass a
database filename to keep records between sessions. The context manager
closes the database automatically.

| Operation | Behavior |
| --- | --- |
| `create(collection, id, data)` | Adds a record; raises `DuplicateRecordError` for an existing ID. |
| `get(collection, id)` | Returns its data or `None` if missing. |
| `update(collection, id, data)` | Replaces the entire record; raises `RecordNotFoundError` if missing. |
| `delete(collection, id)` | Returns `True` if deleted, otherwise `False`. |
| `list_records(collection)` | Returns records with IDs and data, sorted by ID. |

## Run tests

From the repository root, with the environment activated:

```sh
python -m unittest discover -s tests -v
```

The tests cover database operations, persistence, error handling, collection
isolation and the runnable demo. No external database or network is needed.

## Project structure

- [datalib/storage.py](datalib/storage.py): SQLite storage implementation.
- [datalib/__main__.py](datalib/__main__.py): runnable demonstration.
- [tests/](tests/): automated tests.
- [pyproject.toml](pyproject.toml): package and installation configuration.
- [DATA_MANAGEMENT.md](DATA_MANAGEMENT.md): additional API and data rules.
- [LICENSE](LICENSE): proprietary license.

## Troubleshooting

- If Python cannot find `datalib`, activate the virtual environment and run
  `python -m pip install .` from the repository root again.
- If the database path cannot be opened, use a writable directory that exists.
- A duplicate record error means the ID already exists in that collection.
  Choose a new ID or update the existing record.

This is a small local library, not a cloud database, authentication service,
or production multi-user system. Do not commit database files with personal
or sensitive records.
