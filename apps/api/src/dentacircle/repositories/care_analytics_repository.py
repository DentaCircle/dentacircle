"""Clinic-scoped counts of care and follow-up steps, and of care that is open now.

Every statement filters on the caller's clinic, and every join also matches clinic_id.
Only counts and dates leave this module.
"""

from collections.abc import Collection
from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, and_, cast, distinct, func, select
from sqlalchemy.orm import Session

from dentacircle.models.care_item import CareItem
from dentacircle.models.care_plan import CarePlan
from dentacircle.models.clinic import Clinic
from dentacircle.models.patient import Patient
from dentacircle.models.timeline_event import TimelineEvent


def clinic_timezone(session: Session, clinic_id: UUID) -> str:
    zone = session.scalar(select(Clinic.timezone).where(Clinic.id == clinic_id))
    if zone is None:
        raise LookupError("clinic missing")
    return zone


def count_steps(
    session: Session,
    clinic_id: UUID,
    kinds: Collection[str],
    since: datetime,
    before: datetime,
    timezone: str,
) -> list[tuple[date, str, int]]:
    """Steps per clinic-local day and kind, for steps at or after `since` and before `before`."""
    local_day = cast(func.timezone(timezone, TimelineEvent.occurred_at), Date).label("day")
    rows = session.execute(
        select(local_day, TimelineEvent.kind, func.count())
        .where(
            TimelineEvent.clinic_id == clinic_id,
            TimelineEvent.kind.in_(kinds),
            TimelineEvent.occurred_at >= since,
            TimelineEvent.occurred_at < before,
        )
        .group_by(local_day, TimelineEvent.kind)
    ).all()
    return [(day, kind, count) for day, kind, count in rows]


def count_open_care(session: Session, clinic_id: UUID) -> tuple[int, int, int]:
    """Planned items, started items and distinct patients with either, active patients only."""
    row = session.execute(
        select(
            func.count().filter(CareItem.status == "planned"),
            func.count().filter(CareItem.status == "started"),
            func.count(distinct(CarePlan.patient_id)),
        )
        .select_from(CareItem)
        .join(
            CarePlan,
            and_(CarePlan.id == CareItem.care_plan_id, CarePlan.clinic_id == CareItem.clinic_id),
        )
        .join(
            Patient,
            and_(Patient.id == CarePlan.patient_id, Patient.clinic_id == CarePlan.clinic_id),
        )
        .where(
            CareItem.clinic_id == clinic_id,
            CarePlan.clinic_id == clinic_id,
            Patient.clinic_id == clinic_id,
            Patient.status == "active",
            CareItem.status.in_(("planned", "started")),
        )
    ).one()
    return int(row[0]), int(row[1]), int(row[2])
