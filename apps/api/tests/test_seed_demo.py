"""make seed-demo: the demo clinic, built through services, refused on a second run."""

from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

import pytest
from alembic import command
from scripts import seed_demo
from scripts.seed_demo import (
    DEMO_CLINIC,
    DEMO_PATIENTS,
    DEMO_USERS,
    DemoClinicExistsError,
)
from sqlalchemy import func, make_url, select
from sqlalchemy.orm import Session

import dentacircle.models  # noqa: F401  (registers every table)
from dentacircle.core.database import Base, clear_engine, get_engine
from dentacircle.integrations.storage.memory import MemoryStorage
from dentacircle.models.app_user import AppUser
from dentacircle.models.audit_event import AuditEvent
from dentacircle.models.clinic import Clinic
from dentacircle.models.follow_up import FollowUp
from dentacircle.models.lab_work import LabWork
from dentacircle.models.patient import Patient
from dentacircle.models.recall import Recall
from dentacircle.models.reminder import Reminder
from dentacircle.models.timeline_event import TimelineEvent
from dentacircle.services import inventory_service
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import alembic_config

ZONE = ZoneInfo("Asia/Kolkata")
PASSWORD = "synthetic-seed-password"

# Every audit row the seed writes, by record type. A change here means a service changed.
AUDIT_COUNTS = {
    "patient": 7,
    "appointment": 31,
    "care_plan": 2,
    "care_item": 8,
    "care_session": 2,
    "follow_up": 14,
    "recall": 2,
    "lab_work": 2,
    "document": 1,
    "reminder": 1,
    "inventory_category": 1,
    "inventory_item": 3,
    "inventory_batch": 3,
    "inventory_transaction": 3,
}

# The demo patient's timeline in order. The five PRODUCT.md thread steps sit inside it.
THREAD_KINDS = [
    "patient_registered",
    # 1. Consultation booked and arrived; the plan is written.
    "visit_booked",
    "visit_arrived",
    "visit_started",
    "care_item_added",
    "care_item_added",
    "care_item_added",
    "visit_completed",
    "follow_up_created",
    # 2. Scaling done with a recall; root canal started.
    "follow_up_contacted",
    "visit_booked",
    "follow_up_booked",
    "visit_arrived",
    "visit_started",
    "care_item_completed",
    "care_item_started",
    "care_session_recorded",
    "visit_completed",
    "follow_up_completed",
    "follow_up_created",
    "recall_created",
    # 4. The root-canal follow-up is contacted and the second visit booked and done.
    "follow_up_contacted",
    "visit_booked",
    "follow_up_booked",
    "visit_arrived",
    "visit_started",
    "care_item_completed",
    "care_item_started",
    "care_session_recorded",
    "visit_completed",
    "follow_up_completed",
    "follow_up_created",
    # 3. Crown lab work, marked ready, pulls the follow-up forward.
    "lab_work_created",
    "follow_up_updated",
    "lab_work_ready",
    # The crown follow-up is contacted and booked; the lab result is stored.
    "follow_up_contacted",
    "visit_booked",
    "follow_up_booked",
    "document_uploaded",
]

NOWS = {
    "now": datetime.now(UTC),
    "sunday": datetime(2026, 12, 13, 10, 0, tzinfo=ZONE),
    "saturday_night": datetime(2026, 12, 12, 21, 30, tzinfo=ZONE),
    "monday_dawn": datetime(2026, 12, 14, 6, 0, tzinfo=ZONE),
}


