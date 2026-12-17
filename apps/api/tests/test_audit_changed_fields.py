"""Audit changed_fields hold field names from a known list, never values.

The session-wide guard in conftest.py fails any test whose code writes an audit row with
an unknown entry. These tests check the guard itself and keep the known list honest.
"""

import ast
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from sqlalchemy.orm import Session

import dentacircle.models  # noqa: F401  (registers every table)
from dentacircle.core.database import Base
from dentacircle.domain.inventory import (
    BATCH_AUDIT_FIELDS,
    CATEGORY_AUDIT_FIELDS,
    ITEM_AUDIT_FIELDS,
)
from dentacircle.domain.patient import PATIENT_AUDIT_FIELDS
from dentacircle.models.audit_event import AuditEvent
from dentacircle.services.provisioning_service import get_or_create_clinic
from tests.audit_field_guard import (
    AUDIT_FIELD_NAMES,
    UnknownAuditFieldError,
    check_changed_fields,
)
from tests.test_migrations import _config

SOURCE = Path(__file__).resolve().parents[1] / "src" / "dentacircle"


def _literal_changed_fields() -> set[str]:
    """Every string written inside a `changed_fields=[...]` or `changed.append(...)`."""
    found: set[str] = set()
    for path in sorted(SOURCE.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.keyword) and node.arg == "changed_fields":
                if isinstance(node.value, ast.List):
                    found |= {
                        item.value for item in node.value.elts if isinstance(item, ast.Constant)
                    }
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "changed" for target in node.targets
            ):
                if isinstance(node.value, ast.List):
                    found |= {
                        item.value for item in node.value.elts if isinstance(item, ast.Constant)
                    }
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "append"
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "changed"
            ):
                found |= {item.value for item in node.args if isinstance(item, ast.Constant)}
    return found


def test_every_known_name_is_a_column() -> None:
    columns = {column.name for table in Base.metadata.tables.values() for column in table.columns}
    assert AUDIT_FIELD_NAMES <= columns


def test_every_literal_the_services_write_is_known() -> None:
    literals = _literal_changed_fields()
    assert len(literals) > 10
    assert literals <= AUDIT_FIELD_NAMES


def test_every_computed_field_list_is_known() -> None:
    computed = (
        set(PATIENT_AUDIT_FIELDS)
        | set(CATEGORY_AUDIT_FIELDS)
        | set(ITEM_AUDIT_FIELDS)
        | set(BATCH_AUDIT_FIELDS)
    )
    assert computed <= AUDIT_FIELD_NAMES


def test_a_value_is_refused_without_being_echoed() -> None:
    with pytest.raises(UnknownAuditFieldError) as caught:
        check_changed_fields(["status", "Sample Ada 9000000001"])
    assert "Sample Ada" not in str(caught.value)
    assert "9000000001" not in str(caught.value)
    check_changed_fields(["status", "phone"])
    check_changed_fields(None)


@pytest.fixture
def migrated(throwaway_database_url: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATABASE_URL", throwaway_database_url)
    command.upgrade(_config(), "head")


def test_the_guard_stops_a_value_reaching_the_database(migrated: None, db_session: Session) -> None:
    clinic = get_or_create_clinic(db_session, "Synthetic Guard Clinic")
    db_session.add(
        AuditEvent(
            id=uuid4(),
            clinic_id=clinic.id,
            actor_user_id=None,
            actor_kind="staff",
            entity_type="patient",
            entity_id=uuid4(),
            action="update",
            changed_fields=["9000000001"],
        )
    )
    with pytest.raises(UnknownAuditFieldError):
        db_session.flush()
