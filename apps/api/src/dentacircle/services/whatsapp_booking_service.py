"""Deterministic patient booking controls, using the verified message identity."""

import re
from datetime import UTC, date, datetime, timedelta
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dentacircle.domain.appointment import AppointmentFieldError
from dentacircle.domain.whatsapp_booking import parse_menu_command
from dentacircle.models.messaging import MessagingContact
from dentacircle.models.whatsapp_booking_session import WhatsAppBookingSession
from dentacircle.repositories.clinic_day_repository import ClinicDayRepository
from dentacircle.repositories.messaging_repository import MessagingRepository
from dentacircle.repositories.patient_repository import PatientRepository
from dentacircle.repositories.whatsapp_booking_repository import WhatsAppBookingRepository
from dentacircle.services.appointment_service import (
    PatientBusyError,
    SlotTakenError,
    book_appointment,
    find_availability,
)
from dentacircle.services.automatic_reply_service import queue_reply
from dentacircle.services.follow_up_service import (
    FollowUpInvalidStatusError,
    FollowUpNotFoundError,
    book_follow_up,
)
from dentacircle.services.recall_service import (
    RecallInvalidStatusError,
    RecallNotFoundError,
    book_recall,
)
from dentacircle.services.whatsapp_actor import WhatsAppActor, require_patient
from dentacircle.services.whatsapp_automation_service import transition
from dentacircle.services.whatsapp_booking_menus import (
    CLINICIAN_TITLE,
    CONFIRMATION_HEADING,
    DATE_TITLE,
    all_clinicians,
    all_types,
    booking_zone,
    new_session,
    offer_clinicians,
    offer_dates,
    offer_slots,
    offer_types,
    queue_confirmation,
    resume_menu,
    rotate_menu,
    show_options,
    show_source,
    show_visits,
    slot_entries,
    source_entries,
    start_booking,
    visit_snapshot,
)
from dentacircle.services.whatsapp_booking_result import result_text

_HANDOFF = (
    "Reception can review your message. Clinical questions need a clinician. "
    "Reply BOOK to request booking again."
)


def _matches_current_prompt(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
) -> bool:
    """Only a verified reply to this contact's current accepted prompt can select."""
    quoted = actor.quoted_stanza_id
    if quoted is None or booking.automation_version != contact.automation_version:
        return False
    rows = WhatsAppBookingRepository(session, actor.clinic_id).accepted_prompts(
        booking, contact.id, actor.account_key, ("menu", "resume_challenge")
    )
    matches = [
        row
        for row in rows
        if row.provider_message_id is not None
        and row.provider_message_id.rsplit("_", 1)[-1] == quoted
    ]
    return len(matches) == 1


def _matches_booked_confirmation(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
) -> bool:
    quoted = actor.quoted_stanza_id
    if quoted is None or booking.automation_version != contact.automation_version:
        return False
    rows = WhatsAppBookingRepository(session, actor.clinic_id).accepted_prompts(
        booking, contact.id, actor.account_key, ("menu",)
    )
    return (
        sum(
            row.provider_message_id is not None
            and row.provider_message_id.rsplit("_", 1)[-1] == quoted
            and CONFIRMATION_HEADING in row.body
            for row in rows
        )
        == 1
    )


def _quoted_command(booking: WhatsAppBookingSession, command: str) -> str:
    """Translate a reply only after its prompt has been authenticated."""
    token = booking.menu_token
    number = command.replace("\ufe0f", "").replace("\u20e3", "")
    if booking.state == "resume_challenge" and number == "1":
        return f"BOOK {token}"
    if booking.state == "visits" and number == "1":
        if booking.choices["next_cursor"] < len(booking.choices["display"]):
            return f"MORE {token}"
        return f"{'ANOTHER' if booking.choices['visits'] else 'CONTINUE'} {token}"
    if booking.state == "confirmation":
        return {"1": f"CONFIRM {token}", "2": f"TIMES {token}", "3": f"TYPE {token}"}.get(
            number, command
        )
    if booking.state in ("source", "type", "slots"):
        if number.isdigit():
            return f"{token}:{number}"
        if command in ("MORE", "TYPE", "CLINICIANS"):
            return f"{command} {token}"
        if booking.state == "slots" and command.startswith("DATE "):
            return f"{command} {token}"
    return command


