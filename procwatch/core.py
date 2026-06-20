"""Watch a PID file and restart a command when the tracked process exits."""

from __future__ import annotations

import argparse
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

from .store import EventStore

DEFAULT_INTERVAL = 5.0


@dataclass(frozen=True)
class PidState:
    """Outcome of reading and probing a PID file."""

    pid: int | None
    alive: bool
    reason: str


def read_pid_file(path):
    """Return the positive integer stored in path, or None when unusable."""
    try:
        raw = Path(path).read_text(encoding="utf-8")
    except (FileNotFoundError, NotADirectoryError, IsADirectoryError, PermissionError):
        return None
    except OSError:
        return None
    text = raw.strip()
    if not text:
        return None
    line = text.splitlines()[0].strip()
    try:
        pid = int(line)
    except ValueError:
        return None
    return pid if pid > 0 else None


def pid_alive(pid):
    """Return True when pid exists and the caller may signal it."""
    if pid is None or pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False
    return True


def probe(path):
    """Read the PID file and report whether the process is still alive."""
    pid = read_pid_file(path)
    if pid is None:
        return PidState(pid=None, alive=False, reason="unreadable")
    if pid_alive(pid):
        return PidState(pid=pid, alive=True, reason="running")
    return PidState(pid=pid, alive=False, reason="gone")


def run_restart(command, cwd=None):
    """Spawn command without a shell and return the new process id."""
    argv = shlex.split(command)
    if not argv:
        raise ValueError("restart command is empty")
    proc = subprocess.Popen(argv, cwd=cwd, start_new_session=True)
    return proc.pid


def write_pid_file(path, pid):
    """Replace the PID file with pid, creating parent directories."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(f"{pid}\n", encoding="utf-8")


def watch_once(pid_file, command, store, cwd=None):
    """Probe once, restart command when the process is gone, probe again."""
    state = probe(pid_file)
    store.record("probe", state.pid, state.reason)
    if state.alive or not command:
        return state
    new_pid = run_restart(command, cwd=cwd)
    write_pid_file(pid_file, new_pid)
    store.record("restart", new_pid, "spawned")
    return probe(pid_file)


def watch(pid_file, command, store, interval=DEFAULT_INTERVAL, cwd=None, max_restarts=0, sleep=time.sleep):
    """Loop over watch_once until interrupted or the restart budget runs out."""
    restarts = 0
    while True:
        state = watch_once(pid_file, command, store, cwd=cwd)
        if state.alive:
            sleep(interval)
            continue
        restarts += 1
        if max_restarts and restarts >= max_restarts:
            store.record("halt", state.pid, "restart limit reached")
            return 0
        sleep(interval)


def build_parser():
    parser = argparse.ArgumentParser(
        prog="procwatch",
        description="Restart a command when the process behind a PID file disappears.",
    )
    sub = parser.add_subparsers(dest="action", required=True)

    run_parser = sub.add_parser("run", help="watch a PID file and restart on exit")
    run_parser.add_argument("pid_file")
    run_parser.add_argument("--restart", required=True, metavar="CMD")
    run_parser.add_argument("--interval", type=float, default=DEFAULT_INTERVAL)
    run_parser.add_argument("--db", default="procwatch.sqlite3")
    run_parser.add_argument("--cwd")
    run_parser.add_argument("--max-restarts", type=int, default=0)
    run_parser.add_argument("--once", action="store_true")

    status_parser = sub.add_parser("status", help="print the state of a PID file")
    status_parser.add_argument("pid_file")

    history_parser = sub.add_parser("history", help="show recent events")
    history_parser.add_argument("--db", default="procwatch.sqlite3")
    history_parser.add_argument("--limit", type=int, default=20)
    return parser


def format_state(state):
    pid = state.pid if state.pid is not None else "-"
    return f"pid={pid} alive={str(state.alive).lower()} reason={state.reason}"


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.action == "status":
        state = probe(args.pid_file)
        print(format_state(state))
        return 0 if state.alive else 1
    if args.action == "history":
        with EventStore(args.db) as store:
            for row in store.recent(args.limit):
                pid = row["pid"] if row["pid"] is not None else "-"
                print(f"{row['ts']} {row['kind']:<8} pid={pid} {row['detail']}")
        return 0
    with EventStore(args.db) as store:
        if args.once:
            state = watch_once(args.pid_file, args.restart, store, cwd=args.cwd)
            return 0 if state.alive else 1
        try:
            return watch(
                args.pid_file,
                args.restart,
                store,
                interval=args.interval,
                cwd=args.cwd,
                max_restarts=args.max_restarts,
            )
        except KeyboardInterrupt:
            store.record("halt", None, "interrupted")
            return 130
