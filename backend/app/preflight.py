import sqlite3
from pathlib import Path

from backend.app.phones import normalize_phone
from backend.app.services.common import DomainError


def check_local_sqlite(database_path: Path) -> list[dict[str, int | str]]:
    """Report rows incompatible with E.164/uniqueness without changing the file."""
    uri = f"{database_path.resolve().as_uri()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        if "students" not in tables:
            return []
        rows = connection.execute(
            "SELECT id, phone FROM students ORDER BY id"
        ).fetchall()

    issues: list[dict[str, int | str]] = []
    normalized_owners: dict[str, int] = {}
    for student_id, phone in rows:
        if not phone or not str(phone).strip():
            issues.append({"studentId": student_id, "kind": "missing_phone"})
            continue
        try:
            normalized = normalize_phone(str(phone))
        except DomainError:
            issues.append({"studentId": student_id, "kind": "invalid_phone"})
            continue
        owner_id = normalized_owners.get(normalized)
        if owner_id is not None:
            issues.append({"studentId": student_id, "kind": "duplicate_phone_e164"})
        else:
            normalized_owners[normalized] = student_id
    return issues