def process_action(session: Session, actor: WhatsAppActor) -> None:
    """Apply one authenticated inbound message within the callback transaction."""
    patient = PatientRepository(session, actor.clinic_id).get(actor.patient_id, lock=True)
    if patient is None or patient.status != "active":
        return
    require_patient(session, actor, actor.clinic_id, actor.patient_id)
    messages = MessagingRepository(session, actor.clinic_id)
    contact = messages.contact_for_patient(actor.patient_id, lock=True)
    incoming = messages.message(actor.message_id)
    if contact is None or incoming is None or incoming.contact_id != contact.id:
        return
    now = datetime.now(UTC)
    command = incoming.body.strip().upper().replace("\ufe0f", "").replace("\u20e3", "")
    booking = WhatsAppBookingRepository(session, actor.clinic_id).current(
        contact.id, actor.account_key
    )
    if _saved_result_command(session, actor, contact, command, now):
        return
    if booking is not None and booking.expires_at <= now:
        booking.state = "expired"
        session.flush()
        booking = None
    if booking is not None and _matches_current_prompt(session, actor, contact, booking):
        command = _quoted_command(booking, command)
    if command in ("STOP", "STAFF", "TALK TO RECEPTION"):
        state: Literal["stopped", "needs_staff"] = "stopped" if command == "STOP" else "needs_staff"
        transition(session, actor.clinic_id, contact, actor, state)
        queue_reply(
            session,
            actor,
            "Booking stopped. Your appointments are unchanged." if state == "stopped" else _HANDOFF,
        )
        return
    if contact.automation_state != "active":
        _paused_command(session, actor, contact, booking, command, now)
        return
    if (
        booking is not None
        and booking.state == "visits"
        and _visit_command(session, actor, contact, booking, command, now)
    ):
        return
    if booking is not None and booking.state in ("source", "type", "slots", "confirmation"):
        try:
            if _choice_command(session, actor, contact, booking, command, now):
                return
        except AppointmentFieldError:
            previous = booking.acknowledged_visits
            booking.state = "stopped"
            session.flush()
            start_booking(
                session,
                actor,
                contact,
                now,
                previous,
                "Those choices changed. Please review again.",
            )
            return
    if command == "BOOK" or command == "START OVER":
        if booking is None or command == "START OVER":
            if booking is not None:
                booking.state = "stopped"
                session.flush()
            start_booking(session, actor, contact, now)
        else:
            rotate_menu(booking, now)
            resume_menu(session, actor, booking)
    elif (
        command.startswith(("CONFIRM", "MORE", "ANOTHER", "BOOK ", "DATE ", "TYPE ", "CLINICIANS "))
        or command.isdigit()
        or re.fullmatch(r"[A-Z0-9]+:\d+", command)
    ):
        queue_reply(
            session,
            actor,
            "That choice is invalid. Reply to the latest message or send STAFF for help.",
        )
    elif command in ("HI", "HELLO", "HEY"):
        queue_reply(
            session,
            actor,
            "Welcome. Reply BOOK to choose an appointment or STAFF for reception.",
            kind="menu",
            standalone_version=contact.automation_version,
        )
    elif command == "HELP":
        queue_reply(
            session,
            actor,
            "Reply BOOK to book, STAFF for reception, or STOP to pause booking.",
            kind="menu",
            standalone_version=contact.automation_version,
        )
    elif booking is not None and command not in ("THANKS", "THANK YOU"):
        transition(session, actor.clinic_id, contact, actor, "needs_staff")
        queue_reply(session, actor, _HANDOFF)


