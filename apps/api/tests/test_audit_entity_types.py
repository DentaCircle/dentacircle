"""Every audit_service.record call site uses a listed record type."""

import ast
from pathlib import Path

from dentacircle.domain.audit import AUDIT_ENTITY_TYPES

SOURCE = Path(__file__).resolve().parents[1] / "src" / "dentacircle"


def _record_entity_types() -> list[tuple[str, int, ast.expr | None]]:
    found: list[tuple[str, int, ast.expr | None]] = []
    for path in sorted(SOURCE.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text())):
            if not isinstance(node, ast.Call):
                continue
            name = getattr(node.func, "id", None) or getattr(node.func, "attr", None)
            if name != "record":
                continue
            argument = node.args[3] if len(node.args) > 3 else None
            for keyword in node.keywords:
                if keyword.arg == "entity_type":
                    argument = keyword.value
            found.append((path.name, node.lineno, argument))
    return found


def test_every_record_call_uses_a_listed_literal_type() -> None:
    calls = _record_entity_types()
    assert len(calls) > 30
    for filename, line, argument in calls:
        assert isinstance(argument, ast.Constant), f"{filename}:{line}"
        assert argument.value in AUDIT_ENTITY_TYPES, f"{filename}:{line}"


def test_every_listed_type_is_written_somewhere() -> None:
    used = {
        argument.value
        for _, _, argument in _record_entity_types()
        if isinstance(argument, ast.Constant)
    }
    assert used == set(AUDIT_ENTITY_TYPES)
