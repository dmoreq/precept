"""Input checks shared by all actions."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from .errors import ValidationError

MAX_QTY = 1_000_000


def positive_int(value: Any, name: str, maximum: int = MAX_QTY) -> int:
    if type(value) is not int or not 1 <= value <= maximum:
        raise ValidationError(f"{name} must be an integer from 1 to {maximum}")
    return value


def text(value: Any, name: str, maximum: int = 200) -> str:
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValidationError(f"{name} must be a non-empty string of at most {maximum} characters")
    return value


def quantities(lines: Any) -> dict[str, int]:
    """Check a `{sku: qty}` mapping."""
    if not isinstance(lines, Mapping) or not lines:
        raise ValidationError("lines must be a non-empty mapping of sku to quantity")
    return {text(sku, "sku"): positive_int(qty, "quantity") for sku, qty in lines.items()}
