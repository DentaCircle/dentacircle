"""The shape shared by each feature's own field error.

Catch the feature's own class, never this one: otherwise one feature would answer for another.
"""


class FieldError(Exception):
    """One field failed a rule. `code` is a validation name and carries no submitted value."""

    def __init__(self, field: str, code: str) -> None:
        self.field = field
        self.code = code
        super().__init__(code)
