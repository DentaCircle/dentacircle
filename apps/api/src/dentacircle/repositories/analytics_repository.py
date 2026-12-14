"""One statement provides a consistent clinic timezone and visit history."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from dentacircle.models.appointment import Appointment
from dentacircle.models.clinic import Clinic


def read_visits(session: Session, clinic_id: UUID) -> tuple[str, list[tuple[UUID, datetime, str]]]:
    rows = session.execute(
        select(Clinic.timezone, Appointment.patient_id, Appointment.starts_at, Appointment.status)
        .outerjoin(Appointment, Appointment.clinic_id == Clinic.id)
        .where(Clinic.id == clinic_id)
    ).all()
    if not rows:
        raise ValueError("clinic_missing")
    visits = [
        (patient, start, status)
        for _, patient, start, status in rows
        if patient is not None and start is not None and status is not None
    ]
    return rows[0][0], visits
