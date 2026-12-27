"""The timing label shared by the follow-up and recall lists."""

from datetime import date


def due_timing(due_on: date, today: date) -> str:
    """overdue, due_today, or upcoming from the stored date and clinic-local today."""
    if due_on < today:
        return "overdue"
    if due_on == today:
        return "due_today"
    return "upcoming"
