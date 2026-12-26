"""Read clinic-wide appointment, care and follow-up analytics."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from dentacircle.api.shared import ErrorResponse, IsoDate
from dentacircle.core.access import SessionDep, require_roles
from dentacircle.domain.appointment import APPOINTMENT_ROLES
from dentacircle.domain.report_range import Group
from dentacircle.services.analytics_service import Report, read_report
from dentacircle.services.auth_service import CurrentUser
from dentacircle.services.care_analytics_service import CareFollowUpReport, read_care_report

router = APIRouter()
can_read = require_roles(*APPOINTMENT_ROLES)


@router.get(
    "/analytics/appointments",
    responses={422: {"model": ErrorResponse, "description": "validation_error"}},
)
def appointments_report(
    user: Annotated[CurrentUser, Depends(can_read)],
    session: SessionDep,
    start: Annotated[IsoDate | None, Query(alias="from")] = None,
    end: Annotated[IsoDate | None, Query(alias="to")] = None,
    group_by: Group = "day",
) -> Report:
    try:
        return read_report(session, user.clinic.id, start, end, group_by)
    except ValueError:
        raise HTTPException(status_code=422) from None


@router.get(
    "/analytics/care-follow-ups",
    responses={422: {"model": ErrorResponse, "description": "validation_error"}},
)
def care_follow_ups_report(
    user: Annotated[CurrentUser, Depends(can_read)],
    session: SessionDep,
    start: Annotated[IsoDate | None, Query(alias="from")] = None,
    end: Annotated[IsoDate | None, Query(alias="to")] = None,
    group_by: Group = "day",
) -> CareFollowUpReport:
    try:
        return read_care_report(session, user.clinic.id, start, end, group_by)
    except ValueError:
        raise HTTPException(status_code=422) from None
