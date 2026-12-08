from datetime import datetime, timedelta

from sqlalchemy import insert, select, update
from sqlalchemy.engine import Connection
from sqlalchemy.orm import aliased

from backend.app.db_context import Actor
from backend.app.services.audit import write_event
from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    add_elapsed,
    as_instant,
    as_local,
    now_local,
    subtract_elapsed,
)
from backend.app.services.sessions import occupancy_for_connection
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


def _require_administrator(actor: Actor) -> None:
    if actor.role != "administrator" or not actor.active:
        raise DomainError("Esta corrección requiere una cuenta Administradora.", 403)


def _inserted_id(result) -> int:
    keys = result.inserted_primary_key
    if not keys or keys[0] is None:
        raise RuntimeError("La base de datos no devolvió el ID insertado.")
    return int(keys[0])


def _register_corrected_absence(
    connection: Connection, student_id: int, session_id: int, registered_at: datetime
) -> dict:
    session_query = select(sessions.c.starts_at, sessions.c.capacity).where(
        sessions.c.id == session_id
    )
    if connection.dialect.name == "postgresql":
        session_query = session_query.with_for_update()
    session = connection.execute(session_query).first()
    if not session:
        raise DomainError("No se encontró la sesión de reemplazo.", 404)
    starts_at = as_local(session.starts_at)
    policy = connection.execute(
        select(recovery_policy.c.notice_hours, recovery_policy.c.recovery_days).where(
            recovery_policy.c.id == 1
        )
    ).one()
    notice_cutoff = subtract_elapsed(
        session.starts_at, timedelta(hours=policy.notice_hours)
    )
    if as_instant(registered_at) >= as_instant(session.starts_at) or (
        as_instant(registered_at) > as_instant(notice_cutoff)
    ):
        raise DomainError(
            f"La ausencia de reemplazo requiere {policy.notice_hours} horas de preaviso."
        )
    if not connection.execute(
        select(session_students.c.student_id).where(
            session_students.c.session_id == session_id,
            session_students.c.student_id == student_id,
        )
    ).first():
        raise DomainError("El alumno no está asignado a la sesión de reemplazo.", 409)
    if connection.execute(
        select(absences.c.id).where(
            absences.c.student_id == student_id,
            absences.c.session_id == session_id,
        )
    ).first():
        raise DomainError(
            "La sesión de reemplazo ya tiene un registro de ausencia.", 409
        )
    if not connection.execute(
        select(students.c.id).where(
            students.c.id == student_id, students.c.active.is_(True)
        )
    ).first():
        raise DomainError("No se encontró el alumno activo.", 404)
    absence_result = connection.execute(
        insert(absences).values(
            student_id=student_id,
            session_id=session_id,
            registered_at=registered_at,
            status="accepted",
        )
    )
    absence_id = _inserted_id(absence_result)
    expires_on = starts_at.date() + timedelta(days=policy.recovery_days)
    entitlement_result = connection.execute(
        insert(recovery_entitlements).values(
            absence_id=absence_id,
            notice_hours=policy.notice_hours,
            recovery_days=policy.recovery_days,
            expires_on=expires_on,
            status="available",
            created_at=registered_at,
        )
    )
    entitlement_id = _inserted_id(entitlement_result)
    occupied, capacity = occupancy_for_connection(
        connection, session_id, session.capacity
    )
    if occupied > capacity:
        raise DomainError("La sesión de reemplazo ya no tiene capacidad.", 409)
    return {
        "id": absence_id,
        "studentId": student_id,
        "sessionId": session_id,
        "entitlementId": entitlement_id,
        "registeredAt": as_local(registered_at).isoformat(),
        "deadline": expires_on.isoformat(),
    }


