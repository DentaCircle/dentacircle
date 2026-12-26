"""Reads and writes for one clinic's lab work. Every query filters by that clinic."""

from collections.abc import Collection
from typing import Any, cast
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from dentacircle.core.tenancy import scoped_select
from dentacircle.models.lab_work import LabWork
from dentacircle.models.patient import Patient


class LabWorkRepository:
    def __init__(self, session: Session, clinic_id: UUID) -> None:
        self._session = session
        self._clinic_id = clinic_id

    def add(self, lab_work: LabWork) -> None:
        lab_work.clinic_id = self._clinic_id
        self._session.add(lab_work)

    def patient_id_for(self, lab_work_id: UUID) -> UUID | None:
        """The patient's id only, so no row is cached before the caller locks it."""
        return self._session.scalar(
            select(LabWork.patient_id).where(
                LabWork.clinic_id == self._clinic_id, LabWork.id == lab_work_id
            )
        )

    def get(self, lab_work_id: UUID, *, lock: bool = False) -> LabWork | None:
        """This clinic's lab item, or none. Other clinics are not found."""
        statement = scoped_select(LabWork, self._clinic_id).where(LabWork.id == lab_work_id)
        if lock:
            statement = statement.with_for_update().execution_options(populate_existing=True)
        return cast(LabWork | None, self._session.scalar(statement))

    def get_for_patient(self, lab_work_id: UUID, patient_id: UUID) -> LabWork | None:
        """This clinic's lab item for this patient, or none. Status does not matter."""
        statement = scoped_select(LabWork, self._clinic_id).where(
            LabWork.id == lab_work_id,
            LabWork.patient_id == patient_id,
        )
        return cast(LabWork | None, self._session.scalar(statement))

    def get_with_patient(self, lab_work_id: UUID) -> tuple[LabWork, Patient] | None:
        statement = self._joined().where(LabWork.id == lab_work_id)
        found = self._session.execute(statement).one_or_none()
        if found is None:
            return None
        lab_work, patient = found
        return lab_work, patient

    def list_for_patient(
        self, patient_id: UUID, page: int, page_size: int
    ) -> tuple[list[tuple[LabWork, Patient]], int]:
        """Newest first: created_at, then id. Every status."""
        where = [LabWork.clinic_id == self._clinic_id, LabWork.patient_id == patient_id]
        total = self._session.scalar(select(func.count()).select_from(LabWork).where(*where))
        statement = (
            self._joined()
            .where(LabWork.patient_id == patient_id)
            .order_by(LabWork.created_at.desc(), LabWork.id.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = self._session.execute(statement).all()
        return [(lab_work, patient) for lab_work, patient in rows], int(total or 0)

    def list_for_clinic(
        self,
        statuses: Collection[str],
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[LabWork, Patient]], int]:
        """Expected date ascending, empty dates last, then the oldest created item."""
        where = [
            LabWork.clinic_id == self._clinic_id,
            LabWork.status.in_(tuple(statuses)),
        ]
        total = self._session.scalar(select(func.count()).select_from(LabWork).where(*where))
        statement = (
            self._joined()
            .where(LabWork.status.in_(tuple(statuses)))
            .order_by(
                LabWork.expected_on.asc().nulls_last(),
                LabWork.created_at.asc(),
                LabWork.id.asc(),
            )
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        rows = self._session.execute(statement).all()
        return [(lab_work, patient) for lab_work, patient in rows], int(total or 0)

    def _joined(self) -> Any:
        return (
            select(LabWork, Patient)
            .join(
                Patient,
                (Patient.id == LabWork.patient_id) & (Patient.clinic_id == LabWork.clinic_id),
            )
            .where(LabWork.clinic_id == self._clinic_id)
        )
