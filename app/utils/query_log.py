"""Optional search query logging for self-hosted Whoogle instances.

When enabled via WHOOGLE_QUERY_LOG=1, writes each search query with an
ISO-8601 timestamp to a JSONL file.  Designed for privacy:
  - NO IP addresses or user identifiers are ever recorded.
  - Only the decrypted query string and timestamp are stored.

Concurrency safety:
  - A threading.Lock serialises writes within a single process.
  - An advisory file lock (fcntl.flock) serialises writes across
    multiple worker processes (e.g. gunicorn prefork).
  - Each JSON line is kept well under POSIX PIPE_BUF (4096 bytes)
    so the underlying write(2) is atomic on compliant filesystems.

Disk-space protection:
  - When the log file exceeds WHOOGLE_QUERY_LOG_MAX_BYTES (default
    10 MiB), it is rotated: the current file is renamed with a ".1"
    suffix and a new empty file is started.  At most ~2x the limit
    is kept on disk.
"""

import fcntl
import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from app.utils.misc import read_config_bool

# Default maximum log file size in bytes (10 MiB).
_DEFAULT_MAX_BYTES = 10 * 1024 * 1024

# Maximum allowed query length to keep lines under PIPE_BUF.
_MAX_QUERY_LEN = 2048


class QueryLogger:
    """Thread-safe, cross-process-safe JSONL query logger."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: Path | None = None
        self._max_bytes: int = _DEFAULT_MAX_BYTES

    # -- public API --------------------------------------------------------

    @property
    def enabled(self) -> bool:
        return read_config_bool('WHOOGLE_QUERY_LOG')

    def log(self, query: str) -> None:
        """Append a single query entry to the log file.

        This method is a no-op when logging is disabled or when the
        query is empty.  Any I/O or encoding error is silently ignored
        so that logging never disrupts the search flow.
        """
        if not self.enabled:
            return

        if not query or not query.strip():
            return

        # Resolve path lazily so that env vars set after import are
        # picked up.
        try:
            self._resolve_path()
        except Exception:
            return

        # Truncate extremely long queries to keep each JSONL line well
        # within PIPE_BUF for atomic writes.
        safe_query = query[:_MAX_QUERY_LEN]

        entry = json.dumps(
            {
                'timestamp': datetime.now(timezone.utc).isoformat(),
                'query': safe_query,
            },
            ensure_ascii=False,
        )
        # Each entry is a single line; verify it fits in PIPE_BUF.
        line = entry + '\n'
        if len(line.encode('utf-8')) > 4096:
            # Should not happen after truncation, but guard anyway.
            return

        try:
            self._write(line)
        except Exception:
            # Logging must never break search — swallow all errors.
            pass

    # -- internals ---------------------------------------------------------

    def _resolve_path(self) -> None:
        raw = os.getenv('WHOOGLE_QUERY_LOG_PATH', '/config/query_log.jsonl')
        self._path = Path(raw)
        raw_max = os.getenv('WHOOGLE_QUERY_LOG_MAX_BYTES')
        if raw_max is not None:
            try:
                self._max_bytes = max(int(raw_max), 1024)
            except ValueError:
                self._max_bytes = _DEFAULT_MAX_BYTES
        else:
            self._max_bytes = _DEFAULT_MAX_BYTES

    def _write(self, line: str) -> None:
        """Write *line* to the log file with locking and rotation."""
        assert self._path is not None

        with self._lock:
            # Ensure parent directory exists.
            self._path.parent.mkdir(parents=True, exist_ok=True)

            # Check current size to decide whether rotation is needed
            # *before* opening for append.  This avoids writing to a
            # file handle that has been closed by the rotation step.
            needs_rotate = False
            try:
                if self._path.exists() and self._path.stat().st_size > self._max_bytes:
                    needs_rotate = True
            except OSError:
                pass

            if needs_rotate:
                self._rotate()

            # Open (or create) the log file and write under an
            # exclusive advisory lock for cross-process safety.
            with open(self._path, 'a', encoding='utf-8') as fh:
                fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
                try:
                    fh.write(line)
                    fh.flush()
                finally:
                    fcntl.flock(fh.fileno(), fcntl.LOCK_UN)

    def _rotate(self) -> None:
        """Rotate the current log file.

        The existing file is renamed to ``<path>.1`` (overwriting any
        previous ``.1`` file), and a new empty file is created at the
        original path.
        """
        assert self._path is not None

        backup = self._path.with_suffix(self._path.suffix + '.1')

        try:
            self._path.rename(backup)
        except OSError:
            pass

        # Create an empty file at the original path.
        with open(self._path, 'w', encoding='utf-8'):
            pass


# Module-level singleton so all workers within a process share one lock.
_query_logger = QueryLogger()


def log_query(query: str) -> None:
    """Convenience wrapper around the module-level :class:`QueryLogger`."""
    _query_logger.log(query)
