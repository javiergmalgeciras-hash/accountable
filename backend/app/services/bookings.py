from datetime import datetime, timedelta

from sqlalchemy import insert, select, update
from sqlalchemy.engine import Connection

from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    add_elapsed,
    as_instant,
    as_local,
    now_local,
    subtract_elapsed,
)
from backend.app.services.sessions import (
    list_student_sessions,
    lock_session_for_change,
    occupancy_for_connection,
)
from backend.app.tables import (
    absences,
    groups,
    recoveries,
    recovery_entitlements,
    recovery_policy,
    session_students,
    sessions,
    students,
)


def expire_recovery_entitlements(engine) -> int:
    today = now_local().date()
    with engine.begin() as connection:
        result = connection.execute(
            update(recovery_entitlements)
            .where(
                recovery_entitlements.c.status == "available",
                recovery_entitlements.c.expires_on < today,
                ~select(recoveries.c.id)
                .where(recoveries.c.entitlement_id == recovery_entitlements.c.id)
                .exists(),
            )
            .values(status="expired")
        )
        return result.rowcount or 0


def register_absence(
    engine, student_id: int, session_id: int, registered_at: datetime | None = None
) -> dict:
    registered_value = registered_at or now_local()
    registered = as_local(registered_value)
    with MUTATION_LOCK, engine.begin() as connection:
        if not lock_session_for_change(connection, session_id):
            raise DomainError("No se encontró la sesión.", 404)
        session_query = select(
            sessions.c.starts_at,
            sessions.c.capacity,
            sessions.c.duration_minutes,
            sessions.c.class_type,
        ).where(sessions.c.id == session_id)
        session = connection.execute(session_query).first()
        if not session:
            raise DomainError("No se encontró la sesión.", 404)
        starts_at = as_local(session.starts_at)
        policy = connection.execute(
            select(
                recovery_policy.c.notice_hours, recovery_policy.c.recovery_days
            ).where(recovery_policy.c.id == 1)
        ).one()
        notice_cutoff = subtract_elapsed(
            session.starts_at, timedelta(hours=policy.notice_hours)
        )
        if as_instant(registered_value) >= as_instant(session.starts_at) or (
            as_instant(registered_value) > as_instant(notice_cutoff)
        ):
            raise DomainError(
                f"La ausencia debe registrarse al menos {policy.notice_hours} horas antes de la clase."
            )
        assigned = connection.execute(
            select(session_students.c.student_id).where(
                session_students.c.session_id == session_id,
                session_students.c.student_id == student_id,
            )
        ).first()
        if not assigned:
            raise DomainError("El alumno no está asignado a esta sesión.", 409)
        existing = connection.execute(
            select(absences.c.id).where(
                absences.c.student_id == student_id,
                absences.c.session_id == session_id,
                absences.c.status == "accepted",
            )
        ).first()
        if existing:
            raise DomainError(
                "Ya hay una ausencia registrada para este alumno y esta clase.", 409
            )
        if not connection.execute(
            select(students.c.id).where(
                students.c.id == student_id, students.c.active.is_(True)
            )
        ).first():
            raise DomainError("No se encontró el alumno activo.", 404)
        result = connection.execute(
            insert(absences).values(
                student_id=student_id,
                session_id=session_id,
                registered_at=registered,
                status="accepted",
            )
        )
        absence_id = result.inserted_primary_key[0]
        expires_on = starts_at.date() + timedelta(days=policy.recovery_days)
        entitlement = connection.execute(
            insert(recovery_entitlements).values(
                absence_id=absence_id,
                notice_hours=policy.notice_hours,
                recovery_days=policy.recovery_days,
                expires_on=expires_on,
                status="available",
                created_at=registered,
            )
        )
        occupied, capacity = occupancy_for_connection(
            connection, session_id, session.capacity
        )
        if occupied > capacity:
            raise DomainError("No se pudo actualizar la ocupación de la clase.", 409)
        return {
            "id": absence_id,
            "studentId": student_id,
            "sessionId": session_id,
            "registeredAt": registered.isoformat(),
            "entitlementId": entitlement.inserted_primary_key[0],
            "deadline": expires_on.isoformat(),
        }


