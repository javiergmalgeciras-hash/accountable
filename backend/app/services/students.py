from datetime import datetime

from sqlalchemy import delete, insert, select, text, update
from sqlalchemy.engine import Connection
from sqlalchemy.exc import IntegrityError

from backend.app.db_context import Actor
from backend.app.phones import normalize_phone
from backend.app.services.audit import write_event
from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    clean_required,
    normalize_name,
    now_local,
)
from backend.app.services.sessions import occupancy_for_connection
from backend.app.tables import (
    absences,
    application_accounts,
    group_students,
    groups,
    session_students,
    sessions,
    students,
)


def _validate_groups(
    conn: Connection, student_id: int, group_ids: list[int]
) -> list[int]:
    chosen = list(dict.fromkeys(group_ids))
    rows = (
        conn.execute(
            select(groups.c.id, groups.c.capacity).where(
                groups.c.id.in_(chosen), groups.c.active.is_(True)
            )
        ).all()
        if chosen
        else []
    )
    if len(rows) != len(chosen):
        raise DomainError("Uno o más grupos ya no están disponibles.")
    for row in rows:
        already_assigned = conn.execute(
            select(group_students.c.student_id).where(
                group_students.c.group_id == row.id,
                group_students.c.student_id == student_id,
            )
        ).first()
        count = conn.execute(
            select(group_students.c.student_id).where(
                group_students.c.group_id == row.id
            )
        ).all()
        if not already_assigned and len(count) >= row.capacity:
            raise DomainError("El grupo no tiene plazas disponibles.", 409)
    return chosen


def _set_groups(conn: Connection, student_id: int, group_ids: list[int]) -> None:
    chosen = _validate_groups(conn, student_id, group_ids)
    current = {
        row.group_id
        for row in conn.execute(
            select(group_students.c.group_id).where(
                group_students.c.student_id == student_id
            )
        )
    }
    conn.execute(
        delete(group_students).where(
            group_students.c.student_id == student_id,
            group_students.c.group_id.not_in(chosen),
        )
    ) if chosen else conn.execute(
        delete(group_students).where(group_students.c.student_id == student_id)
    )
    for group_id in chosen:
        if group_id not in current:
            conn.execute(
                insert(group_students).values(student_id=student_id, group_id=group_id)
            )
    # All future sessions follow current assignments; completed sessions keep their historical roster.
    affected_groups = current | set(chosen)
    if not affected_groups:
        return
    future = conn.execute(
        select(sessions.c.id, sessions.c.group_id, sessions.c.capacity).where(
            sessions.c.starts_at > now_local(), sessions.c.group_id.in_(affected_groups)
        )
    ).all()
    for session_id, group_id, capacity in future:
        rostered = conn.execute(
            select(session_students.c.student_id).where(
                session_students.c.session_id == session_id,
                session_students.c.student_id == student_id,
            )
        ).first()
        if group_id in chosen and not rostered:
            occupied, _ = occupancy_for_connection(conn, session_id, capacity)
            if occupied >= capacity:
                raise DomainError("Una sesión futura no tiene plazas disponibles.", 409)
            conn.execute(
                insert(session_students).values(
                    session_id=session_id, student_id=student_id
                )
            )
        elif group_id not in chosen and rostered:
            has_absence = conn.execute(
                select(absences.c.id).where(
                    absences.c.session_id == session_id,
                    absences.c.student_id == student_id,
                    absences.c.status == "accepted",
                )
            ).first()
            if not has_absence:
                conn.execute(
                    delete(session_students).where(
                        session_students.c.session_id == session_id,
                        session_students.c.student_id == student_id,
                    )
                )


