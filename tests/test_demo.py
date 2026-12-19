"""Tests for the runnable demonstration."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from datalib.__main__ import main


class DemoTests(unittest.TestCase):
    def test_demo_is_repeatable_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as directory:
            for _ in range(2):
                output = io.StringIO()
                with patch("datalib.__main__.TemporaryDirectory",
                           side_effect=lambda **kw: tempfile.TemporaryDirectory(
                               dir=directory, **kw)), redirect_stdout(output):
                    main()
                self.assertEqual(output.getvalue().splitlines(), [
                    "Created: {'name': 'Notebook', 'quantity': 3}",
                    "Updated: {'name': 'Notebook', 'quantity': 5}",
                    "Records: [{'id': '001', 'data': {'name': 'Notebook', 'quantity': 5}}]",
                    "After reopening: {'name': 'Notebook', 'quantity': 5}",
                    "Deleted: True",
                    "Remaining records: []",
                ])
                self.assertEqual(list(Path(directory).iterdir()), [])


if __name__ == "__main__":
    unittest.main()