def eligible_absence_sessions(
    engine, student_id: int, as_of: datetime | None = None
) -> list[dict]:
    """Return the student's upcoming classes that meet the current notice rule.

    The API uses this to avoid offering classes that would be rejected by
    ``register_absence``. Registration still checks the policy again inside its
    write transaction, since the policy or class can change after this read.
    """
    registered = as_of or now_local()
    with engine.connect() as connection:
        notice_hours = connection.execute(
            select(recovery_policy.c.notice_hours).where(recovery_policy.c.id == 1)
        ).scalar_one()

    earliest_start = add_elapsed(registered, timedelta(hours=notice_hours))
    return [
        session
        for session in list_student_sessions(engine, student_id)
        if as_instant(datetime.fromisoformat(session["startsAt"]))
        >= as_instant(earliest_start)
    ]


def _eligible(
    connection: Connection, absence_id: int, as_of: datetime | None = None
) -> list[dict]:
    origin = (
        connection.execute(
            select(
                absences.c.id,
                absences.c.student_id,
                absences.c.registered_at,
                students.c.active.label("student_active"),
                sessions.c.starts_at,
                sessions.c.duration_minutes,
                sessions.c.class_type,
                recovery_entitlements.c.id.label("entitlement_id"),
                recovery_entitlements.c.notice_hours,
                recovery_entitlements.c.expires_on,
                recovery_entitlements.c.status.label("entitlement_status"),
            )
            .join(sessions, sessions.c.id == absences.c.session_id)
            .join(students, students.c.id == absences.c.student_id)
            .join(
                recovery_entitlements,
                recovery_entitlements.c.absence_id == absences.c.id,
            )
            .where(absences.c.id == absence_id, absences.c.status == "accepted")
        )
        .mappings()
        .first()
    )
    if not origin:
        raise DomainError(
            "No se encontró una ausencia con derecho de recuperación.", 404
        )
    if not origin.student_active:
        raise DomainError("No se puede reservar para un alumno inactivo.", 403)
    if origin.entitlement_status != "available":
        raise DomainError(
            "El derecho de recuperación ya se ha consumido o ha vencido.", 409
        )
    if origin.expires_on < now_local().date():
        raise DomainError("El derecho de recuperación ha vencido.", 409)
    original_start = as_local(origin.starts_at)
    notice_cutoff = subtract_elapsed(
        origin.starts_at, timedelta(hours=origin.notice_hours)
    )
    if as_instant(origin.registered_at) >= as_instant(origin.starts_at) or (
        as_instant(origin.registered_at) > as_instant(notice_cutoff)
    ):
        raise DomainError(
            "Esta ausencia no permite reservar una recuperación porque se registró fuera de plazo."
        )
    original_end = (
        add_elapsed(origin.starts_at, timedelta(minutes=origin.duration_minutes))
        if origin.duration_minutes is not None
        else None
    )
    current_time = as_of or now_local()
    candidates = (
        connection.execute(
            select(
                sessions.c.id,
                sessions.c.starts_at,
                sessions.c.duration_minutes,
                sessions.c.capacity,
                sessions.c.class_type,
                sessions.c.level,
                sessions.c.modality,
                groups.c.id.label("group_id"),
                groups.c.name,
            )
            .join(groups, groups.c.id == sessions.c.group_id)
            .where(
                sessions.c.enabled.is_(True),
                groups.c.active.is_(True),
                sessions.c.class_type == origin.class_type,
            )
            .order_by(sessions.c.starts_at)
        )
        .mappings()
        .all()
    )
    result = []
    for candidate in candidates:
        starts_at = as_local(candidate.starts_at)
        if (
            starts_at.date() < original_start.date()
            or starts_at.date() > origin.expires_on
            or as_instant(candidate.starts_at) <= as_instant(current_time)
        ):
            continue
        if starts_at.date() == original_start.date() and (
            original_end is None
            or as_instant(candidate.starts_at) <= as_instant(original_end)
        ):
            continue
        occupied, capacity = occupancy_for_connection(
            connection, candidate.id, candidate.capacity
        )
        if occupied < capacity:
            result.append(
                {
                    "id": candidate.id,
                    "startsAt": starts_at.isoformat(),
                    "durationMinutes": candidate.duration_minutes,
                    "capacity": capacity,
                    "occupancy": occupied,
                    "freeSeats": capacity - occupied,
                    "classType": candidate.class_type,
                    "group": {
                        "id": candidate.group_id,
                        "name": candidate.name,
                        "level": candidate.level,
                        "modality": candidate.modality,
                    },
                    "deadline": origin.expires_on.isoformat(),
                    "entitlementId": origin.entitlement_id,
                }
            )
    return result


