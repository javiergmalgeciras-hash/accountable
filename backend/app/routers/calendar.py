from datetime import date, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.schemas import CalendarDayWrite, ManualSessionWrite
from backend.app.services import calendar, sessions
from backend.app.services.common import now_local

router = APIRouter(
    prefix="/api/calendar",
    tags=["calendar"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]


@router.get("")
def list_calendar(
    engine: EngineDependency, start: date | None = None, end: date | None = None
) -> dict:
    first = start or now_local().date()
    last = end or first + timedelta(days=35)
    return {
        "days": calendar.list_calendar(engine, first, last),
        "sessions": sessions.list_sessions(engine, first, last),
    }


@router.put("/days/{day}")
def set_calendar_day(
    day: date, payload: CalendarDayWrite, engine: EngineDependency
) -> dict:
    return calendar.set_calendar_day(
        engine,
        day,
        {"isNonWorking": payload.is_non_working, "note": payload.note},
    )


@router.post("/manual-sessions", status_code=201)
def enable_manual_session(
    payload: ManualSessionWrite, engine: EngineDependency
) -> dict:
    return calendar.enable_manual_session(
        engine,
        {"groupId": payload.group_id, "startsAt": payload.starts_at},
    )
