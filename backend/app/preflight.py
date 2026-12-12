import sqlite3
from pathlib import Path

from backend.app.phones import normalize_phone
from backend.app.services.common import DomainError

_LEGACY_RECOVERY_REVISIONS = {
    "0001_initial",
    "0002_group_weekly_schedules",
    "0003_group_session_durations",
    "0004_session_tags",
}


def check_local_sqlite(database_path: Path) -> list[dict[str, int | str]]:
    """Report upgrade blockers without changing the local SQLite file."""
    uri = f"{database_path.resolve().as_uri()}?mode=ro"
    with sqlite3.connect(uri, uri=True) as connection:
        tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        }
        rows = (
            connection.execute("SELECT id, phone FROM students ORDER BY id").fetchall()
            if "students" in tables
            else []
        )
        revision = None
        if "alembic_version" in tables:
            revision_row = connection.execute(
                "SELECT version_num FROM alembic_version LIMIT 1"
            ).fetchone()
            revision = revision_row[0] if revision_row else None
        if revision in _LEGACY_RECOVERY_REVISIONS:
            accepted_absences = connection.execute(
                "SELECT count(*) FROM absences WHERE status = 'accepted'"
            ).fetchone()[0]
            recoveries = connection.execute(
                "SELECT count(*) FROM recoveries"
            ).fetchone()[0]
        else:
            accepted_absences = recoveries = 0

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
    if accepted_absences or recoveries:
        issues.append(
            {
                "kind": "legacy_recovery_history",
                "acceptedAbsences": accepted_absences,
                "recoveries": recoveries,
            }
        )
    return issues
