"""Clinic-scoped queries used by the patient booking dialogue."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from dentacircle.domain.whatsapp_booking import ACTIVE_STATES
from dentacircle.models.app_user import AppUser
from dentacircle.models.appointment_type import AppointmentType
from dentacircle.models.follow_up import FollowUp
from dentacircle.models.messaging import Message
from dentacircle.models.recall import Recall
from dentacircle.models.user_role import UserRole
from dentacircle.models.whatsapp_booking_session import WhatsAppBookingSession


class WhatsAppBookingRepository:
    def __init__(self, session: Session, clinic_id: UUID) -> None:
        self.session = session
        self.clinic_id = clinic_id

    def current(self, contact_id: UUID, account_key: str) -> WhatsAppBookingSession | None:
        """The contact's booking in progress, locked."""
        return self.session.scalar(
            select(WhatsAppBookingSession)
            .where(
                WhatsAppBookingSession.clinic_id == self.clinic_id,
                WhatsAppBookingSession.contact_id == contact_id,
                WhatsAppBookingSession.account_key == account_key,
                WhatsAppBookingSession.state.in_(ACTIVE_STATES),
            )
            .with_for_update()
        )

    def latest_booked(
        self, contact_id: UUID, account_key: str, menu_token: str | None = None
    ) -> WhatsAppBookingSession | None:
        query = select(WhatsAppBookingSession).where(
            WhatsAppBookingSession.clinic_id == self.clinic_id,
            WhatsAppBookingSession.contact_id == contact_id,
            WhatsAppBookingSession.account_key == account_key,
            WhatsAppBookingSession.state == "booked",
        )
        if menu_token is not None:
            query = query.where(WhatsAppBookingSession.menu_token == menu_token)
        return self.session.scalar(
            query.order_by(WhatsAppBookingSession.created_at.desc()).limit(1)
        )

    def for_reply(
        self, booking_id: UUID, contact_id: UUID, account_key: str
    ) -> WhatsAppBookingSession | None:
        """The booking a queued reply belongs to, locked. The caller locks the contact first."""
        return self.session.scalar(
            select(WhatsAppBookingSession)
            .where(
                WhatsAppBookingSession.clinic_id == self.clinic_id,
                WhatsAppBookingSession.id == booking_id,
                WhatsAppBookingSession.contact_id == contact_id,
                WhatsAppBookingSession.account_key == account_key,
            )
            .with_for_update()
        )

    def stop_active(self, contact_id: UUID, at: datetime) -> None:
        """Stop every booking in progress for this contact, on any account."""
        self.session.execute(
            update(WhatsAppBookingSession)
            .where(
                WhatsAppBookingSession.clinic_id == self.clinic_id,
                WhatsAppBookingSession.contact_id == contact_id,
                WhatsAppBookingSession.state.in_(ACTIVE_STATES),
            )
            .values(state="stopped", updated_at=at)
        )

    def accepted_prompts(
        self,
        booking: WhatsAppBookingSession,
        contact_id: UUID,
        account_key: str,
        kinds: Sequence[str],
    ) -> list[Message]:
        """Sent prompts for the booking's current menu that a patient can quote."""
        return list(
            self.session.scalars(
                select(Message).where(
                    Message.clinic_id == self.clinic_id,
                    Message.contact_id == contact_id,
                    Message.account_key == account_key,
                    Message.origin == "automation",
                    Message.state == "accepted",
                    Message.booking_session_id == booking.id,
                    Message.menu_version == booking.menu_version,
                    Message.automation_version == booking.automation_version,
                    Message.reply_kind.in_(kinds),
                    Message.provider_message_id.is_not(None),
                )
            )
        )

    def sources(self, patient_id: UUID) -> list[tuple[str, UUID, str]]:
        follow_up = self.session.scalar(
            select(FollowUp).where(
                FollowUp.clinic_id == self.clinic_id,
                FollowUp.patient_id == patient_id,
                FollowUp.status.in_(("scheduled", "contacted")),
            )
        )
        recall = self.session.scalar(
            select(Recall).where(
                Recall.clinic_id == self.clinic_id,
                Recall.patient_id == patient_id,
                Recall.status.in_(("scheduled", "contacted")),
            )
        )
        result: list[tuple[str, UUID, str]] = []
        if follow_up is not None:
            result.append(("Follow-up", follow_up.id, follow_up.due_on.isoformat()))
        if recall is not None:
            result.append(("Recall", recall.id, recall.due_on.isoformat()))
        return result

    def type_page(self, after: UUID | None) -> list[AppointmentType]:
        query = select(AppointmentType).where(
            AppointmentType.clinic_id == self.clinic_id, AppointmentType.is_active.is_(True)
        )
        if after is not None:
            query = query.where(AppointmentType.id > after)
        return list(self.session.scalars(query.order_by(AppointmentType.id).limit(5)))

    def clinician_page(self, after: UUID | None) -> list[AppUser]:
        query = (
            select(AppUser)
            .join(
                UserRole,
                (UserRole.user_id == AppUser.id) & (UserRole.clinic_id == AppUser.clinic_id),
            )
            .where(
                AppUser.clinic_id == self.clinic_id,
                AppUser.is_active.is_(True),
                UserRole.clinic_id == self.clinic_id,
                UserRole.role == "clinician",
            )
        )
        if after is not None:
            query = query.where(AppUser.id > after)
        return list(self.session.scalars(query.order_by(AppUser.id).limit(5)))