def _saved_result_command(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    command: str,
    now: datetime,
) -> bool:
    """Answer with a booking already made. False when nothing was answered."""
    bookings = WhatsAppBookingRepository(session, actor.clinic_id)
    if command == "STATUS" or command.startswith("CONFIRM "):
        menu_token = None if command == "STATUS" else command[8:].strip()
        saved = bookings.latest_booked(contact.id, actor.account_key, menu_token)
        if saved is not None:
            queue_reply(
                session,
                actor,
                result_text(session, actor, saved, now),
                booking=saved,
                kind="result",
            )
            return True
        if command == "STATUS":
            queue_reply(
                session, actor, "No booking result is available. Reply STAFF for reception."
            )
            return True
    if command == "1" and actor.quoted_stanza_id is not None:
        saved = bookings.latest_booked(contact.id, actor.account_key)
        if saved is not None and _matches_booked_confirmation(session, actor, contact, saved):
            queue_reply(
                session,
                actor,
                result_text(session, actor, saved, now),
                booking=saved,
                kind="result",
            )
            return True
    return False


def _paused_command(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession | None,
    command: str,
    now: datetime,
) -> None:
    """Booking is stopped or with reception: only BOOK and its challenge are answered."""
    if command == "BOOK":
        if booking is None or booking.state != "resume_challenge":
            booking = new_session(session, actor, contact, "resume_challenge", now)
        queue_reply(
            session,
            actor,
            "To resume booking, reply to this message with 1\ufe0f\u20e3 within 15 minutes.",
            booking=booking,
            kind="resume_challenge",
        )
    elif command.startswith("BOOK "):
        if (
            booking is not None
            and booking.state == "resume_challenge"
            and command == f"BOOK {booking.menu_token}"
            and booking.automation_version == contact.automation_version
        ):
            transition(session, actor.clinic_id, contact, actor, "active")
            start_booking(session, actor, contact, now)
        else:
            queue_reply(session, actor, "That reply is no longer valid. Send BOOK to start again.")


def _choice_command(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
    command: str,
    now: datetime,
) -> bool:
    if command in ("BOOK", "START OVER", "HELP", "STOP", "STAFF", "TALK TO RECEPTION"):
        return False
    if booking.state == "confirmation":
        return _confirmation_command(session, actor, contact, booking, command, now)
    if booking.state == "slots" and command.startswith("DATE "):
        _date_command(session, actor, booking, command, now)
        return True
    if booking.state == "slots" and command == f"CLINICIANS {booking.menu_token}":
        rotate_menu(booking, now)
        offer_clinicians(session, actor, booking)
        return True
    if command == f"TYPE {booking.menu_token}":
        rotate_menu(booking, now)
        offer_types(session, actor, booking)
        return True
    if (
        command.startswith("MORE ")
        and command == f"MORE {booking.menu_token}"
        and _refresh_changed_menu(session, actor, booking, now)
    ):
        return True
    if booking.state == "source":
        if source_entries(session, actor) != booking.choices["entries"]:
            rotate_menu(booking, now)
            show_source(session, actor, booking, "Your booking options changed.")
            return True
    parsed, selected = parse_menu_command(command, booking.menu_token, booking.choices["count"])
    if parsed == "invalid":
        queue_reply(
            session,
            actor,
            "That choice is invalid. Reply to the latest message or send STAFF for help.",
        )
        return True
    if parsed == "more":
        next_cursor = booking.choices["next_cursor"]
        if next_cursor >= len(booking.choices["entries"]):
            queue_reply(session, actor, "There are no more choices. Reply BOOK or STAFF.")
        else:
            entries, title = booking.choices["entries"], booking.choices["title"]
            rotate_menu(booking, now)
            show_options(session, actor, booking, entries, title, next_cursor)
        return True
    if parsed != "select" or selected is None:
        return False
    choice = booking.choices["entries"][booking.choices["cursor"] + selected]
    _apply_choice(session, actor, contact, booking, choice, now)
    return True


def _confirmation_command(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
    command: str,
    now: datetime,
) -> bool:
    if command == f"TYPE {booking.menu_token}":
        rotate_menu(booking, now)
        offer_types(session, actor, booking)
        return True
    if command == f"TIMES {booking.menu_token}":
        booking.clinician_user_id = None
        booking.selected_date = None
        rotate_menu(booking, now)
        offer_slots(session, actor, booking, now)
        return True
    if command.startswith("CONFIRM"):
        if command == f"CONFIRM {booking.menu_token}":
            _confirm(session, actor, contact, booking, now)
        else:
            queue_reply(
                session, actor, "That confirmation is invalid. Send BOOK or STAFF for help."
            )
        return True
    return False


