# procwatch-pid

`procwatch` watches a PID file and restarts a command when the tracked process
disappears. Every probe and restart is appended to a small SQLite log, so the
history survives the shell you started it from.

## Quick start

    python -m procwatch run run/app.pid --restart "run/app" --interval 5 --db procwatch.sqlite3

The watcher runs until Ctrl-C, until `--max-restarts` is reached, or until a
`--once` probe finishes.

## Commands

| Command | Purpose |
| --- | --- |
| `run <pid_file>` | watch a PID file and restart the command when the process is gone |
| `status <pid_file>` | print the current state of a PID file without signalling anything |
| `history` | print recent events from the SQLite log |

## Flags

| Flag | Default | Meaning |
| --- | --- | --- |
| `--restart CMD` | required for `run` | command line spawned without a shell after the process disappears |
| `--interval SECONDS` | `5` | delay between probes |
| `--db PATH` | `procwatch.sqlite3` | SQLite file holding the event log |
| `--cwd PATH` | current directory | working directory for the restarted command |
| `--max-restarts N` | `0` (unlimited) | stop after N restarts |
| `--once` | off | probe once, restart at most once, then exit |
| `--limit N` | `20` | rows printed by `history` |

## Exit codes

| Code | Meaning |
| --- | --- |
| `0` | tracked process alive, or a `--once` run finished with a live process |
| `1` | process gone and no restart happened |
| `2` | invalid arguments |
| `130` | interrupted with Ctrl-C while watching |

## Sample session

    $ cat run/app.pid
    48120
    $ python -m procwatch status run/app.pid
    pid=48120 alive=false reason=gone
    $ python -m procwatch run run/app.pid --restart "run/app" --once
    $ python -m procwatch history --limit 3
    2025-02-11T09:14:02+00:00 probe    pid=48120 gone
    2025-02-11T09:14:02+00:00 restart  pid=48144 spawned
    2025-02-11T09:14:02+00:00 probe    pid=48144 running

A missing, blank, or non-numeric PID file is reported as `unreadable`; the
watcher then treats the tracked process as gone and restarts it.

## Tests

    python -m unittest discover -s tests -v
