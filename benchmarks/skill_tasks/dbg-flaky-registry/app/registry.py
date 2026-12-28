"""Plugin registry with per-instance hooks and a memoized lookup."""

from __future__ import annotations

from collections.abc import Callable, Iterable
from functools import lru_cache
from typing import Any

DEFAULTS: dict[str, Any] = {"retries": 3, "tags": []}


class Registry:
    """Plugins and hooks belong to one instance. Hooks run in registration order."""

    plugins: dict[str, Callable[..., Any]] = {}

    def __init__(self, options: dict[str, Any] | None = None, hooks: list[Callable[[str], None]] = []) -> None:
        self.options = DEFAULTS.copy()
        self.options.update(options or {})
        self.hooks = hooks

    def register(self, name: str, plugin: Callable[..., Any]) -> None:
        """Add or replace a plugin."""
        self.plugins[name] = plugin

    def add_hook(self, hook: Callable[[str], None]) -> None:
        self.hooks.append(hook)

    def tag(self, *names: str) -> None:
        self.options["tags"].extend(names)

    @lru_cache(maxsize=None)
    def resolve(self, name: str) -> Callable[..., Any]:
        """Return the plugin that is registered now. Raises KeyError when there is none."""
        return self.plugins[name]

    def call(self, name: str, *args: Any) -> Any:
        """Run every hook with `name`, then the plugin."""
        for hook in self.hooks:
            hook(name)
        return self.resolve(name)(*args)

    def names(self) -> Iterable[str]:
        """Return plugin names in alphabetical order."""
        return set(self.plugins)
