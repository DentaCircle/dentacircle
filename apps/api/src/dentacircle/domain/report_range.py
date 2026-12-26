"""The date range and the day, week or month buckets that every report uses."""

from datetime import date, timedelta
from typing import Literal

Group = Literal["day", "week", "month"]


def validate_range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    if start is None and end is None:
        return today - timedelta(days=29), today
    if start is None or end is None or start > end or end > today or (end - start).days >= 366:
        raise ValueError("invalid_range")
    return start, end


def bucket_edges(start: date, end: date, group: Group) -> list[tuple[date, date]]:
    """Chronological day, Monday-Sunday week or calendar month buckets, clipped to the range."""
    edges: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        if group == "day":
            last = cursor
        elif group == "week":
            last = cursor + timedelta(days=6 - cursor.weekday())
        else:
            last = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        last = min(last, end)
        edges.append((cursor, last))
        cursor = last + timedelta(days=1)
    return edges
