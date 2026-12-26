"""Lock a patient row without flushing a pending timeline insert.

Every write for a patient that locks more than one row takes the locks in this order, so that two
requests for one patient wait for each other instead of deadlocking:

1. the patient
2. the visit
3. the follow-up, recall, lab work or care items
4. the stock batches

A timeline insert needs a share lock on the patient, so a write that locks a visit or a
care item and then adds a timeline step must lock the patient first.
"""

from uuid import UUID

from sqlalchemy.orm import Session

from dentacircle.models.patient import Patient
from dentacircle.repositories.patient_repository import PatientRepository


def lock_patient(session: Session, clinic_id: UUID, patient_id: UUID) -> Patient:
    """Take a row lock without flushing pending timeline rows that reference the patient."""
    with session.no_autoflush:
        patient = PatientRepository(session, clinic_id).get(patient_id, lock=True)
    if patient is None:
        raise RuntimeError("visit points at a missing patient")
    return patient
