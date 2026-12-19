# Data Management Library (Python)

A beginner-friendly library for storing structured records in SQLite. Uses only the Python standard library: no network access, credentials, or third-party dependencies.

## Features

- Create a record with a unique ID.
- Read records by ID.
- Update records (replaces the entire dictionary).
- Delete records and check whether they existed.
- List records within a collection, sorted by ID.
- Persist records in a local SQLite file or work in memory.

## Quick start

Requires Python 3.10+.

```python
from datalib import DataStore

with DataStore("my_records.db") as db:
    db.create("students", "001", {"name": "Ada", "grade": 95})
    print(db.get("students", "001"))
    db.update("students", "001", {"name": "Ada", "grade": 96})
    print(db.list_records("students"))
    db.delete("students", "001")
```

## Tests

Run from the repository root:

```sh
python -m unittest discover -s tests -v
```

## Data rules

- A **collection** is a category (e.g. `students`).
- A **record ID** is a nonempty string, unique within that collection.
- A **record** is a dictionary of JSON-compatible data.
- `get` returns `None` when missing.
- `create` raises `DuplicateRecordError` if the ID is taken.
- `update` raises `RecordNotFoundError` if the record is missing.
- `delete` returns `False` if the record is missing.
- SQLite queries use parameters instead of interpolating user data.

## Scope

A small local library, not a cloud database, server, authentication system, or production multi-user service. Do not commit database files containing personal information.
