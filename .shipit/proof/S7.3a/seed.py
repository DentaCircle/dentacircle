"""Synthetic data for S7.3a proof. Creates a throwaway database; never touches the dev one.

Every audit row is written by the real API routes, so the log shows what staff actions record.
"""

import os
import stat
import tempfile

from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.main import create_app
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import create_throwaway_database, next_open_slot
from tests.test_migrations import _config

PASSWORD = "synthetic-demo-password"

# Keep the URL in a folder only this user can read, so a shared temp folder is safe.
URL_DIR = os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}")
os.makedirs(URL_DIR, mode=0o700, exist_ok=True)
info = os.lstat(URL_DIR)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    raise SystemExit(f"{URL_DIR} must be a folder you own with mode 0700")
URL_FILE = os.path.join(URL_DIR, "s73a_proof_db_url")
url = create_throwaway_database("postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle")
with open(URL_FILE, "w") as handle:
    handle.write(url)
print(f"Database URL written to {URL_FILE}")
os.environ["DATABASE_URL"] = url
os.environ["COOKIE_SECURE"] = "false"
command.upgrade(_config(), "head")
clear_engine()

with Session(get_engine()) as session:
    clinic = get_or_create_clinic(session, "Synthetic Clinic")
    accounts = [
        ("admin@x.test", "Synthetic Admin", ["clinic_admin"]),
        ("desk@x.test", "Synthetic Reception", ["receptionist"]),
        ("doctor@x.test", "Synthetic Clinician", ["clinician"]),
        ("stock@x.test", "Synthetic Stock Keeper", ["inventory_admin"]),
    ]
    for email, name, roles in accounts:
        create_user(session, clinic.id, email, name, PASSWORD, roles)
    session.commit()


def login(api: TestClient, email: str) -> dict[str, str]:
    response = api.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert response.status_code == 200
    return {"dc_session": str(response.cookies["dc_session"])}


def ok(response, status: int = 200) -> dict:  # type: ignore[no-untyped-def,type-arg]
    assert response.status_code == status, response.status_code
    return response.json()  # type: ignore[no-any-return]


with TestClient(create_app()) as api:
    desk = login(api, "desk@x.test")
    stock = login(api, "stock@x.test")
    patients = [
        ok(api.post("/patients", cookies=desk, json={"full_name": f"Synthetic Person {i}", "phone": f"900000000{i}"}), 201)
        for i in range(1, 4)
    ]
    ok(api.patch(f"/patients/{patients[0]['id']}", cookies=desk, json={"phone": "9000000009"}))
    ok(api.put(f"/patients/{patients[2]['id']}/status", cookies=desk, json={"status": "inactive"}))

    clinician = ok(api.get("/clinicians", cookies=desk))[0]["id"]
    kind = ok(api.get("/appointment-types", cookies=desk))[0]["id"]
    for index in (0, 1):
        start = next_open_slot(api, desk, clinician, kind, index)
        booked = ok(api.post("/appointments", cookies=desk, json={
            "patient_id": patients[index]["id"], "clinician_id": clinician,
            "appointment_type_id": kind, "starts_at": start,
        }), 201)
        if index == 1:
            ok(api.post(f"/appointments/{booked['id']}/cancel", cookies=desk))

    category = ok(api.post("/inventory/categories", cookies=stock, json={"name": "Synthetic consumables"}), 201)
    item = ok(api.post("/inventory/items", cookies=stock, json={
        "name": "Synthetic gloves", "category_id": category["id"], "unit": "box", "low_stock_threshold": 2,
    }), 201)
    ok(api.patch(f"/inventory/items/{item['id']}", cookies=stock, json={"low_stock_threshold": 3}))
    ok(api.post(f"/inventory/items/{item['id']}/batches", cookies=stock, json={"batch_number": "SYN-001"}), 201)

print("Seeded. Sign in as admin@x.test or desk@x.test with the password in seed.py.")
