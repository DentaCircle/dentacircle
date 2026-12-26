"""Staff messaging routes and the credential-protected OpenWA callback."""

from datetime import datetime
from typing import Annotated, Literal, NoReturn
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict
from sqlalchemy.exc import SQLAlchemyError

from dentacircle.core.access import SessionDep, require_roles
from dentacircle.core.config import Settings, get_settings
from dentacircle.core.errors import CodedHttpError
from dentacircle.domain.patient import display_id
from dentacircle.integrations.messaging.base import MalformedEvent, MessagingProvider
from dentacircle.integrations.messaging.bounded_provider import BoundedMessagingProvider
from dentacircle.integrations.messaging.openwa import OpenWaMessagingProvider
from dentacircle.services.auth_service import CurrentUser
from dentacircle.services.messaging_service import (
    ContactConflict,
    MessageView,
    MessagingInvalid,
    MessagingUnavailable,
    connection_status,
    link_contact,
    list_history,
    list_inbox,
    receive_event,
    send_message,
)
from dentacircle.services.messaging_service import (
    get_contact as get_patient_contact,
)
from dentacircle.services.patient_service import PatientNotFoundError
from dentacircle.services.whatsapp_actor import (
    InvalidCallbackCredential,
    VerifiedCallback,
    authenticate_callback,
)
from dentacircle.services.whatsapp_automation_service import (
    AutomationConflict,
    set_staff_automation,
)
from dentacircle.services.whatsapp_booking_service import process_action

router = APIRouter()
roles = require_roles("receptionist", "clinician", "clinic_admin")
UserDep = Annotated[CurrentUser, Depends(roles)]
# One lower than MAX_PAGE in api/shared.py. It is part of the published contract.
_MAX_MESSAGE_PAGE = (2**63 - 1) // 100


class ContactInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    number: str


class SendInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    body: str
    request_id: UUID
    purpose: Literal["chat", "booking_invitation"] = "chat"


class AutomationInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    state: Literal["active", "staff_handling"]


class ContactBody(BaseModel):
    id: UUID
    patient_id: UUID
    number: str
    automation_state: Literal["active", "needs_staff", "staff_handling", "stopped"]


class ActorBody(BaseModel):
    id: UUID
    name: str


class MessageBody(BaseModel):
    id: UUID
    patient_id: UUID
    direction: Literal["inbound", "outbound"]
    origin: Literal["staff", "provider", "automation"]
    body: str
    state: Literal["received", "queued", "sending", "accepted", "failed", "unknown", "superseded"]
    created_at: datetime
    updated_at: datetime
    provider_sent_at: datetime | None
    created_by: ActorBody | None


class PatientBody(BaseModel):
    id: UUID
    display_id: str
    full_name: str
    status: str


class InboxRow(BaseModel):
    patient: PatientBody
    latest_message: MessageBody
    message_count: int
    automation_state: Literal["active", "needs_staff", "staff_handling", "stopped"]


class InboxPage(BaseModel):
    items: list[InboxRow]
    total: int
    page: int
    page_size: int


class HistoryPage(BaseModel):
    items: list[MessageBody]
    total: int
    page: int
    page_size: int


class ConnectionBody(BaseModel):
    status: Literal["connected", "disconnected", "unconfigured"]
    can_send_text: bool


def allowlist(settings: Settings) -> set[str]:
    return {number.strip() for number in settings.messaging_allowlist.split(",") if number.strip()}


def provider(settings: Settings) -> MessagingProvider:
    return BoundedMessagingProvider(
        OpenWaMessagingProvider(
            settings.messaging_url, settings.messaging_api_key, settings.messaging_account
        )
    )


def configured(settings: Settings, clinic_id: UUID) -> bool:
    return bool(
        settings.messaging_clinic_id
        and settings.messaging_clinic_id == str(clinic_id)
        and settings.messaging_account
        and settings.messaging_callback_secret
    )


def message_body(row: MessageView, patient_id: UUID) -> MessageBody:
    return MessageBody(
        id=row.id,
        patient_id=patient_id,
        direction=row.direction,
        origin=row.origin,
        body=row.body,
        state=row.state,
        created_at=row.created_at,
        updated_at=row.updated_at,
        provider_sent_at=row.provider_sent_at,
        created_by=ActorBody(id=row.actor_id, name=row.actor_name)
        if row.actor_id is not None and row.actor_name is not None
        else None,
    )


def fail(exc: Exception) -> NoReturn:
    if isinstance(exc, PatientNotFoundError):
        raise HTTPException(404) from None
    if isinstance(exc, MessagingInvalid):
        raise CodedHttpError(422, "validation_error", "Invalid messaging input.") from None
    if isinstance(exc, MessagingUnavailable):
        raise CodedHttpError(503, "messaging_unavailable", "Messaging is unavailable.") from None
    raise CodedHttpError(
        409, "messaging_conflict", "This messaging action is not available."
    ) from None


@router.get("/messaging/connection")
def connection(user: UserDep) -> ConnectionBody:
    settings = get_settings()
    result = connection_status(provider(settings)) if configured(settings, user.clinic.id) else None
    return ConnectionBody(
        status=result.status if result else "unconfigured",
        can_send_text=result.can_send_text if result else False,
    )


