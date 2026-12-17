"""Synthetic data for S7.2a proof. Creates a throwaway database; never touches the dev one.

Four follow-ups and two recalls, all due today, each for its own synthetic patient. Recall
rows are inserted against a real booked visit, as the recall API tests do.
"""

import os
import stat
import tempfile
from datetime import UTC, datetime, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from alembic import command
from sqlalchemy import text
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.services.appointment_service import book_appointment
from dentacircle.services.appointment_type_service import list_appointment_types
from dentacircle.services.follow_up_service import create_manual_follow_up
from dentacircle.services.patient_service import register_patient
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import create_throwaway_database
from tests.test_migrations import _config

ZONE = ZoneInfo("Asia/Kolkata")
URL_DIR = os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}")
os.makedirs(URL_DIR, mode=0o700, exist_ok=True)
info = os.lstat(URL_DIR)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    raise SystemExit(f"{URL_DIR} must be a folder you own with mode 0700")
URL_FILE = os.path.join(URL_DIR, "s72a_proof_db_url")
url = create_throwaway_database("postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle")
with open(URL_FILE, "w") as handle:
    handle.write(url)
print(f"Database URL written to {URL_FILE}")
os.environ["DATABASE_URL"] = url
command.upgrade(_config(), "head")
clear_engine()

now = datetime.now(UTC)
today = now.astimezone(ZONE).date()


def visit_start(index: int) -> datetime:
    day = today + timedelta(days=1)
    while day.weekday() == 6:
        day += timedelta(days=1)
    return datetime(day.year, day.month, day.day, 10 + 2 * index, 0, tzinfo=ZONE)


with Session(get_engine()) as session:
    clinic = get_or_create_clinic(session, "Synthetic Clinic")
    user = create_user(
        session,
        clinic.id,
        "demo@x.test",
        "Synthetic Staff",
        "synthetic-demo-password",
        ["clinic_admin", "clinician"],
    )
    for index, name in enumerate(["Synthetic Ada", "Synthetic Ben", "Synthetic Cy", "Synthetic Dee"]):
        patient = register_patient(session, clinic.id, user.id, name, f"900000000{index}", None)
        create_manual_follow_up(session, clinic.id, user.id, patient.id, today, now)
    session.commit()
    scaling = next(
        item
        for item in list_appointment_types(session, clinic.id, include_inactive=False)
        if item.name == "Scaling"
    )
    for index, name in enumerate(["Synthetic Eve", "Synthetic Fay"]):
        patient = register_patient(session, clinic.id, user.id, name, f"900000001{index}", None)
        visit = book_appointment(
            session, clinic.id, user.id, patient.id, user.id, scaling.id, visit_start(index), now
        )
        session.execute(
            text(
                "INSERT INTO recall (id, clinic_id, patient_id, appointment_type_id,"
                " source_appointment_id, status, due_on)"
                " VALUES (:id, :clinic, :patient, :type, :visit, 'scheduled', :due)"
            ),
            {"id": str(uuid4()), "clinic": clinic.id, "patient": patient.id,
             "type": scaling.id, "visit": visit.id, "due": today},
        )
    session.commit()
print("Seeded 4 follow-ups and 2 recalls due today.")