def revoke_absence(
    engine,
    absence_id: int,
    actor: Actor,
    reason: str,
    replacement_session_id: int | None = None,
) -> dict:
    _require_administrator(actor)
    if not reason.strip():
        raise DomainError("Indica el motivo de la corrección.")
    with MUTATION_LOCK, engine.begin() as connection:
        query = (
            select(
                absences.c.id,
                absences.c.student_id,
                absences.c.session_id,
                absences.c.status.label("absence_status"),
                sessions.c.capacity,
                recovery_entitlements.c.id.label("entitlement_id"),
                recovery_entitlements.c.status.label("entitlement_status"),
            )
            .join(sessions, sessions.c.id == absences.c.session_id)
            .join(
                recovery_entitlements,
                recovery_entitlements.c.absence_id == absences.c.id,
            )
            .where(absences.c.id == absence_id)
        )
        old = connection.execute(query).mappings().first()
        if not old:
            raise DomainError("No se encontró la ausencia.", 404)
        if connection.dialect.name == "postgresql":
            connection.execute(
                select(recovery_entitlements.c.id)
                .where(recovery_entitlements.c.id == old.entitlement_id)
                .with_for_update()
            ).first()
            session_ids = [old.session_id]
            if replacement_session_id is not None:
                session_ids.append(replacement_session_id)
            locked = (
                connection.execute(
                    select(sessions.c.id)
                    .where(sessions.c.id.in_(sorted(set(session_ids))))
                    .order_by(sessions.c.id)
                    .with_for_update()
                )
                .scalars()
                .all()
            )
            if len(locked) != len(set(session_ids)):
                raise DomainError("No se encontró una sesión de la corrección.", 404)
            old = (
                connection.execute(
                    query.with_for_update(of=(absences, recovery_entitlements))
                )
                .mappings()
                .first()
            )
            if not old:
                raise DomainError("No se encontró la ausencia.", 404)
        if old.absence_status != "accepted" or old.entitlement_status not in {
            "available",
            "expired",
        }:
            raise DomainError(
                "La ausencia o su derecho ya no se pueden rectificar.", 409
            )
        if connection.execute(
            select(recoveries.c.id).where(recoveries.c.absence_id == absence_id)
        ).first():
            raise DomainError(
                "Una ausencia con reserva de recuperación no se puede rectificar.", 409
            )
        session_ids = [old.session_id]
        if replacement_session_id is not None:
            if replacement_session_id == old.session_id:
                raise DomainError("La sesión de reemplazo debe ser distinta.", 409)
            session_ids.append(replacement_session_id)
        occupied, capacity = occupancy_for_connection(
            connection, old.session_id, old.capacity
        )
        if occupied + 1 > capacity:
            raise DomainError(
                "Rectificar la ausencia superaría el aforo de la clase.", 409
            )
        replacement = None
        if replacement_session_id is not None:
            replacement = _register_corrected_absence(
                connection,
                old.student_id,
                replacement_session_id,
                now_local(),
            )
        before = {
            "absenceId": old.id,
            "sessionId": old.session_id,
            "status": old.absence_status,
            "entitlementId": old.entitlement_id,
            "entitlementStatus": old.entitlement_status,
        }
        connection.execute(
            update(absences)
            .where(absences.c.id == old.id, absences.c.status == "accepted")
            .values(status="revoked")
        )
        connection.execute(
            update(recovery_entitlements)
            .where(
                recovery_entitlements.c.id == old.entitlement_id,
                recovery_entitlements.c.status == old.entitlement_status,
            )
            .values(status="revoked")
        )
        after = {
            "absenceId": old.id,
            "sessionId": old.session_id,
            "status": "revoked",
            "entitlementId": old.entitlement_id,
            "entitlementStatus": "revoked",
            "replacement": replacement,
        }
        write_event(
            connection,
            actor,
            action="absence_corrected",
            entity_type="absence",
            entity_id=old.id,
            reason=reason,
            before=before,
            after=after,
        )
    return after