def list_students(engine, search: str = "") -> list[dict]:
    term = normalize_name(search)
    phone_term = "".join(character for character in search if character.isdigit())
    with engine.connect() as conn:
        account_status = _student_account_status(conn)
        rows = (
            conn.execute(
                select(students)
                .where(students.c.active.is_(True))
                .order_by(students.c.name)
            )
            .mappings()
            .all()
        )
        result = []
        for row in rows:
            phone_digits = "".join(
                character for character in row.phone if character.isdigit()
            )
            phone_match = bool(phone_term and phone_term in phone_digits)
            if term and term not in row.normalized_name and not phone_match:
                continue
            assigned = (
                conn.execute(
                    select(group_students.c.group_id).where(
                        group_students.c.student_id == row.id
                    )
                )
                .scalars()
                .all()
            )
            result.append(
                {
                    "id": row.id,
                    "name": row.name,
                    "phone": row.phone,
                    "active": row.active,
                    "groupIds": assigned,
                    "hasAccount": account_status.get(row.id, False),
                }
            )
        return result


def _student_account_status(conn: Connection) -> dict[int, bool]:
    if conn.dialect.name == "postgresql":
        rows = conn.execute(
            text(
                "SELECT student_id, has_account "
                "FROM public.app_student_account_status()"
            )
        ).mappings()
        return {row["student_id"]: row["has_account"] for row in rows}
    return {
        row.student_id: bool(row.auth_user_id and row.active)
        for row in conn.execute(
            select(
                application_accounts.c.student_id,
                application_accounts.c.auth_user_id,
                application_accounts.c.active,
            ).where(application_accounts.c.student_id.is_not(None))
        )
    }


def create_student(engine, payload: dict) -> dict:
    name = clean_required(payload["name"], "El nombre")
    normalized = normalize_name(name)
    phone = normalize_phone(payload.get("phone") or "")
    with MUTATION_LOCK, engine.begin() as conn:
        try:
            result = conn.execute(
                insert(students).values(
                    name=name,
                    normalized_name=normalized,
                    phone=phone,
                    active=True,
                    created_at=now_local(),
                )
            )
        except IntegrityError as exc:
            raise DomainError("Ya existe un alumno con ese teléfono.", 409) from exc
        student_id = result.inserted_primary_key[0]
        _set_groups(conn, student_id, payload.get("groupIds", []))
    return get_student(engine, student_id)


def get_student(engine, student_id: int) -> dict:
    with engine.connect() as conn:
        row = (
            conn.execute(select(students).where(students.c.id == student_id))
            .mappings()
            .first()
        )
        if not row:
            raise DomainError("No se encontró el alumno.", 404)
        group_ids = (
            conn.execute(
                select(group_students.c.group_id).where(
                    group_students.c.student_id == student_id
                )
            )
            .scalars()
            .all()
        )
        has_account = _student_account_status(conn).get(student_id, False)
        return {
            "id": row.id,
            "name": row.name,
            "phone": row.phone,
            "active": row.active,
            "groupIds": group_ids,
            "hasAccount": has_account,
        }


def update_student(
    engine, student_id: int, payload: dict, actor: Actor, reason: str
) -> dict:
    if actor.role != "administrator" or not actor.active:
        raise DomainError("Esta corrección requiere una cuenta Administradora.", 403)
    clean_reason = clean_required(reason, "El motivo")
    name = clean_required(payload["name"], "El nombre")
    normalized = normalize_name(name)
    with MUTATION_LOCK, engine.begin() as conn:
        existing = (
            conn.execute(
                select(students.c.id, students.c.name, students.c.phone).where(
                    students.c.id == student_id
                )
            )
            .mappings()
            .first()
        )
        if not existing:
            raise DomainError("No se encontró el alumno.", 404)
        before_groups = sorted(
            conn.execute(
                select(group_students.c.group_id).where(
                    group_students.c.student_id == student_id
                )
            )
            .scalars()
            .all()
        )
        phone = (
            normalize_phone(payload["phone"])
            if payload.get("phone") is not None
            else existing.phone
        )
        try:
            conn.execute(
                update(students)
                .where(students.c.id == student_id)
                .values(name=name, normalized_name=normalized, phone=phone)
            )
        except IntegrityError as exc:
            raise DomainError("Ya existe un alumno con ese teléfono.", 409) from exc
        _set_groups(conn, student_id, payload.get("groupIds", []))
        after_groups = sorted(
            conn.execute(
                select(group_students.c.group_id).where(
                    group_students.c.student_id == student_id
                )
            )
            .scalars()
            .all()
        )
        write_event(
            conn,
            actor,
            action="student_profile_corrected",
            entity_type="student",
            entity_id=student_id,
            reason=clean_reason,
            before={
                "id": student_id,
                "name": existing.name,
                "phone": existing.phone,
                "groupIds": before_groups,
            },
            after={
                "id": student_id,
                "name": name,
                "phone": phone,
                "groupIds": after_groups,
            },
        )
    return get_student(engine, student_id)


