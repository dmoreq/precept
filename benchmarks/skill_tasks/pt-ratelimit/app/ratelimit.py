"""Token-bucket rate limiter with an injectable clock."""

from __future__ import annotations

import time
from collections.abc import Callable


class TokenBucket:
    """Allow bursts up to `capacity`; refill continuously at `rate` tokens per second.

    Each key has its own bucket, and a new key starts full.
    """

    def __init__(self, capacity: int, rate: float, clock: Callable[[], float] = time.monotonic) -> None:
        if capacity < 1 or rate <= 0:
            raise ValueError("capacity must be >= 1 and rate must be > 0")
        self.capacity = capacity
        self.rate = rate
        self._clock = clock
        self._state: dict[str, tuple[float, float]] = {}

    def _level(self, key: str) -> float:
        now = self._clock()
        tokens, seen = self._state.get(key, (float(self.capacity), now))
        elapsed = max(0.0, now - seen)
        tokens = min(float(self.capacity), tokens + elapsed * self.rate)
        self._state[key] = (tokens, now)
        return tokens

    def allow(self, key: str, cost: int = 1) -> bool:
        """Take `cost` tokens and return True, or leave the bucket unchanged and return False.

        Raises ValueError when `cost` is below 1 or above `capacity`.
        """
        if cost < 1 or cost > self.capacity:
            raise ValueError("cost must be between 1 and capacity")
        tokens = self._level(key)
        if tokens < cost:
            return False
        self._state[key] = (tokens - cost, self._state[key][1])
        return True

    def retry_after(self, key: str, cost: int = 1) -> float:
        """Return the seconds until `allow(key, cost)` can succeed; 0.0 when it can succeed now."""
        if cost < 1 or cost > self.capacity:
            raise ValueError("cost must be between 1 and capacity")
        missing = cost - self._level(key)
        return max(0.0, missing / self.rate)

    def reset(self, key: str) -> None:
        """Forget `key`, so that its next use starts from a full bucket. Unknown keys are ignored."""
        self._state.pop(key, None)