def _date_command(
    session: Session,
    actor: WhatsAppActor,
    booking: WhatsAppBookingSession,
    command: str,
    now: datetime,
) -> None:
    parts = command.split()
    clinic = ClinicDayRepository(session, actor.clinic_id).get_clinic()
    try:
        if len(parts) != 3 or parts[2] != booking.menu_token or clinic is None:
            raise ValueError
        chosen = date.fromisoformat(parts[1])
        today = now.astimezone(ZoneInfo(clinic.timezone)).date()
        if not today <= chosen <= today + timedelta(days=365):
            raise ValueError
    except ValueError:
        queue_reply(session, actor, "That date or reply is invalid. Send BOOK or STAFF for help.")
        return
    booking.selected_date = chosen
    rotate_menu(booking, now)
    offer_slots(session, actor, booking, now, chosen, booking.clinician_user_id)


def _refresh_changed_menu(
    session: Session,
    actor: WhatsAppActor,
    booking: WhatsAppBookingSession,
    now: datetime,
) -> bool:
    """Show the menu again if its options changed. False when they are the same."""
    entries = booking.choices["entries"]
    if booking.state == "type":
        current = all_types(session, actor) + [{"id": "unsure", "label": "Not sure what to book"}]
    elif booking.state == "slots" and booking.choices["title"] == CLINICIAN_TITLE:
        current = [
            {"id": "any", "label": "Any available clinician"},
            *all_clinicians(session, actor),
        ]
    elif booking.state == "slots" and booking.choices["title"] == DATE_TITLE:
        current = entries
    elif booking.state == "slots":
        current = slot_entries(
            session, actor, booking, now, booking.selected_date, booking.clinician_user_id
        )
    else:
        current = entries
    if current != entries:
        rotate_menu(booking, now)
        if booking.state == "type":
            offer_types(session, actor, booking)
        elif booking.choices["title"] == CLINICIAN_TITLE:
            show_options(session, actor, booking, current, CLINICIAN_TITLE, 0)
        else:
            offer_slots(
                session, actor, booking, now, booking.selected_date, booking.clinician_user_id
            )
        return True
    return False


def _apply_choice(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
    choice: dict[str, str],
    now: datetime,
) -> None:
    if booking.state == "source":
        booking.follow_up_id = UUID(choice["id"]) if choice.get("kind") == "follow-up" else None
        booking.recall_id = UUID(choice["id"]) if choice.get("kind") == "recall" else None
        rotate_menu(booking, now)
        offer_types(session, actor, booking)
    elif booking.state == "type":
        if choice["id"] == "unsure":
            transition(session, actor.clinic_id, contact, actor, "needs_staff")
            queue_reply(session, actor, _HANDOFF)
        else:
            booking.appointment_type_id = UUID(choice["id"])
            booking.selected_date = None
            booking.clinician_user_id = None
            rotate_menu(booking, now)
            offer_dates(session, actor, booking, now)
    elif booking.choices["title"] == DATE_TITLE:
        selected = choice["id"]
        booking.selected_date = None if selected == "earliest" else date.fromisoformat(selected)
        today = now.astimezone(booking_zone(session, actor)).date()
        if (
            booking.selected_date is not None
            and not today <= booking.selected_date <= today + timedelta(days=6)
        ):
            rotate_menu(booking, now)
            offer_dates(session, actor, booking, now)
            return
        rotate_menu(booking, now)
        offer_clinicians(session, actor, booking)
    elif booking.choices["title"] == CLINICIAN_TITLE:
        if choice["id"] != "any" and choice not in all_clinicians(session, actor):
            rotate_menu(booking, now)
            offer_clinicians(session, actor, booking)
            return
        booking.clinician_user_id = None if choice["id"] == "any" else UUID(choice["id"])
        rotate_menu(booking, now)
        offer_slots(session, actor, booking, now, booking.selected_date, booking.clinician_user_id)
    else:
        booking.clinician_user_id = UUID(choice["id"])
        booking.state = "confirmation"
        booking.choices = {"selected": choice}
        rotate_menu(booking, now)
        queue_confirmation(session, actor, booking)


