from sqlalchemy import select, update

from backend.app.db_context import Actor
from backend.app.services.audit import write_event
from backend.app.services.common import MUTATION_LOCK, DomainError, now_local
from backend.app.tables import recovery_policy


def get_policy(engine) -> dict:
    with engine.connect() as connection:
        row = (
            connection.execute(select(recovery_policy).where(recovery_policy.c.id == 1))
            .mappings()
            .first()
        )
    if not row:
        raise DomainError("No se encontró la política de recuperaciones.", 500)
    return {
        "noticeHours": row.notice_hours,
        "recoveryDays": row.recovery_days,
        "updatedAt": row.updated_at.isoformat(),
    }


def update_policy(engine, payload: dict, actor: Actor, reason: str) -> dict:
    notice_hours = payload.get("noticeHours")
    recovery_days = payload.get("recoveryDays")
    if (
        not isinstance(notice_hours, int)
        or isinstance(notice_hours, bool)
        or notice_hours < 0
    ):
        raise DomainError(
            "El preaviso debe ser un número entero de horas igual o mayor que cero."
        )
    if (
        not isinstance(recovery_days, int)
        or isinstance(recovery_days, bool)
        or recovery_days < 1
    ):
        raise DomainError("El plazo debe ser un número entero de días mayor que cero.")
    clean_reason = reason.strip()
    if not clean_reason:
        raise DomainError("Indica el motivo del cambio de política.")
    with MUTATION_LOCK, engine.begin() as connection:
        previous = (
            connection.execute(select(recovery_policy).where(recovery_policy.c.id == 1))
            .mappings()
            .one()
        )
        updated_at = now_local()
        connection.execute(
            update(recovery_policy)
            .where(recovery_policy.c.id == 1)
            .values(
                notice_hours=notice_hours,
                recovery_days=recovery_days,
                updated_at=updated_at,
            )
        )
        result = {
            "noticeHours": notice_hours,
            "recoveryDays": recovery_days,
            "updatedAt": updated_at.isoformat(),
        }
        write_event(
            connection,
            actor,
            action="recovery_policy_updated",
            entity_type="recovery_policy",
            entity_id=1,
            reason=clean_reason,
            before={
                "noticeHours": previous.notice_hours,
                "recoveryDays": previous.recovery_days,
            },
            after={"noticeHours": notice_hours, "recoveryDays": recovery_days},
        )
    return result
