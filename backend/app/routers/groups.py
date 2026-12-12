from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import GroupUpdateWrite, GroupWrite
from backend.app.services import groups

router = APIRouter(
    prefix="/api/groups",
    tags=["groups"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]
Administrator = Annotated[Actor, Depends(require_administrator)]


@router.get("")
def list_groups(
    engine: EngineDependency, q: str = Query(default="", max_length=120)
) -> list[dict]:
    return groups.list_groups(engine, q)


@router.post("", status_code=201)
def create_group(payload: GroupWrite, engine: EngineDependency) -> dict:
    return groups.create_group(engine, payload.model_dump(by_alias=True))


@router.put("/{group_id}")
def update_group(
    group_id: int,
    payload: GroupUpdateWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return groups.update_group(
        engine,
        group_id,
        payload.model_dump(by_alias=True, exclude={"reason"}),
        audit_actor=actor,
        audit_reason=payload.reason,
    )
