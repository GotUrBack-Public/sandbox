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

## Extended API (used by the web interface)

All original methods behave as before. `update` now also returns the new
version number. A single `DataStore` can be shared between threads.

| Method | Behavior |
| --- | --- |
| `create(..., actor=None)` | As before; stores who created the record. |
| `update(..., expected_version=None, actor=None)` | As before; with `expected_version` raises `ConflictError` if someone changed the record in the meantime. Returns the new version. |
| `get_record(collection, id)` | Data plus `version`, `created_at`, `updated_at`, `updated_by`, or `None`. |
| `list_collections()` | Every collection with record count and last change. |
| `query_records(collection, search=None, limit=100, offset=0)` | One page of records with metadata and the total number of matches. The search is case-insensitive for ASCII letters and matches IDs and content. |
| `import_records(collection, pairs, mode="skip")` | Imports `(id, data)` pairs in one transaction; `mode` is `skip`, `overwrite` or `fail`. Nothing is written if any record is invalid. |
| `log_activity(...)` / `list_activity(limit)` | Activity log, newest first. |
| `backup(path)` | Consistent copy of the database. |

Existing database files are upgraded automatically when opened; the stored
records are not changed.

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

The library itself is a small local store. For use by several people at once, start the web interface (see README.md), which adds a login code, versions against conflicting edits, an activity log and automatic backups. Do not commit database files containing personal information.
