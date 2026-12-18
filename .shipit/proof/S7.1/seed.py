"""Synthetic users for S7.1 proof: one per role. Creates a throwaway database; never touches
the dev one. Needs DATABASE_URL set to reach the local server; it is never printed."""

import os
import stat
import tempfile

from alembic import command
from sqlalchemy.orm import Session

from dentacircle.core.database import clear_engine, get_engine
from dentacircle.services.provisioning_service import create_user, get_or_create_clinic
from tests.support import create_throwaway_database
from tests.test_migrations import _config

PASSWORD = "synthetic-demo-password"
USERS = {
    "admin@x.test": ("Synthetic Admin", ["clinic_admin"]),
    "clinician@x.test": ("Synthetic Clinician", ["clinician"]),
    "reception@x.test": ("Synthetic Reception", ["receptionist"]),
    "stock@x.test": ("Synthetic Stock", ["inventory_admin"]),
}

# Keep the URL in a folder only this user can read, so a shared temp folder is safe.
URL_DIR = os.path.join(tempfile.gettempdir(), f"dentacircle-proof-{os.getuid()}")
os.makedirs(URL_DIR, mode=0o700, exist_ok=True)
info = os.lstat(URL_DIR)
if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077:
    raise SystemExit(f"{URL_DIR} must be a folder you own with mode 0700")
URL_FILE = os.path.join(URL_DIR, "s71_proof_db_url")
url = create_throwaway_database(os.environ["DATABASE_URL"])
with open(URL_FILE, "w") as handle:
    handle.write(url)
print(f"Database URL written to {URL_FILE}")
os.environ["DATABASE_URL"] = url
command.upgrade(_config(), "head")
clear_engine()

with Session(get_engine()) as session:
    clinic = get_or_create_clinic(session, "Synthetic Clinic")
    for email, (name, roles) in USERS.items():
        create_user(session, clinic.id, email, name, PASSWORD, roles)
    session.commit()
