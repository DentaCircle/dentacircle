"""Text for a "contains" search in SQL LIKE."""


def contains_pattern(text: str) -> str:
    """Escape LIKE's own characters, so `%` and `_` match themselves. Use with escape="\\"."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"
