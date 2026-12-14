"""The care and follow-up report through HTTP: roles, ranges, real steps and isolation."""

from collections import Counter
from collections.abc import Iterator
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.models.app_user import AppUser
from dentacircle.models.patient import Patient
from dentacircle.models.user_role import UserRole
from dentacircle.services.provisioning_service import create_user
from tests.patient_harness import patient_api
from tests.support import post_visit_status
from tests.test_core_loop import (
    _arrive_and_start,
    _book,
    _book_from,
    _cookie,
    _desk,
    _open_follow_up,
    _other_clinic,
    _patient,
    _plan,
    _today,
)

PATH = "/analytics/care-follow-ups"


@pytest.fixture
def api(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    with patient_api(throwaway_database_url, monkeypatch) as client:
        yield client


def _report(api: TestClient, cookies: dict[str, str], **params: str) -> dict[str, Any]:
    response = api.get(PATH, cookies=cookies, params=params)
    assert response.status_code == 200
    body: dict[str, Any] = response.json()
    return body


def test_roles_default_range_and_validation(api: TestClient) -> None:
    api.cookies.clear()
    assert api.get(PATH).status_code == 401
    for email in ("receptionist@x.test", "clinician@x.test", "admin@x.test"):
        body = _report(api, _cookie(api, email))
        assert body["group_by"] == "day"
        assert body["to"] == body["today"] == _today().isoformat()
        assert len(body["buckets"]) == 30
        assert body["summary"]["care"] == {
            "added": 0,
            "started": 0,
            "completed": 0,
            "cancelled": 0,
        }
        assert body["open_care"] == {"planned": 0, "started": 0, "patients": 0}
    refused = api.get(PATH, cookies=_cookie(api, "inventory@x.test"))
    assert refused.status_code == 403
    with Session(get_engine()) as session:
        clinic = session.scalars(select(AppUser.clinic_id)).first()
        assert clinic is not None
        roleless = create_user(
            session,
            clinic,
            "none@x.test",
            "Synthetic Person",
            "synthetic-password-marker",
            ["clinician"],
        )
        session.execute(delete(UserRole).where(UserRole.user_id == roleless.id))
        create_user(
            session,
            clinic,
            "mixed@x.test",
            "Synthetic Person",
            "synthetic-password-marker",
            ["inventory_admin", "receptionist"],
        )
        session.commit()
    assert api.get(PATH, cookies=_cookie(api, "none@x.test")).status_code == 403
    assert api.get(PATH, cookies=_cookie(api, "mixed@x.test")).status_code == 200
    auth = _cookie(api)
    today = _today()
    for params in (
        {"from": "2026-01-01"},
        {"to": "2026-01-01"},
        {"from": "bad", "to": "2026-01-01"},
        {"from": "0", "to": "2026-01-01"},
        {"from": "2026-02-01", "to": "2026-01-01"},
        {"from": "2000-01-01", "to": "2026-01-01"},
        {"group_by": "year"},
        {"from": today.isoformat(), "to": (today + timedelta(days=1)).isoformat()},
    ):
        response = api.get(PATH, cookies=auth, params=params)
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"


def test_real_steps_are_counted_once_each(api: TestClient) -> None:
    cookies = _cookie(api)
    clinician_id, types = _desk(api, cookies)
    patient_id = _patient(api, cookies, "9000000091")
    visit_id = _book(api, cookies, patient_id, clinician_id, types["Consultation"])
    _arrive_and_start(api, cookies, visit_id, 10)
    scaling_id, root_canal_id = _plan(api, cookies, patient_id)
    assert root_canal_id is not None
    extra_id, _ = _plan(api, cookies, patient_id, second=False)
    cancelled = api.post(
        f"/care-items/{extra_id}/status", cookies=cookies, json={"status": "cancelled"}
    )
    assert cancelled.status_code == 200
    # A care session moves one item planned -> completed and one planned -> started.
    recorded = api.post(
        f"/appointments/{visit_id}/care-session",
        cookies=cookies,
        json={
            "items": [
                {"care_item_id": scaling_id, "status": "completed"},
                {"care_item_id": root_canal_id, "status": "started"},
            ]
        },
    )
    assert recorded.status_code == 201
    today = _today().isoformat()
    post_visit_status(api, cookies, visit_id, "completed", follow_up_due_on=today)

    # Contacted, booked, returned by a cancelled visit, then booked again.
    follow_up_id = _open_follow_up(api, cookies, patient_id)["id"]
    assert api.post(f"/follow-ups/{follow_up_id}/contacted", cookies=cookies).status_code == 200
    first = _book_from(
        api, cookies, "follow-ups", follow_up_id, clinician_id, types["Consultation"]
    )
    assert api.post(f"/appointments/{first}/cancel", cookies=cookies).status_code == 200
    again = _book_from(
        api, cookies, "follow-ups", follow_up_id, clinician_id, types["Consultation"]
    )
    _arrive_and_start(api, cookies, again, 11)
    post_visit_status(api, cookies, again, "completed")
    # The root canal is still started, so completing the visit opens a new follow-up.
    newer = _open_follow_up(api, cookies, patient_id)["id"]
    assert newer != follow_up_id
    assert api.post(f"/follow-ups/{newer}/cancel", cookies=cookies).status_code == 204

    body = _report(api, cookies)
    assert body["summary"]["care"] == {"added": 3, "started": 1, "completed": 1, "cancelled": 1}
    assert body["summary"]["follow_ups"] == {
        "opened": 2,
        "contacted": 1,
        "booked": 2,
        "returned": 1,
        "completed": 1,
        "cancelled": 1,
    }
    assert body["open_care"] == {"planned": 0, "started": 1, "patients": 1}
    for group in ("care", "follow_ups"):
        for key, value in body["summary"][group].items():
            assert sum(bucket[group][key] for bucket in body["buckets"]) == value
    assert body["buckets"][-1]["care"]["added"] == 3

    # Every counted kind matches the patient's own timeline; ignored kinds add nothing.
    timeline = api.get(
        f"/patients/{patient_id}/timeline", cookies=cookies, params={"page_size": 100}
    ).json()
    kinds = Counter(item["kind"] for item in timeline["items"])
    assert kinds["follow_up_released"] == body["summary"]["follow_ups"]["returned"]
    assert kinds["care_item_completed"] == body["summary"]["care"]["completed"]
    assert kinds["care_session_recorded"] == 1

    # No subject ids or names leave the report.
    raw = api.get(PATH, cookies=cookies).text
    for secret in (patient_id, scaling_id, root_canal_id, follow_up_id, newer, "Scaling"):
        assert secret not in raw

    weekly = _report(api, cookies, group_by="week")
    assert weekly["summary"] == body["summary"]
    monthly = _report(api, cookies, group_by="month")
    assert monthly["summary"] == body["summary"]


def test_reread_inactive_patient_and_clinic_isolation(api: TestClient) -> None:
    cookies = _cookie(api)
    patient_id = _patient(api, cookies, "9000000092")
    _plan(api, cookies, patient_id, second=False)
    before = _report(api, cookies)
    assert before["summary"]["care"]["added"] == 1
    assert before["open_care"] == {"planned": 1, "started": 0, "patients": 1}
    _plan(api, cookies, patient_id, second=False)
    after = _report(api, cookies)
    assert after["summary"]["care"]["added"] == 2
    assert after["open_care"] == {"planned": 2, "started": 0, "patients": 1}

    with Session(get_engine()) as session:
        patient = session.get(Patient, UUID(patient_id))
        assert patient is not None
        patient.status = "inactive"
        session.commit()
    inactive = _report(api, cookies)
    assert inactive["summary"]["care"]["added"] == 2
    assert inactive["open_care"] == {"planned": 0, "started": 0, "patients": 0}

    _other_clinic()
    other = _report(api, _cookie(api, "other@x.test"))
    assert other["summary"]["care"]["added"] == 0
    assert other["open_care"] == {"planned": 0, "started": 0, "patients": 0}
    earlier = (_today() - timedelta(days=200)).isoformat()
    old_day = _report(api, cookies, **{"from": earlier, "to": earlier})
    assert old_day["summary"]["care"]["added"] == 0
    assert len(old_day["buckets"]) == 1
