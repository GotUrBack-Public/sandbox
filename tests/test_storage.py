"""Run with: python -m unittest discover -s tests -v."""

import tempfile
import unittest
from pathlib import Path
from datalib import DataStore, DuplicateRecordError, RecordNotFoundError


class DataStoreTests(unittest.TestCase):
    def test_create_read_update_delete(self):
        with DataStore() as db:
            self.assertIsNone(db.get("students", "1"))
            db.create("students", "1", {"name": "Ada", "grade": 90})
            self.assertEqual(db.get("students", "1"), {"name": "Ada", "grade": 90})
            db.update("students", "1", {"name": "Ada", "grade": 95})
            self.assertEqual(db.get("students", "1")["grade"], 95)
            self.assertTrue(db.delete("students", "1"))
            self.assertFalse(db.delete("students", "1"))
            self.assertIsNone(db.get("students", "1"))

    def test_duplicates_and_missing_updates(self):
        with DataStore() as db:
            db.create("items", "x", {})
            with self.assertRaises(DuplicateRecordError):
                db.create("items", "x", {})
            with self.assertRaises(RecordNotFoundError):
                db.update("items", "missing", {})

    def test_collections_are_isolated_and_ordered(self):
        with DataStore() as db:
            db.create("users", "b", {"v": 2})
            db.create("users", "a", {"v": 1})
            db.create("items", "a", {"v": 3})
            self.assertEqual([r["id"] for r in db.list_records("users")], ["a", "b"])
            self.assertEqual(db.get("items", "a"), {"v": 3})

    def test_persists_across_connections(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "test.db"
            with DataStore(path) as db:
                db.create("items", "1", {"name": "Book"})
            with DataStore(path) as db:
                self.assertEqual(db.get("items", "1"), {"name": "Book"})

    def test_rejects_invalid_inputs_and_sql_like_keys(self):
        with DataStore() as db:
            for bad in ("", "  ", None, 2):
                with self.assertRaises(ValueError):
                    db.create(bad, "1", {})
            with self.assertRaises(TypeError):
                db.create("items", "1", [])
            with self.assertRaises(ValueError):
                db.create("items", "1", {"bad": float("nan")})
            db.create("users'; DROP TABLE records;--", "a'; --", {"safe": True})
            db.create("users", "1", {"name": "Still here"})
            self.assertEqual(db.get("users", "1")["name"], "Still here")


if __name__ == "__main__":
    unittest.main()
