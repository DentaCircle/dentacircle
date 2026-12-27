from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from dentacircle.domain.report_range import validate_range
from dentacircle.services.analytics_service import Visit, build_report


def test_report_counts_and_bucket_attendance() -> None:
    a, b = uuid4(), uuid4()
    visits = [
        Visit(a, datetime(2025, 12, 1, tzinfo=UTC), "completed"),
        Visit(a, datetime(2026, 1, 1, tzinfo=UTC), "arrived"),
        Visit(b, datetime(2026, 1, 2, tzinfo=UTC), "completed"),
        Visit(b, datetime(2026, 1, 3, tzinfo=UTC), "in_progress"),
        Visit(b, datetime(2026, 1, 3, tzinfo=UTC), "cancelled"),
    ]
    report = build_report(visits, date(2026, 1, 1), date(2026, 1, 4), "day", "UTC")
    assert report.summary.appointments == 4
    assert report.summary.footfall == 3
    assert (report.summary.new_patients, report.summary.returning_patients) == (1, 1)
    assert report.buckets[2].returning_patients == 1
    assert report.buckets[3].appointments == 0
    assert sum(report.summary.status_counts.model_dump().values()) == 4


def test_range_validation() -> None:
    today = date(2026, 1, 10)
    assert validate_range(None, None, today) == (date(2025, 12, 12), today)
    assert validate_range(today, today, today) == (today, today)
    assert validate_range(date(2025, 1, 10), today, today) == (date(2025, 1, 10), today)
    for start, end in [
        (today, None),
        (today, date(2026, 1, 11)),
        (today, date(2026, 1, 9)),
        (date(2024, 1, 1), today),
    ]:
        with pytest.raises(ValueError):
            validate_range(start, end, today)


def test_partial_weeks_months_and_local_dst() -> None:
    patient = uuid4()
    visits = [
        Visit(patient, datetime(2026, 3, 8, 4, 59, tzinfo=UTC), "completed"),
        Visit(patient, datetime(2026, 3, 8, 5, 0, tzinfo=UTC), "arrived"),
        Visit(patient, datetime(2026, 3, 9, 4, 0, tzinfo=UTC), "completed"),
    ]
    report = build_report(visits, date(2026, 3, 8), date(2026, 3, 10), "week", "America/New_York")
    assert [(b.from_date, b.to) for b in report.buckets] == [
        (date(2026, 3, 8), date(2026, 3, 8)),
        (date(2026, 3, 9), date(2026, 3, 10)),
    ]
    assert report.summary.appointments == 2
    assert (report.summary.new_patients, report.summary.returning_patients) == (0, 1)
    assert [b.footfall for b in report.buckets] == [1, 1]
    monthly = build_report([], date(2026, 1, 30), date(2026, 3, 2), "month", "UTC")
    assert [(b.from_date, b.to) for b in monthly.buckets] == [
        (date(2026, 1, 30), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 2)),
    ]


def test_all_statuses_repeated_patients_and_rescheduled_visit() -> None:
    first, second, other = uuid4(), uuid4(), uuid4()

    def visit(patient: object, day: int, status: str) -> Visit:
        from uuid import UUID

        assert isinstance(patient, UUID)
        return Visit(patient, datetime(2026, 2, day, 12, tzinfo=UTC), status)

    visits = [
        visit(first, 1, "scheduled"),
        visit(first, 2, "arrived"),
        visit(first, 3, "completed"),
        visit(second, 3, "in_progress"),
        visit(other, 3, "cancelled"),
        visit(other, 3, "no_show"),
    ]
    report = build_report(visits, date(2026, 2, 1), date(2026, 2, 3), "day", "UTC")
    assert report.summary.appointments == 6
    assert list(report.summary.status_counts.model_dump().values()) == [1, 1, 1, 1, 1, 1]
    assert report.summary.footfall == 3
    assert report.summary.unique_attended_patients == 2
    assert (report.summary.new_patients, report.summary.returning_patients) == (2, 0)
    assert (
        report.buckets[1].new_patients,
        report.buckets[2].new_patients,
        report.buckets[2].returning_patients,
    ) == (1, 1, 1)
    moved = [visit(first, 4, "scheduled"), *visits[1:]]
    changed = build_report(moved, date(2026, 2, 1), date(2026, 2, 3), "day", "UTC")
    assert changed.summary.appointments == 5
    assert changed.summary.status_counts.scheduled == 0
