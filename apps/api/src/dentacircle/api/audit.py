"""Read the clinic's audit trail. Clinic admins only."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query

from dentacircle.api.analytics import ErrorResponse, IsoDate
from dentacircle.core.access import SessionDep, require_roles
from dentacircle.services.audit_service import AuditPage, InvalidAuditQueryError, list_events
from dentacircle.services.auth_service import CurrentUser

router = APIRouter()
can_read = require_roles("clinic_admin")


@router.get(
    "/audit-events",
    responses={422: {"model": ErrorResponse, "description": "validation_error"}},
)
def audit_events(
    user: Annotated[CurrentUser, Depends(can_read)],
    session: SessionDep,
    start: Annotated[IsoDate | None, Query(alias="from")] = None,
    end: Annotated[IsoDate | None, Query(alias="to")] = None,
    entity_type: str | None = None,
    action: str | None = None,
    cursor: str | None = None,
) -> AuditPage:
    try:
        return list_events(session, user.clinic.id, start, end, entity_type, action, cursor)
    except InvalidAuditQueryError:
        raise HTTPException(status_code=422) from None
