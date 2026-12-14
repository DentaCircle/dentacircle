"""Synthetic data for S6.4 proof. Creates a throwaway database; never touches the dev one."""

import os
import stat
import tempfile
from datetime import UTC, datetime, timedelta

from alembic import command
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.models.patient import Patient
from dentacircle.services.care_service import add_item, change_item_status, create_plan
from dentacircle.services.follow_up_service import create_manual_follow_up
from dentacircle.services.patient_service import register_patient
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from dentacircle.services.timeline_service import record as record_timeline
from tests.support import create_throwaway_database
from tests.test_migrations import _config

# Keep the URL in a folder only this user can read, so a shared temp folder is safe.
URL_DIR = os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}")
os.makedirs(URL_DIR, mode=0o700, exist_ok=True)
info = os.lstat(URL_DIR)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    raise SystemExit(f"{URL_DIR} must be a folder you own with mode 0700")
URL_FILE = os.path.join(URL_DIR, "s64_proof_db_url")
url = create_throwaway_database("postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle")
with open(URL_FILE, "w") as handle:
    handle.write(url)
print(f"Database URL written to {URL_FILE}")
os.environ["DATABASE_URL"] = url
command.upgrade(_config(), "head")
clear_engine()

now = datetime.now(UTC)
noon = now.replace(hour=6, minute=30, second=0, microsecond=0)  # 12:00 in Asia/Kolkata


def day(offset: int) -> datetime:
    return noon - timedelta(days=offset)


with Session(get_engine()) as session:
    clinic = get_or_create_clinic(session, "Synthetic Clinic")
    user = create_user(
        session, clinic.id, "demo@x.test", "Synthetic Staff", "synthetic-demo-password", ["clinician"]
    )
    actor = user.id
    people = [
        register_patient(session, clinic.id, actor, f"Synthetic Person {i}", "9000000000", None).id
        for i in range(1, 7)
    ]
    # Care: (patient, days ago added, then [(days ago, target)])
    plans = {person: create_plan(session, clinic.id, actor, person, "Synthetic plan").id for person in people}
    care = [
        (0, 40, [(38, "started"), (33, "completed")]),
        (0, 25, [(20, "completed")]),
        (1, 18, [(12, "started")]),
        (1, 18, []),
        (2, 9, [(6, "started"), (2, "completed")]),
        (2, 9, [(5, "cancelled")]),
        (3, 4, [(1, "completed")]),
        (3, 3, []),
        (4, 2, [(0, "started")]),
        (5, 1, []),
    ]
    for index, added, moves in care:
        item = add_item(session, clinic.id, actor, plans[people[index]], "Synthetic item", occurred_at=day(added))
        for ago, target in moves:
            change_item_status(session, clinic.id, actor, item.id, target, occurred_at=day(ago))
    # Follow-ups: one per patient, then steps placed on past days (proof only).
    steps = {
        0: [(35, "follow_up_created"), (32, "follow_up_contacted"), (31, "follow_up_booked"), (28, "follow_up_completed")],
        1: [(15, "follow_up_created"), (11, "follow_up_contacted"), (10, "follow_up_booked"),
            (7, "follow_up_released"), (6, "follow_up_booked"), (3, "follow_up_completed")],
        2: [(8, "follow_up_created"), (4, "follow_up_contacted"), (4, "follow_up_updated"), (2, "follow_up_booked")],
        3: [(5, "follow_up_created"), (1, "follow_up_cancelled")],
        4: [(2, "follow_up_created"), (0, "follow_up_contacted")],
    }
    for index, entries in steps.items():
        person = people[index]
        follow_up = create_manual_follow_up(session, clinic.id, actor, person, now.date() + timedelta(days=7), now)
        for ago, kind in entries:
            record_timeline(session, clinic.id, actor, person, kind, follow_up_id=follow_up.id, occurred_at=day(ago))
    # Inactive patient: its steps count, its planned item is not open care now.
    patient = session.get(Patient, people[5])
    assert patient is not None
    patient.status = "inactive"
    session.commit()
print("Seeded synthetic care and follow-up steps.")
