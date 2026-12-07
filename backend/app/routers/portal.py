from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.engine import Engine

from backend.app.auth import require_student
from backend.app.database import get_engine
from backend.app.db_context import Actor
from backend.app.schemas import PortalAbsenceWrite, RecoveryWrite
from backend.app.services import bookings, portal
from backend.app.services.common import DomainError
from backend.app.tables import absences

router = APIRouter(
    prefix="/api/portal",
    tags=["student portal"],
    dependencies=[Depends(require_student)],
)
EngineDependency = Annotated[Engine, Depends(get_engine)]
StudentActor = Annotated[Actor, Depends(require_student)]


@router.get("")
def get_portal(engine: EngineDependency, actor: StudentActor) -> dict:
    if actor.student_id is None:
        raise DomainError("No se encontró el perfil del alumno.", 403)
    return portal.get_student_portal(engine, actor)


@router.post("/absences", status_code=201)
def report_absence(
    payload: PortalAbsenceWrite,
    engine: EngineDependency,
    actor: StudentActor,
) -> dict:
    if actor.student_id is None:
        raise DomainError("No se encontró el perfil del alumno.", 403)
    return bookings.register_absence(engine, actor.student_id, payload.session_id)


@router.get("/absences/{absence_id}/recoveries")
def list_recoveries(
    absence_id: int,
    engine: EngineDependency,
    actor: StudentActor,
) -> list[dict]:
    if actor.student_id is None:
        raise DomainError("No se encontró el perfil del alumno.", 403)
    with engine.connect() as connection:
        owned = connection.execute(
            select(absences.c.id).where(
                absences.c.id == absence_id,
                absences.c.student_id == actor.student_id,
            )
        ).first()
    if not owned:
        raise DomainError("No se encontró la ausencia.", 404)
    return bookings.eligible_recoveries(engine, absence_id)


@router.post("/recoveries", status_code=201)
def book_recovery(
    payload: RecoveryWrite,
    engine: EngineDependency,
    actor: StudentActor,
) -> dict:
    if actor.student_id is None:
        raise DomainError("No se encontró el perfil del alumno.", 403)
    with engine.connect() as connection:
        owned = connection.execute(
            select(absences.c.id).where(
                absences.c.id == payload.absence_id,
                absences.c.student_id == actor.student_id,
            )
        ).first()
    if not owned:
        raise DomainError("No se encontró la ausencia.", 404)
    return bookings.book_recovery(engine, payload.absence_id, payload.session_id)
