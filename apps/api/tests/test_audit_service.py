"""The audit log read: range, filters, cursor paging and clinic scoping."""

import base64
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.domain.audit import AUDIT_PAGE_SIZE
from dentacircle.models.audit_event import AuditEvent
from dentacircle.models.clinic import Clinic
from dentacircle.services.audit_service import (
    InvalidAuditQueryError,
    StaffActor,
    WhatsAppPatientActor,
    _item,
    audit_range,
    decode_cursor,
    encode_cursor,
    list_events,
)
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import alembic_config

TODAY = date(2026, 6, 15)


@pytest.fixture
def database(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("DATABASE_URL", throwaway_database_url)
    command.upgrade(alembic_config(), "head")
    clear_engine()
    return throwaway_database_url


def _clinic(name: str) -> tuple[UUID, UUID, ZoneInfo]:
    with Session(get_engine()) as session:
        clinic = get_or_create_clinic(session, name)
        user = create_user(
            session,
            clinic.id,
            f"{uuid4().hex}@x.test",
            "Synthetic Admin",
            "pw-marker",
            ["clinic_admin"],
        )
        session.commit()
        zone = ZoneInfo(session.get_one(Clinic, clinic.id).timezone)
        return clinic.id, user.id, zone


def _add(
    clinic_id: UUID,
    actor_id: UUID,
    occurred_at: datetime,
    entity_type: str = "patient",
    action: str = "create",
) -> UUID:
    with Session(get_engine()) as session:
        event = AuditEvent(
            id=uuid4(),
            clinic_id=clinic_id,
            actor_user_id=actor_id,
            actor_kind="staff",
            entity_type=entity_type,
            entity_id=uuid4(),
            action=action,
            changed_fields=[],
            occurred_at=occurred_at,
        )
        session.add(event)
        session.commit()
        return event.id


def _list(clinic_id: UUID, **kwargs: object) -> list[UUID]:
    params: dict[str, object] = {
        "start": None,
        "end": None,
        "entity_type": None,
        "action": None,
        "cursor": None,
    }
    params.update(kwargs)
    with Session(get_engine()) as session:
        page = list_events(session, clinic_id, today=TODAY, **params)  # type: ignore[arg-type]
    return [item.id for item in page.items]


def _local(zone: ZoneInfo, day: date, at: time) -> datetime:
    return datetime.combine(day, at, zone)


def test_default_range_is_the_last_seven_clinic_days(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    first = TODAY - timedelta(days=6)
    inside_first = _add(clinic_id, actor_id, _local(zone, first, time.min))
    inside_last = _add(clinic_id, actor_id, _local(zone, TODAY, time(23, 59, 59)))
    _add(clinic_id, actor_id, _local(zone, first, time.min) - timedelta(microseconds=1))
    _add(clinic_id, actor_id, _local(zone, TODAY + timedelta(days=1), time.min))

    assert _list(clinic_id) == [inside_last, inside_first]


def test_explicit_range_is_inclusive_in_clinic_time(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    day = TODAY - timedelta(days=40)
    morning = _add(clinic_id, actor_id, _local(zone, day, time.min))
    night = _add(clinic_id, actor_id, _local(zone, day, time(23, 59)))
    _add(clinic_id, actor_id, _local(zone, day + timedelta(days=1), time.min))

    assert _list(clinic_id, start=day, end=day) == [night, morning]


def test_filters_by_record_type_and_action(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    at = _local(zone, TODAY, time(9))
    wanted = _add(clinic_id, actor_id, at, "appointment", "status_change")
    _add(clinic_id, actor_id, at, "appointment", "create")
    _add(clinic_id, actor_id, at, "patient", "status_change")

    assert _list(clinic_id, entity_type="appointment", action="status_change") == [wanted]


def test_another_clinics_rows_never_appear(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    other_id, other_actor, _ = _clinic("Other Synthetic Clinic")
    at = _local(zone, TODAY, time(9))
    mine = _add(clinic_id, actor_id, at)
    _add(other_id, other_actor, at)

    assert _list(clinic_id) == [mine]
    assert _list(clinic_id, entity_type="patient", action="create") == [mine]


def test_cursor_returns_every_row_once_even_with_tied_times(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    tied = _local(zone, TODAY, time(10))
    expected = {_add(clinic_id, actor_id, tied) for _ in range(AUDIT_PAGE_SIZE + 10)}
    expected |= {
        _add(clinic_id, actor_id, tied - timedelta(minutes=minute)) for minute in range(1, 61)
    }

    seen: list[UUID] = []
    cursor: str | None = None
    pages = 0
    while True:
        with Session(get_engine()) as session:
            page = list_events(session, clinic_id, None, None, None, None, cursor, today=TODAY)
        assert len(page.items) <= AUDIT_PAGE_SIZE
        times = [(item.occurred_at, item.id) for item in page.items]
        assert times == sorted(times, reverse=True)
        seen.extend(item.id for item in page.items)
        pages += 1
        cursor = page.next_cursor
        if cursor is None:
            break

    assert pages == 3
    assert len(seen) == len(set(seen))
    assert set(seen) == expected


def test_default_range_paging_keeps_its_first_day_across_midnight(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    oldest = _add(clinic_id, actor_id, _local(zone, TODAY - timedelta(days=6), time(9)))
    for _ in range(AUDIT_PAGE_SIZE):
        _add(clinic_id, actor_id, _local(zone, TODAY, time(10)))
    tomorrow = TODAY + timedelta(days=1)
    with Session(get_engine()) as session:
        page = list_events(session, clinic_id, None, None, None, None, None, today=TODAY)
        rest = list_events(
            session, clinic_id, None, None, None, None, page.next_cursor, today=tomorrow
        )
    assert [item.id for item in rest.items] == [oldest]
    assert rest.next_cursor is None


def test_a_cursor_cannot_widen_the_range_past_the_limit(database: str) -> None:
    clinic_id, _, zone = _clinic("Synthetic Clinic")
    cursor = encode_cursor(_local(zone, TODAY, time(9)), uuid4(), TODAY - timedelta(days=366))
    with pytest.raises(InvalidAuditQueryError), Session(get_engine()) as session:
        list_events(session, clinic_id, None, None, None, None, cursor, today=TODAY)


def test_a_full_last_page_has_no_cursor(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    for _ in range(AUDIT_PAGE_SIZE):
        _add(clinic_id, actor_id, _local(zone, TODAY, time(10)))
    with Session(get_engine()) as session:
        page = list_events(session, clinic_id, None, None, None, None, None, today=TODAY)
    assert len(page.items) == AUDIT_PAGE_SIZE
    assert page.next_cursor is None


def test_reading_writes_no_audit_row(database: str) -> None:
    clinic_id, actor_id, zone = _clinic("Synthetic Clinic")
    _add(clinic_id, actor_id, _local(zone, TODAY, time(10)))
    with Session(get_engine()) as session:
        before = session.scalar(select(func.count()).select_from(AuditEvent))
        list_events(session, clinic_id, None, None, None, None, None, today=TODAY)
        session.commit()
        after = session.scalar(select(func.count()).select_from(AuditEvent))
    assert before == after == 1


@pytest.mark.parametrize(
    ("start", "end"),
    [
        (TODAY, None),
        (None, TODAY),
        (TODAY, TODAY - timedelta(days=1)),
        (TODAY - timedelta(days=366), TODAY),
        (TODAY, TODAY + timedelta(days=1)),
    ],
)
def test_bad_ranges_are_rejected(start: date | None, end: date | None) -> None:
    with pytest.raises(InvalidAuditQueryError):
        audit_range(start, end, TODAY)


def test_a_full_year_range_is_allowed() -> None:
    start = TODAY - timedelta(days=365)
    assert audit_range(start, TODAY, TODAY) == (start, TODAY)
    assert audit_range(None, None, TODAY) == (TODAY - timedelta(days=6), TODAY)


@pytest.mark.parametrize(("entity_type", "action"), [("visit", None), (None, "erase")])
def test_unknown_type_or_action_is_rejected(entity_type: str | None, action: str | None) -> None:
    with pytest.raises(InvalidAuditQueryError):
        list_events(None, uuid4(), None, None, entity_type, action, None)  # type: ignore[arg-type]


def test_cursor_round_trip() -> None:
    stamp = datetime(2026, 6, 15, 4, 30, 1, 123456, tzinfo=UTC)
    event_id = uuid4()
    first = date(2026, 6, 9)
    assert decode_cursor(encode_cursor(stamp, event_id, first)) == (stamp, event_id, first)


def _b64(text: str) -> str:
    return base64.urlsafe_b64encode(text.encode()).decode()


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "not base64 !",
        _b64("no-separator"),
        _b64(f"2026-06-15T04:30:00+00:00|{uuid4()}"),
        _b64(f"2026-06-15T04:30:00+00:00|{uuid4()}|2026-06-09|extra"),
        _b64(f"not-a-date|{uuid4()}|2026-06-09"),
        _b64("2026-06-15T04:30:00+00:00|not-a-uuid|2026-06-09"),
        _b64(f"2026-06-15T04:30:00+00:00|{uuid4()}|not-a-date"),
        _b64(f"2026-06-15T04:30:00|{uuid4()}|2026-06-09"),
        base64.urlsafe_b64encode(b"\xff\xfe").decode(),
    ],
)
def test_malformed_cursor_is_rejected(cursor: str) -> None:
    with pytest.raises(InvalidAuditQueryError):
        decode_cursor(cursor)


def test_actor_is_staff_name_or_whatsapp() -> None:
    staff = AuditEvent(
        id=uuid4(),
        actor_kind="staff",
        entity_type="patient",
        entity_id=uuid4(),
        action="create",
        changed_fields=None,
        occurred_at=datetime.now(UTC),
    )
    assert _item(staff, "Synthetic Admin").actor == StaffActor(name="Synthetic Admin")
    assert _item(staff, "Synthetic Admin").changed_fields == []
    whatsapp = AuditEvent(
        id=uuid4(),
        actor_kind="whatsapp",
        entity_type="appointment",
        entity_id=uuid4(),
        action="create",
        changed_fields=[],
        occurred_at=datetime.now(UTC),
    )
    assert _item(whatsapp, None).actor == WhatsAppPatientActor()
