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
import stat
import tempfile
# Keep the URL in a folder only this user can read, so a shared temp folder is safe.
URL_DIR = os.path.join(tempfile.gettempdir(), f'dentacircle-proof-{os.getuid()}')
os.makedirs(URL_DIR, mode=0o700, exist_ok=True)
info = os.lstat(URL_DIR)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    raise SystemExit(f'{URL_DIR} must be a folder you own with mode 0700')
URL_FILE = os.path.join(URL_DIR, 's63_proof_db_url')
url = create_throwaway_database('postgresql://dentacircle:dentacircle@127.0.0.1:5432/dentacircle')
with open(URL_FILE, 'w') as handle:
    handle.write(url)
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
