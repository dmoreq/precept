"""Payment gateway interface, and an in-memory gateway for tests and local runs."""

from __future__ import annotations

from typing import Protocol

from .errors import ShopError


class Declined(ShopError):
    """The gateway refused the call. No money moved."""


class GatewayTimeout(ShopError):
    """No answer. The money may or may not have moved."""


class Gateway(Protocol):
    """`amount` is in cents and must be positive. A repeated `key` returns the first result."""

    def charge(self, key: str, amount: int) -> None: ...

    def refund(self, key: str, charge_key: str, amount: int) -> None: ...


class FakeGateway:
    """Keeps every movement in `moved` as `{key: signed amount}`."""

    def __init__(self) -> None:
        self.moved: dict[str, int] = {}

    def charge(self, key: str, amount: int) -> None:
        self._move(key, amount, 1)

    def refund(self, key: str, charge_key: str, amount: int) -> None:
        if charge_key not in self.moved:
            raise Declined(f"unknown charge {charge_key}")
        self._move(key, amount, -1)

    def _move(self, key: str, amount: int, sign: int) -> None:
        if amount <= 0:
            raise ValueError("amount must be positive")
        self.moved.setdefault(key, sign * amount)
