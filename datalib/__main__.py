"""Demonstrate the local DataStore with disposable, fictional data."""

from pathlib import Path
from tempfile import TemporaryDirectory

from . import DataStore


def main() -> None:
    """Run CRUD operations and demonstrate persistence across connections."""
    with TemporaryDirectory(prefix="datalib-demo-") as directory:
        path = Path(directory) / "demo.db"
        with DataStore(path) as db:
            db.create("items", "001", {"name": "Notebook", "quantity": 3})
            print("Created:", db.get("items", "001"))
            db.update("items", "001", {"name": "Notebook", "quantity": 5})
            print("Updated:", db.get("items", "001"))
            print("Records:", db.list_records("items"))

        with DataStore(path) as db:
            print("After reopening:", db.get("items", "001"))
            print("Deleted:", db.delete("items", "001"))
            print("Remaining records:", db.list_records("items"))


if __name__ == "__main__":
    main()
