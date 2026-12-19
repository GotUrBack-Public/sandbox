"""Tests for the DataStore features used by the web interface."""

import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from datalib import ConflictError, DataStore, DuplicateRecordError


class MetadataAndVersionTests(unittest.TestCase):
    def test_create_sets_metadata_and_update_increments_version(self):
        with DataStore() as db:
            db.create("items", "1", {"v": 1}, actor="Ana")
            record = db.get_record("items", "1")
            self.assertEqual(record["version"], 1)
            self.assertEqual(record["updated_by"], "Ana")
            self.assertIsNotNone(record["created_at"])
            self.assertEqual(db.update("items", "1", {"v": 2}, actor="Ben"), 2)
            record = db.get_record("items", "1")
            self.assertEqual((record["version"], record["updated_by"], record["data"]),
                             (2, "Ben", {"v": 2}))

    def test_expected_version_detects_concurrent_changes(self):
        with DataStore() as db:
            db.create("items", "1", {"v": 1})
            db.update("items", "1", {"v": 2}, expected_version=1)
            with self.assertRaises(ConflictError) as caught:
                db.update("items", "1", {"v": 3}, expected_version=1)
            self.assertEqual(caught.exception.current_version, 2)
            self.assertEqual(db.get("items", "1"), {"v": 2})

    def test_get_record_missing(self):
        with DataStore() as db:
            self.assertIsNone(db.get_record("items", "nope"))

    def test_original_api_unchanged(self):
        with DataStore() as db:
            db.create("items", "1", {"a": 1})
            self.assertEqual(db.list_records("items"), [{"id": "1", "data": {"a": 1}}])


class CollectionAndQueryTests(unittest.TestCase):
    def setUp(self):
        self.db = DataStore()
        for i in range(1, 8):
            self.db.create("users", f"u{i}", {"name": f"Person {i}", "city": "Cologne" if i % 2 else "Bonn"})
        self.db.create("items", "a", {"name": "Lamp"})

    def tearDown(self):
        self.db.close()

    def test_list_collections(self):
        result = self.db.list_collections()
        self.assertEqual([(c["name"], c["count"]) for c in result], [("items", 1), ("users", 7)])

    def test_paging_and_total(self):
        page, total = self.db.query_records("users", limit=3, offset=3)
        self.assertEqual(total, 7)
        self.assertEqual([r["id"] for r in page], ["u4", "u5", "u6"])

    def test_search_matches_ids_and_content_case_insensitively(self):
        _, total = self.db.query_records("users", search="BONN")
        self.assertEqual(total, 3)
        page, total = self.db.query_records("users", search="u7")
        self.assertEqual((total, page[0]["id"]), (1, "u7"))

    def test_search_treats_wildcards_literally(self):
        self.db.create("users", "special", {"note": "100% sure_x"})
        _, total = self.db.query_records("users", search="%")
        self.assertEqual(total, 1)
        _, total = self.db.query_records("users", search="_")
        self.assertEqual(total, 1)

    def test_invalid_paging(self):
        for kwargs in ({"limit": 0}, {"limit": 1001}, {"offset": -1}):
            with self.assertRaises(ValueError):
                self.db.query_records("users", **kwargs)


class ImportTests(unittest.TestCase):
    def test_modes(self):
        with DataStore() as db:
            db.create("items", "1", {"v": "old"})
            counts = db.import_records("items", [("1", {"v": "new"}), ("2", {"v": 2})], mode="skip")
            self.assertEqual(counts, {"created": 1, "updated": 0, "skipped": 1})
            self.assertEqual(db.get("items", "1"), {"v": "old"})
            counts = db.import_records("items", [("1", {"v": "new"})], mode="overwrite")
            self.assertEqual(counts["updated"], 1)
            self.assertEqual(db.get_record("items", "1")["version"], 2)

    def test_fail_mode_and_invalid_data_write_nothing(self):
        with DataStore() as db:
            db.create("items", "1", {})
            with self.assertRaises(DuplicateRecordError):
                db.import_records("items", [("new", {}), ("1", {})], mode="fail")
            self.assertIsNone(db.get("items", "new"))
            with self.assertRaises(TypeError):
                db.import_records("items", [("x", {}), ("y", [])])
            self.assertIsNone(db.get("items", "x"))
            with self.assertRaises(ValueError):
                db.import_records("items", [("d", {}), ("d", {})])
            with self.assertRaises(ValueError):
                db.import_records("items", [], mode="replace")


class ActivityBackupAndMigrationTests(unittest.TestCase):
    def test_activity_newest_first(self):
        with DataStore() as db:
            db.log_activity("Ana", "create", "items", "1")
            db.log_activity("Ben", "delete", "items", "1")
            entries = db.list_activity(10)
            self.assertEqual([e["actor"] for e in entries], ["Ben", "Ana"])

    def test_backup_copies_data(self):
        with tempfile.TemporaryDirectory() as directory:
            with DataStore(Path(directory) / "a.db") as db:
                db.create("items", "1", {"v": 1})
                db.backup(Path(directory) / "b.db")
            with DataStore(Path(directory) / "b.db") as copy:
                self.assertEqual(copy.get("items", "1"), {"v": 1})

    def test_old_database_is_migrated(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "old.db"
            connection = sqlite3.connect(path)
            connection.execute(
                "CREATE TABLE records (collection TEXT NOT NULL, record_id TEXT NOT NULL, "
                "payload TEXT NOT NULL, PRIMARY KEY (collection, record_id))"
            )
            connection.execute("INSERT INTO records VALUES ('items', '1', '{\"v\": 1}')")
            connection.commit()
            connection.close()
            with DataStore(path) as db:
                self.assertEqual(db.get_record("items", "1")["version"], 1)
                db.update("items", "1", {"v": 2}, expected_version=1)
                self.assertEqual(db.get("items", "1"), {"v": 2})

    def test_shared_between_threads(self):
        with tempfile.TemporaryDirectory() as directory:
            with DataStore(Path(directory) / "t.db") as db:
                errors = []

                def worker(n):
                    try:
                        for i in range(25):
                            db.create("items", f"{n}-{i}", {"n": n})
                    except Exception as error:  # pragma: no cover - reported below
                        errors.append(error)

                threads = [threading.Thread(target=worker, args=(n,)) for n in range(4)]
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
                self.assertEqual(errors, [])
                self.assertEqual(db.list_collections()[0]["count"], 100)


if __name__ == "__main__":
    unittest.main()
