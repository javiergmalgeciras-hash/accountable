from datetime import timedelta

from sqlalchemy import select

from backend.app.db_context import Actor
from backend.app.services.common import DomainError, now_local, to_iso
from backend.app.services.sessions import occupancy_for_connection
from backend.app.tables import (
    absences,
    groups,
    recoveries,
    recovery_entitlements,
    session_students,
    sessions,
    students,
)


def get_student_portal(engine, actor: Actor) -> dict:
    if actor.role != "student" or actor.student_id is None:
        raise DomainError("Esta sección requiere una cuenta de Alumno.", 403)
    current = now_local()
    first_day = (current - timedelta(days=30)).date()
    last_day = (current + timedelta(days=42)).date()
    start = current.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
        days=30
    )
    end = current.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(
        days=43
    )
    with engine.connect() as connection:
        student = (
            connection.execute(
                select(students.c.id, students.c.name).where(
                    students.c.id == actor.student_id, students.c.active.is_(True)
                )
            )
            .mappings()
            .first()
        )
        if not student:
            raise DomainError("No se encontró el perfil del alumno.", 404)
        assigned_ids = set(
            connection.execute(
                select(session_students.c.session_id).where(
                    session_students.c.student_id == actor.student_id
                )
            ).scalars()
        )
        recovery_ids = set(
            connection.execute(
                select(recoveries.c.session_id)
                .join(absences, absences.c.id == recoveries.c.absence_id)
                .where(
                    absences.c.student_id == actor.student_id,
                    recoveries.c.status == "confirmed",
                )
            ).scalars()
        )
        session_ids = assigned_ids | recovery_ids
        if not session_ids:
            session_rows = []
        else:
            session_rows = (
                connection.execute(
                    select(
                        sessions.c.id,
                        sessions.c.starts_at,
                        sessions.c.duration_minutes,
                        sessions.c.capacity,
                        sessions.c.class_type,
                        groups.c.id.label("group_id"),
                        groups.c.name.label("group_name"),
                        groups.c.level,
                        groups.c.modality,
                    )
                    .join(groups, groups.c.id == sessions.c.group_id)
                    .where(
                        sessions.c.id.in_(session_ids),
                        sessions.c.starts_at >= start,
                        sessions.c.starts_at < end,
                        sessions.c.enabled.is_(True),
                    )
                    .order_by(sessions.c.starts_at)
                )
                .mappings()
                .all()
            )
        own_absences = (
            connection.execute(
                select(
                    absences.c.id,
                    absences.c.session_id,
                    absences.c.registered_at,
                    sessions.c.starts_at.label("session_starts_at"),
                    groups.c.name.label("group_name"),
                    recovery_entitlements.c.expires_on.label("deadline"),
                )
                .join(sessions, sessions.c.id == absences.c.session_id)
                .join(groups, groups.c.id == sessions.c.group_id)
                .join(
                    recovery_entitlements,
                    recovery_entitlements.c.absence_id == absences.c.id,
                )
                .where(
                    absences.c.student_id == actor.student_id,
                    absences.c.status == "accepted",
                )
                .order_by(absences.c.registered_at.desc())
            )
            .mappings()
            .all()
        )
        own_recoveries = (
            connection.execute(
                select(
                    recoveries.c.id,
                    recoveries.c.absence_id,
                    recoveries.c.session_id,
                    recoveries.c.confirmed_at,
                    recoveries.c.status,
                )
                .join(absences, absences.c.id == recoveries.c.absence_id)
                .where(absences.c.student_id == actor.student_id)
                .order_by(recoveries.c.confirmed_at.desc())
            )
            .mappings()
            .all()
        )
        sessions_view = []
        for row in session_rows:
            occupied, capacity = occupancy_for_connection(
                connection, row.id, row.capacity
            )
            own_absence = next(
                (item for item in own_absences if item.session_id == row.id), None
            )
            own_recovery = next(
                (item for item in own_recoveries if item.session_id == row.id), None
            )
            sessions_view.append(
                {
                    "id": row.id,
                    "startsAt": to_iso(row.starts_at),
                    "durationMinutes": row.duration_minutes,
                    "classType": row.class_type,
                    "capacity": capacity,
                    "reservedPlaces": occupied,
                    "freeSeats": capacity - occupied,
                    "absenceId": own_absence.id if own_absence else None,
                    "recoveryId": own_recovery.id if own_recovery else None,
                    "group": {
                        "id": row.group_id,
                        "name": row.group_name,
                        "level": row.level,
                        "modality": row.modality,
                    },
                }
            )
        absences_view = [
            {
                "id": row.id,
                "sessionId": row.session_id,
                "registeredAt": to_iso(row.registered_at),
                "sessionStartsAt": to_iso(row.session_starts_at),
                "groupName": row.group_name,
                "deadline": row.deadline.isoformat(),
            }
            for row in own_absences
        ]
        recoveries_view = [
            {
                "id": row.id,
                "absenceId": row.absence_id,
                "sessionId": row.session_id,
                "confirmedAt": to_iso(row.confirmed_at),
                "status": row.status,
            }
            for row in own_recoveries
        ]
    return {
        "student": {"id": student.id, "name": student.name},
        "period": {"start": first_day.isoformat(), "end": last_day.isoformat()},
        "sessions": sessions_view,
        "absences": absences_view,
        "recoveries": recoveries_view,
    }
