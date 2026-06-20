"""procwatch: restart a command when its PID file goes stale."""

from .core import main, probe, read_pid_file, watch_once

__all__ = ["main", "probe", "read_pid_file", "watch_once"]
__version__ = "0.1.0"
