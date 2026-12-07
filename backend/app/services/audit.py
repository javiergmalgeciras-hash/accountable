import json

from sqlalchemy import insert
from sqlalchemy.engine import Connection

from backend.app.db_context import Actor
from backend.app.services.common import DomainError, now_local
from backend.app.tables import audit_events


def write_event(
    connection: Connection,
    actor: Actor,
    *,
    action: str,
    entity_type: str,
    entity_id: int | str,
    reason: str,
    before: dict | None,
    after: dict | None,
) -> None:
    clean_reason = reason.strip()
    if not clean_reason:
        raise DomainError("Indica el motivo de la corrección.")
    connection.execute(
        insert(audit_events).values(
            actor_account_id=actor.account_id,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id),
            reason=clean_reason,
            before_json=json.dumps(before, ensure_ascii=False, sort_keys=True)
            if before is not None
            else None,
            after_json=json.dumps(after, ensure_ascii=False, sort_keys=True)
            if after is not None
            else None,
            created_at=now_local(),
        )
    )
