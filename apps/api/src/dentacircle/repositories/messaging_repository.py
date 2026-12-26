"""Clinic-scoped messaging reads and writes."""

from uuid import UUID, uuid4

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from dentacircle.integrations.messaging.base import IncomingText
from dentacircle.models.messaging import Message, MessagingContact
from dentacircle.models.patient import Patient


class MessagingRepository:
    def __init__(self, session: Session, clinic_id: UUID) -> None:
        self.session = session
        self.clinic_id = clinic_id

    def contact_for_patient(
        self, patient_id: UUID, *, lock: bool = False
    ) -> MessagingContact | None:
        statement = select(MessagingContact).where(
            MessagingContact.clinic_id == self.clinic_id,
            MessagingContact.patient_id == patient_id,
        )
        if lock:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return self.session.scalar(statement)

    def contact_for_number(self, account: str, number: str) -> MessagingContact | None:
        return self.session.scalar(
            select(MessagingContact).where(
                MessagingContact.clinic_id == self.clinic_id,
                MessagingContact.account_key == account,
                MessagingContact.number == number,
            )
        )

    def contact_for_reply(self, contact_id: UUID, account_key: str) -> MessagingContact | None:
        """The contact a queued reply goes to, locked."""
        return self.session.scalar(
            select(MessagingContact)
            .where(
                MessagingContact.clinic_id == self.clinic_id,
                MessagingContact.id == contact_id,
                MessagingContact.account_key == account_key,
            )
            .with_for_update()
        )

    def message(self, message_id: UUID) -> Message | None:
        return self.session.scalar(
            select(Message).where(Message.clinic_id == self.clinic_id, Message.id == message_id)
        )

    def reply_to(self, message_id: UUID) -> Message | None:
        """The automatic reply this inbound message caused."""
        return self.session.scalar(
            select(Message).where(
                Message.clinic_id == self.clinic_id, Message.caused_by_message_id == message_id
            )
        )

    def by_request(self, request_id: UUID) -> Message | None:
        return self.session.scalar(
            select(Message).where(
                Message.clinic_id == self.clinic_id,
                Message.request_id == request_id,
            )
        )

    def add_contact(self, row: MessagingContact) -> None:
        row.clinic_id = self.clinic_id
        self.session.add(row)

    def add_message(self, row: Message) -> None:
        row.clinic_id = self.clinic_id
        self.session.add(row)

    def add_incoming(self, contact: MessagingContact, event: IncomingText) -> UUID | None:
        statement = (
            insert(Message)
            .values(
                id=uuid4(),
                clinic_id=self.clinic_id,
                contact_id=contact.id,
                account_key=event.account_key,
                direction="inbound",
                origin="provider",
                body=event.body,
                state="received",
                provider_message_id=event.provider_message_id,
                provider_sent_at=event.provider_sent_at,
            )
            .on_conflict_do_nothing(constraint="uq_message_provider_id")
            .returning(Message.id)
        )
        return self.session.scalar(statement)

    def inbound_identity(
        self, message_id: UUID, account_key: str
    ) -> tuple[Message, MessagingContact, Patient] | None:
        row = self.session.execute(
            select(Message, MessagingContact, Patient)
            .join(
                MessagingContact,
                (MessagingContact.id == Message.contact_id)
                & (MessagingContact.clinic_id == Message.clinic_id)
                & (MessagingContact.account_key == Message.account_key),
            )
            .join(
                Patient,
                (Patient.id == MessagingContact.patient_id)
                & (Patient.clinic_id == MessagingContact.clinic_id),
            )
            .where(
                Message.clinic_id == self.clinic_id,
                Message.id == message_id,
                Message.origin == "provider",
                Message.direction == "inbound",
                Message.state == "received",
                Message.account_key == account_key,
                Patient.status == "active",
            )
        ).one_or_none()
        if row is None:
            return None
        message, contact, patient = row
        return message, contact, patient

    def history(self, contact_id: UUID, page: int, page_size: int) -> tuple[list[Message], int]:
        query = select(Message).where(
            Message.clinic_id == self.clinic_id, Message.contact_id == contact_id
        )
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self.session.scalars(
            query.order_by(Message.created_at.desc(), Message.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        return list(rows), total

    def inbox(
        self, page: int, page_size: int
    ) -> tuple[list[tuple[Patient, Message, int, str]], int]:
        ranked = (
            select(
                Message.id.label("message_id"),
                Message.contact_id,
                func.row_number()
                .over(
                    partition_by=Message.contact_id,
                    order_by=(Message.created_at.desc(), Message.id.desc()),
                )
                .label("rank"),
                func.count().over(partition_by=Message.contact_id).label("message_count"),
            )
            .where(Message.clinic_id == self.clinic_id)
            .subquery()
        )
        query = (
            select(Patient, Message, ranked.c.message_count, MessagingContact.automation_state)
            .join(
                MessagingContact,
                (MessagingContact.patient_id == Patient.id)
                & (MessagingContact.clinic_id == Patient.clinic_id),
            )
            .join(ranked, ranked.c.contact_id == MessagingContact.id)
            .join(
                Message, (Message.id == ranked.c.message_id) & (Message.clinic_id == self.clinic_id)
            )
            .where(Patient.clinic_id == self.clinic_id, ranked.c.rank == 1)
        )
        total = self.session.scalar(select(func.count()).select_from(query.subquery())) or 0
        rows = self.session.execute(
            query.order_by(Message.created_at.desc(), Message.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
        return [(patient, message, count, state) for patient, message, count, state in rows], total
