import os
import tempfile
import unittest
from pathlib import Path

from procwatch.core import pid_alive, probe, read_pid_file, watch_once
from procwatch.store import EventStore


class PidFileTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.dir = Path(self.tmp.name)

    def write(self, text, name="app.pid"):
        path = self.dir / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_missing_file_returns_none(self):
        self.assertIsNone(read_pid_file(self.dir / "absent.pid"))

    def test_blank_file_returns_none(self):
        self.assertIsNone(read_pid_file(self.write("  \n")))

    def test_garbage_returns_none(self):
        self.assertIsNone(read_pid_file(self.write("not-a-pid\n")))

    def test_negative_pid_returns_none(self):
        self.assertIsNone(read_pid_file(self.write("-4\n")))

    def test_valid_pid(self):
        self.assertEqual(read_pid_file(self.write("4242\n")), 4242)


class ProbeTests(unittest.TestCase):
    def test_current_process_is_alive(self):
        self.assertTrue(pid_alive(os.getpid()))

    def test_unused_pid_is_dead(self):
        self.assertFalse(pid_alive(999999))

    def test_probe_reports_gone(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.pid"
            path.write_text("999999\n", encoding="utf-8")
            state = probe(path)
            self.assertEqual(state.pid, 999999)
            self.assertFalse(state.alive)
            self.assertEqual(state.reason, "gone")


class RestartTests(unittest.TestCase):
    def test_watch_once_restarts_dead_process(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "app.pid"
            path.write_text("999999\n", encoding="utf-8")
            store = EventStore(Path(tmp) / "events.sqlite3")
            self.addCleanup(store.close)
            watch_once(path, "true", store)
            self.assertEqual(store.count("restart"), 1)
            self.assertNotEqual(read_pid_file(path), 999999)


class StoreTests(unittest.TestCase):
    def test_records_are_returned_newest_first(self):
        store = EventStore(":memory:")
        self.addCleanup(store.close)
        store.record("probe", 10, "running")
        store.record("restart", 11, "spawned")
        rows = store.recent(2)
        self.assertEqual([row["kind"] for row in rows], ["restart", "probe"])
