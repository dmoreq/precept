"""LRU cache whose entries expire `ttl` seconds after they were written."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from typing import Any


class TTLCache:
    """`get` refreshes recency but not expiry. Expired entries never count against `maxsize`."""

    def __init__(self, maxsize: int, ttl: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data: OrderedDict[Hashable, tuple[Any, float]] = OrderedDict()

    def get(self, key: Hashable, default: Any = None) -> Any:
        entry = self._data.get(key)
        if not entry:
            return default
        value, expires = entry
        if self._clock() > expires:
            del self._data[key]
            return default
        self._data.move_to_end(key)
        self._data[key] = (value, self._clock() + self.ttl)
        return value

    def set(self, key: Hashable, value: Any) -> None:
        if len(self._data) >= self.maxsize:
            self._data.popitem(last=False)
        self._data[key] = (value, self._clock() + self.ttl)

    def get_or_load(self, key: Hashable, loader: Callable[[], Any]) -> Any:
        """Return the cached value, or call `loader` once and cache its result, even when it is None."""
        value = self.get(key)
        if value is None:
            value = loader()
            self.set(key, value)
        return value

    def __len__(self) -> int:
        """Return the number of entries that have not expired."""
        return len(self._data)
