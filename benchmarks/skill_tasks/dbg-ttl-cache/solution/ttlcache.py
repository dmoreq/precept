"""LRU cache whose entries expire `ttl` seconds after they were written."""

from __future__ import annotations

import time
from collections import OrderedDict
from collections.abc import Callable, Hashable
from typing import Any

_MISSING = object()


class TTLCache:
    """`get` refreshes recency but not expiry. Expired entries never count against `maxsize`."""

    def __init__(self, maxsize: int, ttl: float, clock: Callable[[], float] = time.monotonic) -> None:
        self.maxsize = maxsize
        self.ttl = ttl
        self._clock = clock
        self._data: OrderedDict[Hashable, tuple[Any, float]] = OrderedDict()

    def _purge(self) -> None:
        now = self._clock()
        for key in [k for k, (_, expires) in self._data.items() if now >= expires]:
            del self._data[key]

    def get(self, key: Hashable, default: Any = None) -> Any:
        self._purge()
        if key not in self._data:
            return default
        self._data.move_to_end(key)
        return self._data[key][0]

    def set(self, key: Hashable, value: Any) -> None:
        self._purge()
        self._data.pop(key, None)
        while len(self._data) >= self.maxsize:
            self._data.popitem(last=False)
        self._data[key] = (value, self._clock() + self.ttl)

    def get_or_load(self, key: Hashable, loader: Callable[[], Any]) -> Any:
        """Return the cached value, or call `loader` once and cache its result, even when it is None."""
        value = self.get(key, _MISSING)
        if value is _MISSING:
            value = loader()
            self.set(key, value)
        return value

    def __len__(self) -> int:
        """Return the number of entries that have not expired."""
        self._purge()
        return len(self._data)
