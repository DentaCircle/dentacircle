"""Messaging endpoints enforce staff roles and callback credentials."""

import json
from collections.abc import Iterator
from typing import Any
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.models.clinic import Clinic
from dentacircle.models.messaging import Message
from tests.patient_harness import login, patient_api

EVENTS_PATH = "/integrations/messaging/openwa/events"
CALLBACK_HEADERS = {"X-Webhook-Secret": "synthetic-secret", "Content-Type": "application/json"}


@pytest.fixture
def callback_api(
    throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[TestClient]:
    """An API with the callback configured and one patient linked to +15551234567."""
    with patient_api(throwaway_database_url, monkeypatch) as api:
        with Session(get_engine()) as session:
            clinic = session.scalar(select(Clinic))
            assert clinic is not None
            monkeypatch.setenv("MESSAGING_CLINIC_ID", str(clinic.id))
        monkeypatch.setenv("MESSAGING_ACCOUNT", "demo")
        monkeypatch.setenv("MESSAGING_CALLBACK_SECRET", "synthetic-secret")
        monkeypatch.setenv("MESSAGING_ALLOWLIST", "+15551234567")
        desk = {"dc_session": login(api, "receptionist@x.test")}
        created = api.post(
            "/patients",
            cookies=desk,
            json={"full_name": "Synthetic Example", "phone": "9000000001"},
        )
        assert created.status_code == 201
        linked = api.put(
            f"/patients/{created.json()['id']}/messaging-contact",
            cookies=desk,
            json={"number": "+15551234567"},
        )
        assert linked.status_code == 200
        yield api


def _event(number: str = "15551234567", **data: object) -> str:
    """The event as JSON text. Half of a surrogate pair stays an escape, as OpenWA sends it."""
    return json.dumps(
        {
            "sessionId": "demo",
            "event": "onMessage",
            "data": {
                "id": "synthetic-id",
                "from": f"{number}@c.us",
                "body": "Hello",
                "type": "chat",
                "fromMe": False,
                "isGroupMsg": False,
                **data,
            },
        }
    )


def test_an_internal_value_error_is_not_reported_as_a_malformed_event(
    callback_api: TestClient, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    def broken_action(*args: object) -> None:
        raise ValueError("detail must not leak")

    monkeypatch.setattr("dentacircle.api.messaging.process_action", broken_action)
    client = TestClient(callback_api.app, raise_server_exceptions=False)
    response = client.post(EVENTS_PATH, headers=CALLBACK_HEADERS, content=_event())
    assert response.status_code == 500
    assert "detail must not leak" not in response.text
    assert "exception_class=ValueError" in caplog.text
    with Session(get_engine()) as session:
        assert session.scalar(select(func.count()).select_from(Message)) == 0


@pytest.mark.parametrize(
    "content",
    [
        pytest.param("{", id="bad json"),
        pytest.param(b'{"sessionId": "\xff"}', id="bad utf-8"),
        pytest.param("[]", id="json list"),
        pytest.param("{}", id="missing fields"),
        pytest.param(_event(body="\ud800"), id="half a surrogate pair in the body"),
        pytest.param(_event(id="\ud800"), id="half a surrogate pair in the id"),
    ],
)
def test_a_malformed_event_is_rejected(callback_api: TestClient, content: str | bytes) -> None:
    response = callback_api.post(EVENTS_PATH, headers=CALLBACK_HEADERS, content=content)
    assert response.status_code == 422


def test_an_unknown_sender_is_ignored_before_its_text_is_checked(callback_api: TestClient) -> None:
    response = callback_api.post(
        EVENTS_PATH, headers=CALLBACK_HEADERS, content=_event("15550000000", body="\ud800")
    )
    assert response.status_code == 204


def test_routes_and_callback(
    throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    with patient_api(throwaway_database_url, monkeypatch) as api:
        with Session(get_engine()) as session:
            clinic = session.scalar(select(Clinic))
            assert clinic is not None
            monkeypatch.setenv("MESSAGING_CLINIC_ID", str(clinic.id))
        monkeypatch.setenv("MESSAGING_ACCOUNT", "demo")
        monkeypatch.setenv("MESSAGING_CALLBACK_SECRET", "synthetic-secret")
        monkeypatch.setenv("MESSAGING_ALLOWLIST", "+15551234567")
        desk = {"dc_session": login(api, "receptionist@x.test")}
        inventory = {"dc_session": login(api, "inventory@x.test")}
        api.cookies.clear()
        assert api.get("/messages").status_code == 401
        assert api.get("/messages", cookies=inventory).status_code == 403
        created = api.post(
            "/patients",
            cookies=desk,
            json={"full_name": "Synthetic Example", "phone": "9000000001"},
        )
        assert created.status_code == 201
        patient_id = created.json()["id"]
        linked = api.put(
            f"/patients/{patient_id}/messaging-contact",
            cookies=desk,
            json={"number": "+15551234567"},
        )
        assert linked.status_code == 200
        payload: dict[str, Any] = {
            "sessionId": "demo",
            "event": "onMessage",
            "data": {
                "id": "synthetic-id",
                "from": "123456789@lid",
                "sender": {"lid": "123456789@lid", "phoneNumber": "15551234567@c.us"},
                "body": "Hello",
                "type": "chat",
                "fromMe": False,
                "isGroupMsg": False,
            },
        }
        path = "/integrations/messaging/openwa/events"
        assert api.post(path, json=payload).status_code == 401
        assert (
            api.post(path, content="{", headers={"Content-Type": "application/json"}).status_code
            == 401
        )
        assert (
            api.post(path, headers={"X-Webhook-Secret": "wrong"}, json=payload).status_code == 401
        )
        assert (
            api.post(
                path, headers={"X-Webhook-Secret": "synthetic-secret"}, json=payload
            ).status_code
            == 204
        )
        assert (
            api.post(
                path, headers={"X-Webhook-Secret": "synthetic-secret"}, json=payload
            ).status_code
            == 204
        )
        malformed = api.post(
            path,
            headers={"X-Webhook-Secret": "synthetic-secret"},
            content="{",
        )
        assert malformed.status_code == 422
        payload["sessionId"] = "different"
        assert (
            api.post(
                path, headers={"X-Webhook-Secret": "synthetic-secret"}, json=payload
            ).status_code
            == 204
        )
        payload["sessionId"] = "demo"
        from sqlalchemy.exc import SQLAlchemyError

        from dentacircle.repositories.messaging_repository import MessagingRepository

        def fail_write(*args: object) -> None:
            raise SQLAlchemyError("provider data must not leak")

        monkeypatch.setattr(MessagingRepository, "add_incoming", fail_write)
        payload["data"]["id"] = "another-id"
        failed = api.post(path, headers={"X-Webhook-Secret": "synthetic-secret"}, json=payload)
        assert failed.status_code == 503
        assert "provider data must not leak" not in failed.text
        caplog.clear()
        history = api.get(f"/patients/{patient_id}/messages", cookies=desk)
        server_logs = " ".join(
            record.getMessage()
            for record in caplog.records
            if record.name.startswith("dentacircle")
        )
        assert patient_id not in server_logs
        assert "+15551234567" not in server_logs
        assert history.status_code == 200
        assert history.json()["total"] == 2
        assert any(item["body"] == "Hello" for item in history.json()["items"])
        assert any(item["origin"] == "automation" for item in history.json()["items"])
        listing = api.get("/messages", cookies=desk)
        assert listing.status_code == 200
        assert listing.json()["items"][0]["message_count"] == 2
        assert api.get(f"/patients/{uuid4()}/messages", cookies=desk).status_code == 404


def test_foreign_patient_is_not_found(
    throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dentacircle.services.patient_service import register_patient
    from dentacircle.services.provisioning_service import create_user, get_or_create_clinic

    with patient_api(throwaway_database_url, monkeypatch) as api:
        with Session(get_engine()) as session:
            foreign = get_or_create_clinic(session, "Other Synthetic Clinic")
            actor = create_user(
                session,
                foreign.id,
                "other@example.test",
                "Other Staff",
                "synthetic-password-marker",
                ["receptionist"],
            )
            patient = register_patient(
                session, foreign.id, actor.id, "Other Synthetic", "9000000002", None
            )
            session.commit()
            foreign_id = str(patient.id)
        desk = {"dc_session": login(api, "receptionist@x.test")}
        assert api.get(f"/patients/{foreign_id}/messaging-contact", cookies=desk).status_code == 404
        assert api.get(f"/patients/{foreign_id}/messages", cookies=desk).status_code == 404
        assert (
            api.put(
                f"/patients/{foreign_id}/messaging-contact",
                cookies=desk,
                json={"number": "+15551234567"},
            ).status_code
            == 404
        )
        assert (
            api.post(
                f"/patients/{foreign_id}/messages",
                cookies=desk,
                json={"body": "Hello", "request_id": str(uuid4())},
            ).status_code
            == 404
        )


def test_staff_roles_and_session_are_enforced(
    throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    with patient_api(throwaway_database_url, monkeypatch) as api:
        for email in ("receptionist@x.test", "clinician@x.test", "admin@x.test"):
            cookies = {"dc_session": login(api, email)}
            assert api.get("/messages", cookies=cookies).status_code == 200
            assert api.get("/messaging/connection", cookies=cookies).status_code == 200
        inventory = {"dc_session": login(api, "inventory@x.test")}
        patient_id = str(uuid4())
        for method, path, body in (
            ("GET", "/messages", None),
            ("GET", "/messaging/connection", None),
            ("GET", f"/patients/{patient_id}/messaging-contact", None),
            ("PUT", f"/patients/{patient_id}/messaging-contact", {"number": "+15551234567"}),
            ("GET", f"/patients/{patient_id}/messages", None),
            (
                "POST",
                f"/patients/{patient_id}/messages",
                {"body": "Hello", "request_id": str(uuid4())},
            ),
        ):
            assert api.request(method, path, cookies=inventory, json=body).status_code == 403
        api.cookies.clear()
        assert api.get("/messages").status_code == 401


def test_staff_automation_role_tenancy_and_resume(
    throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    with patient_api(throwaway_database_url, monkeypatch) as api:
        with Session(get_engine()) as session:
            clinic = session.scalar(select(Clinic))
            assert clinic is not None
            monkeypatch.setenv("MESSAGING_CLINIC_ID", str(clinic.id))
        monkeypatch.setenv("MESSAGING_ACCOUNT", "demo")
        monkeypatch.setenv("MESSAGING_CALLBACK_SECRET", "synthetic-secret")
        monkeypatch.setenv("MESSAGING_ALLOWLIST", "+15551234567")
        desk = {"dc_session": login(api, "receptionist@x.test")}
        inventory = {"dc_session": login(api, "inventory@x.test")}
        api.cookies.clear()
        patient_id = api.post(
            "/patients",
            cookies=desk,
            json={"full_name": "Synthetic Person", "phone": "9000000001"},
        ).json()["id"]
        path = f"/patients/{patient_id}/messaging-automation"
        assert api.put(path, json={"state": "active"}).status_code == 401
        assert api.put(path, cookies=inventory, json={"state": "active"}).status_code == 403
        assert api.put(path, cookies=desk, json={"state": "active"}).status_code == 409
        assert (
            api.put(
                f"/patients/{patient_id}/messaging-contact",
                cookies=desk,
                json={"number": "+15551234567"},
            ).status_code
            == 200
        )
        takeover = api.put(path, cookies=desk, json={"state": "staff_handling"})
        assert takeover.status_code == 200
        assert takeover.json()["automation_state"] == "staff_handling"
        resume = api.put(path, cookies=desk, json={"state": "active"})
        assert resume.status_code == 200 and resume.json()["automation_state"] == "active"
        assert (
            api.put(
                f"/patients/{uuid4()}/messaging-automation", cookies=desk, json={"state": "active"}
            ).status_code
            == 404
        )
        assert api.put(path, cookies=desk, json={"state": "stopped"}).status_code == 422
