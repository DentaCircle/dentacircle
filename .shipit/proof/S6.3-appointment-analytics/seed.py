from datetime import UTC, datetime, timedelta
from uuid import uuid4
from alembic import command
from sqlalchemy import select
from sqlalchemy.orm import Session
from dentacircle.core.database import clear_engine, get_engine
from dentacircle.models.appointment import Appointment
from dentacircle.models.appointment_type import AppointmentType
from dentacircle.services.patient_service import register_patient
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import create_throwaway_database
from tests.test_migrations import _config
import os
import tempfile
URL_FILE = os.path.join(tempfile.gettempdir(), 's63_proof_db_url')
url = create_throwaway_database('postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle')
open(URL_FILE, 'w').write(url)
print(f'Database URL written to {URL_FILE}')
os.environ['DATABASE_URL'] = url
command.upgrade(_config(), 'head')
clear_engine()
with Session(get_engine()) as session:
    clinic = get_or_create_clinic(session, 'Synthetic Clinic')
    user = create_user(session, clinic.id, 'demo@x.test', 'Synthetic Staff', 'synthetic-demo-password', ['clinician'])
    kind = session.scalars(select(AppointmentType).where(AppointmentType.clinic_id == clinic.id)).first()
    assert kind is not None
    people = [register_patient(session, clinic.id, user.id, f'Synthetic Person {i}', '9000000000', None) for i in range(1, 7)]
    now = datetime.now(UTC).replace(hour=4, minute=0, second=0, microsecond=0)
    for i, status in enumerate(['scheduled', 'arrived', 'in_progress', 'completed', 'cancelled', 'no_show']):
        start = now - timedelta(days=i + 1)
        session.add(Appointment(id=uuid4(), clinic_id=clinic.id, patient_id=people[i].id, clinician_user_id=user.id, appointment_type_id=kind.id, starts_at=start, ends_at=start + timedelta(minutes=30), status=status))
    start = now - timedelta(days=45)
    session.add(Appointment(id=uuid4(), clinic_id=clinic.id, patient_id=people[1].id, clinician_user_id=user.id, appointment_type_id=kind.id, starts_at=start, ends_at=start + timedelta(minutes=30), status='completed'))
    session.commit()
