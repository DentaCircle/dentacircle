"""Seed the M5 demo clinic through the service layer.

Creates "Synthetic Demo Clinic" with one user per role and the PRODUCT.md demo thread,
plus a few other patients, stock and a staff reminder. Every write goes through a
service method, so audit rows, timeline steps, follow-ups and recalls are real.

Dates are relative to the day it runs. Past steps pass a past `now` to the services,
the same way a clock would have read on that day.

The password comes from SEED_DEMO_PASSWORD or a prompt, never from an argument.
Running it again refuses and changes nothing. It never deletes data. It creates working
logins, so it refuses a database on another machine unless SEED_DEMO_ALLOW_REMOTE=1.

    make seed-demo
"""

import getpass
import os
import sys
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import URL, select
from sqlalchemy.orm import Session

from dentacircle.core.database import get_engine
from dentacircle.domain.recall import add_months
from dentacircle.integrations.storage import DocumentStorage, get_storage
from dentacircle.models.clinic import Clinic
from dentacircle.services import (
    appointment_service,
    care_service,
    care_session_service,
    document_service,
    follow_up_service,
    inventory_service,
    lab_work_service,
    patient_service,
    reminder_service,
)
from dentacircle.services.appointment_type_service import list_appointment_types
from dentacircle.services.provisioning_service import (
    DuplicateEmailError,
    create_user,
    get_or_create_clinic,
)

DEMO_CLINIC = "Synthetic Demo Clinic"

# (email, full name, role). Names are clearly not real people.
DEMO_USERS: tuple[tuple[str, str, str], ...] = (
    ("desk.demo@x.test", "Demo Desk", "receptionist"),
    ("doctor.demo@x.test", "Dr Demo Clinician", "clinician"),
    ("stock.demo@x.test", "Demo Stock Keeper", "inventory_admin"),
    ("admin.demo@x.test", "Demo Clinic Admin", "clinic_admin"),
)

# The only names and phones the seed may use. Phones are in the reserved 90000 range.
DEMO_PATIENTS: tuple[tuple[str, str], ...] = (
    ("Asha Demopatient", "9000000101"),
    ("Bina Testpatient", "9000000102"),
    ("Chetan Sampleperson", "9000000103"),
    ("Divya Placeholder", "9000000104"),
    ("Esha Mockname", "9000000105"),
    ("Farhan Fakename", "9000000106"),
    ("Gauri Notreal", "9000000107"),
)

# A minimal PDF standing in for the returned lab result. Synthetic text only.
LAB_RESULT_PDF = (
    b"%PDF-1.4\n1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
    b"2 0 obj<</Type/Pages/Kids[]/Count 0>>endobj\n"
    b"% Synthetic demo lab result. Not a real patient.\n"
    b"trailer<</Root 1 0 R>>\n%%EOF\n"
)


LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


class DemoClinicExistsError(Exception):
    """The demo clinic is already there. The seed refuses instead of resetting it."""


