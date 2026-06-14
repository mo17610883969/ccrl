from __future__ import annotations

import math
import threading
import time
from collections import defaultdict, deque
from typing import Deque, Dict, Tuple


class SlidingWindowRateLimiter:
    """Thread-safe, in-memory sliding-window rate limiter.

    Keeps a per-key (e.g. client IP) record of recent request timestamps and
    allows at most ``limit`` requests within any rolling ``window`` second
    period. Unlike a fixed-window counter, this does not reset on a calendar
    boundary, so a client cannot send ``2 * limit`` requests by straddling the
    edge of two windows.

    The limiter is intended for a single process. State lives in memory and is
    not shared across workers.
    """

    def __init__(self) -> None:
        self._hits: Dict[str, Deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()
        self._last_sweep = 0.0

    def check(self, key: str, limit: int, window: float,
              now: float | None = None) -> Tuple[bool, int]:
        """Record a request for ``key`` and report whether it is allowed.

        Args:
            key: Identifier to rate limit on (typically the client IP).
            limit: Maximum number of requests permitted within ``window``.
            window: Length of the rolling window, in seconds.
            now: Current time (monotonic seconds). Injected for testing;
                defaults to ``time.monotonic()``.

        Returns:
            A ``(allowed, retry_after)`` tuple. When ``allowed`` is ``False``,
            ``retry_after`` is the number of whole seconds the caller should
            wait before the oldest in-window request expires (always >= 1).
            When allowed, ``retry_after`` is 0 and the request is recorded.
        """
        if now is None:
            now = time.monotonic()
        cutoff = now - window

        with self._lock:
            self._maybe_sweep(now, window)

            hits = self._hits[key]

            # Drop timestamps that have aged out of the rolling window.
            while hits and hits[0] <= cutoff:
                hits.popleft()

            if len(hits) >= limit:
                # Limit reached: reject without recording this request so that
                # rejected attempts don't extend the block window.
                retry_after = max(1, math.ceil(hits[0] + window - now))
                return False, retry_after

            hits.append(now)
            return True, 0

    def _maybe_sweep(self, now: float, window: float) -> None:
        """Discard keys whose timestamps have all expired.

        Prevents unbounded memory growth from transient client IPs. Runs at
        most once per ``window`` and must be called while holding the lock.
        """
        if now - self._last_sweep < window:
            return
        self._last_sweep = now
        cutoff = now - window
        for key in list(self._hits.keys()):
            hits = self._hits[key]
            while hits and hits[0] <= cutoff:
                hits.popleft()
            if not hits:
                del self._hits[key]

    def reset(self) -> None:
        """Clear all recorded state. Primarily useful for tests."""
        with self._lock:
            self._hits.clear()
            self._last_sweep = 0.0
