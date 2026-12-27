"""S7.2: every JSON body refuses unknown fields, input is bounded, and a bare 422 has fixed copy."""

from collections.abc import Iterator
from types import UnionType
from typing import Union, get_args, get_origin

import pytest
from alembic import command
from fastapi import params
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.core.errors import MAX_LISTED_ERRORS, MAX_LOCATION_LENGTH
from dentacircle.main import create_app
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import alembic_config
from tests.test_access import iter_api_routes

_PASSWORD = "synthetic-password-marker"
_ADMIN = "admin@x.test"
_MARKER = "synthetic-extra-marker"
_NOT_VALID = "The request is not valid."
_DAY = {
    "timezone": "Asia/Kolkata",
    "default_appointment_minutes": 30,
    "working_hours": [{"weekday": 1, "opens_at": "09:00:00", "closes_at": "17:00:00"}],
}


@pytest.fixture
def api(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("DATABASE_URL", throwaway_database_url)
    monkeypatch.setenv("COOKIE_SECURE", "false")
    command.upgrade(alembic_config(), "head")
    clear_engine()
    with Session(get_engine()) as session:
        clinic = get_or_create_clinic(session, "Synthetic Clinic")
        create_user(session, clinic.id, _ADMIN, "Synthetic Person", _PASSWORD, ["clinic_admin"])
        session.commit()
    with TestClient(create_app()) as client:
        yield client


def _signed_in(api: TestClient) -> dict[str, str]:
    response = api.post("/auth/login", json={"email": _ADMIN, "password": _PASSWORD})
    assert response.status_code == 200
    return {"dc_session": response.cookies["dc_session"]}


def _assert_refused_without_echo(response_text: str, status_code: int, *secrets: str) -> None:
    assert status_code == 422
    for secret in secrets:
        assert secret not in response_text


# Criterion 1: a contract over every route.


def _models_in(annotation: object) -> Iterator[type[BaseModel]]:
    if isinstance(annotation, type) and issubclass(annotation, BaseModel):
        yield annotation
        for field in annotation.model_fields.values():
            yield from _models_in(field.annotation)
        return
    if get_origin(annotation) in (Union, UnionType) or get_args(annotation):
        for argument in get_args(annotation):
            yield from _models_in(argument)


def _json_body_models() -> dict[str, type[BaseModel]]:
    application = create_app()
    found: dict[str, type[BaseModel]] = {}
    for route in iter_api_routes(application):
        for body in route.dependant.body_params:
            # Form and File bodies are multipart, not JSON. Form is a Body subclass.
            if isinstance(body.field_info, params.Form | params.File):
                continue
            for model in _models_in(body.field_info.annotation):
                found[f"{model.__module__}.{model.__qualname__}"] = model
    return found


def test_every_json_body_model_forbids_extra_fields(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle",
    )
    models = _json_body_models()
    named = {name.rsplit(".", 1)[-1] for name in models}
    # The walk must reach the bodies this slice tightened, or it proves nothing.
    assert {
        "LoginRequest",
        "PatientCreate",
        "AppointmentTypeCreate",
        "AppointmentTypeUpdate",
        "ClinicDayBody",
        "WorkingHoursInterval",
    } <= named
    allowing = sorted(
        name for name, model in models.items() if model.model_config.get("extra") != "forbid"
    )
    assert allowing == []


# Criterion 1: the five tightened routes refuse an unknown field.


def test_login_refuses_an_unknown_field(api: TestClient) -> None:
    response = api.post(
        "/auth/login", json={"email": _ADMIN, "password": _PASSWORD, "remember": _MARKER}
    )
    _assert_refused_without_echo(response.text, response.status_code, _MARKER, _PASSWORD)
    assert response.json()["error"]["code"] == "validation_error"
    assert "dc_session" not in response.cookies


def test_many_long_unknown_field_names_give_a_bounded_message(api: TestClient) -> None:
    extras = {f"{index}-{'k' * 1000}": 1 for index in range(500)}
    response = api.post("/auth/login", json={"email": _ADMIN, "password": _PASSWORD, **extras})
    assert response.status_code == 422
    parts = response.json()["error"]["message"].split("; ")
    assert len(parts) == MAX_LISTED_ERRORS
    assert all(len(part) <= MAX_LOCATION_LENGTH + len(": extra_forbidden") for part in parts)


def test_a_body_with_many_errors_lists_only_the_first_few(api: TestClient) -> None:
    cookie = _signed_in(api)
    payload = {**_DAY, "working_hours": [{"weekday": "x"}] * 100}
    response = api.put("/clinic/day", cookies=cookie, json=payload)
    assert response.status_code == 422
    assert len(response.json()["error"]["message"].split("; ")) == MAX_LISTED_ERRORS


def test_patient_create_refuses_an_unknown_field(api: TestClient) -> None:
    cookie = _signed_in(api)
    response = api.post(
        "/patients",
        cookies=cookie,
        json={"full_name": "Synthetic A", "phone": "9000000001", "notes": _MARKER},
    )
    _assert_refused_without_echo(response.text, response.status_code, _MARKER)
    assert response.json()["error"]["code"] == "validation_error"
    assert api.get("/patients", cookies=cookie).json()["total"] == 0


def test_appointment_type_create_and_update_refuse_an_unknown_field(api: TestClient) -> None:
    cookie = _signed_in(api)
    create = api.post(
        "/appointment-types",
        cookies=cookie,
        json={"name": "Synthetic Review", "duration_minutes": 20, "colour": _MARKER},
    )
    _assert_refused_without_echo(create.text, create.status_code, _MARKER)
    assert create.json()["error"]["code"] == "validation_error"

    created = api.post(
        "/appointment-types", cookies=cookie, json={"name": "Synthetic Review"}
    ).json()
    update = api.put(
        f"/appointment-types/{created['id']}",
        cookies=cookie,
        json={
            "name": "Synthetic Review",
            "duration_minutes": None,
            "is_active": True,
            "colour": _MARKER,
        },
    )
    _assert_refused_without_echo(update.text, update.status_code, _MARKER)
    assert update.json()["error"]["code"] == "validation_error"


def test_clinic_day_refuses_an_unknown_field(api: TestClient) -> None:
    cookie = _signed_in(api)
    before = api.get("/clinic/day", cookies=cookie).json()
    for payload in (
        {**_DAY, "holiday": _MARKER},
        {**_DAY, "working_hours": [{**_DAY["working_hours"][0], "note": _MARKER}]},  # type: ignore[index]
    ):
        response = api.put("/clinic/day", cookies=cookie, json=payload)
        _assert_refused_without_echo(response.text, response.status_code, _MARKER)
        assert response.json()["error"]["code"] == "validation_error"
    assert api.get("/clinic/day", cookies=cookie).json() == before


# Criterion 2: login input is bounded and never says whether the account exists.


@pytest.mark.parametrize(
    ("email", "password", "secret"),
    [
        ("a" * 243 + "@x.test.long", _PASSWORD, "a" * 243),
        ("", _PASSWORD, _PASSWORD),
        (_ADMIN, "p" * 1025, "p" * 1025),
        (_ADMIN, "", _ADMIN),
    ],
)
def test_out_of_range_login_is_a_422_without_echo(
    api: TestClient, email: str, password: str, secret: str
) -> None:
    response = api.post("/auth/login", json={"email": email, "password": password})
    _assert_refused_without_echo(response.text, response.status_code, secret)
    assert response.json()["error"]["code"] == "validation_error"
    assert "dc_session" not in response.cookies


def test_over_length_login_reads_the_same_for_known_and_unknown_accounts(
    api: TestClient,
) -> None:
    long_password = "p" * 1025
    known = api.post("/auth/login", json={"email": _ADMIN, "password": long_password})
    unknown = api.post("/auth/login", json={"email": "nobody@x.test", "password": long_password})
    assert known.status_code == unknown.status_code == 422
    assert known.json()["error"]["code"] == unknown.json()["error"]["code"]
    assert known.json()["error"]["message"] == unknown.json()["error"]["message"]


def test_login_at_the_limits_is_not_refused_by_validation(api: TestClient) -> None:
    email = "a" * (254 - len("@x.test")) + "@x.test"
    response = api.post("/auth/login", json={"email": email, "password": "p" * 1024})
    assert len(email) == 254
    assert response.status_code == 401


# Criterion 3: search text is bounded.


@pytest.mark.parametrize("path", ["/patients", "/inventory/items"])
def test_long_search_text_is_a_422_without_echo(api: TestClient, path: str) -> None:
    cookie = _signed_in(api)
    long_query = "s" * 201
    response = api.get(path, cookies=cookie, params={"q": long_query})
    _assert_refused_without_echo(response.text, response.status_code, long_query)
    error = response.json()["error"]
    assert error["code"] == "validation_error"
    assert "query.q" in error["message"]

    at_limit = api.get(path, cookies=cookie, params={"q": "s" * 200})
    assert at_limit.status_code == 200


# Criterion 4: a bare 422 has fixed copy.


def test_analytics_bare_422_has_fixed_copy(api: TestClient) -> None:
    cookie = _signed_in(api)
    for path in ("/analytics/appointments", "/analytics/care-follow-ups"):
        response = api.get(path, cookies=cookie, params={"from": "2026-02-01", "to": "2026-01-01"})
        assert response.status_code == 422
        assert response.json()["error"] == {
            "code": "validation_error",
            "message": _NOT_VALID,
            "request_id": response.json()["error"]["request_id"],
        }


def test_clinic_day_bare_422_has_fixed_copy(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The body validators catch every rule first, so the service guard is reached by a stub.
    from dentacircle.api import clinic_day
    from dentacircle.domain.clinic_day import ClinicDayValidationError

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise ClinicDayValidationError("interval_overlap")

    cookie = _signed_in(api)
    monkeypatch.setattr(clinic_day, "replace_clinic_day", refuse)
    response = api.put("/clinic/day", cookies=cookie, json=_DAY)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert response.json()["error"]["message"] == _NOT_VALID


def test_appointment_type_bare_422_has_fixed_copy(
    api: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    from dentacircle.api import appointment_types
    from dentacircle.services.appointment_type_service import InvalidAppointmentTypeError

    def refuse(*_args: object, **_kwargs: object) -> None:
        raise InvalidAppointmentTypeError

    cookie = _signed_in(api)
    created = api.post(
        "/appointment-types", cookies=cookie, json={"name": "Synthetic Review"}
    ).json()
    monkeypatch.setattr(appointment_types, "create_appointment_type", refuse)
    monkeypatch.setattr(appointment_types, "update_appointment_type", refuse)
    create = api.post("/appointment-types", cookies=cookie, json={"name": "Synthetic Other"})
    update = api.put(
        f"/appointment-types/{created['id']}",
        cookies=cookie,
        json={"name": "Synthetic Review", "duration_minutes": None, "is_active": True},
    )
    for response in (create, update):
        assert response.status_code == 422
        assert response.json()["error"]["code"] == "validation_error"
        assert response.json()["error"]["message"] == _NOT_VALID