@dataclass(frozen=True)
class _Demo:
    session: Session
    clinic_id: UUID
    zone: ZoneInfo
    today: date
    desk: UUID
    doctor: UUID
    stock: UUID
    types: dict[str, UUID]

    def day(self, offset: int) -> date:
        """A clinic day `offset` days from today, moved back off Sunday (closed)."""
        found = self.today + timedelta(days=offset)
        return found - timedelta(days=1) if found.weekday() == 6 else found

    def at(self, day: date, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(day, time(hour, minute), tzinfo=self.zone)


def seed_demo(
    session: Session, storage: DocumentStorage, password: str, now: datetime
) -> list[tuple[str, str]]:
    """Write the demo clinic and return (email, role) for each user. Commits once at the end.

    Raises DemoClinicExistsError before writing anything when the clinic exists.
    """
    if session.scalars(select(Clinic).where(Clinic.name == DEMO_CLINIC)).first() is not None:
        raise DemoClinicExistsError
    clinic = get_or_create_clinic(session, DEMO_CLINIC)
    users = {
        role: create_user(session, clinic.id, email, name, password, [role]).id
        for email, name, role in DEMO_USERS
    }
    zone = ZoneInfo(clinic.timezone)
    demo = _Demo(
        session=session,
        clinic_id=clinic.id,
        zone=zone,
        today=now.astimezone(zone).date(),
        desk=users["receptionist"],
        doctor=users["clinician"],
        stock=users["inventory_admin"],
        types={
            row.name: row.id
            for row in list_appointment_types(session, clinic.id, include_inactive=False)
        },
    )
    patients = _register_patients(demo)
    lab_work_id = _demo_thread(demo, patients[0], now)
    _other_patients(demo, patients[1:], now)
    _stock(demo, now)
    # Upload commits the whole seed, so it is the last write.
    document_service.upload_document(
        session,
        storage,
        clinic.id,
        demo.desk,
        patients[0],
        "synthetic-crown-lab-result.pdf",
        "application/pdf",
        LAB_RESULT_PDF,
        lab_work_id=lab_work_id,
    )
    return [(email, role) for email, _name, role in DEMO_USERS]


def _register_patients(demo: _Demo) -> list[UUID]:
    registered_on = add_months(demo.today, -7)
    ids: list[UUID] = []
    for index, (name, phone) in enumerate(DEMO_PATIENTS):
        view = patient_service.register_patient(
            demo.session,
            demo.clinic_id,
            demo.desk,
            name,
            phone,
            None,
            occurred_at=demo.at(registered_on, 9, index),
        )
        ids.append(view.id)
    return ids


def _demo_thread(demo: _Demo, patient: UUID, now: datetime) -> UUID:
    """PRODUCT.md demo thread. Returns the crown lab work id."""
    # 1. A consultation is booked and the patient arrives. The plan is written.
    consult_day = demo.day(-28)
    consult = _book(
        demo, patient, "Consultation", consult_day, demo.at(consult_day - timedelta(2), 9)
    )
    start = _arrive_and_start(demo, consult)
    plan = care_service.create_plan(
        demo.session, demo.clinic_id, demo.doctor, patient, "Demo treatment plan"
    )
    items = {
        name: care_service.add_item(
            demo.session,
            demo.clinic_id,
            demo.doctor,
            plan.id,
            name,
            occurred_at=start + timedelta(minutes=10),
        ).id
        for name in ("Scaling", "Root canal", "Crown")
    }
    _complete(demo, consult, start + timedelta(minutes=25))

    # 2. Scaling done with a six-month recall; root canal started over two visits.
    scaling_day = demo.day(-21)
    scaling = _book_open_follow_up(demo, patient, "Scaling", scaling_day)
    start = _arrive_and_start(demo, scaling)
    _record(
        demo, scaling, [(items["Scaling"], "completed"), (items["Root canal"], "started")], start
    )
    _complete(demo, scaling, start + timedelta(minutes=25))

    # The root-canal follow-up is contacted and the second visit booked and done.
    root_day = demo.day(-14)
    root = _book_open_follow_up(demo, patient, "Root canal visit", root_day)
    start = _arrive_and_start(demo, root)
    _record(demo, root, [(items["Root canal"], "completed"), (items["Crown"], "started")], start)
    _complete(demo, root, start + timedelta(minutes=50))

    # 3. A crown creates lab work. Marked ready, it pulls the follow-up forward.
    lab = lab_work_service.create_lab_work(
        demo.session,
        demo.clinic_id,
        demo.doctor,
        patient,
        "Crown",
        root_day + timedelta(days=7),
        root,
        start + timedelta(minutes=55),
    )
    ready_day = demo.day(-9)
    lab_work_service.change_lab_status(
        demo.session, demo.clinic_id, demo.desk, lab.id, "ready", demo.at(ready_day, 12)
    )

    # 4. The follow-up is contacted and the crown visit booked, with a staff reminder.
    crown = _book_open_follow_up(demo, patient, "Crown visit", demo.day(3), contacted_at=now)
    reminder_service.schedule(demo.session, demo.clinic_id, demo.desk, crown, None, now)
    return lab.id


def _other_patients(demo: _Demo, patients: list[UUID], now: datetime) -> None:
    overdue, due_today, recall_due, booked, today_visit, finished = patients
    # An open item twelve days ago: the follow-up is overdue.
    day = demo.day(-12)
    visit = _book(demo, overdue, "Consultation", day, demo.at(day - timedelta(1), 9))
    start = _arrive_and_start(demo, visit)
    plan = care_service.create_plan(demo.session, demo.clinic_id, demo.doctor, overdue, "Plan")
    care_service.add_item(
        demo.session, demo.clinic_id, demo.doctor, plan.id, "Filling", occurred_at=start
    )
    _complete(demo, visit, start + timedelta(minutes=20))

    # A clinician date of today: due today.
    day = demo.day(-3)
    visit = _book(demo, due_today, "Consultation", day, demo.at(day - timedelta(1), 9))
    start = _arrive_and_start(demo, visit)
    _complete(demo, visit, start + timedelta(minutes=20), follow_up_due_on=demo.today)

    # Scaling about six months ago: the recall is due.
    day = add_months(demo.today, -6) - timedelta(days=4)
    day = day - timedelta(days=1) if day.weekday() == 6 else day
    visit = _book(demo, recall_due, "Scaling", day, demo.at(day - timedelta(1), 9))
    start = _arrive_and_start(demo, visit)
    _complete(demo, visit, start + timedelta(minutes=25))

    # A visit booked for a coming day, and one booked for today.
    upcoming = demo.day(2)
    _book(demo, booked, "Consultation", upcoming, now)
    if demo.today.weekday() != 6:
        _book(demo, today_visit, "Consultation", demo.today, demo.at(demo.today, 0))

    # A finished consultation with nothing open, for the analytics counts.
    day = demo.day(-2)
    visit = _book(demo, finished, "Consultation", day, demo.at(day - timedelta(1), 9))
    start = _arrive_and_start(demo, visit)
    _complete(demo, visit, start + timedelta(minutes=20))


def _stock(demo: _Demo, now: datetime) -> None:
    category = inventory_service.create_category(
        demo.session, demo.clinic_id, demo.stock, "Consumables"
    )
    # (name, unit, threshold, batch, days to expiry or None, quantity)
    rows: tuple[tuple[str, str, int, str, int | None, int], ...] = (
        ("Gloves M", "box", 10, "GLV-DEMO-1", None, 4),
        ("Composite A2", "syringe", 2, "CMP-DEMO-1", 10, 6),
        ("Anaesthetic cartridge", "box", 3, "ANS-DEMO-1", 300, 20),
    )
    for name, unit, threshold, batch_number, expiry_days, quantity in rows:
        item = inventory_service.create_item(
            demo.session, demo.clinic_id, demo.stock, name, category.id, unit, threshold
        )
        expiry = None if expiry_days is None else demo.today + timedelta(days=expiry_days)
        batch = inventory_service.add_batch(
            demo.session, demo.clinic_id, demo.stock, item.id, batch_number, expiry, now
        )
        inventory_service.restock(demo.session, demo.clinic_id, demo.stock, batch.id, quantity)


def _first_slot(demo: _Demo, type_name: str, day: date, now: datetime) -> datetime:
    found = appointment_service.find_availability(
        demo.session, demo.clinic_id, demo.doctor, demo.types[type_name], day, now
    )
    if not found.slots:
        raise RuntimeError("no open slot for a demo visit")
    return found.slots[0].starts_at


def _book(demo: _Demo, patient: UUID, type_name: str, day: date, booked_at: datetime) -> UUID:
    starts_at = _first_slot(demo, type_name, day, booked_at)
    view = appointment_service.book_appointment(
        demo.session,
        demo.clinic_id,
        demo.desk,
        patient,
        demo.doctor,
        demo.types[type_name],
        starts_at,
        booked_at,
    )
    return view.id


def _book_open_follow_up(
    demo: _Demo,
    patient: UUID,
    type_name: str,
    day: date,
    *,
    contacted_at: datetime | None = None,
) -> UUID:
    """Mark the patient's open follow-up contacted, then book it into `day`."""
    follow_up = follow_up_service.get_open_follow_up(demo.session, demo.clinic_id, patient)
    if follow_up is None:
        raise RuntimeError("the demo thread expected an open follow-up")
    moment = contacted_at if contacted_at is not None else demo.at(day - timedelta(2), 11)
    follow_up_service.mark_contacted(demo.session, demo.clinic_id, demo.desk, follow_up.id, moment)
    starts_at = _first_slot(demo, type_name, day, moment)
    view = follow_up_service.book_follow_up(
        demo.session,
        demo.clinic_id,
        demo.desk,
        follow_up.id,
        demo.doctor,
        demo.types[type_name],
        starts_at,
        moment,
    )
    return view.id


def _arrive_and_start(demo: _Demo, visit: UUID) -> datetime:
    view = appointment_service.get_appointment(
        demo.session, demo.clinic_id, visit, datetime.now(UTC)
    )
    start = view.starts_at
    appointment_service.change_status(
        demo.session, demo.clinic_id, demo.desk, ["receptionist"], visit, "arrived", start
    )
    appointment_service.change_status(
        demo.session,
        demo.clinic_id,
        demo.doctor,
        ["clinician"],
        visit,
        "in_progress",
        start + timedelta(minutes=5),
    )
    return start


def _record(demo: _Demo, visit: UUID, entries: list[tuple[UUID, str]], start: datetime) -> None:
    care_session_service.record_session(
        demo.session,
        demo.clinic_id,
        demo.doctor,
        visit,
        entries,
        occurred_at=start + timedelta(minutes=20),
    )


def _complete(
    demo: _Demo, visit: UUID, moment: datetime, follow_up_due_on: date | None = None
) -> None:
    appointment_service.change_status(
        demo.session,
        demo.clinic_id,
        demo.doctor,
        ["clinician"],
        visit,
        "completed",
        moment,
        follow_up_due_on=follow_up_due_on,
    )


def is_local(url: URL) -> bool:
    """True when every host is this machine. No host, or a path, means a local socket."""
    query_hosts = url.query.get("host", ())
    hosts = [query_hosts] if isinstance(query_hosts, str) else list(query_hosts)
    if url.host:
        hosts.append(url.host)
    names = [name for host in hosts for name in host.split(",")]
    return all(name in LOCAL_HOSTS or name == "" or name.startswith("/") for name in names)


def main() -> None:
    if not is_local(get_engine().url) and os.environ.get("SEED_DEMO_ALLOW_REMOTE") != "1":
        sys.exit(
            "DATABASE_URL is not a local database. Nothing was changed. "
            "Set SEED_DEMO_ALLOW_REMOTE=1 to seed it anyway."
        )
    password = os.environ.get("SEED_DEMO_PASSWORD") or getpass.getpass("Demo password: ")
    if not password:
        sys.exit("A password is required.")
    with Session(get_engine()) as session:
        try:
            users = seed_demo(session, get_storage(), password, datetime.now(UTC))
        except DemoClinicExistsError:
            sys.exit(f"{DEMO_CLINIC} already exists. Nothing was changed.")
        except DuplicateEmailError:
            sys.exit("A demo email already exists. Nothing was changed.")
    print(f"Created {DEMO_CLINIC}. Sign in at /login as:")
    for email, role in users:
        print(f"  {email}  ({role})")


if __name__ == "__main__":
    main()
