"""Tests for the dependency check in start.py (standard library only)."""

import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("start", ROOT / "start.py")
start = importlib.util.module_from_spec(spec)
spec.loader.exec_module(start)


class LauncherTests(unittest.TestCase):
    def test_install_needed_until_stamp_matches(self):
        with tempfile.TemporaryDirectory() as directory:
            requirements = Path(directory) / "requirements.txt"
            stamp = Path(directory) / "stamp"
            requirements.write_text("fastapi==1\n")
            self.assertTrue(start.needs_install(stamp, requirements))
            stamp.write_text(start.requirements_hash(requirements))
            self.assertFalse(start.needs_install(stamp, requirements))
            requirements.write_text("fastapi==2\n")
            self.assertTrue(start.needs_install(stamp, requirements))

    def test_venv_python_path(self):
        path = start.venv_python(Path("env"))
        expected = ("Scripts", "python.exe") if sys.platform == "win32" else ("bin", "python")
        self.assertEqual(path.parts[-2:], expected)

    def test_requirements_are_pinned(self):
        for line in (ROOT / "requirements.txt").read_text().splitlines():
            line = line.split(";")[0].strip()
            if line and not line.startswith("#"):
                self.assertIn("==", line, f"unpinned requirement: {line}")


if __name__ == "__main__":
    unittest.main()
