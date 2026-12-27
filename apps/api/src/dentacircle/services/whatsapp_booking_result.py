"""The result of a WhatsApp booking, and the last check before a queued reply is sent."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from dentacircle.domain.whatsapp_booking import ACTIVE_STATES
from dentacircle.models.messaging import Message
from dentacircle.models.whatsapp_booking_session import WhatsAppBookingSession
from dentacircle.repositories.appointment_repository import AppointmentRepository
from dentacircle.repositories.clinic_day_repository import ClinicDayRepository
from dentacircle.repositories.messaging_repository import MessagingRepository
from dentacircle.repositories.whatsapp_booking_repository import WhatsAppBookingRepository
from dentacircle.services.whatsapp_actor import WhatsAppActor


def result_text(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession, now: datetime
) -> str:
    if booking.booked_appointment_id is None:
        raise RuntimeError("booked visit is missing")
    detail = AppointmentRepository(session, actor.clinic_id).get_detail(
        booking.booked_appointment_id
    )
    clinic = ClinicDayRepository(session, actor.clinic_id).get_clinic()
    if detail is None or clinic is None or detail[0].patient_id != actor.patient_id:
        raise RuntimeError("booked visit is not available")
    visit, _, clinician, kind = detail
    local = visit.starts_at.astimezone(ZoneInfo(clinic.timezone))
    local_end = visit.ends_at.astimezone(ZoneInfo(clinic.timezone))
    return (
        f"*Appointment update*\n\n{local:%d %b %Y} at {local:%H:%M}–{local_end:%H:%M}\n"
        f"{kind.name} with {clinician.full_name}\nStatus: {visit.status}\n\n"
        f"Updated {now.astimezone(ZoneInfo(clinic.timezone)):%d %b %Y at %H:%M %Z}."
    )


class BookingResultUnavailable(Exception):
    """A committed result could not be refreshed and must stay queued."""


def render_queued_reply(session: Session, row: Message) -> str | None:
    """Recheck menu versions or refresh a committed result immediately before claim."""
    if row.booking_session_id is None and row.reply_kind != "menu":
        return row.body
    contact = MessagingRepository(session, row.clinic_id).contact_for_reply(
        row.contact_id, row.account_key
    )
    if row.booking_session_id is None:
        if (
            contact is None
            or contact.automation_state != "active"
            or contact.automation_version != row.automation_version
        ):
            return None
        return row.body
    booking = WhatsAppBookingRepository(session, row.clinic_id).for_reply(
        row.booking_session_id, row.contact_id, row.account_key
    )
    if contact is None or booking is None:
        if row.reply_kind == "result":
            raise BookingResultUnavailable
        return None
    if row.reply_kind == "result":
        if row.caused_by_message_id is None:
            raise BookingResultUnavailable
        actor = WhatsAppActor(
            row.clinic_id, contact.patient_id, row.caused_by_message_id, row.account_key
        )
        try:
            return result_text(session, actor, booking, datetime.now(UTC))
        except RuntimeError as exc:
            raise BookingResultUnavailable from exc
    if row.reply_kind == "control_ack":
        return row.body
    if (
        row.menu_version != booking.menu_version
        or row.automation_version != booking.automation_version
        or row.automation_version != contact.automation_version
        or booking.expires_at <= datetime.now(UTC)
    ):
        return None
    if row.reply_kind == "resume_challenge":
        return (
            row.body
            if contact.automation_state != "active" and booking.state == "resume_challenge"
            else None
        )
    return (
        row.body
        if contact.automation_state == "active" and booking.state in ACTIVE_STATES
        else None
    )
