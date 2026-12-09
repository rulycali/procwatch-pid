import tempfile
import unittest
from pathlib import Path

from procwatch.core import probe, read_pid_file


class EmptyPidFileTests(unittest.TestCase):
    def test_empty_file_is_unreadable(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.pid"
            path.write_text("", encoding="utf-8")
            self.assertIsNone(read_pid_file(path))
            state = probe(path)
            self.assertFalse(state.alive)
            self.assertEqual(state.reason, "unreadable")