@pytest.fixture
def migrated(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("DATABASE_URL", throwaway_database_url)
    command.upgrade(alembic_config(), "head")
    clear_engine()
    yield


def _seed(now: datetime, storage: MemoryStorage | None = None) -> list[tuple[str, str]]:
    with Session(get_engine()) as session:
        return seed_demo.seed_demo(session, storage or MemoryStorage(), PASSWORD, now)


def _row_counts() -> dict[str, int]:
    with Session(get_engine()) as session:
        return {
            name: session.scalar(select(func.count()).select_from(table)) or 0
            for name, table in Base.metadata.tables.items()
        }


@pytest.mark.parametrize("now", list(NOWS.values()), ids=list(NOWS))
def test_the_seed_builds_the_demo_thread_through_services(migrated: None, now: datetime) -> None:
    storage = MemoryStorage()
    users = _seed(now, storage)
    assert users == [(email, role) for email, _name, role in DEMO_USERS]

    with Session(get_engine()) as session:
        clinic = session.scalars(select(Clinic).where(Clinic.name == DEMO_CLINIC)).one()
        emails = set(session.scalars(select(AppUser.email)))
        assert emails == {email for email, _name, _role in DEMO_USERS}
        assert all(email.endswith(".demo@x.test") for email in emails)

        audit = Counter(
            session.scalars(select(AuditEvent.entity_type).where(AuditEvent.clinic_id == clinic.id))
        )
        today = now.astimezone(ZONE).date()
        # On a Sunday the clinic is closed, so no visit is booked for today.
        expected = dict(AUDIT_COUNTS)
        if today.weekday() == 6:
            expected["appointment"] -= 1
        assert dict(audit) == expected

        demo_patient = session.scalars(
            select(Patient).where(Patient.phone == DEMO_PATIENTS[0][1])
        ).one()
        kinds = list(
            session.scalars(
                select(TimelineEvent.kind)
                .where(TimelineEvent.patient_id == demo_patient.id)
                .order_by(TimelineEvent.occurred_at, TimelineEvent.seq)
            )
        )
        assert kinds == THREAD_KINDS

        recalls = list(session.scalars(select(Recall)))
        assert len(recalls) == 2
        assert any(recall.due_on <= today for recall in recalls)
        open_follow_ups = list(
            session.scalars(select(FollowUp).where(FollowUp.status.in_(("scheduled", "booked"))))
        )
        due = sorted(row.due_on for row in open_follow_ups if row.status == "scheduled")
        assert due[0] < today
        assert today in due
        booked = [row for row in open_follow_ups if row.status == "booked"]
        assert [row.patient_id for row in booked] == [demo_patient.id]

        lab = session.scalars(select(LabWork)).one()
        assert (lab.title, lab.status) == ("Crown", "ready")
        assert session.scalars(select(Reminder.status)).all() == ["pending"]

        listed = inventory_service.list_items(
            session, clinic.id, "active", None, None, 1, 20, now=now
        )
        alerts = {item.name: set(item.alerts) for item in listed.items}
        assert "low_stock" in alerts["Gloves M"]
        assert "expiring_soon" in alerts["Composite A2"]
        assert alerts["Anaesthetic cartridge"] == set()
    assert len(storage.files) == 1


def test_the_seed_uses_only_the_synthetic_names_and_phones(migrated: None) -> None:
    _seed(NOWS["now"])
    with Session(get_engine()) as session:
        seeded = {(row.full_name, row.phone) for row in session.scalars(select(Patient))}
    assert seeded == set(DEMO_PATIENTS)
    for _name, phone in DEMO_PATIENTS:
        assert phone.startswith("90000")


def test_a_second_run_refuses_and_changes_nothing(migrated: None) -> None:
    _seed(NOWS["now"])
    before = _row_counts()
    with pytest.raises(DemoClinicExistsError):
        _seed(NOWS["now"])
    assert _row_counts() == before


def test_the_command_prints_only_emails_and_roles_and_exits_non_zero_on_rerun(
    migrated: None, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("SEED_DEMO_PASSWORD", PASSWORD)
    monkeypatch.setattr(seed_demo, "get_storage", MemoryStorage)
    seed_demo.main()
    printed = capsys.readouterr().out
    for email, _name, role in DEMO_USERS:
        assert f"{email}  ({role})" in printed
    assert PASSWORD not in printed
    for name, phone in DEMO_PATIENTS:
        assert name not in printed
        assert phone not in printed

    before = _row_counts()
    with pytest.raises(SystemExit) as refused:
        seed_demo.main()
    assert refused.value.code not in (0, None)
    assert _row_counts() == before


def test_a_taken_demo_email_exits_cleanly_and_changes_nothing(
    migrated: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SEED_DEMO_PASSWORD", PASSWORD)
    monkeypatch.setattr(seed_demo, "get_storage", MemoryStorage)
    email, name, role = DEMO_USERS[-1]
    with Session(get_engine()) as session:
        clinic = get_or_create_clinic(session, "Other Synthetic Clinic")
        create_user(session, clinic.id, email, name, PASSWORD, [role])
        session.commit()
    before = _row_counts()
    with pytest.raises(SystemExit, match="A demo email already exists"):
        seed_demo.main()
    assert _row_counts() == before


@pytest.mark.parametrize(
    ("url", "local"),
    [
        ("postgresql://u:p@localhost:5432/d", True),
        ("postgresql://u:p@127.0.0.1/d", True),
        ("postgresql://u:p@[::1]:5432/d", True),
        ("postgresql:///d", True),
        ("postgresql:///d?host=/tmp", True),
        ("postgresql://u:p@db.x.test/d", False),
        ("postgresql://u:p@localhost.x.test/d", False),
        ("postgresql:///d?host=db.x.test", False),
        ("postgresql://u:p@localhost/d?host=db.x.test", False),
        ("postgresql:///d?host=localhost&host=db.x.test", False),
        ("postgresql:///d?host=localhost,db.x.test", False),
    ],
)
def test_only_this_machine_counts_as_local(url: str, local: bool) -> None:
    assert seed_demo.is_local(make_url(url)) is local


def test_a_remote_database_is_refused_unless_overridden(
    migrated: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("SEED_DEMO_PASSWORD", PASSWORD)
    monkeypatch.setattr(seed_demo, "get_storage", MemoryStorage)
    monkeypatch.setattr(seed_demo, "is_local", lambda _url: False)
    monkeypatch.delenv("SEED_DEMO_ALLOW_REMOTE", raising=False)
    before = _row_counts()
    with pytest.raises(SystemExit, match="not a local database"):
        seed_demo.main()
    assert _row_counts() == before

    monkeypatch.setenv("SEED_DEMO_ALLOW_REMOTE", "1")
    seed_demo.main()
    assert _row_counts() != before


def test_the_password_is_never_an_argument() -> None:
    source = seed_demo.__file__
    assert source is not None
    with open(source) as handle:
        text = handle.read()
    assert "argparse" not in text
    assert "sys.argv" not in text
