"""Durable SQLite storage for JSON-compatible records."""

import json
import sqlite3
from pathlib import Path
from typing import Any


class DuplicateRecordError(ValueError):
    """A record already exists with the given collection and ID."""


class RecordNotFoundError(KeyError):
    """The selected record does not exist."""


class DataStore:
    """Store records as JSON dictionaries in SQLite."""

    def __init__(self, path: str | Path = ":memory:") -> None:
        self._connection = sqlite3.connect(str(path))
        self._connection.execute(
            "CREATE TABLE IF NOT EXISTS records ("
            "collection TEXT NOT NULL, record_id TEXT NOT NULL, payload TEXT NOT NULL, "
            "PRIMARY KEY (collection, record_id))"
        )
        self._connection.commit()

    @staticmethod
    def _validate_key(value: str, name: str) -> None:
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a nonempty string")

    @staticmethod
    def _encode(data: dict[str, Any]) -> str:
        if not isinstance(data, dict) or any(not isinstance(k, str) for k in data):
            raise TypeError("data must be a dictionary with string keys")
        return json.dumps(data, ensure_ascii=False, allow_nan=False)

    def create(self, collection: str, record_id: str, data: dict[str, Any]) -> None:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        payload = self._encode(data)
        try:
            with self._connection:
                self._connection.execute(
                    "INSERT INTO records (collection, record_id, payload) VALUES (?, ?, ?)",
                    (collection, record_id, payload),
                )
        except sqlite3.IntegrityError as error:
            raise DuplicateRecordError(f"{collection}/{record_id} already exists") from error

    def get(self, collection: str, record_id: str) -> dict[str, Any] | None:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        row = self._connection.execute(
            "SELECT payload FROM records WHERE collection = ? AND record_id = ?",
            (collection, record_id),
        ).fetchone()
        return json.loads(row[0]) if row else None

    def update(self, collection: str, record_id: str, data: dict[str, Any]) -> None:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        payload = self._encode(data)
        with self._connection:
            cursor = self._connection.execute(
                "UPDATE records SET payload = ? WHERE collection = ? AND record_id = ?",
                (payload, collection, record_id),
            )
            if cursor.rowcount == 0:
                raise RecordNotFoundError(f"{collection}/{record_id} not found")

    def delete(self, collection: str, record_id: str) -> bool:
        self._validate_key(collection, "collection")
        self._validate_key(record_id, "record_id")
        with self._connection:
            cursor = self._connection.execute(
                "DELETE FROM records WHERE collection = ? AND record_id = ?",
                (collection, record_id),
            )
        return cursor.rowcount > 0

    def list_records(self, collection: str) -> list[dict[str, Any]]:
        self._validate_key(collection, "collection")
        rows = self._connection.execute(
            "SELECT record_id, payload FROM records WHERE collection = ? ORDER BY record_id",
            (collection,),
        ).fetchall()
        return [{"id": record_id, "data": json.loads(payload)} for record_id, payload in rows]

    def close(self) -> None:
        self._connection.close()

    def __enter__(self) -> "DataStore":
        return self

    def __exit__(self, _exc_type: Any, _exc_value: Any, _traceback: Any) -> None:
        self.close()
