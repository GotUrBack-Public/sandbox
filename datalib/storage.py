"""Durable SQLite storage for JSON-compatible records.

The original API (``create``, ``get``, ``update``, ``delete``, ``list_records``)
behaves exactly as before. Additional methods support the web interface:
record metadata and versions, collection overviews, search with paging,
bulk import and an activity log. A single ``DataStore`` may be shared between
threads; every operation is serialised with a lock.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable


class DuplicateRecordError(ValueError):
    """A record already exists with the given collection and ID."""


class RecordNotFoundError(KeyError):
    """The selected record does not exist."""


class ConflictError(RuntimeError):
    """The record was changed by someone else since it was read."""

    def __init__(self, message: str, current_version: int) -> None:
        super().__init__(message)
        self.current_version = current_version


IMPORT_MODES = ("skip", "overwrite", "fail")

_METADATA_COLUMNS = {
    "version": "INTEGER NOT NULL DEFAULT 1",
    "created_at": "TEXT",
    "updated_at": "TEXT",
    "updated_by": "TEXT",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class DataStore:
    """Store records as JSON dictionaries in SQLite."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(str(path), check_same_thread=False)
        self._connection.execute("PRAGMA foreign_keys = ON")
        if str(path) != ":memory:":
            self._connection.execute("PRAGMA journal_mode = WAL")
            self._connection.execute("PRAGMA busy_timeout = 5000")
        self._migrate()

    # ------------------------------------------------------------------ schema

    def _migrate(self) -> None:
        with self._lock, self._connection:
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS records ("
                "collection TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL, "
                "PRIMARY KEY (collection, record_id))"
            )
            existing = {
                row[1] for row in self._connection.execute("PRAGMA table_info(records)")
            }
            for column, definition in _METADATA_COLUMNS.items():
                if column not in existing:
                    self._connection.execute(
                        f"ALTER TABLE records ADD COLUMN {column} {definition}"
                    )
            self._connection.execute(
                "CREATE TABLE IF NOT EXISTS activity ("
                "id INTEGER PRIMARY KEY AUTOINCREMENT, "
                "timestamp TEXT NOT NULL, actor TEXT NOT NULL, action TEXT NOT NULL, "
                "collection TEXT, record_id TEXT, details TEXT)"
            )

    # -------------------------------------------------------------- validation

    @staticmethod
    def _validate_key(value: str, name: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a nonempty string")

    @staticmethod
    def _encode(data: dict[str, Any]) -> str:
        if not isinstance(data, dict) or any(not isinstance(k, str) for k in data):
            raise TypeError("data must be a dictionary with string keys")
        return json.dumps(data, ensure_ascii=False, allow_nan=False)

    @staticmethod
    def _row_to_record(row: tuple) -> dict[str, Any]:
        record_id, payload, version, created_at, updated_at, updated_by = row
        return {
            "id": record_id,
            "data": json.loads(payload),
            "version": version,
            "created_at": created_at,
            "updated_at": updated_at,
            "updated_by": updated_by,
        }

    # ------------------------------------------------------------ original API

    def create(
        self,
        collection: str,
        record_id: str,
        data: dict[str, Any],
        *,
        actor: str | None = None,
    ) -> None:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        payload = self._encode(data)
        now = _now()
        try:
            with self._lock, self._connection:
                self._connection.execute(
                    "INSERT INTO records (collection, record_id, payload, version, "
                    "created_at, updated_at, updated_by) VALUES (?, ?, ?, 1, ?, ?, ?)",
                    (collection, record_id, payload, now, now, actor),
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateRecordError(f"{collection}/{record_id} already exists") from error

    def get(self, collection: str, record_id: str) -> dict[str, Any] | None:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        with self._lock:
            row = self._connection.execute(
                "SELECT payload FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            ).fetchone()
        return json.loads(row[0]) if row else None

    def update(
        self,
        collection: str,
        record_id: str,
        data: dict[str, Any],
        *,
        expected_version: int | None = None,
        actor: str | None = None,
    ) -> int:
        """Replace a record's data and return its new version.

        With ``expected_version`` the update only succeeds if nobody changed the
        record in the meantime; otherwise ``ConflictError`` is raised.
        """
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        payload = self._encode(data)
        with self._lock, self._connection:
            row = self._connection.execute(
                "SELECT version FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            ).fetchone()
            if row is None:
                raise RecordNotFoundError(f"{collection}/{record_id} not found")
            current = row[0]
            if expected_version is not None and expected_version != current:
                raise ConflictError(
                    f"{collection}/{record_id} was changed by someone else", current
                )
            self._connection.execute(
                "UPDATE records SET payload = ?, version = ?, updated_at = ?, updated_by = ? "
                "WHERE collection = ? AND record_id = ?",
                (payload, current + 1, _now(), actor, collection, record_id),
            )
        return current + 1

    def delete(self, collection: str, record_id: str) -> bool:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        with self._lock, self._connection:
            cursor = self._connection.execute(
                "DELETE FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            )
        return cursor.rowcount > 0

    def list_records(self, collection: str) -> list[dict[str, Any]]:
        self._validate_key(collection, "collection")
        with self._lock:
            rows = self._connection.execute(
                "SELECT record_id, payload FROM records WHERE collection = ? ORDER BY record_id",
                (collection,),
            ).fetchall()
        return [{"id": record_id, "data": json.loads(payload)} for record_id, payload in rows]

    # ---------------------------------------------------------- extended API

    def get_record(self, collection: str, record_id: str) -> dict[str, Any] | None:
        """Return a record with its metadata, or ``None`` if it is missing."""
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        with self._lock:
            row = self._connection.execute(
                "SELECT record_id, payload, version, created_at, updated_at, updated_by "
                "FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            ).fetchone()
        return self._row_to_record(row) if row else None

    def list_collections(self) -> list[dict[str, Any]]:
        """Return every collection with its record count and last change."""
        with self._lock:
            rows = self._connection.execute(
                "SELECT collection, COUNT(*), MAX(updated_at) FROM records "
                "GROUP BY collection ORDER BY collection"
            ).fetchall()
        return [
            {"name": name, "count": count, "updated_at": updated_at}
            for name, count, updated_at in rows
        ]

    def query_records(
        self,
        collection: str,
        *,
        search: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> tuple[list[dict[str, Any]], int]:
        """Return one page of records (with metadata) and the total match count.

        ``search`` matches case-insensitively against the record ID and the
        stored JSON text.
        """
        self._validate_key(collection, "collection")
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        if not isinstance(offset, int) or offset < 0:
            raise ValueError("offset must be zero or positive")
        where = "collection = ?"
        params: list[Any] = [collection]
        if search and search.strip():
            pattern = f"%{_escape_like(search.strip())}%"
            where += (
                " AND (record_id LIKE ? ESCAPE '\\' COLLATE NOCASE"
                " OR payload LIKE ? ESCAPE '\\' COLLATE NOCASE)"
            )
            params += [pattern, pattern]
        with self._lock:
            total = self._connection.execute(
                f"SELECT COUNT(*) FROM records WHERE {where}", params
            ).fetchone()[0]
            rows = self._connection.execute(
                "SELECT record_id, payload, version, created_at, updated_at, updated_by "
                f"FROM records WHERE {where} ORDER BY record_id LIMIT ? OFFSET ?",
                params + [limit, offset],
            ).fetchall()
        return [self._row_to_record(row) for row in rows], total

    def import_records(
        self,
        collection: str,
        records: Iterable[tuple[str, dict[str, Any]]],
        *,
        mode: str = "skip",
        actor: str | None = None,
    ) -> dict[str, int]:
        """Import ``(record_id, data)`` pairs in one transaction.

        ``mode`` decides what happens to IDs that already exist: ``skip`` keeps
        the stored record, ``overwrite`` replaces it and ``fail`` aborts the
        whole import with ``DuplicateRecordError``. Nothing is written if any
        record is invalid.
        """
        self._validate_key(collection, "collection")
        if mode not in IMPORT_MODES:
            raise ValueError(f"mode must be one of {', '.join(IMPORT_MODES)}")
        prepared: list[tuple[str, str]] = []
        seen: set[str] = set()
        for record_id, data in records:
            self._validate_key(record_id, "record_id")
            if record_id in seen:
                raise ValueError(f"record_id {record_id!r} appears more than once")
            seen.add(record_id)
            prepared.append((record_id, self._encode(data)))
        counts = {"created": 0, "updated": 0, "skipped": 0}
        now = _now()
        with self._lock, self._connection:
            for record_id, payload in prepared:
                row = self._connection.execute(
                    "SELECT version FROM records WHERE collection = ? AND record_id = ?",
                    (collection, record_id),
                ).fetchone()
                if row is None:
                    self._connection.execute(
                        "INSERT INTO records (collection, record_id, payload, version, "
                        "created_at, updated_at, updated_by) VALUES (?, ?, ?, 1, ?, ?, ?)",
                        (collection, record_id, payload, now, now, actor),
                    )
                    counts["created"] += 1
                elif mode == "skip":
                    counts["skipped"] += 1
                elif mode == "overwrite":
                    self._connection.execute(
                        "UPDATE records SET payload = ?, version = ?, updated_at = ?, "
                        "updated_by = ? WHERE collection = ? AND record_id = ?",
                        (payload, row[0] + 1, now, actor, collection, record_id),
                    )
                    counts["updated"] += 1
                else:
                    raise DuplicateRecordError(f"{collection}/{record_id} already exists")
        return counts

    def log_activity(
        self,
        actor: str,
        action: str,
        collection: str | None = None,
        record_id: str | None = None,
        details: str | None = None,
    ) -> None:
        """Append an entry to the activity log."""
        with self._lock, self._connection:
            self._connection.execute(
                "INSERT INTO activity (timestamp, actor, action, collection, record_id, details) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (_now(), actor, action, collection, record_id, details),
            )

    def list_activity(self, limit: int = 100) -> list[dict[str, Any]]:
        """Return the newest activity log entries first."""
        if not isinstance(limit, int) or not 1 <= limit <= 1000:
            raise ValueError("limit must be between 1 and 1000")
        with self._lock:
            rows = self._connection.execute(
                "SELECT timestamp, actor, action, collection, record_id, details "
                "FROM activity ORDER BY id DESC LIMIT ?",
                (limit,),
            ).fetchall()
        keys = ("timestamp", "actor", "action", "collection", "record_id", "details")
        return [dict(zip(keys, row)) for row in rows]

    def backup(self, target: str | Path) -> None:
        """Write a consistent copy of the database to ``target``."""
        with self._lock:
            destination = sqlite3.connect(str(target))
            try:
                self._connection.backup(destination)
            finally:
                destination.close()

    # -------------------------------------------------------------- lifecycle

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    def __enter__(self) -> "DataStore":
        return self

    def __exit__(self, _exc_type: Any, _exc_value: Any, _traceback: Any) -> None:
        self.close()
