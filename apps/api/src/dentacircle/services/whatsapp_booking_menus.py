"""Menus and prompts for a patient who is booking on WhatsApp."""

import secrets
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy.orm import Session

from dentacircle.domain.whatsapp_booking import menu_page
from dentacircle.models.app_user import AppUser
from dentacircle.models.appointment import Appointment
from dentacircle.models.appointment_type import AppointmentType
from dentacircle.models.messaging import MessagingContact
from dentacircle.models.whatsapp_booking_session import WhatsAppBookingSession
from dentacircle.repositories.appointment_repository import AppointmentRepository
from dentacircle.repositories.clinic_day_repository import ClinicDayRepository
from dentacircle.repositories.whatsapp_booking_repository import WhatsAppBookingRepository
from dentacircle.services.appointment_service import find_availability
from dentacircle.services.automatic_reply_service import queue_reply
from dentacircle.services.whatsapp_actor import WhatsAppActor

# These texts are also read back. The menu titles are stored in `booking.choices` and say
# which menu a patient is answering. The heading finds the confirmation in a sent message.
# Rewording one affects bookings already in progress.
DATE_TITLE = "Choose a date"
CLINICIAN_TITLE = "Choose a clinician"
CONFIRMATION_HEADING = "Please check your appointment"


def new_session(
    session: Session, actor: WhatsAppActor, contact: MessagingContact, state: str, now: datetime
) -> WhatsAppBookingSession:
    booking = WhatsAppBookingSession(
        id=uuid4(),
        clinic_id=actor.clinic_id,
        contact_id=contact.id,
        account_key=actor.account_key,
        state=state,
        menu_version=1,
        menu_token=secrets.token_hex(4).upper(),
        automation_version=contact.automation_version,
        choices={},
        acknowledged_visits=[],
        expires_at=now + timedelta(minutes=15),
    )
    session.add(booking)
    session.flush()
    return booking


def resume_menu(session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession) -> None:
    if booking.state == "visits":
        show_visits(session, actor, booking)
    elif booking.state in ("source", "type", "slots"):
        show_options(
            session,
            actor,
            booking,
            booking.choices["entries"],
            booking.choices["title"],
            booking.choices["cursor"],
        )
    elif booking.state == "confirmation":
        queue_confirmation(session, actor, booking)


def queue_confirmation(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession
) -> None:
    choice = booking.choices["selected"]
    type_name = next(
        (
            item["label"]
            for item in all_types(session, actor)
            if item["id"] == str(booking.appointment_type_id)
        ),
        "Appointment",
    )
    queue_reply(
        session,
        actor,
        f"*{CONFIRMATION_HEADING}*\n\n{type_name}\n{choice['label']}\n\n"
        "Your appointment is not reserved yet.\n\n"
        "1\ufe0f\u20e3 Confirm booking\n2\ufe0f\u20e3 Change time\n"
        "3\ufe0f\u20e3 Change appointment type\n\n"
        "Use WhatsApp Reply on this message, then send your choice.",
        booking=booking,
        kind="menu",
    )


def booking_zone(session: Session, actor: WhatsAppActor) -> ZoneInfo:
    clinic = ClinicDayRepository(session, actor.clinic_id).get_clinic()
    if clinic is None:
        raise RuntimeError("clinic not found")
    return ZoneInfo(clinic.timezone)


def _visit_entry(visit: Appointment, clinician: AppUser, kind: AppointmentType) -> dict[str, str]:
    """One visit as stored in `booking.choices` and `booking.acknowledged_visits`."""
    return {
        "id": str(visit.id),
        "starts_at": visit.starts_at.isoformat(),
        "ends_at": visit.ends_at.isoformat(),
        "clinician_id": str(visit.clinician_user_id),
        "type_id": str(visit.appointment_type_id),
        "status": visit.status,
        "clinician_name": clinician.full_name,
        "type_name": kind.name,
    }


def visit_snapshot(session: Session, actor: WhatsAppActor, now: datetime) -> list[dict[str, str]]:
    repo = AppointmentRepository(session, actor.clinic_id)
    cursor: tuple[datetime, UUID] | None = None
    result: list[dict[str, str]] = []
    while True:
        rows = repo.booking_upcoming_page(actor.patient_id, now, cursor)
        if not rows:
            return result
        for visit, _, clinician, kind in rows:
            result.append(_visit_entry(visit, clinician, kind))
        last = rows[-1][0]
        cursor = last.starts_at, last.id