@router.get("/messages")
def inbox(
    user: UserDep,
    session: SessionDep,
    page: Annotated[int, Query(ge=1, le=_MAX_MESSAGE_PAGE)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> InboxPage:
    rows, total = list_inbox(session, user.clinic.id, page, page_size)
    return InboxPage(
        items=[
            InboxRow(
                patient=PatientBody(
                    id=p.id,
                    display_id=display_id(p.patient_number),
                    full_name=p.full_name,
                    status=p.status,
                ),
                latest_message=message_body(m, p.id),
                message_count=n,
                automation_state=state,
            )
            for p, m, n, state in rows
        ],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/patients/{patient_id}/messaging-contact")
def get_contact(patient_id: UUID, user: UserDep, session: SessionDep) -> ContactBody | None:
    try:
        row = get_patient_contact(session, user.clinic.id, patient_id)
    except PatientNotFoundError:
        raise HTTPException(404) from None
    return (
        ContactBody(
            id=row.id,
            patient_id=row.patient_id,
            number=row.number,
            automation_state=row.automation_state,
        )
        if row
        else None
    )


@router.put("/patients/{patient_id}/messaging-contact")
def put_contact(
    patient_id: UUID, body: ContactInput, user: UserDep, session: SessionDep
) -> ContactBody:
    settings = get_settings()
    try:
        row = link_contact(
            session,
            user.clinic.id,
            user.id,
            patient_id,
            settings.messaging_account if configured(settings, user.clinic.id) else "",
            body.number,
            allowlist(settings),
        )
    except (PatientNotFoundError, MessagingInvalid, MessagingUnavailable, ContactConflict) as exc:
        fail(exc)
    return ContactBody(
        id=row.id,
        patient_id=row.patient_id,
        number=row.number,
        automation_state=row.automation_state,
    )


@router.put("/patients/{patient_id}/messaging-automation")
def put_automation(
    patient_id: UUID, body: AutomationInput, user: UserDep, session: SessionDep
) -> ContactBody:
    try:
        settings = get_settings()
        row = set_staff_automation(
            session,
            user.clinic.id,
            user.id,
            patient_id,
            body.state,
            settings.messaging_account if configured(settings, user.clinic.id) else "",
            allowlist(settings),
        )
    except (PatientNotFoundError, AutomationConflict) as exc:
        fail(exc)
    return ContactBody(
        id=row.id,
        patient_id=row.patient_id,
        number=row.number,
        automation_state=row.automation_state,
    )


@router.get("/patients/{patient_id}/messages")
def history(
    patient_id: UUID,
    user: UserDep,
    session: SessionDep,
    page: Annotated[int, Query(ge=1, le=_MAX_MESSAGE_PAGE)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
) -> HistoryPage:
    try:
        rows, total = list_history(session, user.clinic.id, patient_id, page, page_size)
    except PatientNotFoundError:
        raise HTTPException(404) from None
    return HistoryPage(
        items=[message_body(row, patient_id) for row in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post("/patients/{patient_id}/messages", status_code=201)
def send(
    patient_id: UUID, body: SendInput, response: Response, user: UserDep, session: SessionDep
) -> MessageBody:
    settings = get_settings()
    active_provider = (
        provider(settings)
        if configured(settings, user.clinic.id)
        else OpenWaMessagingProvider("", "", "")
    )
    try:
        row, created = send_message(
            session,
            active_provider,
            user.clinic.id,
            user.id,
            patient_id,
            body.body,
            body.request_id,
            settings.messaging_account,
            allowlist(settings),
            purpose=body.purpose,
        )
    except (PatientNotFoundError, MessagingInvalid, MessagingUnavailable, ContactConflict) as exc:
        fail(exc)
    response.status_code = 201 if created else 200
    return message_body(row, patient_id)


def callback_credential(
    secret: Annotated[str | None, Header(alias="X-Webhook-Secret")] = None,
) -> VerifiedCallback:
    try:
        return authenticate_callback(secret, get_settings())
    except InvalidCallbackCredential:
        raise HTTPException(401) from None
    except ValueError:
        raise HTTPException(422) from None


callback_credential.credential_protected = True  # type: ignore[attr-defined]


@router.post("/integrations/messaging/openwa/events", status_code=204)
async def callback(
    request: Request,
    session: SessionDep,
    authority: Annotated[VerifiedCallback, Depends(callback_credential)],
) -> Response:
    settings = get_settings()
    try:
        payload = await request.json()
    except ValueError:
        raise HTTPException(422) from None
    if not isinstance(payload, dict):
        raise HTTPException(422)
    try:
        await run_in_threadpool(
            receive_event, session, authority, provider(settings), payload, process_action
        )
    except (MalformedEvent, UnicodeEncodeError):
        # Text with half of a surrogate pair is valid JSON, and only the database driver refuses it.
        raise HTTPException(422) from None
    except SQLAlchemyError:
        await run_in_threadpool(session.rollback)
        raise CodedHttpError(503, "messaging_unavailable", "Messaging is unavailable.") from None
    return Response(status_code=204)
