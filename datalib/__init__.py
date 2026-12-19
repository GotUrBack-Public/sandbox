"""Small, dependency-free SQLite record-management library."""

from .storage import DataStore, DuplicateRecordError, RecordNotFoundError

__all__ = ["DataStore", "DuplicateRecordError", "RecordNotFoundError"]
