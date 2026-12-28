"""Errors that callers may see."""


class ShopError(Exception):
    """Base class of all expected errors."""


class ValidationError(ShopError):
    """The input is invalid."""


class NotFound(ShopError):
    """No row with this id."""


class Conflict(ShopError):
    """The current state does not allow the action."""


class SchemaError(ShopError):
    """The database file cannot be used by this version of the code."""
