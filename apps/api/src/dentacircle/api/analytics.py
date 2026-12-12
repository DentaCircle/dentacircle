"""Read clinic-wide appointment analytics."""

import re
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BeforeValidator

from dentacircle.core.access import SessionDep, require_roles
from dentacircle.domain.appointment import APPOINTMENT_ROLES
from dentacircle.services.analytics_service import Group, Report, read_report
from dentacircle.services.auth_service import CurrentUser

router = APIRouter()
can_read = require_roles(*APPOINTMENT_ROLES)


def _iso_date(value: object) -> object:
    if isinstance(value, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", value) is None:
        raise ValueError("invalid_date")
    return value


IsoDate = Annotated[date, BeforeValidator(_iso_date)]


@router.get("/analytics/appointments")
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
