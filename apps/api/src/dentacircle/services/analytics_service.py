"""Clinic-local appointment and recorded-attendance reports."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from dentacircle.repositories.analytics_repository import read_visits

Group = Literal["day", "week", "month"]
ATTENDED = {"arrived", "in_progress", "completed"}


@dataclass(frozen=True)
class Visit:
    patient_id: UUID
    starts_at: datetime
    status: str


class StatusCounts(BaseModel):
    scheduled: int = Field(default=0, ge=0)
    arrived: int = Field(default=0, ge=0)
    in_progress: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)
    cancelled: int = Field(default=0, ge=0)
    no_show: int = Field(default=0, ge=0)


class Metrics(BaseModel):
    appointments: int = Field(ge=0)
    status_counts: StatusCounts
    footfall: int = Field(ge=0)
    unique_attended_patients: int = Field(ge=0)
    new_patients: int = Field(ge=0)
    returning_patients: int = Field(ge=0)


class Bucket(Metrics):
    from_date: date = Field(serialization_alias="from")
    to: date


class Report(BaseModel):
    from_date: date = Field(serialization_alias="from")
    to: date
    today: date
    timezone: str
    group_by: Group
    summary: Metrics
    buckets: list[Bucket]


def validate_range(start: date | None, end: date | None, today: date) -> tuple[date, date]:
    if start is None and end is None:
        return today - timedelta(days=29), today
    if start is None or end is None or start > end or end > today or (end - start).days >= 366:
        raise ValueError("invalid_range")
    return start, end


def bucket_edges(start: date, end: date, group: Group) -> list[tuple[date, date]]:
    """Chronological day, Monday-Sunday week or calendar month buckets, clipped to the range."""
    edges: list[tuple[date, date]] = []
    cursor = start
    while cursor <= end:
        if group == "day":
            last = cursor
        elif group == "week":
            last = cursor + timedelta(days=6 - cursor.weekday())
        else:
            last = (cursor.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        last = min(last, end)
        edges.append((cursor, last))
        cursor = last + timedelta(days=1)
    return edges


def _metrics(
    visits: list[tuple[Visit, date]], first: dict[UUID, date], start: date, end: date
) -> Metrics:
    selected = [(visit, day) for visit, day in visits if start <= day <= end]
    counts = {name: 0 for name in StatusCounts.model_fields}
    patients: set[UUID] = set()
    for visit, _ in selected:
        counts[visit.status] += 1
        if visit.status in ATTENDED:
            patients.add(visit.patient_id)
    new = sum(1 for patient in patients if first[patient] >= start)
    return Metrics(
        appointments=len(selected),
        status_counts=StatusCounts(**counts),
        footfall=sum(counts[name] for name in ATTENDED),
        unique_attended_patients=len(patients),
        new_patients=new,
        returning_patients=len(patients) - new,
    )


def build_report(
    visits: list[Visit],
    start: date,
    end: date,
    group: Group,
    timezone: str,
    today: date | None = None,
) -> Report:
    zone = ZoneInfo(timezone)
    local_visits = [(visit, visit.starts_at.astimezone(zone).date()) for visit in visits]
    first: dict[UUID, date] = {}
    for visit, day in local_visits:
        if visit.status in ATTENDED:
            first[visit.patient_id] = min(first.get(visit.patient_id, day), day)
    range_visits = [(visit, day) for visit, day in local_visits if start <= day <= end]
    buckets = [
        Bucket(
            **_metrics(range_visits, first, first_day, last).model_dump(),
            from_date=first_day,
            to=last,
        )
        for first_day, last in bucket_edges(start, end, group)
    ]
    return Report(
        from_date=start,
        to=end,
        today=today or end,
        timezone=timezone,
        group_by=group,
        summary=_metrics(range_visits, first, start, end),
        buckets=buckets,
    )


def read_report(
    session: Session, clinic_id: UUID, start: date | None, end: date | None, group: Group
) -> Report:
    timezone, rows = read_visits(session, clinic_id)
    today = datetime.now(UTC).astimezone(ZoneInfo(timezone)).date()
    start, end = validate_range(start, end, today)
    return build_report([Visit(*row) for row in rows], start, end, group, timezone, today)
