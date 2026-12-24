"""The role list of every API route, pinned, and swept with real sessions.

ROUTE_ROLES is the single place that says who may call what. A route added, removed
or given different roles fails test_route_roles_match_the_pin until this table is
updated on purpose.
"""

import os
import re
from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.dependencies.models import Dependant
from fastapi.testclient import TestClient

from dentacircle.core.access import public
from dentacircle.main import create_app
from tests.patient_harness import login, patient_api
from tests.support import create_throwaway_database, drop_database
from tests.test_access import iter_api_routes

CA = "clinic_admin"
CL = "clinician"
RC = "receptionist"
IA = "inventory_admin"
ROLES = (CA, CL, RC, IA)

ALL = frozenset({CA, CL, RC, IA})
CARE_TEAM = frozenset({CA, CL, RC})
CARE_WRITE = frozenset({CA, CL})
ADMIN = frozenset({CA})
STOCK_READ = frozenset({CA, CL, IA})
STOCK_WRITE = frozenset({CA, IA})

PUBLIC = "public"
CREDENTIAL = "credential"

ROUTE_ROLES: dict[tuple[str, str], frozenset[str] | str] = {
    # Public and credential-protected
    ("GET", "/health"): PUBLIC,
    ("GET", "/health/ready"): PUBLIC,
    ("POST", "/auth/login"): PUBLIC,
    ("POST", "/auth/logout"): PUBLIC,
    ("POST", "/integrations/messaging/openwa/events"): CREDENTIAL,
    # Every signed-in role
    ("GET", "/auth/me"): ALL,
    ("GET", "/clinic/day"): ALL,
    ("GET", "/appointment-types"): ALL,
    # Clinic admin only
    ("PUT", "/clinic/day"): ADMIN,
    ("POST", "/appointment-types"): ADMIN,
    ("PUT", "/appointment-types/{type_id}"): ADMIN,
    ("GET", "/audit-events"): ADMIN,
    # Analytics
    ("GET", "/analytics/appointments"): CARE_TEAM,
    ("GET", "/analytics/care-follow-ups"): CARE_TEAM,
    # Patients
    ("POST", "/patients"): CARE_TEAM,
    ("GET", "/patients"): CARE_TEAM,
    ("GET", "/patients/{patient_id}"): CARE_TEAM,
    ("PATCH", "/patients/{patient_id}"): CARE_TEAM,
    ("PUT", "/patients/{patient_id}/status"): CARE_TEAM,
    # Clinicians, appointments and calendar
    ("GET", "/clinicians"): CARE_TEAM,
    ("GET", "/appointments"): CARE_TEAM,
    ("GET", "/appointments/availability"): CARE_TEAM,
    ("POST", "/appointments"): CARE_TEAM,
    ("GET", "/appointments/{appointment_id}"): CARE_TEAM,
    ("POST", "/appointments/{appointment_id}/cancel"): CARE_TEAM,
    ("POST", "/appointments/{appointment_id}/status"): CARE_TEAM,
    ("POST", "/appointments/{appointment_id}/reschedule"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/appointments"): CARE_TEAM,
    # Care plans and care sessions
    ("GET", "/patients/{patient_id}/care-plans"): CARE_TEAM,
    ("POST", "/patients/{patient_id}/care-plans"): CARE_WRITE,
    ("PATCH", "/care-plans/{plan_id}"): CARE_WRITE,
    ("POST", "/care-plans/{plan_id}/items"): CARE_WRITE,
    ("PATCH", "/care-items/{item_id}"): CARE_WRITE,
    ("POST", "/care-items/{item_id}/status"): CARE_WRITE,
    ("GET", "/appointments/{appointment_id}/care-session"): CARE_TEAM,
    ("POST", "/appointments/{appointment_id}/care-session"): CARE_WRITE,
    # Follow-ups
    ("GET", "/follow-ups"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/follow-up"): CARE_TEAM,
    ("POST", "/patients/{patient_id}/follow-up"): CARE_TEAM,
    ("POST", "/follow-ups/{follow_up_id}/contacted"): CARE_TEAM,
    ("POST", "/follow-ups/{follow_up_id}/book"): CARE_TEAM,
    ("POST", "/follow-ups/{follow_up_id}/cancel"): CARE_TEAM,
    # Recalls
    ("GET", "/recalls"): CARE_TEAM,
    ("GET", "/recalls/{recall_id}"): CARE_TEAM,
    ("POST", "/recalls/{recall_id}/contacted"): CARE_TEAM,
    ("POST", "/recalls/{recall_id}/book"): CARE_TEAM,
    ("POST", "/recalls/{recall_id}/cancel"): CARE_TEAM,
    # Reminders
    ("POST", "/appointments/{appointment_id}/reminders"): CARE_TEAM,
    ("GET", "/reminders"): CARE_TEAM,
    ("POST", "/reminders/{reminder_id}/complete"): CARE_TEAM,
    ("POST", "/reminders/{reminder_id}/cancel"): CARE_TEAM,
    # Timeline
    ("GET", "/patients/{patient_id}/timeline"): CARE_TEAM,
    # Documents
    ("POST", "/patients/{patient_id}/documents"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/documents"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/documents/{document_id}"): CARE_TEAM,
    ("PATCH", "/patients/{patient_id}/documents/{document_id}"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/documents/{document_id}/file"): CARE_TEAM,
    # Lab work
    ("POST", "/patients/{patient_id}/lab-work"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/lab-work"): CARE_TEAM,
    ("GET", "/lab-work"): CARE_TEAM,
    ("GET", "/lab-work/{lab_work_id}"): CARE_TEAM,
    ("POST", "/lab-work/{lab_work_id}/status"): CARE_TEAM,
    # Messaging
    ("GET", "/messaging/connection"): CARE_TEAM,
    ("GET", "/messages"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/messaging-contact"): CARE_TEAM,
    ("PUT", "/patients/{patient_id}/messaging-contact"): CARE_TEAM,
    ("PUT", "/patients/{patient_id}/messaging-automation"): CARE_TEAM,
    ("GET", "/patients/{patient_id}/messages"): CARE_TEAM,
    ("POST", "/patients/{patient_id}/messages"): CARE_TEAM,
    # Inventory
    ("POST", "/inventory/categories"): STOCK_WRITE,
    ("GET", "/inventory/categories"): STOCK_READ,
    ("PATCH", "/inventory/categories/{category_id}"): STOCK_WRITE,
    ("POST", "/inventory/items"): STOCK_WRITE,
    ("GET", "/inventory/items"): STOCK_READ,
    ("GET", "/inventory/items/{item_id}"): STOCK_READ,
    ("PATCH", "/inventory/items/{item_id}"): STOCK_WRITE,
    ("POST", "/inventory/items/{item_id}/status"): STOCK_WRITE,
    ("POST", "/inventory/items/{item_id}/batches"): STOCK_WRITE,
    ("PATCH", "/inventory/batches/{batch_id}"): STOCK_WRITE,
    ("POST", "/inventory/batches/{batch_id}/restock"): STOCK_WRITE,
    ("POST", "/inventory/batches/{batch_id}/adjustments"): STOCK_WRITE,
    ("GET", "/inventory/items/{item_id}/transactions"): STOCK_READ,
    # Resource rules
    ("GET", "/appointment-types/{type_id}/resource-rules"): STOCK_READ,
    ("PUT", "/appointment-types/{type_id}/resource-rules/{item_id}"): STOCK_WRITE,
    ("DELETE", "/appointment-types/{type_id}/resource-rules/{item_id}"): STOCK_WRITE,
}

ROLE_PROTECTED = sorted(
    (key, roles) for key, roles in ROUTE_ROLES.items() if isinstance(roles, frozenset)
)

_PATH_PARAM = re.compile(r"\{[^}]+\}")


def declared_route_roles(application: FastAPI) -> dict[tuple[str, str], frozenset[str] | str]:
    """What each route declares, read from its dependency tree."""
    found: dict[tuple[str, str], frozenset[str] | str] = {}
    for route in iter_api_routes(application):
        role_sets = set(_role_sets(route.dependant))
        if getattr(route.endpoint, "is_public", False):
            declared: frozenset[str] | str = PUBLIC
        elif not role_sets and _credential_protected(route.dependant):
            declared = CREDENTIAL
        else:
            assert len(role_sets) == 1, f"{route.path} declares {role_sets}"
            declared = role_sets.pop()
        for method in route.methods or set():
            # The app serves the first match, so a second one would hide it from the pin.
            assert (method, route.path) not in found, f"{method} {route.path} is declared twice"
            found[(method, route.path)] = declared
    return found


def _role_sets(dependant: Dependant) -> Iterator[frozenset[str]]:
    roles = getattr(dependant.call, "allowed_roles", None)
    if roles:
        yield frozenset(roles)
    for child in dependant.dependencies:
        yield from _role_sets(child)


def _credential_protected(dependant: Dependant) -> bool:
    return any(getattr(dep.call, "credential_protected", False) for dep in dependant.dependencies)


def test_route_roles_match_the_pin(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL", "postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle"
    )
    declared = declared_route_roles(create_app())

    assert sorted(declared.keys() - ROUTE_ROLES.keys()) == [], "routes missing from the pin"
    assert sorted(ROUTE_ROLES.keys() - declared.keys()) == [], "pinned routes that are gone"
    changed = {key: declared[key] for key in ROUTE_ROLES if declared[key] != ROUTE_ROLES[key]}
    assert changed == {}


def test_a_route_declared_twice_is_refused() -> None:
    application = FastAPI()

    @public
    def open_route() -> dict[str, str]:
        return {"status": "open"}

    application.get("/twice")(open_route)
    application.get("/twice")(open_route)
    with pytest.raises(AssertionError, match="declared twice"):
        declared_route_roles(application)


def test_the_pin_covers_85_route_and_method_pairs() -> None:
    assert len(ROUTE_ROLES) == 85


def _concrete(path: str) -> str:
    """Fill every path id with a random UUID, so nothing can be found."""
    return _PATH_PARAM.sub(lambda _: str(uuid4()), path)


@pytest.fixture(scope="module")
def sweep() -> Iterator[tuple[TestClient, dict[str, str]]]:
    """One migrated API and one signed-in user per role, shared by the sweeps."""
    database_url = os.environ.get("DATABASE_URL")
    if database_url is None:
        pytest.skip("DATABASE_URL is not set")
    created = create_throwaway_database(database_url)
    try:
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr("dentacircle.core.config.env_file", lambda: None)
            with patient_api(created, patch) as client:
                cookies = {
                    CA: login(client, "admin@x.test"),
                    CL: login(client, "clinician@x.test"),
                    RC: login(client, "receptionist@x.test"),
                    IA: login(client, "inventory@x.test"),
                }
                yield client, cookies
    finally:
        drop_database(created)


@pytest.mark.parametrize("role", ROLES)
def test_a_role_not_listed_gets_403_on_every_route(
    role: str, sweep: tuple[TestClient, dict[str, str]]
) -> None:
    client, cookies = sweep
    client.cookies.clear()
    client.cookies.set("dc_session", cookies[role])
    wrong: list[str] = []
    # clinic_admin is listed on every route today, so its sweep checks nothing yet.
    # It stays in the sweep so a future route that leaves it out is covered.
    for (method, path), allowed in ROLE_PROTECTED:
        if role in allowed:
            continue
        response = client.request(method, _concrete(path))
        if response.status_code != 403:
            wrong.append(f"{method} {path} -> {response.status_code}")
    assert wrong == []


def test_no_session_gets_401_on_every_role_protected_route(
    sweep: tuple[TestClient, dict[str, str]],
) -> None:
    client, _ = sweep
    client.cookies.clear()
    wrong: list[str] = []
    for (method, path), _allowed in ROLE_PROTECTED:
        response = client.request(method, _concrete(path))
        if response.status_code != 401:
            wrong.append(f"{method} {path} -> {response.status_code}")
    assert wrong == []
