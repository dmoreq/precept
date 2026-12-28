"""Order handling for a small web shop. The rules in docs/CONTRACTS.md apply to every module."""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from .db import Database
from .gateway import FakeGateway, Gateway

__all__ = ["Shop", "open_shop"]


@dataclass
class Shop:
    """Everything an action needs. Each process opens its own `Shop` on the shared database file."""

    db: Database
    gateway: Gateway
    clock: Callable[[], int]
    timezone: str


def open_shop(
    path: str, gateway: Gateway | None = None, clock: Callable[[], int] | None = None, timezone: str = "Europe/Berlin"
) -> Shop:
    return Shop(Database(path), gateway or FakeGateway(), clock or (lambda: int(time.time())), timezone)
