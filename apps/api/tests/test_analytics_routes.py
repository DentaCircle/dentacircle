"""Analytics uses the caller's clinic, current status and recorded attendance."""

from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.models.app_user import AppUser
from dentacircle.models.appointment import Appointment
from dentacircle.models.appointment_type import AppointmentType
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.patient_harness import login, patient_api


@pytest.fixture
def api(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with patient_api(throwaway_database_url, monkeypatch) as client:
        yield client


def cookie(api: TestClient, email: str) -> dict[str, str]:
    return {"dc_session": login(api, email)}


def test_roles_and_validation(api: TestClient) -> None:
    api.cookies.clear()
    assert api.get("/analytics/appointments").status_code == 401
    for email in ("receptionist@x.test", "clinician@x.test", "admin@x.test"):
        response = api.get("/analytics/appointments", cookies=cookie(api, email))
        assert response.status_code == 200
        assert response.json()["summary"]["appointments"] == 0
    assert (
        api.get("/analytics/appointments", cookies=cookie(api, "inventory@x.test")).status_code
        == 403
    )
    with Session(get_engine()) as session:
        clinic = session.scalars(select(AppUser.clinic_id)).first()
        assert clinic is not None
        create_user(
            session,
            clinic,
            "mixed@x.test",
            "Synthetic Person",
            "synthetic-password-marker",
            ["inventory_admin", "clinician"],
        )
        session.commit()
    assert (
        api.get("/analytics/appointments", cookies=cookie(api, "mixed@x.test")).status_code == 200
    )
    auth = cookie(api, "clinician@x.test")
    for params in (
        {"from": "2026-01-01"},
        {"from": "bad", "to": "2026-01-01"},
        {"from": "0", "to": "2026-01-01"},
        {"from": "2026-02-01", "to": "2026-01-01"},
        {"from": "2000-01-01", "to": "2026-01-01"},
        {"group_by": "year"},
        {"from": "2999-01-01", "to": "2999-01-02"},
    ):
        assert api.get("/analytics/appointments", cookies=auth, params=params).status_code == 422
    reversed_range = api.get(
        "/analytics/appointments", cookies=auth, params={"from": "2026-02-01", "to": "2026-01-01"}
    )
    assert reversed_range.json()["error"]["message"] == "The request is not valid."


def test_current_values_and_clinic_isolation(api: TestClient) -> None:
    auth = cookie(api, "receptionist@x.test")
    patient = api.post(
        "/patients", cookies=auth, json={"full_name": "Synthetic A", "phone": "9000000001"}
    ).json()["id"]
    now = datetime.now(UTC).replace(hour=4, minute=0, second=0, microsecond=0) - timedelta(days=3)
    with Session(get_engine()) as session:
        clinician = session.scalars(
            select(AppUser).where(AppUser.email == "clinician@x.test")
        ).one()
        kind = session.scalars(
            select(AppointmentType).where(AppointmentType.clinic_id == clinician.clinic_id)
        ).first()
        assert kind is not None
        row = Appointment(
            id=uuid4(),
            clinic_id=clinician.clinic_id,
            patient_id=patient,
            clinician_user_id=clinician.id,
            appointment_type_id=kind.id,
            starts_at=now,
            ends_at=now + timedelta(minutes=30),
            status="completed",
        )
        session.add(row)
        other = get_or_create_clinic(session, "Other synthetic clinic")
        assert other.id != clinician.clinic_id
        session.commit()
        row_id = row.id
    params = {
        "from": (now - timedelta(days=1)).date().isoformat(),
        "to": (now + timedelta(days=1)).date().isoformat(),
        "group_by": "week",
    }
    response = api.get("/analytics/appointments", cookies=auth, params=params)
    assert response.status_code == 200
    body = response.json()
    assert body["summary"]["footfall"] == 1
    assert body["summary"]["new_patients"] == 1
    assert patient not in response.text
    with Session(get_engine()) as session:
        updated = session.get(Appointment, row_id)
        assert updated is not None
        updated.status = "cancelled"
        session.commit()
    body = api.get("/analytics/appointments", cookies=auth, params=params).json()
    assert body["summary"]["footfall"] == 0
    assert body["summary"]["status_counts"]["cancelled"] == 1


def test_other_clinic_appointments_are_not_reported(api: TestClient) -> None:
    from dentacircle.services.patient_service import register_patient

    with Session(get_engine()) as session:
        clinic = get_or_create_clinic(session, "Other Synthetic Clinic")
        user = create_user(
            session,
            clinic.id,
            "other@x.test",
            "Synthetic Staff",
            "synthetic-password-marker",
            ["clinician"],
        )
        patient = register_patient(
            session, clinic.id, user.id, "Synthetic Person", "9000000000", None
        )
        kind = session.scalars(
            select(AppointmentType).where(AppointmentType.clinic_id == clinic.id)
        ).first()
        assert kind is not None
        start = datetime.now(UTC) - timedelta(days=2)
        session.add(
            Appointment(
                id=uuid4(),
                clinic_id=clinic.id,
                patient_id=patient.id,
                clinician_user_id=user.id,
                appointment_type_id=kind.id,
                starts_at=start,
                ends_at=start + timedelta(minutes=30),
                status="completed",
            )
        )
        session.commit()
    own = api.get("/analytics/appointments", cookies=cookie(api, "clinician@x.test"))
    other = api.get("/analytics/appointments", cookies=cookie(api, "other@x.test"))
    assert own.json()["summary"]["appointments"] == 0
    assert other.json()["summary"]["appointments"] == 1
    assert other.json()["summary"]["new_patients"] == 1


def test_inactive_history_and_moved_visit(api: TestClient) -> None:
    from uuid import UUID

    from dentacircle.models.patient import Patient

    auth = cookie(api, "receptionist@x.test")
    patient_id = UUID(
        api.post(
            "/patients", cookies=auth, json={"full_name": "Synthetic A", "phone": "9000000001"}
        ).json()["id"]
    )
    now = datetime.now(UTC).replace(hour=4, minute=0, second=0, microsecond=0)
    with Session(get_engine()) as session:
        clinician = session.scalars(
            select(AppUser).where(AppUser.email == "clinician@x.test")
        ).one()
        kind = session.scalars(
            select(AppointmentType).where(AppointmentType.clinic_id == clinician.clinic_id)
        ).first()
        patient = session.get(Patient, patient_id)
        assert kind is not None and patient is not None
        patient.status = "inactive"
        clinician.is_active = False
        kind.is_active = False
        for days in (40, 2, 1):
            start = now - timedelta(days=days)
            session.add(
                Appointment(
                    id=uuid4(),
                    clinic_id=clinician.clinic_id,
                    patient_id=patient_id,
                    clinician_user_id=clinician.id,
                    appointment_type_id=kind.id,
                    starts_at=start,
                    ends_at=start + timedelta(minutes=30),
                    status="completed",
                )
            )
        session.commit()
    params = {
        "from": (now - timedelta(days=3)).date().isoformat(),
        "to": now.date().isoformat(),
        "group_by": "day",
    }
    response = api.get("/analytics/appointments", cookies=auth, params=params)
    assert response.status_code == 200
    summary = response.json()["summary"]
    assert (summary["appointments"], summary["footfall"], summary["unique_attended_patients"]) == (
        2,
        2,
        1,
    )
    assert (summary["new_patients"], summary["returning_patients"]) == (0, 1)
    assert sum(bucket["appointments"] for bucket in response.json()["buckets"]) == 2


def test_report_uses_one_consistent_view_during_a_status_change(api: TestClient) -> None:
    from typing import Any

    from sqlalchemy import event, text
    from sqlalchemy.engine import Connection

    auth = cookie(api, "receptionist@x.test")
    patient_id = api.post(
        "/patients", cookies=auth, json={"full_name": "Synthetic A", "phone": "9000000001"}
    ).json()["id"]
    start = datetime.now(UTC).replace(hour=4, minute=0, second=0, microsecond=0) - timedelta(days=2)
    with Session(get_engine()) as session:
        clinician = session.scalars(
            select(AppUser).where(AppUser.email == "clinician@x.test")
        ).one()
        kind = session.scalars(
            select(AppointmentType).where(AppointmentType.clinic_id == clinician.clinic_id)
        ).first()
        assert kind is not None
        row = Appointment(
            id=uuid4(),
            clinic_id=clinician.clinic_id,
            patient_id=patient_id,
            clinician_user_id=clinician.id,
            appointment_type_id=kind.id,
            starts_at=start,
            ends_at=start + timedelta(minutes=30),
            status="completed",
        )
        session.add(row)
        session.commit()
        row_id = row.id
    engine = get_engine()
    changed = False

    def change_after_read(
        conn: Connection,
        cursor: Any,
        statement: str,
        parameters: Any,
        context: Any,
        executemany: bool,
    ) -> None:
        nonlocal changed
        if not changed and "LEFT OUTER JOIN appointment" in statement:
            changed = True
            with engine.begin() as other:
                other.execute(
                    text("UPDATE appointment SET status = 'cancelled' WHERE id = :id"),
                    {"id": row_id},
                )

    event.listen(engine, "after_cursor_execute", change_after_read)
    try:
        first = api.get("/analytics/appointments", cookies=auth).json()
    finally:
        event.remove(engine, "after_cursor_execute", change_after_read)
    assert changed
    assert first["summary"]["status_counts"]["completed"] == 1
    assert first["summary"]["footfall"] == 1
    assert sum(bucket["footfall"] for bucket in first["buckets"]) == 1
    second = api.get("/analytics/appointments", cookies=auth).json()
    assert second["summary"]["status_counts"]["cancelled"] == 1
    assert second["summary"]["footfall"] == 0
