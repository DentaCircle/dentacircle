"""Step counts use clinic-local days in SQL; open care is clinic-scoped and active-only."""

from collections.abc import Iterator
from datetime import UTC, date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.models.app_user import AppUser
from dentacircle.models.clinic import Clinic
from dentacircle.models.patient import Patient
from dentacircle.repositories.care_analytics_repository import (
    clinic_timezone,
    count_open_care,
    count_steps,
)
from dentacircle.services.care_analytics_service import (
    CARE_STEP_KINDS,
    FOLLOW_UP_STEP_KINDS,
    local_bounds,
)
from dentacircle.services.care_service import add_item, change_item_status, create_plan
from dentacircle.services.patient_service import register_patient
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.patient_harness import PASSWORD, patient_api

KINDS = [*CARE_STEP_KINDS, *FOLLOW_UP_STEP_KINDS]
NEW_YORK = "America/New_York"


@pytest.fixture
def api(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with patient_api(throwaway_database_url, monkeypatch) as client:
        yield client


def _clinic(session: Session, name: str, email: str) -> tuple[UUID, UUID]:
    clinic = get_or_create_clinic(session, name)
    clinic.timezone = NEW_YORK
    user = session.scalars(select(AppUser).where(AppUser.email == email)).one_or_none()
    if user is None:
        user = create_user(session, clinic.id, email, "Synthetic Person", PASSWORD, ["clinician"])
    return clinic.id, user.id


def _plan(session: Session, clinic: UUID, user: UUID, phone: str) -> tuple[UUID, UUID]:
    patient = register_patient(session, clinic, user, "Synthetic Person", phone, None)
    plan = create_plan(session, clinic, user, patient.id, "Synthetic plan")
    return patient.id, plan.id


def test_steps_fall_on_clinic_local_days_across_dst(api: TestClient) -> None:
    instants = [
        datetime(2026, 3, 8, 4, 59, tzinfo=UTC),  # 2026-03-07 23:59 EST
        datetime(2026, 3, 8, 5, 0, tzinfo=UTC),  # 2026-03-08 00:00 EST
        datetime(2026, 3, 9, 3, 59, tzinfo=UTC),  # 2026-03-08 23:59 EDT
        datetime(2026, 3, 9, 4, 0, tzinfo=UTC),  # 2026-03-09 00:00 EDT
    ]
    with Session(get_engine()) as session:
        clinic, user = _clinic(session, "Synthetic Clinic", "clinician@x.test")
        other, other_user = _clinic(session, "Other Synthetic Clinic", "other@x.test")
        _, plan = _plan(session, clinic, user, "9000000001")
        _, other_plan = _plan(session, other, other_user, "9000000002")
        for moment in instants:
            add_item(session, clinic, user, plan, "Synthetic item", occurred_at=moment)
            add_item(session, other, other_user, other_plan, "Synthetic item", occurred_at=moment)
        item = add_item(session, clinic, user, plan, "Synthetic item", occurred_at=instants[0])
        change_item_status(session, clinic, user, item.id, "completed", occurred_at=instants[1])
        session.commit()

        assert clinic_timezone(session, clinic) == NEW_YORK
        zone = ZoneInfo(NEW_YORK)
        since, before = local_bounds(date(2026, 3, 8), date(2026, 3, 8), zone)
        one_day = count_steps(session, clinic, KINDS, since, before, NEW_YORK)
        assert sorted(one_day) == [
            (date(2026, 3, 8), "care_item_added", 2),
            (date(2026, 3, 8), "care_item_completed", 1),
        ]
        since, before = local_bounds(date(2026, 3, 7), date(2026, 3, 9), zone)
        three_days = count_steps(session, clinic, KINDS, since, before, NEW_YORK)
        assert sorted(three_days) == [
            (date(2026, 3, 7), "care_item_added", 2),
            (date(2026, 3, 8), "care_item_added", 2),
            (date(2026, 3, 8), "care_item_completed", 1),
            (date(2026, 3, 9), "care_item_added", 1),
        ]
        other_days = count_steps(session, other, KINDS, since, before, NEW_YORK)
        assert sum(count for _, _, count in other_days) == 4
        # Kinds outside the list are never read.
        assert count_steps(session, clinic, ["care_item_started"], since, before, NEW_YORK) == []


def test_open_care_counts_active_patients_in_this_clinic_only(api: TestClient) -> None:
    with Session(get_engine()) as session:
        clinic, user = _clinic(session, "Synthetic Clinic", "clinician@x.test")
        other, other_user = _clinic(session, "Other Synthetic Clinic", "other@x.test")
        patient, plan = _plan(session, clinic, user, "9000000001")
        second_plan = create_plan(session, clinic, user, patient, "Second synthetic plan").id
        for target in (None, None, "started", "completed", "cancelled"):
            item = add_item(session, clinic, user, plan, "Synthetic item")
            if target is not None:
                change_item_status(session, clinic, user, item.id, target)
        add_item(session, clinic, user, second_plan, "Synthetic item")
        _, busy_plan = _plan(session, clinic, user, "9000000003")
        busy = add_item(session, clinic, user, busy_plan, "Synthetic item")
        change_item_status(session, clinic, user, busy.id, "started")
        inactive, inactive_plan = _plan(session, clinic, user, "9000000004")
        add_item(session, clinic, user, inactive_plan, "Synthetic item")
        _, other_plan = _plan(session, other, other_user, "9000000005")
        add_item(session, other, other_user, other_plan, "Synthetic item")
        row = session.get(Patient, inactive)
        assert row is not None
        row.status = "inactive"
        session.commit()

        assert count_open_care(session, clinic) == (3, 2, 2)
        assert count_open_care(session, other) == (1, 0, 1)
        empty = get_or_create_clinic(session, "Empty Synthetic Clinic")
        assert count_open_care(session, empty.id) == (0, 0, 0)
        assert session.get(Clinic, empty.id) is not None
