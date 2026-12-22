"""The one place that builds an audit event, and the read side of the audit log.

Callers do not assemble the row themselves.
"""

import base64
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated, Literal, NamedTuple
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from dentacircle.domain.audit import (
    AUDIT_ACTIONS,
    AUDIT_DEFAULT_DAYS,
    AUDIT_ENTITY_TYPES,
    AUDIT_PAGE_SIZE,
)
from dentacircle.models.audit_event import AuditEvent
from dentacircle.repositories.audit_repository import AuditRepository
from dentacircle.repositories.clinic_day_repository import ClinicDayRepository
from dentacircle.services.analytics_service import validate_range
from dentacircle.services.whatsapp_actor import WhatsAppActor


class UnknownAuditActionError(Exception):
    """An action outside the four the audit table allows."""


def record(
    session: Session,
    clinic_id: UUID,
    actor_user_id: UUID | WhatsAppActor,
    entity_type: str,
    entity_id: UUID,
    action: str,
    changed_fields: list[str] | None = None,
) -> None:
    if action not in AUDIT_ACTIONS:
        raise UnknownAuditActionError
    AuditRepository(session, clinic_id).add(
        AuditEvent(
            id=uuid4(),
            actor_user_id=actor_user_id if isinstance(actor_user_id, UUID) else None,
            actor_kind="staff" if isinstance(actor_user_id, UUID) else "whatsapp",
            actor_message_id=actor_user_id.message_id
            if isinstance(actor_user_id, WhatsAppActor)
            else None,
            entity_type=entity_type,
            entity_id=entity_id,
            action=action,
            changed_fields=[] if changed_fields is None else changed_fields,
        )
    )


class InvalidAuditQueryError(Exception):
    """A bad range, filter or cursor. It never carries the submitted value."""


class AuditCursor(NamedTuple):
    """The last row already returned, and the first clinic-local date of its range."""

    occurred_at: datetime
    event_id: UUID
    first: date


class StaffActor(BaseModel):
    kind: Literal["staff"] = "staff"
    name: str


class WhatsAppPatientActor(BaseModel):
    kind: Literal["whatsapp"] = "whatsapp"


class AuditItem(BaseModel):
    id: UUID
    occurred_at: datetime
    actor: Annotated[StaffActor | WhatsAppPatientActor, Field(discriminator="kind")]
    entity_type: str
    entity_id: UUID
    action: str
    changed_fields: list[str]


class AuditPage(BaseModel):
    items: list[AuditItem]
    next_cursor: str | None


def list_events(
    session: Session,
    clinic_id: UUID,
    start: date | None,
    end: date | None,
    entity_type: str | None,
    action: str | None,
    cursor: str | None,
    today: date | None = None,
) -> AuditPage:
    """One page of the clinic's audit rows, newest first. Reading writes no audit row."""
    if entity_type is not None and entity_type not in AUDIT_ENTITY_TYPES:
        raise InvalidAuditQueryError
    if action is not None and action not in AUDIT_ACTIONS:
        raise InvalidAuditQueryError
    after = None if cursor is None else decode_cursor(cursor)
    clinic = ClinicDayRepository(session, clinic_id).get_clinic()
    if clinic is None:
        raise LookupError("clinic missing")
    zone = ZoneInfo(clinic.timezone)
    local_today = today or datetime.now(UTC).astimezone(zone).date()
    if after is not None and start is None and end is None:
        # The default range moves at clinic midnight, so later pages keep the first page's start.
        start, end = after.first, local_today
    first, last = audit_range(start, end, local_today)
    lower = datetime.combine(first, time.min, zone)
    upper = datetime.combine(last + timedelta(days=1), time.min, zone)
    rows = AuditRepository(session, clinic_id).list_for_clinic(
        lower,
        upper,
        entity_type,
        action,
        None if after is None else (after.occurred_at, after.event_id),
        AUDIT_PAGE_SIZE + 1,
    )
    page = rows[:AUDIT_PAGE_SIZE]
    next_cursor = None
    if len(rows) > AUDIT_PAGE_SIZE:
        last_event = page[-1][0]
        next_cursor = encode_cursor(last_event.occurred_at, last_event.id, first)
    return AuditPage(items=[_item(event, name) for event, name in page], next_cursor=next_cursor)


def audit_range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    """Inclusive clinic-local dates. No dates means the last seven days, today included."""
    if start is None and end is None:
        return today - timedelta(days=AUDIT_DEFAULT_DAYS - 1), today
    try:
        return validate_range(start, end, today)
    except ValueError:
        raise InvalidAuditQueryError from None


def encode_cursor(occurred_at: datetime, event_id: UUID, first: date) -> str:
    raw = f"{occurred_at.isoformat()}|{event_id}|{first.isoformat()}".encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> AuditCursor:
    try:
        padded = cursor + "=" * (-len(cursor) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii")).decode()
        stamp, event_id, first_date = raw.split("|")
        occurred_at = datetime.fromisoformat(stamp)
        parsed_id = UUID(event_id)
        first = date.fromisoformat(first_date)
    except (ValueError, UnicodeError):
        raise InvalidAuditQueryError from None
    if occurred_at.tzinfo is None:
        raise InvalidAuditQueryError
    return AuditCursor(occurred_at, parsed_id, first)


def _item(event: AuditEvent, actor_name: str | None) -> AuditItem:
    actor: StaffActor | WhatsAppPatientActor
    if event.actor_kind == "staff" and actor_name is not None:
        actor = StaffActor(name=actor_name)
    else:
        actor = WhatsAppPatientActor()
    return AuditItem(
        id=event.id,
        occurred_at=event.occurred_at,
        actor=actor,
        entity_type=event.entity_type,
        entity_id=event.entity_id,
        action=event.action,
        changed_fields=list(event.changed_fields or []),
    )