def _student_deactivation_snapshot(
    conn: Connection, student_id: int, current_time: datetime
) -> dict:
    row = (
        conn.execute(
            select(
                students.c.id,
                students.c.name,
                students.c.phone,
                students.c.active,
            ).where(students.c.id == student_id)
        )
        .mappings()
        .first()
    )
    if not row:
        raise DomainError("No se encontró el alumno.", 404)
    group_ids = sorted(
        conn.execute(
            select(group_students.c.group_id).where(
                group_students.c.student_id == student_id
            )
        )
        .scalars()
        .all()
    )
    upcoming_session_ids = sorted(
        conn.execute(
            select(session_students.c.session_id)
            .select_from(
                session_students.join(
                    sessions, sessions.c.id == session_students.c.session_id
                )
            )
            .where(
                session_students.c.student_id == student_id,
                sessions.c.starts_at > current_time,
            )
        )
        .scalars()
        .all()
    )
    return {
        "id": row.id,
        "name": row.name,
        "phone": row.phone,
        "active": row.active,
        "groupIds": group_ids,
        "upcomingSessionIds": upcoming_session_ids,
    }


def deactivate_student_in_connection(
    conn: Connection, student_id: int, actor: Actor, reason: str
) -> dict:
    if actor.role != "administrator" or not actor.active:
        raise DomainError("Esta acción requiere una cuenta Administradora.", 403)
    clean_reason = clean_required(reason, "El motivo")
    if not conn.execute(
        select(students.c.id).where(students.c.id == student_id)
    ).first():
        raise DomainError("No se encontró el alumno.", 404)
    current_time = now_local()
    before = _student_deactivation_snapshot(conn, student_id, current_time)
    conn.execute(
        update(students).where(students.c.id == student_id).values(active=False)
    )
    conn.execute(
        delete(group_students).where(group_students.c.student_id == student_id)
    )
    # Upcoming sessions lose the assignment; completed session records stay intact.
    upcoming = (
        conn.execute(select(sessions.c.id).where(sessions.c.starts_at > current_time))
        .scalars()
        .all()
    )
    for session_id in upcoming:
        has_absence = conn.execute(
            select(absences.c.id).where(
                absences.c.session_id == session_id,
                absences.c.student_id == student_id,
                absences.c.status == "accepted",
            )
        ).first()
        if not has_absence:
            conn.execute(
                delete(session_students).where(
                    session_students.c.session_id == session_id,
                    session_students.c.student_id == student_id,
                )
            )
    after = _student_deactivation_snapshot(conn, student_id, current_time)
    write_event(
        conn,
        actor,
        action="student_deactivated",
        entity_type="student",
        entity_id=student_id,
        reason=clean_reason,
        before=before,
        after=after,
    )
    return {"id": student_id, "active": False}


def deactivate_student(engine, student_id: int, actor: Actor, reason: str) -> dict:
    from backend.app.services.administration import deactivate_student_access

    deactivate_student_access(engine, student_id, actor, reason)
    return {"id": student_id, "active": False}