def _visit_command(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
    command: str,
    now: datetime,
) -> bool:
    if not command.startswith(("MORE", "ANOTHER", "CONTINUE")):
        return False
    expected = booking.choices["visits"]
    if visit_snapshot(session, actor, now) != expected:
        booking.state = "stopped"
        session.flush()
        start_booking(session, actor, contact, now, expected)
        return True
    token = booking.menu_token
    display = booking.choices["display"]
    if command == f"MORE {token}" and booking.choices["next_cursor"] < len(display):
        booking.choices = {
            "visits": expected,
            "display": display,
            "cursor": booking.choices["next_cursor"],
        }
        rotate_menu(booking, now)
        show_visits(session, actor, booking)
    elif booking.choices["next_cursor"] == len(display) and (
        (command == f"ANOTHER {token}" and expected)
        or (command == f"CONTINUE {token}" and not expected)
    ):
        booking.acknowledged_visits = expected
        rotate_menu(booking, now)
        show_source(session, actor, booking)
    else:
        queue_reply(
            session,
            actor,
            "That choice is not available. Reply BOOK to resume or STAFF for reception.",
        )
    return True


def _confirm(
    session: Session,
    actor: WhatsAppActor,
    contact: MessagingContact,
    booking: WhatsAppBookingSession,
    now: datetime,
) -> None:
    if booking.automation_version != contact.automation_version or booking.expires_at <= now:
        queue_reply(session, actor, "That confirmation expired. Reply START OVER or STAFF.")
        return
    if visit_snapshot(session, actor, now) != booking.acknowledged_visits:
        booking.state = "stopped"
        session.flush()
        start_booking(
            session,
            actor,
            contact,
            now,
            booking.acknowledged_visits,
            "Your appointments changed. Please review them again.",
        )
        return
    choice = booking.choices["selected"]
    if booking.appointment_type_id is None or booking.clinician_user_id is None:
        raise RuntimeError("booking choice is missing")
    starts = datetime.fromisoformat(choice["start"])
    try:
        with session.begin_nested():
            available = find_availability(
                session,
                actor.clinic_id,
                booking.clinician_user_id,
                booking.appointment_type_id,
                starts.date(),
                now,
            )
            if not any(
                slot.starts_at == starts and slot.ends_at.isoformat() == choice["end"]
                for slot in available.slots
            ):
                raise SlotTakenError
            args = (session, actor.clinic_id, actor)
            if booking.follow_up_id is not None:
                visit = book_follow_up(
                    *args,
                    booking.follow_up_id,
                    booking.clinician_user_id,
                    booking.appointment_type_id,
                    starts,
                    now,
                )
            elif booking.recall_id is not None:
                visit = book_recall(
                    *args,
                    booking.recall_id,
                    booking.clinician_user_id,
                    booking.appointment_type_id,
                    starts,
                    now,
                )
            else:
                visit = book_appointment(
                    *args,
                    actor.patient_id,
                    booking.clinician_user_id,
                    booking.appointment_type_id,
                    starts,
                    now,
                )
    except (
        AppointmentFieldError,
        PatientBusyError,
        SlotTakenError,
        FollowUpInvalidStatusError,
        FollowUpNotFoundError,
        RecallInvalidStatusError,
        RecallNotFoundError,
        IntegrityError,
    ):
        booking.state = "stopped"
        session.flush()
        start_booking(
            session,
            actor,
            contact,
            now,
            booking.acknowledged_visits,
            "That time is no longer available. Please choose again or contact reception.",
        )
        return
    booking.booked_appointment_id = visit.id
    booking.state = "booked"
    session.flush()
    queue_reply(
        session, actor, result_text(session, actor, booking, now), booking=booking, kind="result"
    )