def rotate_menu(booking: WhatsAppBookingSession, now: datetime) -> None:
    booking.menu_version += 1
    booking.menu_token = secrets.token_hex(4).upper()
    booking.expires_at = now + timedelta(minutes=15)
    booking.updated_at = now


def show_visits(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession, notice: str = ""
) -> None:
    zone = booking_zone(session, actor)
    visits = booking.choices["visits"]
    display = booking.choices["display"]
    cursor = booking.choices["cursor"]
    page_size = min(5, len(display) - cursor)
    while True:
        lines = [notice, "", "*Your appointments*"] if notice else ["*Your appointments*"]
        for index, visit in enumerate(display[cursor : cursor + page_size], start=cursor + 1):
            start = datetime.fromisoformat(visit["starts_at"]).astimezone(zone)
            name = " ".join(visit["type_name"].split())[:150]
            clinician = " ".join(visit["clinician_name"].split())[:150]
            lines.append(
                f"\nAppointment {index}\n"
                f"{start:%d %b %Y} at {start:%H:%M}\n"
                f"{name} with {clinician}\nStatus: {visit['status']}"
            )
        next_cursor = cursor + page_size
        if next_cursor < len(display):
            action = "See more appointments"
        elif visits:
            action = "Book another visit"
        else:
            action = "Continue"
        lines.extend(
            [
                "",
                f"1️⃣ {action}",
                "",
                "Use WhatsApp Reply on this message, then send 1.",
                "",
                "Need help? Reply STAFF.",
            ]
        )
        if len("\n".join(lines)) <= 2000 or page_size <= 1:
            break
        page_size -= 1
    next_cursor = cursor + page_size
    booking.choices = {
        "visits": visits,
        "display": display,
        "cursor": cursor,
        "next_cursor": next_cursor,
    }
    queue_reply(session, actor, "\n".join(lines), booking=booking, kind="menu")


def source_entries(session: Session, actor: WhatsAppActor) -> list[dict[str, str]]:
    entries = [{"id": "general", "label": "General visit"}]
    for name, source_id, due in WhatsAppBookingRepository(session, actor.clinic_id).sources(
        actor.patient_id
    ):
        entries.append({"id": str(source_id), "kind": name.lower(), "label": f"{name} due {due}"})
    return entries


def show_source(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession, notice: str = ""
) -> None:
    booking.state = "source"
    entries = source_entries(session, actor)
    title = f"{notice} Choose a booking source" if notice else "Choose a booking source"
    show_options(session, actor, booking, entries, title, 0)


def show_options(
    session: Session,
    actor: WhatsAppActor,
    booking: WhatsAppBookingSession,
    entries: list[dict[str, str]],
    title: str,
    cursor: int,
) -> None:
    page = menu_page(title, [entry["label"] for entry in entries], cursor, booking.menu_token)
    booking.choices = {
        "entries": entries,
        "title": title,
        "cursor": cursor,
        "next_cursor": page.next_cursor,
        "count": len(page.entries),
    }
    queue_reply(session, actor, page.text, booking=booking, kind="menu")


def all_types(session: Session, actor: WhatsAppActor) -> list[dict[str, str]]:
    repo = WhatsAppBookingRepository(session, actor.clinic_id)
    result: list[dict[str, str]] = []
    cursor = None
    while rows := repo.type_page(cursor):
        result.extend({"id": str(row.id), "label": row.name} for row in rows)
        cursor = rows[-1].id
    return result


def all_clinicians(session: Session, actor: WhatsAppActor) -> list[dict[str, str]]:
    repo = WhatsAppBookingRepository(session, actor.clinic_id)
    result: list[dict[str, str]] = []
    cursor = None
    while rows := repo.clinician_page(cursor):
        result.extend({"id": str(row.id), "label": row.full_name} for row in rows)
        cursor = rows[-1].id
    return result


def offer_types(session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession) -> None:
    booking.state = "type"
    entries = all_types(session, actor)
    entries.append({"id": "unsure", "label": "Not sure what to book"})
    show_options(session, actor, booking, entries, "Choose an appointment type", 0)


def offer_dates(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession, now: datetime
) -> None:
    today = now.astimezone(booking_zone(session, actor)).date()
    entries = [{"id": "earliest", "label": "Earliest available"}]
    entries.extend(
        {"id": day.isoformat(), "label": day.strftime("%a, %d %b")}
        for day in (today + timedelta(days=i) for i in range(7))
    )
    booking.state = "slots"
    show_options(session, actor, booking, entries, DATE_TITLE, 0)


