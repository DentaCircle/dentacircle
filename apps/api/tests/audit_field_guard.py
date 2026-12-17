"""Every audit row the test suite writes must name fields, never carry values.

The guard listens for AuditEvent inserts for the whole test session. A changed_fields
entry outside AUDIT_FIELD_NAMES fails the test that wrote it, because the insert raises.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from sqlalchemy import event

from dentacircle.models.audit_event import AuditEvent

# Column names the services list in changed_fields. Add a name here only when a service
# starts auditing a new column; never add anything that could be a patient value.
AUDIT_FIELD_NAMES: frozenset[str] = frozenset(
    {
        "appointment_id",
        "appointment_type_id",
        "automation_state",
        "batch_number",
        "booked_appointment_id",
        "category_id",
        "clinician_user_id",
        "date_of_birth",
        "due_on",
        "ends_at",
        "expiry_on",
        "follow_up_id",
        "full_name",
        "lab_work_id",
        "low_stock_threshold",
        "name",
        "phone",
        "quantity",
        "resolved_at",
        "source_appointment_id",
        "starts_at",
        "state",
        "status",
        "title",
        "unit",
    }
)

SEEN_FIELD_NAMES: set[str] = set()


class UnknownAuditFieldError(AssertionError):
    """An audit row listed something that is not a known field name."""


def check_changed_fields(fields: list[str] | None) -> None:
    for name in fields or []:
        if name not in AUDIT_FIELD_NAMES:
            # The entry itself is not echoed: if it is a value, it must not reach the log.
            raise UnknownAuditFieldError("audit changed_fields holds an unknown entry")
        SEEN_FIELD_NAMES.add(name)


def _before_insert(_mapper: Any, _connection: Any, target: AuditEvent) -> None:
    check_changed_fields(target.changed_fields)


@contextmanager
def audit_field_guard() -> Iterator[None]:
    event.listen(AuditEvent, "before_insert", _before_insert)
    try:
        yield
    finally:
        event.remove(AuditEvent, "before_insert", _before_insert)
