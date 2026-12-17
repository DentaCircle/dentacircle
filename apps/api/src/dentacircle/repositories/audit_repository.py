"""Append and read audit rows for one clinic. There is no update or delete."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, tuple_
from sqlalchemy.orm import Session

from dentacircle.core.tenancy import scoped_select
from dentacircle.models.app_user import AppUser
from dentacircle.models.audit_event import AuditEvent


class AuditRepository:
    def __init__(self, session: Session, clinic_id: UUID) -> None:
        self._session = session
        self._clinic_id = clinic_id

    def add(self, event: AuditEvent) -> None:
        event.clinic_id = self._clinic_id
        self._session.add(event)

    def list_for_entity(self, entity_type: str, entity_id: UUID) -> list[AuditEvent]:
        statement = (
            scoped_select(AuditEvent, self._clinic_id)
            .where(AuditEvent.entity_type == entity_type, AuditEvent.entity_id == entity_id)
            .order_by(AuditEvent.occurred_at, AuditEvent.id)
        )
        return list(self._session.scalars(statement))

    def list_for_clinic(
        self,
        start: datetime,
        end: datetime,
        entity_type: str | None,
        action: str | None,
        after: tuple[datetime, UUID] | None,
        limit: int,
    ) -> list[tuple[AuditEvent, str | None]]:
        """Rows with start <= occurred_at < end, newest first, with the staff actor's name.

        `after` is the (occurred_at, id) of the last row already returned.
        """
        statement = (
            scoped_select(AuditEvent, self._clinic_id)
            .add_columns(AppUser.full_name)
            .outerjoin(
                AppUser,
                and_(
                    AppUser.clinic_id == AuditEvent.clinic_id,
                    AppUser.id == AuditEvent.actor_user_id,
                ),
            )
            .where(AuditEvent.occurred_at >= start, AuditEvent.occurred_at < end)
        )
        if entity_type is not None:
            statement = statement.where(AuditEvent.entity_type == entity_type)
        if action is not None:
            statement = statement.where(AuditEvent.action == action)
        if after is not None:
            statement = statement.where(
                tuple_(AuditEvent.occurred_at, AuditEvent.id) < tuple_(after[0], after[1])
            )
        statement = statement.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(
            limit
        )
        return [(event, name) for event, name in self._session.execute(statement).all()]