def offer_clinicians(
    session: Session, actor: WhatsAppActor, booking: WhatsAppBookingSession
) -> None:
    entries = [{"id": "any", "label": "Any available clinician"}, *all_clinicians(session, actor)]
    booking.state = "slots"
    show_options(session, actor, booking, entries, CLINICIAN_TITLE, 0)


def offer_slots(
    session: Session,
    actor: WhatsAppActor,
    booking: WhatsAppBookingSession,
    now: datetime,
    chosen_day: date | None = None,
    chosen_clinician: UUID | None = None,
) -> None:
    all_entries = slot_entries(session, actor, booking, now, chosen_day, chosen_clinician)
    booking.state = "slots"
    if not all_entries:
        title = "No slots found."
    else:
        title = "Choose an available time."
    title += (
        "\nTo change date, reply DATE YYYY-MM-DD.\n"
        "For another clinician, reply CLINICIANS.\nTo change type, reply TYPE."
    )
    show_options(session, actor, booking, all_entries, title, 0)


def slot_entries(
    session: Session,
    actor: WhatsAppActor,
    booking: WhatsAppBookingSession,
    now: datetime,
    chosen_day: date | None,
    chosen_clinician: UUID | None,
) -> list[dict[str, str]]:
    clinic = ClinicDayRepository(session, actor.clinic_id).get_clinic()
    if clinic is None or booking.appointment_type_id is None:
        raise RuntimeError("booking configuration is missing")
    zone = ZoneInfo(clinic.timezone)
    first_day = chosen_day or now.astimezone(zone).date()
    days = [first_day + timedelta(days=i) for i in range(1 if chosen_day else 7)]
    all_entries: list[dict[str, str]] = []
    # Read once for the whole range, because the patient row is locked while slots are built.
    # Compared in UTC: Python compares two times in one zone by the clock on the wall, which
    # is wrong across a clock change.
    patient_busy = [
        (start.astimezone(UTC), end.astimezone(UTC))
        for start, end in AppointmentRepository(session, actor.clinic_id).busy_spans(
            span_start=datetime.combine(days[0], time.min, tzinfo=zone),
            span_end=datetime.combine(days[-1] + timedelta(days=1), time.min, tzinfo=zone),
            patient_id=actor.patient_id,
        )
    ]
    for clinician in all_clinicians(session, actor):
        clinician_id = UUID(clinician["id"])
        if chosen_clinician is not None and clinician_id != chosen_clinician:
            continue
        for day in days:
            available = find_availability(
                session, actor.clinic_id, clinician_id, booking.appointment_type_id, day, now
            )
            for slot in available.slots:
                slot_start = slot.starts_at.astimezone(UTC)
                slot_end = slot.ends_at.astimezone(UTC)
                if any(start < slot_end and end > slot_start for start, end in patient_busy):
                    continue
                all_entries.append(
                    {
                        "id": clinician["id"],
                        "clinician": clinician["label"],
                        "start": slot.starts_at.isoformat(),
                        "end": slot.ends_at.isoformat(),
                        "label": (
                            f"{slot.starts_at:%Y-%m-%d %H:%M}–{slot.ends_at:%H:%M} "
                            f"{clinic.timezone} · {clinician['label']}"
                        ),
                    }
                )
    all_entries.sort(key=lambda entry: (entry["start"], entry["id"]))
    return all_entries


def start_booking(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    now: datetime,
    previous: list[dict[str, str]] | None = None,
    notice: str = "",
) -> None:
    booking = new_session(session, actor, contact, "visits", now)
    visits = visit_snapshot(session, actor, now)
    display = list(visits)
    current_ids = {visit["id"] for visit in visits}
    for old in previous or []:
        if old["id"] in current_ids:
            continue
        detail = AppointmentRepository(session, actor.clinic_id).get_detail(UUID(old["id"]))
        if detail is None or detail[0].patient_id != actor.patient_id:
            continue
        visit, _, clinician, kind = detail
        display.append(_visit_entry(visit, clinician, kind))
    if not display:
        show_source(session, actor, booking, notice)
    else:
        booking.choices = {"visits": visits, "display": display, "cursor": 0}
        show_visits(session, actor, booking, notice)
