from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import GroupCorrectionWrite, StudentProfileCorrection
from backend.app.services import administration, search

router = APIRouter(
    prefix="/api/admin",
    tags=["administration"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]
Administrator = Annotated[Actor, Depends(require_administrator)]


@router.get("/search")
def global_search(
    engine: EngineDependency, q: str = Query(default="", max_length=120)
) -> dict[str, list[dict]]:
    return search.global_search(engine, q)


@router.get("/correction-records")
def get_correction_records(engine: EngineDependency, actor: Administrator) -> dict:
    return administration.correction_records(engine, actor)


@router.put("/students/{student_id}/profile")
def correct_student_profile(
    student_id: int,
    payload: StudentProfileCorrection,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return administration.correct_student_profile(
        engine, student_id, payload.name, payload.phone, actor, payload.reason
    )


@router.put("/groups/{group_id}")
def correct_group(
    group_id: int,
    payload: GroupCorrectionWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return administration.correct_group(
        engine,
        group_id,
        payload.model_dump(by_alias=True, exclude={"reason"}),
        actor,
        payload.reason,
    )
