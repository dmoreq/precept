"""Half-open integer intervals `[start, end)`."""

from __future__ import annotations

Interval = tuple[int, int]


def normalize(items: list[Interval]) -> list[Interval]:
    """Sort intervals, drop empty ones, and merge those that overlap or touch.

    Raises ValueError when an interval has `start > end`. The input list is not modified.
    """
    for start, end in items:
        if start > end:
            raise ValueError(f"start {start} is after end {end}")
    merged: list[Interval] = []
    for start, end in sorted(item for item in items if item[0] < item[1]):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def subtract(items: list[Interval], holes: list[Interval]) -> list[Interval]:
    """Return the parts of `items` that no interval in `holes` covers, normalized."""
    result: list[Interval] = []
    cuts = normalize(holes)
    for start, end in normalize(items):
        cursor = start
        for hole_start, hole_end in cuts:
            if hole_end <= cursor:
                continue
            if hole_start >= end:
                break
            if hole_start > cursor:
                result.append((cursor, hole_start))
            cursor = max(cursor, hole_end)
        if cursor < end:
            result.append((cursor, end))
    return result


def total_length(items: list[Interval]) -> int:
    """Return how many distinct integers the intervals cover."""
    return sum(end - start for start, end in normalize(items))


def first_gap(items: list[Interval], low: int, high: int, size: int) -> int | None:
    """Return the smallest `x` in `[low, high - size]` so that `[x, x + size)` is free, or None.

    Raises ValueError when `size` is not positive.
    """
    if size <= 0:
        raise ValueError("size must be positive")
    for start, end in subtract([(low, high)], items):
        if end - start >= size:
            return start
    return None
