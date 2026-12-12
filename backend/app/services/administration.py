from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import aliased

from backend.app.db_context import Actor
from backend.app.phones import normalize_phone
from backend.app.services import accounts
from backend.app.services import groups as group_service
from backend.app.services import students as student_service
from backend.app.services.audit import write_event
from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    as_local,
    clean_required,
    normalize_name,
    now_local,
    to_iso,
)
from backend.app.tables import (
    absences,
    groups,
    recoveries,
    recovery_entitlements,
    sessions,
    students,
)


def _require_admin(actor: Actor) -> None:
    if actor.role != "administrator" or not actor.active:
        raise DomainError("Esta corrección requiere una cuenta Administradora.", 403)


def correct_student_profile(
    engine: Engine, student_id: int, name: str, phone: str, actor: Actor, reason: str
) -> dict:
    _require_admin(actor)
    clean_reason = clean_required(reason, "El motivo")
    clean_name = clean_required(name, "El nombre")
    normalized_name = normalize_name(clean_name)
    normalized_phone = normalize_phone(phone)
    with MUTATION_LOCK, engine.begin() as connection:
        current = (
            connection.execute(
                select(students.c.id, students.c.name, students.c.phone).where(
                    students.c.id == student_id
                )
            )
            .mappings()
            .first()
        )
        if not current:
            raise DomainError("No se encontró el alumno.", 404)
        before = {
            "id": current.id,
            "name": current.name,
            "phone": current.phone,
        }
        try:
            connection.execute(
                update(students)
                .where(students.c.id == student_id)
                .values(
                    name=clean_name,
                    normalized_name=normalized_name,
                    phone=normalized_phone,
                )
            )
        except IntegrityError as exc:
            raise DomainError("Ya existe un alumno con ese teléfono.", 409) from exc
        after = {
            "id": current.id,
            "name": clean_name,
            "phone": normalized_phone,
        }
        write_event(
            connection,
            actor,
            action="student_profile_corrected",
            entity_type="student",
            entity_id=student_id,
            reason=clean_reason,
            before=before,
            after=after,
        )
    return {"id": student_id, "name": clean_name, "phone": normalized_phone}


def correct_group(
    engine: Engine, group_id: int, payload: dict, actor: Actor, reason: str
) -> dict:
    _require_admin(actor)
    return group_service.update_group(
        engine, group_id, payload, audit_actor=actor, audit_reason=reason
    )


def correction_records(engine: Engine, actor: Actor) -> dict:
    _require_admin(actor)
    with engine.connect() as connection:
        absence_rows = (
            connection.execute(
                select(
                    absences.c.id,
                    absences.c.student_id,
                    students.c.name.label("student_name"),
                    absences.c.session_id,
                    sessions.c.starts_at.label("session_starts_at"),
                    sessions.c.duration_minutes,
                    sessions.c.class_type,
                    groups.c.name.label("group_name"),
                    recovery_entitlements.c.status.label("entitlement_status"),
                    recovery_entitlements.c.expires_on,
                )
                .select_from(
                    absences.join(students, students.c.id == absences.c.student_id)
                    .join(sessions, sessions.c.id == absences.c.session_id)
                    .join(groups, groups.c.id == sessions.c.group_id)
                    .join(
                        recovery_entitlements,
                        recovery_entitlements.c.absence_id == absences.c.id,
                    )
                    .outerjoin(recoveries, recoveries.c.absence_id == absences.c.id)
                )
                .where(
                    absences.c.status == "accepted",
                    recovery_entitlements.c.status.in_(("available", "expired")),
                    recoveries.c.id.is_(None),
                )
                .order_by(sessions.c.starts_at, students.c.name)
            )
            .mappings()
            .all()
        )
        origin_sessions = aliased(sessions)
        destination_sessions = aliased(sessions)
        destination_groups = aliased(groups)
        recovery_rows = (
            connection.execute(
                select(
                    recoveries.c.id,
                    recoveries.c.absence_id,
                    recoveries.c.session_id,
                    students.c.id.label("student_id"),
                    students.c.name.label("student_name"),
                    destination_sessions.c.starts_at.label("session_starts_at"),
                    destination_sessions.c.duration_minutes,
                    destination_sessions.c.class_type,
                    destination_groups.c.name.label("group_name"),
                    origin_sessions.c.starts_at.label("origin_starts_at"),
                    origin_sessions.c.duration_minutes.label("origin_duration"),
                    origin_sessions.c.class_type.label("origin_class_type"),
                    recovery_entitlements.c.expires_on,
                )
                .select_from(
                    recoveries.join(absences, absences.c.id == recoveries.c.absence_id)
                    .join(students, students.c.id == absences.c.student_id)
                    .join(
                        recovery_entitlements,
                        recovery_entitlements.c.id == recoveries.c.entitlement_id,
                    )
                    .join(
                        origin_sessions,
                        origin_sessions.c.id == absences.c.session_id,
                    )
                    .join(
                        destination_sessions,
                        destination_sessions.c.id == recoveries.c.session_id,
                    )
                    .join(
                        destination_groups,
                        destination_groups.c.id == destination_sessions.c.group_id,
                    )
                )
                .where(
                    recoveries.c.status == "confirmed",
                    recovery_entitlements.c.status == "consumed",
                    destination_sessions.c.enabled.is_(True),
                    destination_groups.c.active.is_(True),
                )
                .order_by(destination_sessions.c.starts_at, students.c.name)
            )
            .mappings()
            .all()
        )

    current_time = now_local()
    movable_recoveries = []
    for row in recovery_rows:
        if as_local(row.session_starts_at) <= current_time:
            continue
        movable_recoveries.append(
            {
                "id": row.id,
                "absenceId": row.absence_id,
                "studentId": row.student_id,
                "studentName": row.student_name,
                "sessionId": row.session_id,
                "sessionStartsAt": to_iso(row.session_starts_at),
                "durationMinutes": row.duration_minutes,
                "classType": row.class_type,
                "groupName": row.group_name,
                "originStartsAt": to_iso(row.origin_starts_at),
                "originDurationMinutes": row.origin_duration,
                "originClassType": row.origin_class_type,
                "deadline": row.expires_on.isoformat(),
            }
        )

    return {
        "absences": [
            {
                "id": row.id,
                "studentId": row.student_id,
                "studentName": row.student_name,
                "sessionId": row.session_id,
                "sessionStartsAt": to_iso(row.session_starts_at),
                "durationMinutes": row.duration_minutes,
                "classType": row.class_type,
                "groupName": row.group_name,
                "entitlementStatus": row.entitlement_status,
                "deadline": row.expires_on.isoformat(),
            }
            for row in absence_rows
        ],
        "recoveries": movable_recoveries,
    }


def deactivate_student_access(
    engine: Engine, student_id: int, actor: Actor, reason: str
) -> str | None:
    _require_admin(actor)
    clean_reason = clean_required(reason, "El motivo")
    with MUTATION_LOCK, engine.begin() as connection:
        auth_user_id = accounts.deactivate_account_in_connection(connection, student_id)
        student_service.deactivate_student_in_connection(
            connection, student_id, actor, clean_reason
        )
    return auth_user_id
