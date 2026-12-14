"""Care and follow-up steps per clinic-local period, and the care open now.

A step is one timeline row. It counts in the bucket that holds the clinic-local date of
its `occurred_at`. Range checks and bucket edges are the appointment report's own.
"""

from collections import defaultdict
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from dentacircle.repositories.care_analytics_repository import (
    clinic_timezone,
    count_open_care,
    count_steps,
)
from dentacircle.services.analytics_service import Group, bucket_edges, validate_range

# Timeline kind -> the count it adds to. Kinds not listed here are not counted:
# follow_up_updated (due date or visit link) and every recall step.
CARE_STEP_KINDS = {
    "care_item_added": "added",
    "care_item_started": "started",
    "care_item_completed": "completed",
    "care_item_cancelled": "cancelled",
}
FOLLOW_UP_STEP_KINDS = {
    "follow_up_created": "opened",
    "follow_up_contacted": "contacted",
    "follow_up_booked": "booked",
    "follow_up_released": "returned",
    "follow_up_completed": "completed",
    "follow_up_cancelled": "cancelled",
}


class CareStepCounts(BaseModel):
    added: int = Field(default=0, ge=0)
    started: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)
    cancelled: int = Field(default=0, ge=0)


class FollowUpStepCounts(BaseModel):
    opened: int = Field(default=0, ge=0)
    contacted: int = Field(default=0, ge=0)
    booked: int = Field(default=0, ge=0)
    returned: int = Field(default=0, ge=0)
    completed: int = Field(default=0, ge=0)
    cancelled: int = Field(default=0, ge=0)


class StepCounts(BaseModel):
    care: CareStepCounts
    follow_ups: FollowUpStepCounts


class StepBucket(StepCounts):
    from_date: date = Field(serialization_alias="from")
    to: date


class OpenCare(BaseModel):
    planned: int = Field(ge=0)
    started: int = Field(ge=0)
    patients: int = Field(ge=0)


class CareFollowUpReport(BaseModel):
    from_date: date = Field(serialization_alias="from")
    to: date
    today: date
    timezone: str
    group_by: Group
    open_care: OpenCare
    summary: StepCounts
    buckets: list[StepBucket]


Steps = list[tuple[date, str, int]]


def _counts(steps: Steps, start: date, end: date) -> StepCounts:
    care: dict[str, int] = defaultdict(int)
    follow_ups: dict[str, int] = defaultdict(int)
    for day, kind, count in steps:
        if not start <= day <= end:
            continue
        if kind in CARE_STEP_KINDS:
            care[CARE_STEP_KINDS[kind]] += count
        elif kind in FOLLOW_UP_STEP_KINDS:
            follow_ups[FOLLOW_UP_STEP_KINDS[kind]] += count
    return StepCounts(care=CareStepCounts(**care), follow_ups=FollowUpStepCounts(**follow_ups))


def build_care_report(
    steps: Steps,
    open_care: OpenCare,
    start: date,
    end: date,
    group: Group,
    timezone: str,
    today: date,
) -> CareFollowUpReport:
    """Steps are (clinic-local date, timeline kind, count) rows."""
    buckets = [
        StepBucket(**_counts(steps, first, last).model_dump(), from_date=first, to=last)
        for first, last in bucket_edges(start, end, group)
    ]
    return CareFollowUpReport(
        from_date=start,
        to=end,
        today=today,
        timezone=timezone,
        group_by=group,
        open_care=open_care,
        summary=_counts(steps, start, end),
        buckets=buckets,
    )


def local_bounds(start: date, end: date, zone: ZoneInfo) -> tuple[datetime, datetime]:
    """UTC instants of local midnight on `start` and on the day after `end`."""
    since = datetime.combine(start, time(), tzinfo=zone).astimezone(UTC)
    before = datetime.combine(end + timedelta(days=1), time(), tzinfo=zone).astimezone(UTC)
    return since, before


def read_care_report(
    session: Session, clinic_id: UUID, start: date | None, end: date | None, group: Group
) -> CareFollowUpReport:
    timezone = clinic_timezone(session, clinic_id)
    zone = ZoneInfo(timezone)
    today = datetime.now(UTC).astimezone(zone).date()
    start, end = validate_range(start, end, today)
    since, before = local_bounds(start, end, zone)
    kinds = [*CARE_STEP_KINDS, *FOLLOW_UP_STEP_KINDS]
    steps = count_steps(session, clinic_id, kinds, since, before, timezone)
    planned, started, patients = count_open_care(session, clinic_id)
    open_care = OpenCare(planned=planned, started=started, patients=patients)
    return build_care_report(steps, open_care, start, end, group, timezone, today)
