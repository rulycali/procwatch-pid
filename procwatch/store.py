"""SQLite event log for procwatch probes and restarts."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT NOT NULL,
    kind TEXT NOT NULL,
    pid INTEGER,
    detail TEXT NOT NULL
);
"""


class EventStore:
    """Append-only event log backed by a SQLite file."""

    def __init__(self, path):
        self.path = str(path)
        if self.path != ":memory:":
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(self.path)
        self._conn.row_factory = sqlite3.Row
        self._conn.executescript(SCHEMA)

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        self.close()
        return False

    def close(self):
        self._conn.close()

    def record(self, kind, pid, detail):
        """Append one event row with a UTC timestamp."""
        ts = datetime.now(timezone.utc).isoformat(timespec="seconds")
        with self._conn:
            self._conn.execute(
                "INSERT INTO events (ts, kind, pid, detail) VALUES (?, ?, ?, ?)",
                (ts, kind, pid, detail),
            )

    def recent(self, limit=20):
        """Return up to limit rows, newest first."""
        cur = self._conn.execute(
            "SELECT ts, kind, pid, detail FROM events ORDER BY id DESC LIMIT ?",
            (limit,),
        )
        return [dict(row) for row in cur.fetchall()]

    def count(self, kind=None):
        """Count all events, or only those of one kind."""
        if kind is None:
            cur = self._conn.execute("SELECT COUNT(*) FROM events")
        else:
            cur = self._conn.execute("SELECT COUNT(*) FROM events WHERE kind = ?", (kind,))
        return cur.fetchone()[0]
