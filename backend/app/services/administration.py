from sqlalchemy import select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError

from backend.app.db_context import Actor
from backend.app.phones import normalize_phone
from backend.app.services import accounts
from backend.app.services import groups as group_service
from backend.app.services import students as student_service
from backend.app.services.audit import write_event
from backend.app.services.common import (
    MUTATION_LOCK,
    DomainError,
    clean_required,
    normalize_name,
)
from backend.app.tables import application_accounts, students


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
        account = connection.execute(
            select(application_accounts.c.id).where(
                application_accounts.c.student_id == student_id
            )
        ).scalar_one_or_none()
        before = {
            "id": current.id,
            "name": current.name,
            "phone": current.phone,
            "accountId": account,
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
            "accountId": account,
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


def deactivate_student_access(engine: Engine, student_id: int) -> str | None:
    with MUTATION_LOCK, engine.begin() as connection:
        auth_user_id = accounts.deactivate_account_in_connection(connection, student_id)
        student_service.deactivate_student_in_connection(connection, student_id)
    return auth_user_id
