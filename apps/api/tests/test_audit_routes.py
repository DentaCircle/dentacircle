"""GET /audit-events: roles, validation, clinic scoping and no patient values."""

import logging
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.models.audit_event import AuditEvent
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.patient_harness import PASSWORD, login, patient_api

ECHO = "zzechomarker"


@pytest.fixture
def api(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with patient_api(throwaway_database_url, monkeypatch) as client:
        yield client


def cookie(api: TestClient, email: str) -> dict[str, str]:
    return {"dc_session": login(api, email)}


def test_only_clinic_admin_may_read(api: TestClient) -> None:
    api.cookies.clear()
    no_session = api.get("/audit-events")
    assert no_session.status_code == 401
    assert no_session.json()["error"]["code"] == "unauthenticated"
    for email in ("clinician@x.test", "receptionist@x.test", "inventory@x.test"):
        response = api.get("/audit-events", cookies=cookie(api, email))
        assert response.status_code == 403, email
        assert response.json()["error"]["code"] == "forbidden"
    response = api.get("/audit-events", cookies=cookie(api, "admin@x.test"))
    assert response.status_code == 200
    assert response.json() == {"items": [], "next_cursor": None}


@pytest.mark.parametrize(
    "params",
    [
        {"from": ECHO, "to": "2026-01-01"},
        {"from": "2026-01-01"},
        {"to": "2026-01-01"},
        {"from": "2026-02-01", "to": "2026-01-01"},
        {"from": "2024-01-01", "to": "2025-01-01"},
        {"from": "2999-01-01", "to": "2999-01-02"},
        {"entity_type": ECHO},
        {"action": ECHO},
        {"cursor": ECHO},
    ],
)
def test_bad_queries_give_422_without_echo(api: TestClient, params: dict[str, str]) -> None:
    response = api.get("/audit-events", cookies=cookie(api, "admin@x.test"), params=params)
    assert response.status_code == 422
    body = response.json()
    assert set(body) == {"error"}
    assert body["error"]["code"] == "validation_error"
    assert set(body["error"]) == {"code", "message", "request_id"}
    assert ECHO not in response.text


def test_items_carry_no_patient_values(api: TestClient) -> None:
    staff = cookie(api, "receptionist@x.test")
    name, phone, born = "Zebedee Quillfeather", "9123456780", "1987-03-21"
    new_name, new_phone, new_born = "Zebedee Marlowind", "9123456781", "1988-11-02"
    created = api.post(
        "/patients",
        cookies=staff,
        json={"full_name": name, "phone": phone, "date_of_birth": born},
    )
    assert created.status_code == 201
    patient_id = created.json()["id"]
    edited = api.patch(
        f"/patients/{patient_id}",
        cookies=staff,
        json={"full_name": new_name, "phone": new_phone, "date_of_birth": new_born},
    )
    assert edited.status_code == 200

    response = api.get("/audit-events", cookies=cookie(api, "admin@x.test"))
    assert response.status_code == 200
    items = response.json()["items"]
    assert [item["action"] for item in items] == ["update", "create"]
    for item in items:
        assert set(item) == {
            "id",
            "occurred_at",
            "actor",
            "entity_type",
            "entity_id",
            "action",
            "changed_fields",
        }
        assert item["entity_type"] == "patient"
        assert item["entity_id"] == patient_id
        assert item["actor"] == {"kind": "staff", "name": "Synthetic Person"}
    assert sorted(items[0]["changed_fields"]) == ["date_of_birth", "full_name", "phone"]
    for value in (name, phone, born, new_name, new_phone, new_born, "Zebedee", "Quillfeather"):
        assert value not in response.text


def test_another_clinics_rows_never_appear(api: TestClient) -> None:
    with Session(get_engine()) as session:
        other = get_or_create_clinic(session, "Other Synthetic Clinic")
        create_user(session, other.id, "other@x.test", "Other Admin", PASSWORD, ["clinic_admin"])
        create_user(
            session, other.id, "other-desk@x.test", "Other Desk", PASSWORD, ["receptionist"]
        )
        session.commit()
    other_patient = api.post(
        "/patients",
        cookies=cookie(api, "other-desk@x.test"),
        json={"full_name": "Synthetic Other", "phone": "9000000099"},
    )
    assert other_patient.status_code == 201
    mine = api.post(
        "/patients",
        cookies=cookie(api, "receptionist@x.test"),
        json={"full_name": "Synthetic Mine", "phone": "9000000098"},
    )
    assert mine.status_code == 201

    params = {"entity_type": "patient", "action": "create"}
    response = api.get("/audit-events", cookies=cookie(api, "admin@x.test"), params=params)
    assert [item["entity_id"] for item in response.json()["items"]] == [mine.json()["id"]]
    assert other_patient.json()["id"] not in response.text
    other_view = api.get("/audit-events", cookies=cookie(api, "other@x.test"), params=params)
    assert [item["entity_id"] for item in other_view.json()["items"]] == [
        other_patient.json()["id"]
    ]


def test_reading_writes_no_audit_row_and_logs_no_row_content(
    api: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    created = api.post(
        "/patients",
        cookies=cookie(api, "receptionist@x.test"),
        json={"full_name": "Synthetic Person", "phone": "9000000097"},
    )
    patient_id = created.json()["id"]
    admin = cookie(api, "admin@x.test")
    with Session(get_engine()) as session:
        before = session.scalar(select(func.count()).select_from(AuditEvent))

    caplog.clear()
    with caplog.at_level(logging.DEBUG):
        response = api.get("/audit-events", cookies=admin)
    assert response.status_code == 200
    event_id = response.json()["items"][0]["id"]

    with Session(get_engine()) as session:
        after = session.scalar(select(func.count()).select_from(AuditEvent))
    assert before == after
    logged = "\n".join(record.getMessage() for record in caplog.records)
    assert "path=/audit-events status=200" in logged
    for value in (patient_id, event_id, "Synthetic Person"):
        assert value not in logged