def eligible_recoveries(engine, absence_id: int) -> list[dict]:
    expire_recovery_entitlements(engine)
    with engine.connect() as connection:
        return _eligible(connection, absence_id)


def list_absences(engine) -> list[dict]:
    expire_recovery_entitlements(engine)
    with engine.connect() as connection:
        rows = (
            connection.execute(
                select(
                    absences.c.id,
                    absences.c.student_id,
                    students.c.name.label("student_name"),
                    absences.c.session_id,
                    absences.c.registered_at,
                    sessions.c.starts_at,
                    sessions.c.duration_minutes.label("session_duration_minutes"),
                    groups.c.name.label("group_name"),
                    sessions.c.level,
                    sessions.c.modality,
                    recovery_entitlements.c.expires_on,
                    recovery_entitlements.c.status.label("entitlement_status"),
                )
                .join(students, students.c.id == absences.c.student_id)
                .join(sessions, sessions.c.id == absences.c.session_id)
                .join(groups, groups.c.id == sessions.c.group_id)
                .outerjoin(
                    recovery_entitlements,
                    recovery_entitlements.c.absence_id == absences.c.id,
                )
                .where(absences.c.status == "accepted")
                .order_by(sessions.c.starts_at.desc())
            )
            .mappings()
            .all()
        )
        result = []
        for row in rows:
            booked = (
                connection.execute(
                    select(recoveries.c.id).where(
                        recoveries.c.absence_id == row.id,
                        recoveries.c.status == "confirmed",
                    )
                )
                .scalars()
                .all()
            )
            session_start = as_local(row.starts_at)
            result.append(
                {
                    "id": row.id,
                    "studentId": row.student_id,
                    "studentName": row.student_name,
                    "sessionId": row.session_id,
                    "sessionStartsAt": session_start.isoformat(),
                    "deadline": row.expires_on.isoformat() if row.expires_on else None,
                    "entitlementStatus": row.entitlement_status,
                    "sessionDurationMinutes": row.session_duration_minutes,
                    "groupName": row.group_name,
                    "level": row.level,
                    "modality": row.modality,
                    "registeredAt": as_local(row.registered_at).isoformat(),
                    "recoveryCount": len(booked),
                }
            )
        return result


def book_recovery(
    engine, absence_id: int, session_id: int, confirmed_at: datetime | None = None
) -> dict:
    confirmed_value = confirmed_at or now_local()
    confirmed = as_local(confirmed_value)
    expire_recovery_entitlements(engine)
    with MUTATION_LOCK, engine.begin() as connection:
        entitlement_query = select(recovery_entitlements.c.id).where(
            recovery_entitlements.c.absence_id == absence_id,
            recovery_entitlements.c.status == "available",
        )
        if connection.dialect.name == "postgresql":
            entitlement_query = entitlement_query.with_for_update()
        entitlement_id = connection.execute(entitlement_query).scalar_one_or_none()
        if entitlement_id is None:
            raise DomainError("El derecho de recuperación ya no está disponible.", 409)
        if not lock_session_for_change(connection, session_id):
            raise DomainError("No se encontró la sesión.", 404)
        options = _eligible(connection, absence_id, confirmed_value)
        selected = next((item for item in options if item["id"] == session_id), None)
        if selected is None:
            raise DomainError(
                "La sesión ya no tiene plaza o no cumple los requisitos de recuperación.",
                409,
            )
        result = connection.execute(
            insert(recoveries).values(
                absence_id=absence_id,
                entitlement_id=entitlement_id,
                session_id=session_id,
                confirmed_at=confirmed,
                status="confirmed",
            )
        )
        changed = connection.execute(
            update(recovery_entitlements)
            .where(
                recovery_entitlements.c.id == entitlement_id,
                recovery_entitlements.c.status == "available",
            )
            .values(status="consumed")
        )
        if changed.rowcount != 1:
            raise DomainError("El derecho de recuperación ya no está disponible.", 409)
        occupied, capacity = occupancy_for_connection(
            connection, session_id, selected["capacity"]
        )
        if occupied > capacity:
            raise DomainError("La sesión ya no tiene plazas disponibles.", 409)
        return {
            "id": result.inserted_primary_key[0],
            "absenceId": absence_id,
            "entitlementId": entitlement_id,
            "sessionId": session_id,
            "confirmedAt": confirmed.isoformat(),
            "status": "confirmed",
        }
