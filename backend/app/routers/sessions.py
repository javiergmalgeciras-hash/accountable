from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.services import quick_absence, sessions
from backend.app.services.common import now_local

router = APIRouter(
    prefix="/api/sessions",
    tags=["sessions"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]


@router.get("")
def list_sessions(
    engine: EngineDependency,
    start: date | None = None,
    end: date | None = None,
    group_id: int | None = None,
) -> list[dict]:
    first = start or now_local().date()
    return sessions.list_sessions(engine, first, end or first, group_id)


@router.get("/quick-absence")
def list_quick_absence_sessions(
    student_id: int, engine: EngineDependency
) -> list[dict]:
    return quick_absence.list_eligible_sessions(engine, student_id)


@router.get("/{session_id}")
def get_session(session_id: int, engine: EngineDependency) -> dict:
    return sessions.get_session(engine, session_id)
