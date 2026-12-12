"""Read clinic-wide appointment, care and follow-up analytics."""

import re
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, BeforeValidator

from dentacircle.core.access import SessionDep, require_roles
from dentacircle.domain.appointment import APPOINTMENT_ROLES
from dentacircle.services.analytics_service import Group, Report, read_report
from dentacircle.services.auth_service import CurrentUser
from dentacircle.services.care_analytics_service import CareFollowUpReport, read_care_report

router = APIRouter()
can_read = require_roles(*APPOINTMENT_ROLES)


def _iso_date(value: object) -> object:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ValueError("invalid_date")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str


class ErrorResponse(BaseModel):
    error: ErrorBody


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
