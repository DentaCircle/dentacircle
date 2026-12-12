"""Care and follow-up step counts: kinds, buckets, sums and local-day bounds."""

from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from dentacircle.services.care_analytics_service import (
    OpenCare,
    StepCounts,
    build_care_report,
    local_bounds,
)

OPEN = OpenCare(planned=2, started=1, patients=2)


def _total(counts: StepCounts) -> dict[str, int]:
    care = {f"care.{key}": value for key, value in counts.care.model_dump().items()}
    follow = {f"follow_ups.{key}": value for key, value in counts.follow_ups.model_dump().items()}
    return care | follow


def test_every_counted_kind_and_the_ignored_ones() -> None:
    day = date(2026, 2, 3)
    steps = [
        (day, "care_item_added", 3),
        (day, "care_item_started", 1),
        (day, "care_item_completed", 2),
        (day, "care_item_cancelled", 1),
        (day, "follow_up_created", 2),
        (day, "follow_up_contacted", 2),
        (day, "follow_up_booked", 2),
        (day, "follow_up_released", 1),
        (day, "follow_up_completed", 1),
        (day, "follow_up_cancelled", 1),
        (day, "follow_up_updated", 5),
        (day, "care_session_recorded", 4),
        (day, "recall_created", 1),
        (day, "recall_contacted", 1),
        (day, "recall_booked", 1),
        (day, "recall_released", 1),
        (day, "recall_completed", 1),
        (day, "recall_cancelled", 1),
        (day, "recall_updated", 1),
        (day, "visit_completed", 1),
    ]
    report = build_care_report(steps, OPEN, day, day, "day", "UTC", day)
    assert report.summary.care.model_dump() == {
        "added": 3,
        "started": 1,
        "completed": 2,
        "cancelled": 1,
    }
    assert report.summary.follow_ups.model_dump() == {
        "opened": 2,
        "contacted": 2,
        "booked": 2,
        "returned": 1,
        "completed": 1,
        "cancelled": 1,
    }
    # Planned straight to completed: completed may exceed started.
    assert report.summary.care.completed > report.summary.care.started
    assert report.open_care == OPEN


def test_zero_buckets_and_the_sum_identity_for_every_grouping() -> None:
    steps = [
        (date(2026, 1, 30), "care_item_completed", 2),
        (date(2026, 2, 2), "follow_up_booked", 1),
        (date(2026, 2, 2), "follow_up_booked", 1),
        (date(2026, 3, 2), "follow_up_released", 1),
        (date(2026, 1, 29), "care_item_added", 9),
        (date(2026, 3, 3), "care_item_added", 9),
    ]
    start, end = date(2026, 1, 30), date(2026, 3, 2)
    for group in ("day", "week", "month"):
        report = build_care_report(steps, OPEN, start, end, group, "UTC", end)
        assert report.buckets[0].from_date == start
        assert report.buckets[-1].to == end
        totals = {key: 0 for key in _total(report.summary)}
        for bucket in report.buckets:
            for key, value in _total(bucket).items():
                totals[key] += value
        assert totals == _total(report.summary)
        assert report.summary.care.added == 0
        assert report.summary.care.completed == 2
        assert report.summary.follow_ups.booked == 2
    daily = build_care_report(steps, OPEN, start, end, "day", "UTC", end)
    assert len(daily.buckets) == 32
    assert (
        sum(1 for bucket in daily.buckets if _total(bucket) == dict.fromkeys(_total(bucket), 0))
        == 29
    )
    weekly = build_care_report(steps, OPEN, start, end, "week", "UTC", end)
    assert (weekly.buckets[0].from_date, weekly.buckets[0].to) == (start, date(2026, 2, 1))
    assert (weekly.buckets[-1].from_date, weekly.buckets[-1].to) == (end, end)
    monthly = build_care_report(steps, OPEN, start, end, "month", "UTC", end)
    assert [(b.from_date, b.to) for b in monthly.buckets] == [
        (date(2026, 1, 30), date(2026, 1, 31)),
        (date(2026, 2, 1), date(2026, 2, 28)),
        (date(2026, 3, 1), date(2026, 3, 2)),
    ]


def test_local_bounds_cover_local_midnight_to_midnight() -> None:
    kolkata = ZoneInfo("Asia/Kolkata")
    assert local_bounds(date(2026, 2, 1), date(2026, 2, 1), kolkata) == (
        datetime(2026, 1, 31, 18, 30, tzinfo=UTC),
        datetime(2026, 2, 1, 18, 30, tzinfo=UTC),
    )
    new_york = ZoneInfo("America/New_York")
    # DST starts 2026-03-08 (a 23-hour day) and ends 2026-11-01 (a 25-hour day).
    assert local_bounds(date(2026, 3, 8), date(2026, 3, 8), new_york) == (
        datetime(2026, 3, 8, 5, tzinfo=UTC),
        datetime(2026, 3, 9, 4, tzinfo=UTC),
    )
    assert local_bounds(date(2026, 11, 1), date(2026, 11, 1), new_york) == (
        datetime(2026, 11, 1, 4, tzinfo=UTC),
        datetime(2026, 11, 2, 5, tzinfo=UTC),
    )


def test_response_has_counts_and_dates_only() -> None:
    day = date(2026, 2, 3)
    report = build_care_report([(day, "care_item_added", 1)], OPEN, day, day, "day", "UTC", day)
    body = report.model_dump(mode="json", by_alias=True)
    assert set(body) == {
        "from",
        "to",
        "today",
        "timezone",
        "group_by",
        "open_care",
        "summary",
        "buckets",
    }
    assert set(body["buckets"][0]) == {"from", "to", "care", "follow_ups"}
