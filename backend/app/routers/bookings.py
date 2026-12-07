from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.engine import Engine

from backend.app.auth import require_administrator
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import (
    AbsenceWrite,
    CorrectionWrite,
    MoveRecoveryWrite,
    PolicyWrite,
    RecoveryWrite,
)
from backend.app.services import bookings, corrections, recovery_policy

router = APIRouter(
    prefix="/api",
    tags=["bookings"],
    dependencies=[Depends(require_administrator)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]
Administrator = Annotated[Actor, Depends(require_administrator)]


@router.get("/absences")
def list_absences(engine: EngineDependency) -> list[dict]:
    return bookings.list_absences(engine)


@router.post("/absences", status_code=201)
def register_absence(payload: AbsenceWrite, engine: EngineDependency) -> dict:
    return bookings.register_absence(engine, payload.student_id, payload.session_id)


@router.get("/absences/{absence_id}/recoveries")
def eligible_recoveries(absence_id: int, engine: EngineDependency) -> list[dict]:
    return bookings.eligible_recoveries(engine, absence_id)


@router.post("/recoveries", status_code=201)
def book_recovery(payload: RecoveryWrite, engine: EngineDependency) -> dict:
    return bookings.book_recovery(engine, payload.absence_id, payload.session_id)


@router.get("/recovery-policy")
def get_recovery_policy(engine: EngineDependency) -> dict:
    return recovery_policy.get_policy(engine)


@router.put("/recovery-policy")
def update_recovery_policy(
    payload: PolicyWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return recovery_policy.update_policy(
        engine,
        {"noticeHours": payload.notice_hours, "recoveryDays": payload.recovery_days},
        actor,
        payload.reason,
    )


@router.post("/corrections/absences/{absence_id}/revoke")
def correct_absence(
    absence_id: int,
    payload: CorrectionWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return corrections.revoke_absence(
        engine, absence_id, actor, payload.reason, payload.replacement_session_id
    )


@router.post("/corrections/recoveries/{recovery_id}/move")
def move_recovery(
    recovery_id: int,
    payload: MoveRecoveryWrite,
    engine: EngineDependency,
    actor: Administrator,
) -> dict:
    return corrections.move_recovery(
        engine, recovery_id, payload.session_id, actor, payload.reason
    )