def move_recovery(
    engine,
    recovery_id: int,
    destination_session_id: int,
    actor: Actor,
    reason: str,
) -> dict:
    _require_administrator(actor)
    if not reason.strip():
        raise DomainError("Indica el motivo de la corrección.")
    with MUTATION_LOCK, engine.begin() as connection:
        origin_sessions = aliased(sessions)
        query = (
            select(
                recoveries.c.id,
                recoveries.c.absence_id,
                recoveries.c.entitlement_id,
                recoveries.c.session_id,
                recoveries.c.status,
                absences.c.student_id,
                sessions.c.starts_at.label("current_starts_at"),
                recovery_entitlements.c.status.label("entitlement_status"),
                recovery_entitlements.c.expires_on,
                origin_sessions.c.starts_at.label("origin_starts_at"),
                origin_sessions.c.duration_minutes.label("origin_duration"),
                origin_sessions.c.class_type.label("origin_class_type"),
            )
            .join(absences, absences.c.id == recoveries.c.absence_id)
            .join(
                recovery_entitlements,
                recovery_entitlements.c.id == recoveries.c.entitlement_id,
            )
            .join(sessions, sessions.c.id == recoveries.c.session_id)
            .join(
                origin_sessions,
                origin_sessions.c.id == absences.c.session_id,
            )
            .where(recoveries.c.id == recovery_id)
        )
        booking = connection.execute(query).mappings().first()
        if not booking:
            raise DomainError("No se encontró la reserva de recuperación.", 404)
        if connection.dialect.name == "postgresql":
            connection.execute(
                select(recovery_entitlements.c.id)
                .where(recovery_entitlements.c.id == booking.entitlement_id)
                .with_for_update()
            ).first()
            booking = connection.execute(query).mappings().first()
            if not booking:
                raise DomainError("No se encontró la reserva de recuperación.", 404)
            session_ids = sorted({booking.session_id, destination_session_id})
            locked = (
                connection.execute(
                    select(sessions.c.id)
                    .where(sessions.c.id.in_(session_ids))
                    .order_by(sessions.c.id)
                    .with_for_update()
                )
                .scalars()
                .all()
            )
            if len(locked) != len(session_ids):
                raise DomainError("No se encontró la sesión de destino.", 404)
            booking = (
                connection.execute(query.with_for_update(of=(recoveries,)))
                .mappings()
                .first()
            )
            if not booking:
                raise DomainError("No se encontró la reserva de recuperación.", 404)
        if booking.status != "confirmed" or booking.entitlement_status != "consumed":
            raise DomainError("La reserva o su derecho ya no se pueden mover.", 409)
        if as_instant(booking.current_starts_at) <= as_instant(now_local()):
            raise DomainError("Una clase iniciada o completada no se puede mover.", 409)
        if destination_session_id == booking.session_id:
            raise DomainError("Elige una sesión de destino diferente.", 409)
        destination = connection.execute(
            select(
                sessions.c.starts_at,
                sessions.c.capacity,
                sessions.c.class_type,
                sessions.c.enabled,
                groups.c.active.label("group_active"),
            )
            .join(groups, groups.c.id == sessions.c.group_id)
            .where(sessions.c.id == destination_session_id)
        ).first()
        if not destination:
            raise DomainError("No se encontró la sesión de destino.", 404)
        starts_at = as_local(destination.starts_at)
        original_start = as_local(booking.origin_starts_at)
        original_end = (
            add_elapsed(
                booking.origin_starts_at,
                timedelta(minutes=booking.origin_duration),
            )
            if booking.origin_duration is not None
            else None
        )
        if (
            not destination.enabled
            or not destination.group_active
            or as_instant(destination.starts_at) <= as_instant(now_local())
            or destination.class_type != booking.origin_class_type
            or starts_at.date() < original_start.date()
            or starts_at.date() > booking.expires_on
            or (
                starts_at.date() == original_start.date()
                and (
                    original_end is None
                    or as_instant(destination.starts_at) <= as_instant(original_end)
                )
            )
        ):
            raise DomainError(
                "La sesión de destino no cumple el plazo o el tipo de clase.", 409
            )
        occupied, capacity = occupancy_for_connection(
            connection, destination_session_id, destination.capacity
        )
        if occupied >= capacity:
            raise DomainError("La sesión de destino no tiene plazas disponibles.", 409)
        before = {
            "recoveryId": booking.id,
            "absenceId": booking.absence_id,
            "entitlementId": booking.entitlement_id,
            "sessionId": booking.session_id,
            "status": booking.status,
            "entitlementStatus": booking.entitlement_status,
        }
        connection.execute(
            update(recoveries)
            .where(recoveries.c.id == booking.id, recoveries.c.status == "confirmed")
            .values(session_id=destination_session_id)
        )
        after = {
            **before,
            "sessionId": destination_session_id,
            "status": "confirmed",
        }
        write_event(
            connection,
            actor,
            action="recovery_moved",
            entity_type="recovery",
            entity_id=booking.id,
            reason=reason,
            before=before,
            after=after,
        )
    return after
